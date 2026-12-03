# ToS Guard

Fetches a Terms of Service / privacy policy, stores a snapshot in SQLite, asks an LLM to flag
red flags from `tosguard/rubric.yaml`, verifies every quote against the text, and computes a verdict
(`review` if any high flag, `caution` if 2+ distinct medium flags, else `ok`).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # then set LLM_API_KEY
```

Any OpenAI-compatible endpoint works: set `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (env vars or `.env`).

## Usage

```powershell
python -m tosguard.cli analyze https://www.mozilla.org/en-US/privacy/firefox/ --platform Mozilla --type privacy
python -m tosguard.cli analyze https://example.com/terms --platform Example --type tos --agreed
python -m tosguard.cli show Mozilla
python -m tosguard.cli history Mozilla
```

Re-analyzing unchanged text with the same rubric and model reuses the stored result; add `--force` to call the LLM again.
The database defaults to `tosguard.db` (override with `--db` or `TOSGUARD_DB`).

## Evaluation

Labels live in `eval/labels.yaml` (`expected_flags` per policy; empty = not labeled yet).
Policy texts are stored in `eval/eval.db` (gitignored); reports go to `eval/results_<date>.md` (committed).

```powershell
python -m tosguard.eval --fetch-only        # fetch/store policies, print sizes
python -m tosguard.eval --models nvidia/nemotron-3.5-super-vl-120b-a12b,nvidia/nemotron-3-ultra-550b-a55b,stepfun-ai/step-5-preview,moonshotai/kimi-k3.1-pro
```

Cached analyses (same text, rubric and model) are reused; `--force` re-runs the LLM, `--refetch` downloads the policies again.

## Tests

```powershell
pytest              # offline, LLM mocked (live tests excluded)
pytest -m live -s   # real LLM call, needs LLM_API_KEY
```
