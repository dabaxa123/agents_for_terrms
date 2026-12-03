from tosguard import eval as tg_eval
from tosguard import review
from tests.conftest import RF01_QUOTE, RF05_QUOTE, result
from tests.test_eval import LABELS, setup  # noqa: F401 (fixture)


def test_excerpt_max_two_sentences():
    assert review.excerpt("One.  Two!\nThree? Four.") == "One. Two! [...]"
    assert review.excerpt("Only one sentence") == "Only one sentence"


def test_review_sheets(setup, fake_llm):
    tmp_path, labels, args = setup
    tg_eval.main(args + ["--hash"])
    fake_llm["results"] = [result(("RF01", RF01_QUOTE), ("RF05", RF05_QUOTE)),  # m1 / labeled
                           result(("RF01", RF01_QUOTE)),                         # m1 / unlabeled
                           result(("RF01", RF01_QUOTE[:60]), ("RF10", ""))]      # m2 / both
    tg_eval.main(args + ["--models", "m1,m2", "--no-score"])
    calls = len(fake_llm["calls"])

    out = tmp_path / "review"
    review_args = ["--labels", str(labels), "--db", str(tmp_path / "e.db"), "--out-dir", str(out)]
    assert review.main(review_args + ["--models", "m1,m2,m3"]) == 0
    assert len(fake_llm["calls"]) == calls  # no LLM calls

    sheet = (out / "acme.md").read_text(encoding="utf-8")
    rf01 = sheet.split("### RF01")[1].split("###")[0]
    assert "- [ ] confirmed" in rf01 and "raised by: m1, m2 (2/3)" in rf01
    assert rf01.count("> ") == 1  # m2's shorter quote merged into m1's
    assert "(absence flag, no quote)" in sheet.split("### RF10")[1]
    assert "| m3 | no analysis (failed run) |" in sheet
    not_raised = sheet.split("## Not raised by any model")[1]
    assert "RF12" in not_raised and "`terminate`" in not_raised and "RF01" not in not_raised
    assert (out / "beta.md").exists()
