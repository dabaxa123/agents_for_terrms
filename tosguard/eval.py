import argparse
import logging
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml

from tosguard import analyzer, db, llm

ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"
# kimi-k3.1-pro dropped: 0/5 runs on 2026-12-03 (NIM 503/429/timeouts)
# step-5-preview dropped: TikTok timed out at 2x240s twice, 1111s with LLM_TIMEOUT=600 (rubric v2/v3 analyses kept in eval.db)
CANDIDATES = [
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3-ultra-550b-a55b",
]


@dataclass
class Run:
    policy: str
    model: str
    verdict: str | None = None
    flags: set[str] = field(default_factory=set)
    expected: set[str] | None = None  # None = policy not labeled yet
    dropped: int | None = None
    duration_s: float | None = None
    cached: bool = False
    error: str | None = None
    score: float | None = None
    quotes: dict[str, list[str]] = field(default_factory=dict)  # flag_id -> stored quotes
    run_index: int | None = None  # 1..N for --runs N

    @property
    def fp(self) -> set[str]:
        return self.flags - self.expected if self.expected is not None else set()

    @property
    def fn(self) -> set[str]:
        return self.expected - self.flags if self.expected is not None else set()


def load_labels(path: Path) -> list[dict]:
    policies = yaml.safe_load(path.read_text(encoding="utf-8"))["policies"]
    valid = {f["id"] for f in analyzer.load_rubric()["flags"]}
    for p in policies:
        exp = p.get("expected_flags")
        # must be a list of current rubric ids; a bare string would otherwise become a set of characters
        if exp is not None and not (isinstance(exp, list) and {str(f) for f in exp} <= valid):
            raise ValueError(f"{p.get('id')}: expected_flags must be a list like [RF02, RF07b] or [], got {exp!r}")
        p["expected"] = None if exp is None else set(exp)
        p["path"] = path.parent / p["text_file"]  # text_file is relative to labels.yaml
        p["text_sha256"] = str(p.get("text_sha256") or "").strip()
    return policies


def read_text(path: Path) -> str:
    # utf-8-sig drops a Notepad BOM; text mode normalizes CRLF, so the hash is stable across editors
    return path.read_text(encoding="utf-8-sig")


# --- frozen inputs ------------------------------------------------------------

def check_texts(policies: list[dict]) -> tuple[dict[str, str], list[str]]:
    texts, problems = {}, []
    for p in policies:
        if not p["path"].is_file():
            problems.append(f"{p['id']}: missing file {p['path']}")
            continue
        text = read_text(p["path"])
        if not text.strip():
            problems.append(f"{p['id']}: {p['path'].name} is empty (paste the policy text, then run --hash)")
        elif not p["text_sha256"]:
            problems.append(f"{p['id']}: text_sha256 is empty (run --hash)")
        elif db.sha256(text) != p["text_sha256"]:
            problems.append(f"{p['id']}: {p['path'].name} changed: sha256 {db.sha256(text)[:12]} "
                            f"!= labels.yaml {p['text_sha256'][:12]}")
        else:
            texts[p["id"]] = text
    return texts, problems


def write_hashes(labels_path: Path, hashes: dict[str, str]) -> None:
    # line edit instead of yaml.dump so comments in labels.yaml survive
    lines = labels_path.read_text(encoding="utf-8").splitlines(keepends=True)
    current = None
    for i, line in enumerate(lines):
        m = re.match(r"\s*-\s*id:\s*(\S+)", line)
        if m:
            current = m.group(1)
            continue
        m = re.match(r"(\s*)text_sha256:\s*(?:\"\"|'')?\s*(?:#.*)?$", line.rstrip("\r\n"))
        if m and current in hashes:
            lines[i] = f"{m.group(1)}text_sha256: {hashes[current]}\n"
    labels_path.write_text("".join(lines), encoding="utf-8")


def cmd_hash(labels_path: Path, policies: list[dict]) -> int:
    hashes = {}
    for p in policies:
        if not p["path"].is_file():
            status = "missing file"
        elif not (text := read_text(p["path"])).strip():
            status = "empty file, skipped"
        elif not p["text_sha256"]:
            hashes[p["id"]] = db.sha256(text)
            status = f"hashed {hashes[p['id']][:12]}"
        elif db.sha256(text) == p["text_sha256"]:
            status = "ok (already set)"
        else:
            status = "MISMATCH: file changed; clear text_sha256 to re-hash deliberately"
        print(f"{p['id']:<20} {status}")
    if hashes:
        write_hashes(labels_path, hashes)
        print(f"wrote {len(hashes)} hash(es) to {labels_path}")
    return 0


