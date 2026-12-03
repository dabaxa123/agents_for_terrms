from pathlib import Path

import pytest

from tosguard import analyzer, db, llm
from tosguard.analyzer import AnalysisResult, Flag

FIXTURE = Path(__file__).parent / "fixtures" / "policy.txt"

# planted flags, quoted the way a model typically would (straight quotes, single spaces)
RF01_QUOTE = ("We may sell your personal information to our business partners in exchange for "
              "monetary or other valuable consideration.")
RF05_QUOTE = ("Any dispute arising out of or relating to these Terms will be resolved by binding "
              "individual arbitration, and you waive any right to participate in a class action lawsuit "
              "or class-wide arbitration.")
RF09_QUOTE = ('Your continued use of the Service after any change constitutes your acceptance of the '
              'revised "Terms".')


@pytest.fixture
def policy_text() -> str:
    return FIXTURE.read_text(encoding="utf-8")


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "test.db")
    yield c
    c.close()


@pytest.fixture
def fake_llm(monkeypatch):
    """Patch llm.analyze to return queued AnalysisResults; records calls."""
    state = {"results": [], "calls": []}

    def fake(system_prompt, document_text, schema):
        state["calls"].append(document_text)
        llm.last_model = "private/test-model-served"  # NIM reports a different name than requested
        return state["results"].pop(0) if len(state["results"]) > 1 else state["results"][0]

    monkeypatch.setattr(llm, "analyze", fake)
    monkeypatch.setattr(llm, "last_model", None)
    monkeypatch.setenv("LLM_MODEL", "test-model")
    return state


def result(*flags: tuple[str, str], summary: str = "summary") -> AnalysisResult:
    return AnalysisResult(verdict_summary=summary,
                          flags=[Flag(flag_id=f, quote=q, explanation=f"why {f}") for f, q in flags])


@pytest.fixture(autouse=True)
def _clear_rubric_cache():
    analyzer.load_rubric.cache_clear()


@pytest.fixture(autouse=True)
def log_dir(tmp_path, monkeypatch):
    # keep raw LLM logs out of the repo during tests
    d = tmp_path / "llm-logs"
    monkeypatch.setenv("TOSGUARD_LOG_DIR", str(d))
    return d
