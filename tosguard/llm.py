import hashlib
import json
import logging
import os
import re
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeVar

import openai
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
# openai/gpt-oss-120b is not in NIM's /v1/models list (checked 2026-12-03); closest-size large model
DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
RETRIES = 3  # for 429/5xx/connection errors
TIMEOUT_RETRIES = 1  # a slow model rarely gets faster on retry
DEFAULT_TIMEOUT = 240.0
REJECTED = (openai.BadRequestError, openai.UnprocessableEntityError)
TRANSIENT = (openai.RateLimitError, openai.InternalServerError, openai.APIConnectionError)  # incl. APITimeoutError

T = TypeVar("T", bound=BaseModel)

last_model: str | None = None  # model name reported by the most recent response
_schema_mode_ok: dict[tuple[str, str], bool] = {}  # (base_url, model) -> json_schema accepted?
_log_tag: ContextVar[str] = ContextVar("llm_log_tag", default="untagged")  # platform name for raw logs


def load_env_file(path: str | os.PathLike = ".env") -> None:
    # minimal .env loader; real env vars win
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def base_url() -> str:
    return os.getenv("LLM_BASE_URL") or DEFAULT_BASE_URL


def model_name() -> str:
    return os.getenv("LLM_MODEL") or DEFAULT_MODEL


def _client() -> openai.OpenAI:
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise RuntimeError("LLM_API_KEY is not set")
    return openai.OpenAI(base_url=base_url(), api_key=key, max_retries=0,
                         timeout=float(os.getenv("LLM_TIMEOUT") or DEFAULT_TIMEOUT))


def _retry_after(err: Exception) -> float | None:
    resp = getattr(err, "response", None)
    try:
        return min(float(resp.headers["retry-after"]), 60.0)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _params(messages: list[dict], fmt: dict | None) -> dict:
    kwargs = {"model": model_name(), "messages": messages, "temperature": 0,
              "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "16384"))}
    if fmt:
        kwargs["response_format"] = fmt
    return kwargs


def _call(client: openai.OpenAI, messages: list[dict], fmt: dict | None):
    kwargs = _params(messages, fmt)
    timeouts = 0
    for attempt in range(RETRIES + 1):
        try:
            return client.chat.completions.create(**kwargs)
        except TRANSIENT as e:
            if isinstance(e, openai.APITimeoutError):
                timeouts += 1
                if timeouts > TIMEOUT_RETRIES:
                    raise
            if attempt == RETRIES:
                raise
            delay = _retry_after(e) or 2 ** (attempt + 1)
            log.warning("LLM call failed (%s), retry %d/%d in %.0fs", type(e).__name__, attempt + 1, RETRIES, delay)
            time.sleep(delay)


def _strip_reasoning(text: str) -> str:
    text = re.sub(r"<(think|thinking|reasoning)>.*?</\1>", "", text, flags=re.S | re.I)
    # unopened closing tag: everything before it is reasoning
    m = list(re.finditer(r"</(think|thinking|reasoning)>", text, flags=re.I))
    if m:
        text = text[m[-1].end():]
    # harmony-style channels (gpt-oss): keep only the final message
    if "<|message|>" in text:
        text = text.rsplit("<|message|>", 1)[1]
    return text.replace("<|end|>", "").replace("<|return|>", "").strip()


def _extract_json(text: str) -> dict:
    fence = re.findall(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if fence:
        text = fence[-1]
    decoder = json.JSONDecoder()
    found, i = None, text.find("{")
    while i != -1:
        try:
            obj, end = decoder.raw_decode(text, i)
            if isinstance(obj, dict):
                found = obj  # keep the last top-level object (the final answer)
            i = text.find("{", end)
        except json.JSONDecodeError:
            i = text.find("{", i + 1)
    if found is None:
        raise ValueError("no JSON object found in model output")
    return found


def _content(resp) -> str:
    choice = resp.choices[0]
    content = choice.message.content or ""
    if not content.strip() and choice.finish_reason == "length":
        raise ValueError("model hit max_tokens before answering; raise LLM_MAX_TOKENS")
    return content


def _parse(content: str, schema: type[T]) -> T:
    return schema.model_validate(_extract_json(_strip_reasoning(content)))


# --- raw response logging ------------------------------------------------------

@contextmanager
def log_tag(tag: str):
    token = _log_tag.set(tag)
    try:
        yield
    finally:
        _log_tag.reset(token)


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:60] or "na"


def _request_log(messages: list[dict], fmt: dict | None) -> dict:
    params = _params(messages, fmt)
    # the document (2nd message) is logged as size + hash; its text is in the DB
    doc = messages[1]["content"]
    params["messages"] = [m if i != 1 else {"role": "user", "chars": len(doc),
                                            "sha256": hashlib.sha256(doc.encode("utf-8")).hexdigest()}
                          for i, m in enumerate(messages)]
    return {"base_url": base_url(), **params}


def _response_log(resp) -> dict:
    if hasattr(resp, "model_dump"):
        return resp.model_dump(mode="json")  # includes extra fields such as reasoning_content
    choice = resp.choices[0]
    return {"model": resp.model, "finish_reason": choice.finish_reason, "content": choice.message.content}


def _write_log(record: dict) -> None:
    try:
        folder = Path(os.getenv("TOSGUARD_LOG_DIR") or "logs/llm")
        folder.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc)
        stem = f"{now:%Y%m%dT%H%M%S}.{now.microsecond // 1000:03d}_{_slug(model_name())}_{_slug(_log_tag.get())}"
        path, n = folder / f"{stem}.json", 2
        while path.exists():
            path, n = folder / f"{stem}_{n}.json", n + 1
        record = {"timestamp": now.isoformat(), "platform": _log_tag.get(), **record}
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    except Exception as e:  # logging must never break an analysis
        log.warning("could not write raw LLM log: %s", e)


