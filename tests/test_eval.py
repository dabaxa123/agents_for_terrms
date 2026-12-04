import pytest

from tosguard import db, fetcher, llm
from tosguard import eval as tg_eval
from tests.conftest import RF01_QUOTE, RF05_QUOTE, RF09_QUOTE, result

LABELS = """# comment kept by --hash
policies:
  - id: labeled
    platform: Acme
    doc_type: tos
    url: https://acme.example/terms
    text_file: texts/labeled.txt
    text_sha256:   # filled by --hash
    expected_flags: [RF01, RF05, RF12]
  - id: unlabeled
    platform: Beta
    doc_type: privacy
    url: https://beta.example/privacy
    text_file: texts/unlabeled.txt
    text_sha256:
    expected_flags:  # TODO
"""


@pytest.fixture
def setup(tmp_path, monkeypatch, policy_text):
    (tmp_path / "texts").mkdir()
    (tmp_path / "texts" / "labeled.txt").write_text(policy_text, encoding="utf-8")
    (tmp_path / "texts" / "unlabeled.txt").write_text(policy_text + "\nBeta addendum.", encoding="utf-8")
    labels = tmp_path / "labels.yaml"
    labels.write_text(LABELS, encoding="utf-8")

    def no_fetch(url):
        raise AssertionError("eval must not fetch")

    monkeypatch.setattr(fetcher, "fetch", no_fetch)
    args = ["--labels", str(labels), "--db", str(tmp_path / "e.db"), "--out-dir", str(tmp_path)]
    return tmp_path, labels, args


def test_hash_fills_empty_hashes_and_keeps_comments(setup, policy_text):
    tmp_path, labels, args = setup
    assert tg_eval.main(args + ["--hash"]) == 0
    text = labels.read_text(encoding="utf-8")
    assert f"text_sha256: {db.sha256(policy_text)}" in text
    assert "# comment kept by --hash" in text and "# TODO" in text
    assert [p["text_sha256"] for p in tg_eval.load_labels(labels)] == [
        db.sha256(policy_text), db.sha256(policy_text + "\nBeta addendum.")]


def test_hash_skips_empty_file(setup):
    tmp_path, labels, args = setup
    (tmp_path / "texts" / "unlabeled.txt").write_text("", encoding="utf-8")
    tg_eval.main(args + ["--hash"])
    assert [bool(p["text_sha256"]) for p in tg_eval.load_labels(labels)] == [True, False]


def test_crlf_and_bom_do_not_change_hash(setup, policy_text):
    tmp_path, labels, args = setup
    tg_eval.main(args + ["--hash"])
    (tmp_path / "texts" / "labeled.txt").write_bytes(b"\xef\xbb\xbf" + policy_text.replace("\n", "\r\n").encode("utf-8"))
    texts, problems = tg_eval.check_texts(tg_eval.load_labels(labels))
    assert problems == [] and texts["labeled"] == policy_text


@pytest.mark.parametrize("breakage, message", [
    ("changed", "changed: sha256"),
    ("empty", "is empty"),
    ("missing", "missing file"),
    ("unhashed", "text_sha256 is empty"),
])
def test_refuses_unfrozen_inputs(setup, fake_llm, capsys, breakage, message):
    tmp_path, labels, args = setup
    if breakage != "unhashed":
        tg_eval.main(args + ["--hash"])
    f = tmp_path / "texts" / "labeled.txt"
    if breakage == "changed":
        f.write_text(f.read_text(encoding="utf-8") + " edited", encoding="utf-8")
    elif breakage == "empty":
        f.write_text("", encoding="utf-8")
    elif breakage == "missing":
        f.unlink()
    fake_llm["results"] = [result()]

    assert tg_eval.main(args + ["--models", "m1"]) == 2
    assert message in capsys.readouterr().err
    assert fake_llm["calls"] == [] and not list(tmp_path.glob("results_*.md"))


def test_eval_end_to_end(setup, fake_llm, log_dir):
    tmp_path, labels, args = setup
    tg_eval.main(args + ["--hash"])
    # RF01 + RF05 correct, RF09 false positive, RF12 missed
    fake_llm["results"] = [result(("RF01", RF01_QUOTE), ("RF05", RF05_QUOTE), ("RF09", RF09_QUOTE))]

    assert tg_eval.main(args + ["--models", "m1,m2"]) == 0
    report = next(tmp_path.glob("results_*.md")).read_text(encoding="utf-8")
    assert "| m1 | 2 | 0 | 1 | 2 | 1 | 1 | 67% | 67% | 0 |" in report
    assert "| m1 | RF09 | RF12 |" in report
    assert "| labeled | texts/labeled.txt |" in report
    fp_section = report.split("## False positives with quotes")[1].split("##")[0]
    assert "- m1 / labeled / **RF09**" in fp_section and "Your continued use" in fp_section
    assert "- m1 / labeled / **RF12**: not raised" in report
    assert "| labeled | RF01 RF05 RF12 | m1 | review | 7 |" in report  # score column
    assert len(fake_llm["calls"]) == 4  # 2 models x 2 policies

    # second run reuses cached analyses and writes a new results file
    assert tg_eval.main(args + ["--models", "m1"]) == 0
    assert len(fake_llm["calls"]) == 4
    assert len(list(tmp_path.glob("results_*.md"))) == 2
    assert llm.model_name() == "test-model"  # LLM_MODEL restored