# --- evaluation ---------------------------------------------------------------

def _cached(conn, text: str, model: str):
    doc = conn.execute("SELECT id FROM documents WHERE sha256 = ?", (db.sha256(text),)).fetchone()
    version = str(analyzer.load_rubric()["version"])
    return db.find_analysis(conn, doc["id"], version, model) if doc else None


def run_model(conn, model: str, policies: list[dict], texts: dict[str, str], force: bool,
              cached_only: bool = False, n_runs: int = 1) -> list[Run]:
    os.environ["LLM_MODEL"] = model
    runs = []
    # with n_runs > 1 every (policy, run) is a fresh LLM call stored with its run_index
    jobs = [(p, None) for p in policies] if n_runs == 1 else [(p, i) for p in policies for i in range(1, n_runs + 1)]
    for p, run_index in jobs:
        run = Run(p["id"], model, expected=p["expected"], run_index=run_index)
        try:
            if cached_only:  # scoring pass: read stored analyses, never call the LLM
                a = _cached(conn, texts[p["id"]], model)
                if a is None:
                    raise LookupError("no cached analysis for this text, rubric and model (--cached-only)")
                reused = True
            else:
                out = analyzer.process(conn, p["platform"], p["doc_type"], p["url"], texts[p["id"]], force=force,
                                       run_index=run_index)
                a = conn.execute("SELECT * FROM analyses WHERE id = ?", (out.analysis_id,)).fetchone()
                reused = out.reused_analysis
        except Exception as e:
            run.error = f"{type(e).__name__}: {str(e)[:200]}"
            runs.append(run)
            print(f"  {model} / {p['id']}{_run_tag(run)}: FAILED {run.error}", file=sys.stderr)
            continue
        run.verdict, run.cached = a["verdict"], reused
        run.dropped, run.duration_s = a["dropped_count"], a["duration_s"]
        run.score = a["score"]
        for f in db.get_flags(conn, a["id"]):
            run.quotes.setdefault(f["flag_id"], []).append(f["quote"])
        run.flags = set(run.quotes)
        runs.append(run)
        print(f"  {model} / {p['id']}{_run_tag(run)}: {run.verdict} {sorted(run.flags)}"
              f"{' (cached)' if run.cached else f' in {run.duration_s}s'}", file=sys.stderr)
    return runs


def _run_tag(run: Run) -> str:
    return f" run {run.run_index}" if run.run_index else ""


def summarize(runs: list[Run]) -> dict:
    ok = [r for r in runs if r.error is None]
    labeled = [r for r in ok if r.expected is not None]
    tp = sum(len(r.flags & r.expected) for r in labeled)
    fp = sum(len(r.fp) for r in labeled)
    fn = sum(len(r.fn) for r in labeled)
    times = [r.duration_s for r in ok if r.duration_s is not None]
    return {
        "ok": len(ok), "failures": len(runs) - len(ok), "labeled": len(labeled),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "fp_by_flag": Counter(f for r in labeled for f in r.fp),
        "fn_by_flag": Counter(f for r in labeled for f in r.fn),
        "dropped": sum(r.dropped or 0 for r in ok),
        "avg_time": sum(times) / len(times) if times else None,
    }


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def _counts(c: Counter) -> str:
    return ", ".join(f"{k}x{v}" if v > 1 else k for k, v in sorted(c.items())) or "-"


def excerpt(quote: str, max_sentences: int = 2) -> str:
    # committed reports quote at most two sentences, on one line
    flat = " ".join(quote.split())
    parts = re.split(r"(?<=[.!?])\s+", flat)
    return " ".join(parts[:max_sentences]) + (" [...]" if len(parts) > max_sentences else "")


def _flags(s: set[str] | None) -> str:
    return "not labeled" if s is None else (" ".join(sorted(s)) or "none")


