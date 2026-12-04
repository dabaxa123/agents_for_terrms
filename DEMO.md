# ToS Guard demo

Runs against the main DB (`tosguard.db`). Rubric v4, default model `nvidia/nemotron-3.5-super-vl-120b-a12b`.

## Before the demo (once)

`tosguard.db` is gitignored. Load the cached rubric v4 analyses (Mozilla, TikTok, Liberty Bank, Reddit,
Duolingo) from `eval/eval.db`; no LLM call. Safe to re-run.

```
python -m tosguard.cli import-eval
```

```
rubric v4, model nvidia/nemotron-3.5-super-vl-120b-a12b, from ...\eval\eval.db
  Mozilla        privacy OK      analysis #3 (imported)
  TikTok         privacy REVIEW  analysis #4 (imported)
  ...
```

## 1. Analyze Mozilla

```
python -m tosguard.cli analyze https://www.mozilla.org/en-US/privacy/firefox/ --platform Mozilla --type privacy
```

```
document #1 (unchanged text, reused), 35,829 chars
reused analysis #3 (same text, rubric and model; --force to re-run)
verdict: OK

Mozilla privacy: OK  score 0  (0 flags)
```

## 2. Show TikTok

```
python -m tosguard.cli show TikTok
```

```
TikTok privacy: REVIEW  score 16  (10 flags: 6 high, 4 medium)
  https://www.tiktok.com/legal/page/row/privacy-policy/en
  ...
  HIGH (6)
    RF02  Shares data with advertisers or partners for targeted ads
      "We share information with advertisers, advertising partners, publishers, and third-party
      measurement companies to show how many and which users of the Platform have viewed or clicked
      on an…"
      -> Your data is shared with advertisers and ad partners so they can target ads and bid on ad
         opportunities, exposing your activity to third-party marketing.
  ...
    … 1 more high (--limit 0 shows all)

  MEDIUM (4)
  ...
```

`--limit N` sets flags per severity (default 5, `--limit 0` shows all).

## 3. Show Mozilla

```
python -m tosguard.cli show Mozilla
```

```
Mozilla privacy: OK  score 0  (0 flags)
  https://www.mozilla.org/en-US/privacy/firefox/
  rubric v4  analyzed 2026-12-04  sha c75915689db1
  ...
  No listed red flags are clearly supported by the Firefox Privacy Notice. ...
```

## 4. History Mozilla

```
python -m tosguard.cli history Mozilla
```

```
Mozilla (mozilla.org)
  2026-12-03T15:02:44+00:00  privacy  c75915689db1    35,829 chars  ok       https://www.mozilla.org/en-US/privacy/firefox/
```

## Fallback

if NVIDIA NIM is down, everything above runs from cache

Step 1 still fetches mozilla.org live (needs internet). If Mozilla has changed the page text, the hash differs and
step 1 calls the LLM; steps 2-4 read only the DB.
