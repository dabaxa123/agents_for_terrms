from types import SimpleNamespace

import httpx2
import openai
import pytest

from tosguard import llm
from tosguard.analyzer import AnalysisResult

GOOD = '{"verdict_summary": "s", "flags": [{"flag_id": "RF05", "quote": "q", "explanation": "e"}]}'


def _resp(content: str, model: str = "served-model"):
    msg = SimpleNamespace(content=content)
    return SimpleNamespace(model=model, choices=[SimpleNamespace(message=msg, finish_reason="stop")])


def _status_error(cls, code: int):
    req = httpx2.Request("POST", "https://example.invalid/v1/chat/completions")
    return cls("err", response=httpx2.Response(code, request=req, headers={"retry-after": "0"}), body=None)


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return _resp(out)


@pytest.fixture
def client(monkeypatch):
    def install(*outcomes):
        c = FakeClient(outcomes)
        monkeypatch.setattr(llm, "_client", lambda: c)
        return c

    monkeypatch.setattr(llm, "_schema_mode_ok", {})
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    return install


def test_json_schema_mode_used_first(client):
    c = client(GOOD)
    out = llm.analyze("sys", "doc", AnalysisResult)
    assert out.flags[0].flag_id == "RF05"
    assert c.calls[0]["response_format"]["type"] == "json_schema"
    assert llm.last_model == "served-model"


def test_fallback_to_json_mode_when_schema_rejected(client):
    c = client(_status_error(openai.BadRequestError, 400), GOOD)
    llm.analyze("sys", "doc", AnalysisResult)
    assert c.calls[1]["response_format"] == {"type": "json_object"}
    assert "JSON Schema" in c.calls[1]["messages"][0]["content"]


def test_reask_once_on_validation_error(client):
    bad = '{"verdict_summary": "s", "flags": [{"flag_id": "RF99", "quote": "q", "explanation": "e"}]}'
    c = client(bad, GOOD)
    out = llm.analyze("sys", "doc", AnalysisResult)
    assert out.flags[0].flag_id == "RF05"
    assert len(c.calls) == 2 and c.calls[1]["messages"][-1]["role"] == "user"


def test_retries_on_429_and_5xx(client):
    c = client(_status_error(openai.RateLimitError, 429), _status_error(openai.InternalServerError, 503), GOOD)
    llm.analyze("sys", "doc", AnalysisResult)
    assert len(c.calls) == 3


def test_gives_up_after_three_retries(client):
    client(*[_status_error(openai.RateLimitError, 429)] * 4)
    with pytest.raises(openai.RateLimitError):
        llm.analyze("sys", "doc", AnalysisResult)


def _timeout():
    return openai.APITimeoutError(request=httpx2.Request("POST", "https://example.invalid/v1/chat/completions"))


def test_timeout_retried_only_once(client):
    c = client(_timeout(), _timeout(), GOOD)
    with pytest.raises(openai.APITimeoutError):
        llm.analyze("sys", "doc", AnalysisResult)
    assert len(c.calls) == 2


def test_timeout_then_rate_limit_still_retried(client):
    c = client(_timeout(), _status_error(openai.RateLimitError, 429), GOOD)
    llm.analyze("sys", "doc", AnalysisResult)
    assert len(c.calls) == 3


def test_timeout_configurable(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "x")
    monkeypatch.delenv("LLM_TIMEOUT", raising=False)
    assert llm._client().timeout == 240
    monkeypatch.setenv("LLM_TIMEOUT", "90")
    assert llm._client().timeout == 90


def test_strips_reasoning_before_parsing():
    text = '<think>maybe {"flags": []} is enough?</think>\n```json\n' + GOOD + "\n```"
    assert llm._parse(text, AnalysisResult).flags[0].quote == "q"
    harmony = '<|channel|>analysis<|message|>thinking {"x": 1}<|end|><|start|>assistant<|channel|>final<|message|>' + GOOD
    assert llm._parse(harmony, AnalysisResult).verdict_summary == "s"
    unopened = 'reasoning here {"a": 1}</think>' + GOOD
    assert llm._parse(unopened, AnalysisResult).verdict_summary == "s"


def _logs(log_dir):
    import json
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(log_dir.glob("*.json"))]


def test_raw_response_logged_with_request_params(client, log_dir, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "vendor/some-model")
    client(GOOD)
    with llm.log_tag("Acme Notes"):
        llm.analyze("sys prompt", "the document", AnalysisResult)
    files = list(log_dir.glob("*.json"))
    assert len(files) == 1 and files[0].name.endswith("_vendor-some-model_Acme-Notes.json")
    rec = _logs(log_dir)[0]
    assert rec["platform"] == "Acme Notes" and rec["stage"] == "json_schema"
    assert rec["request"]["model"] == "vendor/some-model" and rec["request"]["temperature"] == 0
    assert rec["request"]["response_format"]["type"] == "json_schema"
    assert rec["request"]["messages"][1] == {"role": "user", "chars": 12, "sha256": rec["request"]["messages"][1]["sha256"]}
    assert rec["response"]["content"] == GOOD and "parse_error" not in rec


def test_parse_error_and_api_error_logged(client, log_dir):
    client(_status_error(openai.BadRequestError, 400), "not json at all", GOOD)
    llm.analyze("sys", "doc", AnalysisResult)
    recs = _logs(log_dir)
    assert [r["stage"] for r in recs] == ["json_schema", "json_object", "reask"]
    assert "BadRequestError" in recs[0]["api_error"]
    assert recs[1]["response"]["content"] == "not json at all" and "no JSON object" in recs[1]["parse_error"]
    assert "parse_error" not in recs[2]