def render(models: list[str], policies: list[dict], texts: dict[str, str], runs: list[Run],
           rubric_version: str, labels_sha: str = "") -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_labeled = sum(p["expected"] is not None for p in policies)
    lines = [
        f"# ToS Guard eval, {now}", "",
        f"Rubric v{rubric_version}. {len(policies)} policies, {n_labeled} labeled. "
        "Precision/recall count distinct flag ids per document (labeled policies only). "
        "Time is LLM analysis time; cached rows show the time of the original run."
        + (f" labels.yaml sha256 {labels_sha[:12]}." if labels_sha else ""), "",
        "## Inputs", "", "| Policy | Text file | Chars | sha256 |", "|---|---|---|---|",
    ]
    lines += [f"| {p['id']} | {p['text_file']} | {len(texts[p['id']]):,} | {p['text_sha256'][:12]} |" for p in policies]
    lines += [
        "", "## Summary", "",
        "| Model | Runs ok | Failures | Labeled | TP | FP | FN | Precision | Recall | Dropped quotes | Avg time (s) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    summaries = {m: summarize([r for r in runs if r.model == m]) for m in models}
    for m, s in summaries.items():
        avg = "n/a" if s["avg_time"] is None else f"{s['avg_time']:.0f}"
        lines.append(f"| {m} | {s['ok']} | {s['failures']} | {s['labeled']} | {s['tp']} | {s['fp']} | {s['fn']} "
                     f"| {_pct(s['precision'])} | {_pct(s['recall'])} | {s['dropped']} | {avg} |")

    lines += ["", "## Per-flag errors", "", "| Model | False positives | False negatives |", "|---|---|---|"]
    lines += [f"| {m} | {_counts(s['fp_by_flag'])} | {_counts(s['fn_by_flag'])} |" for m, s in summaries.items()]

    lines += ["", "## Per policy", "",
              "| Policy | Expected | Model | Verdict | Score | Flags | FP | FN | Dropped | Time (s) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        if r.error:
            lines.append(f"| {r.policy} | {_flags(r.expected)} | {r.model} | FAILED | - | - | - | - | - | - |")
            continue
        fp = _flags(r.fp) if r.expected is not None else "-"
        fn = _flags(r.fn) if r.expected is not None else "-"
        t = f"{r.duration_s}{' (cached)' if r.cached else ''}" if r.duration_s is not None else "?"
        score = "-" if r.score is None else f"{r.score:g}"
        lines.append(f"| {r.policy} | {_flags(r.expected)} | {r.model} | {r.verdict} | {score} "
                     f"| {_flags(r.flags)} | {fp} | {fn} | {r.dropped if r.dropped is not None else '?'} | {t} |")

    labeled = [r for r in runs if not r.error and r.expected is not None]
    lines += ["", "## False positives with quotes", ""]
    fps = [(r, fid) for r in labeled for fid in sorted(r.fp)]
    lines += ["None."] if not fps else []
    for r, fid in fps:
        lines.append(f"- {r.model} / {r.policy} / **{fid}**")
        lines += [f"  > {excerpt(q)}" if q.strip() else "  > (absence flag, no quote)" for q in r.quotes[fid]]
    lines += ["", "## False negatives", ""]
    fns = [(r, fid) for r in labeled for fid in sorted(r.fn)]
    lines += ["None."] if not fns else [f"- {r.model} / {r.policy} / **{fid}**: not raised" for r, fid in fns]

    failures = [r for r in runs if r.error]
    if failures:
        lines += ["", "## Failures", ""] + [f"- {r.model} / {r.policy}: {r.error}" for r in failures]
    return "\n".join(lines) + "\n"


def render_stability(models: list[str], policies: list[dict], runs: list[Run], n: int, rubric_version: str) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# ToS Guard stability, {now}", "",
             f"Rubric v{rubric_version}. {n} independent runs per policy (no cache). "
             f"A flag in k/{n} means it was raised in k of the {n} runs.", ""]
    for m in models:
        lines += [f"## {m}", "",
                  f"| Policy | Verdicts | Scores | Verdict changed | {n}/{n} | Fewer runs | Failed runs | Time (s) |",
                  "|---|---|---|---|---|---|---|---|"]
        for p in policies:
            rs = [r for r in runs if r.model == m and r.policy == p["id"]]
            ok = [r for r in rs if not r.error]
            counts = Counter(f for r in ok for f in r.flags)
            always = " ".join(sorted(f for f, k in counts.items() if k == len(ok))) or "-"
            partial = " ".join(f"{f} ({k}/{len(ok)})" for f, k in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
                               if k < len(ok)) or "-"
            verdicts = " / ".join(r.verdict or "FAILED" for r in rs)
            scores = " / ".join("-" if r.score is None else f"{r.score:g}" for r in rs)
            changed = "yes" if len({r.verdict for r in ok}) > 1 else "no"
            times = " / ".join(f"{r.duration_s:g}" for r in ok if r.duration_s is not None) or "-"
            lines.append(f"| {p['id']} | {verdicts} | {scores} | {changed} | {always} | {partial} "
                         f"| {len(rs) - len(ok)} | {times} |")
        lines.append("")
    failures = [r for r in runs if r.error]
    if failures:
        lines += ["## Failures", ""] + [f"- {r.model} / {r.policy} run {r.run_index}: {r.error}" for r in failures]
    return "\n".join(lines) + "\n"


def results_path(out_dir: Path, prefix: str = "results") -> Path:
    stem = f"{prefix}_{datetime.now(timezone.utc):%Y-%m-%d}"
    path, n = out_dir / f"{stem}.md", 2
    while path.exists():  # never overwrite earlier evidence
        path, n = out_dir / f"{stem}_{n}.md", n + 1
    return path


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    llm.load_env_file()
    ap = argparse.ArgumentParser(prog="tosguard.eval", description="Evaluate models on frozen policy texts.")
    ap.add_argument("--models", default=",".join(CANDIDATES), help="comma-separated model ids (default: CANDIDATES)")
    ap.add_argument("--labels", type=Path, default=EVAL_DIR / "labels.yaml")
    ap.add_argument("--db", type=Path, default=EVAL_DIR / "eval.db")
    ap.add_argument("--out-dir", type=Path, default=EVAL_DIR)
    ap.add_argument("--force", action="store_true", help="re-run the LLM even when a cached analysis exists")
    ap.add_argument("--hash", action="store_true", help="fill empty text_sha256 values in labels.yaml")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--no-score", action="store_true", help="run/cache analyses only; write no report")
    mode.add_argument("--cached-only", action="store_true",
                      help="score stored analyses only; never call the LLM (missing ones count as failures)")
    ap.add_argument("--runs", type=int, default=1,
                    help="stability check: N independent runs per policy, no cache reuse; writes stability_<date>.md")
    args = ap.parse_args(argv)
    if args.runs < 1:
        ap.error("--runs must be >= 1")
    if args.runs > 1 and (args.cached_only or args.no_score):
        ap.error("--runs N > 1 cannot be combined with --cached-only or --no-score")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    policies = load_labels(args.labels)
    if args.hash:
        return cmd_hash(args.labels, policies)

    # never fetch live: every input must be a hashed, unchanged text file
    texts, problems = check_texts(policies)
    if problems:
        print("refusing to run, inputs are not frozen:", file=sys.stderr)
        for msg in problems:
            print(f"  - {msg}", file=sys.stderr)
        return 2

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    conn = db.connect(args.db)
    original_model = os.environ.get("LLM_MODEL")
    runs: list[Run] = []
    try:
        for m in models:
            runs += run_model(conn, m, policies, texts, args.force, args.cached_only, args.runs)
    finally:
        conn.close()
        if original_model is None:
            os.environ.pop("LLM_MODEL", None)
        else:
            os.environ["LLM_MODEL"] = original_model

    if args.no_score:
        failed = [r for r in runs if r.error]
        print(f"{len(runs) - len(failed)}/{len(runs)} analyses stored in {args.db}; not scored (--no-score)")
        return 1 if failed else 0

    if args.runs > 1:
        report = render_stability(models, policies, runs, args.runs, str(analyzer.load_rubric()["version"]))
        print(report)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        path = results_path(args.out_dir, "stability")
        path.write_text(report, encoding="utf-8")
        print(f"saved {path}")
        return 0

    labels_sha = db.sha256(args.labels.read_text(encoding="utf-8"))
    report = render(models, policies, texts, runs, str(analyzer.load_rubric()["version"]), labels_sha)
    print(report)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    path = results_path(args.out_dir)
    path.write_text(report, encoding="utf-8")
    print(f"saved {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