def _logged_call(client: openai.OpenAI, messages: list[dict], fmt: dict | None, stage: str):
    record = {"stage": stage, "request": _request_log(messages, fmt)}
    started = time.perf_counter()
    try:
        resp = _call(client, messages, fmt)
    except Exception as e:
        record.update(duration_s=round(time.perf_counter() - started, 2), api_error=f"{type(e).__name__}: {e}")
        _write_log(record)
        raise
    record.update(duration_s=round(time.perf_counter() - started, 2), response=_response_log(resp))
    return resp, record


def _parse_logged(resp, record: dict, schema: type[T]) -> T:
    try:
        return _parse(_content(resp), schema)
    except (ValueError, ValidationError) as e:
        record["parse_error"] = str(e)
        raise
    finally:
        _write_log(record)


def analyze(system_prompt: str, document_text: str, schema: type[T]) -> T:
    global last_model
    client = _client()
    key = (base_url(), model_name())
    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": document_text}]
    resp, record, fmt = None, None, None

    if _schema_mode_ok.get(key, True):
        fmt = {"type": "json_schema",
               "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()}}
        try:
            resp, record = _logged_call(client, messages, fmt, "json_schema")
            _schema_mode_ok[key] = True
        except REJECTED as e:
            log.info("json_schema rejected (%s); falling back to JSON mode", e.status_code)
            _schema_mode_ok[key] = False

    if resp is None:
        # JSON mode with the schema in the prompt; plain mode if JSON mode is rejected too
        messages[0] = {"role": "system", "content": system_prompt
                       + "\n\nReply with only a JSON object matching this JSON Schema:\n"
                       + json.dumps(schema.model_json_schema())}
        fmt = {"type": "json_object"}
        try:
            resp, record = _logged_call(client, messages, fmt, "json_object")
        except REJECTED:
            fmt = None
            resp, record = _logged_call(client, messages, fmt, "plain")

    try:
        result = _parse_logged(resp, record, schema)
    except (ValueError, ValidationError) as e:
        log.warning("invalid model output, re-asking once: %s", str(e)[:300])
        messages += [
            {"role": "assistant", "content": resp.choices[0].message.content or ""},
            {"role": "user", "content": f"Your reply was invalid: {str(e)[:2000]}\n"
                                        "Reply again with only the corrected JSON object."},
        ]
        resp, record = _logged_call(client, messages, fmt, "reask")
        result = _parse_logged(resp, record, schema)

    last_model = resp.model or model_name()
    return result
