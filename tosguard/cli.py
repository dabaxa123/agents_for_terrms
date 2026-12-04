import argparse
import logging
import sqlite3
import sys
import textwrap
from pathlib import Path

import openai

from tosguard import analyzer, db, fetcher, llm

EVAL_DB = Path(__file__).resolve().parent.parent / "eval" / "eval.db"


def _wrap(text: str, indent: str) -> str:
    return textwrap.fill(" ".join(text.split()), width=100, initial_indent=indent, subsequent_indent=indent)


def cmd_analyze(args, conn) -> int:
    try:
        text = fetcher.fetch(args.url)
    except Exception as e:
        print(f"fetch failed: {e}", file=sys.stderr)
        return 1
    try:
        out = analyzer.process(conn, args.platform, args.type, args.url, text,
                               agreed=args.agreed, force=args.force, domain=args.domain)
    except (RuntimeError, ValueError, openai.OpenAIError) as e:
        # snapshot is already stored; re-running will analyze it
        print(f"analysis failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(f"document #{out.document_id} ({'new' if out.new_document else 'unchanged text, reused'}), "
          f"{len(text):,} chars")
    if out.reused_analysis:
        print(f"reused analysis #{out.analysis_id} (same text, rubric and model; --force to re-run)")
    if out.dropped:
        print(f"dropped {len(out.dropped)} flag(s) with quotes not found in the text")
    if args.agreed:
        print("agreement recorded (source=manual)")
    print(f"verdict: {out.verdict.upper()}")
    platform = conn.execute("SELECT * FROM platforms WHERE id = ?", (out.platform_id,)).fetchone()
    _print_latest(conn, platform)
    return 0


def _print_latest(conn, platform) -> None:
    print(f"\n{platform['name']} ({platform['domain']})")
    rows = db.latest_analyses(conn, platform["id"])
    if not rows:
        print("  no analyses yet")
    for a in rows:
        print(f"\n[{a['doc_type']}] {a['url']}")
        served = f" (served as {a['served_model']})" if a["served_model"] and a["served_model"] != a["model"] else ""
        print(f"  fetched {a['fetched_at']}  sha {a['sha256'][:12]}  analyzed {a['created_at']}"
              f"  rubric v{a['rubric_version']}  model {a['model']}{served}")
        score = f"  (score {a['score']:g})" if a["score"] is not None else ""
        print(f"  VERDICT: {a['verdict'].upper()}{score}")
        if a["summary"]:
            print(_wrap(a["summary"], "  "))
        for f in db.get_flags(conn, a["id"]):
            print(f"\n  {f['flag_id']} [{f['severity']}]")
            print(_wrap(f'"{f["quote"]}"' if f["quote"] else "(absence flag, no quote)", "    "))
            print(_wrap(f["explanation"] or "", "    -> "))


def cmd_show(args, conn) -> int:
    platform = db.find_platform(conn, args.platform)
    if not platform:
        print(f"unknown platform: {args.platform}", file=sys.stderr)
        return 1
    _print_latest(conn, platform)
    return 0


def cmd_history(args, conn) -> int:
    platform = db.find_platform(conn, args.platform)
    if not platform:
        print(f"unknown platform: {args.platform}", file=sys.stderr)
        return 1
    print(f"{platform['name']} ({platform['domain']})")
    for r in db.history(conn, platform["id"]):
        print(f"  {r['fetched_at']}  {r['doc_type']:<7}  {r['sha256'][:12]}  {r['chars']:>8,} chars"
              f"  {(r['verdict'] or '-'):<7}  {r['url']}")
    return 0


def cmd_import_eval(args, conn) -> int:
    src_path = Path(args.source)
    if not src_path.is_file():
        print(f"no eval database at {src_path}", file=sys.stderr)
        return 1
    model = args.model or llm.model_name()
    version = str(analyzer.load_rubric()["version"])
    src = sqlite3.connect(f"file:{src_path.resolve().as_posix()}?mode=ro", uri=True)  # never modify eval.db
    src.row_factory = sqlite3.Row
    try:
        results = db.import_analyses(conn, src, model, version)
    finally:
        src.close()
    if not results:
        print(f"nothing to import: no rubric v{version} analyses by {model} in {src_path}")
        return 1
    print(f"rubric v{version}, model {model}, from {src_path}")
    for r in results:
        status = "imported" if r["imported"] else "already present"
        print(f"  {r['platform']:<14} {r['doc_type']:<7} {r['verdict'].upper():<7} analysis #{r['analysis_id']} ({status})")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    llm.load_env_file()

    p = argparse.ArgumentParser(prog="tosguard")
    p.add_argument("--db", help="SQLite path (default: $TOSGUARD_DB or tosguard.db)")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="fetch, store and analyze a policy URL")
    a.add_argument("url")
    a.add_argument("--platform", required=True)
    a.add_argument("--type", required=True, choices=["tos", "privacy"])
    a.add_argument("--agreed", action="store_true", help="also record a manual agreement")
    a.add_argument("--force", action="store_true", help="re-run the LLM even if this text was analyzed")
    a.add_argument("--domain", help="override the platform domain taken from the URL")

    for name, help_ in (("show", "latest verdict and flags"), ("history", "stored document versions")):
        s = sub.add_parser(name, help=help_)
        s.add_argument("platform", help="platform name or domain")

    i = sub.add_parser("import-eval", help="copy cached analyses for the current rubric and model from eval/eval.db")
    i.add_argument("--from", dest="source", default=str(EVAL_DB), help="source database (default: eval/eval.db)")
    i.add_argument("--model", help="model id to import (default: $LLM_MODEL or the default model)")

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    conn = db.connect(args.db)
    try:
        return {"analyze": cmd_analyze, "show": cmd_show, "history": cmd_history,
                "import-eval": cmd_import_eval}[args.cmd](args, conn)
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
