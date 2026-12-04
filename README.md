# ToS Guard

[![tests](https://github.com/dabaxa123/agents_for_terrms/actions/workflows/tests.yml/badge.svg)](https://github.com/dabaxa123/agents_for_terrms/actions/workflows/tests.yml)

Fetches a Terms of Service / privacy policy, stores a snapshot in SQLite, asks an LLM to flag
red flags from `tosguard/rubric.yaml`, verifies every quote against the text, and computes a verdict
from a score over distinct flag ids (high 3, medium 1, low 0.5): `ok` below 3, `caution` 3 to 5.5,
`review` 6 or more. Weights and thresholds live in `rubric.yaml`.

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

## Run with Docker

The image runs `python -m tosguard.cli` as a non-root user. The database and raw LLM logs live in the `/data`
volume (`TOSGUARD_DB=/data/tosguard.db`, `TOSGUARD_LOG_DIR=/data/logs/llm`). `.env` is never copied into the
image: pass it at run time with `--env-file`. Docker reads values literally, so do not quote them in `.env`.

```powershell
docker build -t tosguard .

# named volume
docker run --rm --env-file .env -v tosguard-data:/data tosguard analyze https://www.mozilla.org/en-US/privacy/firefox/ --platform Mozilla --type privacy
docker run --rm -v tosguard-data:/data tosguard show Mozilla
docker run --rm -v tosguard-data:/data tosguard history Mozilla

# or a host folder, e.g. to reuse an existing database copied to data/tosguard.db
docker run --rm -v "${PWD}/data:/data" tosguard show Mozilla
```

## Evaluation

Inputs are frozen: `eval/labels.yaml` lists each policy with `text_file` (under `eval/texts/`, gitignored),
`text_sha256` and `expected_flags` (empty = not labeled yet). The eval never fetches live and refuses to run
if any file is missing, empty or differs from its recorded hash.

```powershell
python -m tosguard.eval --hash   # after pasting/replacing a text: fill empty text_sha256 values
python -m tosguard.eval           # default candidates (CANDIDATES in tosguard/eval.py)
python -m tosguard.eval --models m1,m2
```

Cached analyses (same text, rubric and model) are reused; `--force` re-runs the LLM.
`--no-score` only runs and caches analyses; `--cached-only` scores stored analyses and never calls the LLM.
`--runs N` (N > 1) is a stability check: N fresh LLM calls per policy, each stored with its `run_index`
(never reused as the cache), reported in `eval/stability_<date>.md` as flags seen in N/N, k/N runs and
whether the verdict changed.

Labeling: `python -m tosguard.review` writes `eval/review/<platform>.md` from the cached analyses: every flag a
model raised (quotes trimmed to 2 sentences, which models found it, a `[ ] confirmed` box) and the flags nobody
raised, with search keywords. Confirmed ids go into `expected_flags` in `labels.yaml`.
Analyses are stored in `eval/eval.db` (gitignored); reports go to `eval/results_<date>.md` (committed).

## Rubric v5 notes

Planned, not implemented.

- **Payment card data exclusion for own-payment processing.** Card or bank account numbers that the company
  (or its payment processor) handles only to charge the user for the company's own service are not sensitive
  data for RF07a/RF07b. Flag them only when used for another purpose (ads, profiling, sharing for value) or
  kept after the payment purpose ends. Reason: in v4 TikTok RF07b was raised on "payment card information"
  for purchases, which would make every paid service a high flag.
- **Legal-basis field per flag.** Each flag gets a `legal_basis`: `consent`, `contract`, `legal_obligation`,
  `legitimate_interest`, `vital_interest`, `public_task` or `not_stated`, with its own verbatim quote validated
  like the flag quote (no quote means `not_stated`). Reason: RF07a vs RF07b turns on explicit consent, and
  Liberty Bank's "unless the law permits us to process this type of Data without your consent" is a legal
  obligation the current rubric cannot express. Needs: Pydantic `Flag` field, a `flags` column (migration),
  a column in the review sheets, and a decision whether `legal_obligation` may qualify for RF07a.

## Raw LLM logs

Every LLM response (CLI and eval) is saved before parsing to `logs/llm/<timestamp>_<model>_<platform>.json`
with the request parameters (the document as length + sha256), the full response including any reasoning,
and the API or parse error if there was one. Override the folder with `TOSGUARD_LOG_DIR`. `logs/` is gitignored.

## Tests

```powershell
pytest              # offline, LLM mocked (live tests excluded)
pytest -m live -s   # real LLM call, needs LLM_API_KEY
```
