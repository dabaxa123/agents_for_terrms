from tosguard import eval as tg_eval
from tosguard import fetcher, llm
from tests.conftest import RF01_QUOTE, RF05_QUOTE, RF09_QUOTE, result

LABELS = """
policies:
  - id: labeled
    platform: Acme
    doc_type: tos
    url: https://acme.example/terms
    expected_flags: [RF01, RF05, RF12]
  - id: unlabeled
    platform: Beta
    doc_type: privacy
    url: https://beta.example/privacy
    expected_flags:  # TODO
  - id: broken
    platform: Gamma
    doc_type: privacy
    url: https://gamma.example/privacy
    expected_flags: []
"""


def test_eval_end_to_end(tmp_path, monkeypatch, policy_text, fake_llm):
    labels = tmp_path / "labels.yaml"
    labels.write_text(LABELS, encoding="utf-8")

    def fake_fetch(url):
        if "gamma" in url:
            raise ValueError("JS-rendered")
        return policy_text if "acme" in url else policy_text + "\nBeta addendum."

    monkeypatch.setattr(fetcher, "fetch", fake_fetch)
    # RF01 + RF05 correct, RF09 false positive, RF12 missed
    fake_llm["results"] = [result(("RF01", RF01_QUOTE), ("RF05", RF05_QUOTE), ("RF09", RF09_QUOTE))]
    args = ["--labels", str(labels), "--db", str(tmp_path / "e.db"), "--out-dir", str(tmp_path)]

    assert tg_eval.main(args + ["--models", "m1,m2"]) == 0
    report = (tmp_path / sorted(p.name for p in tmp_path.glob("results_*.md"))[0]).read_text(encoding="utf-8")
    assert "| m1 | 2 | 0 | 1 | 2 | 1 | 1 | 67% | 67% | 0 |" in report
    assert "| m1 | RF09 | RF12 |" in report
    assert "broken: ValueError: JS-rendered" in report
    assert len(fake_llm["calls"]) == 4  # 2 models x 2 fetchable policies

    # second run reuses cached analyses and writes a new results file
    assert tg_eval.main(args + ["--models", "m1"]) == 0
    assert len(fake_llm["calls"]) == 4
    assert len(list(tmp_path.glob("results_*.md"))) == 2
    assert llm.model_name() == "test-model"  # LLM_MODEL restored


def test_eval_failure_recorded(tmp_path, monkeypatch, policy_text):
    labels = tmp_path / "labels.yaml"
    labels.write_text(LABELS, encoding="utf-8")
    monkeypatch.setattr(fetcher, "fetch", lambda url: policy_text)

    def boom(*a, **k):
        raise TimeoutError("slow")

    monkeypatch.setattr(llm, "analyze", boom)
    assert tg_eval.main(["--labels", str(labels), "--db", str(tmp_path / "e.db"),
                         "--out-dir", str(tmp_path), "--models", "m1"]) == 0
    report = next(tmp_path.glob("results_*.md")).read_text(encoding="utf-8")
    assert "| m1 | 0 | 3 |" in report
    assert "TimeoutError: slow" in report
