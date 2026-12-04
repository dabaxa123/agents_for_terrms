# ToS Guard stability, 2026-12-04 17:31 UTC

Rubric v4. 3 independent runs per policy (no cache). A flag in k/3 means it was raised in k of the 3 runs.

## nvidia/nemotron-3.5-super-vl-120b-a12b

| Policy | Verdicts | Scores | Verdict changed | 3/3 | Fewer runs | Failed runs | Time (s) |
|---|---|---|---|---|---|---|---|
| mozilla-firefox | ok / ok / ok | 0 / 0 / 0 | no | - | - | 0 | 56.3 / 35.6 / 51.8 |
| tiktok | review / review / review | 16 / 13.5 / 13 | no | RF03 RF04 RF07b RF08 RF09 RF11 RF14 | RF05 (1/3) RF15 (1/3) | 0 | 129.9 / 124.8 / 133.2 |
| reddit | review / review / review | 13 / 13 / 10 | no | RF02 RF03 RF07b RF09 | RF04 (2/3) | 0 | 85.9 / 74.8 / 69.5 |
| duolingo | review / review / review | 6.5 / 9.5 / 7.5 | no | RF02 RF15 | RF03 (2/3) RF07b (2/3) RF08 (1/3) | 0 | 152.4 / 130.1 / 137.7 |
| liberty-bank | caution / caution / caution | 5 / 4 / 4 | no | RF07b RF11 | RF14 (1/3) | 0 | 82.2 / 104.1 / 101.5 |