def test_eval_failure_recorded(setup, monkeypatch):
    tmp_path, labels, args = setup
    tg_eval.main(args + ["--hash"])

    def boom(*a, **k):
        raise TimeoutError("slow")

    monkeypatch.setattr(llm, "analyze", boom)
    assert tg_eval.main(args + ["--models", "m1"]) == 0
    report = next(tmp_path.glob("results_*.md")).read_text(encoding="utf-8")
    assert "| m1 | 0 | 2 |" in report
    assert "TimeoutError: slow" in report


@pytest.mark.parametrize("bad", ["none", "RF02 reason- shares data", "[RF02, shares data]", "[RF07]"])
def test_rejects_free_text_labels(tmp_path, bad):
    labels = tmp_path / "labels.yaml"
    labels.write_text(f"policies:\n  - id: x\n    text_file: x.txt\n    expected_flags: {bad}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="expected_flags must be a list"):
        tg_eval.load_labels(labels)


def test_no_score_then_cached_only(setup, fake_llm):
    tmp_path, labels, args = setup
    tg_eval.main(args + ["--hash"])
    fake_llm["results"] = [result(("RF01", RF01_QUOTE))]

    assert tg_eval.main(args + ["--models", "m1", "--no-score"]) == 0
    assert len(fake_llm["calls"]) == 2 and not list(tmp_path.glob("results_*.md"))

    # scoring pass: reads the stored analyses, no LLM calls; m2 was never run -> failures
    assert tg_eval.main(args + ["--models", "m1,m2", "--cached-only"]) == 0
    assert len(fake_llm["calls"]) == 2
    report = next(tmp_path.glob("results_*.md")).read_text(encoding="utf-8")
    assert "| m1 | 2 | 0 |" in report and "| m2 | 0 | 2 |" in report
    assert "no cached analysis" in report


def test_stability_runs(setup, fake_llm):
    tmp_path, labels, args = setup
    tg_eval.main(args + ["--hash"])
    # warm the normal cache first: stability runs must neither reuse it nor replace it
    fake_llm["results"] = [result(("RF09", RF09_QUOTE))]
    tg_eval.main(args + ["--models", "m1", "--no-score"])
    assert len(fake_llm["calls"]) == 2

    # labeled policy: RF01 in 3/3 runs, RF05 in 2/3; unlabeled policy: RF09 every run
    fake_llm["results"] = [result(("RF01", RF01_QUOTE), ("RF05", RF05_QUOTE)),
                           result(("RF01", RF01_QUOTE)),
                           result(("RF01", RF01_QUOTE), ("RF05", RF05_QUOTE)),
                           result(("RF09", RF09_QUOTE))]
    assert tg_eval.main(args + ["--models", "m1", "--runs", "3"]) == 0
    assert len(fake_llm["calls"]) == 2 + 6

    report = next(tmp_path.glob("stability_*.md")).read_text(encoding="utf-8")
    assert "| labeled | review / caution / review | 6 / 3 / 6 | yes | RF01 | RF05 (2/3) | 0 |" in report
    assert "| unlabeled | ok / ok / ok | 1 / 1 / 1 | no | RF09 | - | 0 |" in report

    conn = db.connect(tmp_path / "e.db")
    idx = [r[0] for r in conn.execute("SELECT run_index FROM analyses ORDER BY id")]
    assert idx == [None, None, 1, 2, 3, 1, 2, 3]
    conn.close()
    # cached-only still scores the ordinary analyses, not the last stability run
    assert tg_eval.main(args + ["--models", "m1", "--cached-only"]) == 0
    assert "| labeled | RF01 RF05 RF12 | m1 | ok | 1 | RF09 |" in next(tmp_path.glob("results_*.md")).read_text(encoding="utf-8")


def test_runs_rejects_cached_only(setup):
    tmp_path, labels, args = setup
    with pytest.raises(SystemExit):
        tg_eval.main(args + ["--runs", "3", "--cached-only"])
