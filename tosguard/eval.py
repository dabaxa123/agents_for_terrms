import argparse
import logging
import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml

from tosguard import analyzer, db, fetcher, llm

ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"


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

    @property
    def fp(self) -> set[str]:
        return self.flags - self.expected if self.expected is not None else set()

    @property
    def fn(self) -> set[str]:
        return self.expected - self.flags if self.expected is not None else set()


def load_labels(path: Path) -> list[dict]:
    policies = yaml.safe_load(path.read_text(encoding="utf-8"))["policies"]
    for p in policies:
        exp = p.get("expected_flags")
        p["expected"] = None if exp is None else set(exp)
    return policies


def load_texts(conn, policies: list[dict], refetch: bool) -> dict[str, dict]:
    # policy id -> {"document_id", "text", "chars", "sha", "error"}; texts stay in the (gitignored) DB
    docs = {}
    for p in policies:
        row = None if refetch else db.latest_document_by_url(conn, p["url"])
        if row is None:
            try:
                text = fetcher.fetch(p["url"])
            except Exception as e:
                docs[p["id"]] = {"error": f"{type(e).__name__}: {e}"}
                continue
            pid = db.get_or_create_platform(conn, p["platform"], fetcher.domain_of(p["url"]))
            doc_id, _ = db.upsert_document(conn, pid, p["doc_type"], p["url"], text)
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        docs[p["id"]] = {"document_id": row["id"], "text": row["text"], "chars": len(row["text"]),
                         "sha": row["sha256"], "error": None}
    return docs


def run_model(conn, model: str, policies: list[dict], docs: dict, force: bool) -> list[Run]:
    os.environ["LLM_MODEL"] = model
    runs = []
    for p in policies:
        doc = docs[p["id"]]
        if doc["error"]:
            continue
        run = Run(p["id"], model, expected=p["expected"])
        try:
            out = analyzer.process(conn, p["platform"], p["doc_type"], p["url"], doc["text"], force=force)
        except Exception as e:
            run.error = f"{type(e).__name__}: {str(e)[:200]}"
            runs.append(run)
            print(f"  {model} / {p['id']}: FAILED {run.error}", file=sys.stderr)
            continue
        a = conn.execute("SELECT * FROM analyses WHERE id = ?", (out.analysis_id,)).fetchone()
        run.verdict, run.cached = a["verdict"], out.reused_analysis
        run.dropped, run.duration_s = a["dropped_count"], a["duration_s"]
        run.flags = {f["flag_id"] for f in db.get_flags(conn, out.analysis_id)}
        runs.append(run)
        print(f"  {model} / {p['id']}: {run.verdict} {sorted(run.flags)}"
              f"{' (cached)' if run.cached else f' in {run.duration_s}s'}", file=sys.stderr)
    return runs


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


def _flags(s: set[str] | None) -> str:
    return "not labeled" if s is None else (" ".join(sorted(s)) or "none")


def render(models: list[str], policies: list[dict], docs: dict, runs: list[Run], rubric_version: str) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_labeled = sum(p["expected"] is not None for p in policies)
    lines = [
        f"# ToS Guard eval, {now}", "",
        f"Rubric v{rubric_version}. {len(policies)} policies, {n_labeled} labeled. "
        "Precision/recall count distinct flag ids per document (labeled policies only). "
        "Time is LLM analysis time; cached rows show the time of the original run.", "",
        "## Summary", "",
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
              "| Policy | Chars | Expected | Model | Verdict | Flags | FP | FN | Dropped | Time (s) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    by_id = {p["id"]: p for p in policies}
    for r in runs:
        chars = f"{docs[r.policy]['chars']:,}"
        if r.error:
            lines.append(f"| {r.policy} | {chars} | {_flags(by_id[r.policy]['expected'])} | {r.model} "
                         f"| FAILED | - | - | - | - | - |")
            continue
        fp = _flags(r.fp) if r.expected is not None else "-"
        fn = _flags(r.fn) if r.expected is not None else "-"
        t = f"{r.duration_s}{' (cached)' if r.cached else ''}" if r.duration_s is not None else "?"
        lines.append(f"| {r.policy} | {chars} | {_flags(r.expected)} | {r.model} | {r.verdict} "
                     f"| {_flags(r.flags)} | {fp} | {fn} | {r.dropped if r.dropped is not None else '?'} | {t} |")

    failures = [r for r in runs if r.error]
    if failures:
        lines += ["", "## Failures", ""] + [f"- {r.model} / {r.policy}: {r.error}" for r in failures]
    skipped = {pid: d["error"] for pid, d in docs.items() if d["error"]}
    if skipped:
        lines += ["", "## Skipped policies (fetch failed)", ""] + [f"- {k}: {v}" for k, v in skipped.items()]
    return "\n".join(lines) + "\n"


def results_path(out_dir: Path) -> Path:
    stem = f"results_{datetime.now(timezone.utc):%Y-%m-%d}"
    path, n = out_dir / f"{stem}.md", 2
    while path.exists():  # never overwrite earlier evidence
        path, n = out_dir / f"{stem}_{n}.md", n + 1
    return path


def print_fetch_table(policies: list[dict], docs: dict) -> None:
    print(f"{'policy':<20} {'chars':>8}  {'sha':<12}  status")
    for p in policies:
        d = docs[p["id"]]
        if d["error"]:
            print(f"{p['id']:<20} {'-':>8}  {'-':<12}  FAILED {d['error']}")
        else:
            print(f"{p['id']:<20} {d['chars']:>8,}  {d['sha'][:12]}  ok")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    llm.load_env_file()
    ap = argparse.ArgumentParser(prog="tosguard.eval")
    ap.add_argument("--models", help="comma-separated model ids")
    ap.add_argument("--labels", type=Path, default=EVAL_DIR / "labels.yaml")
    ap.add_argument("--db", type=Path, default=EVAL_DIR / "eval.db")
    ap.add_argument("--out-dir", type=Path, default=EVAL_DIR)
    ap.add_argument("--force", action="store_true", help="re-run the LLM even when a cached analysis exists")
    ap.add_argument("--refetch", action="store_true", help="fetch policies again instead of using stored text")
    ap.add_argument("--fetch-only", action="store_true", help="fetch/store policies and print their sizes")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    if not args.fetch_only and not args.models:
        ap.error("--models is required unless --fetch-only")

    policies = load_labels(args.labels)
    conn = db.connect(args.db)
    try:
        docs = load_texts(conn, policies, args.refetch)
        if args.fetch_only:
            print_fetch_table(policies, docs)
            return 0
        models = [m.strip() for m in args.models.split(",") if m.strip()]
        original_model = os.environ.get("LLM_MODEL")
        runs: list[Run] = []
        try:
            for m in models:
                runs += run_model(conn, m, policies, docs, args.force)
        finally:
            if original_model is None:
                os.environ.pop("LLM_MODEL", None)
            else:
                os.environ["LLM_MODEL"] = original_model
        report = render(models, policies, docs, runs, str(analyzer.load_rubric()["version"]))
        print(report)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        path = results_path(args.out_dir)
        path.write_text(report, encoding="utf-8")
        print(f"saved {path}")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
