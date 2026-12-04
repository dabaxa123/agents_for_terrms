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
    # continuation lines align under the text, so a prefix like "-> " appears once
    return textwrap.fill(" ".join(text.split()), width=100, initial_indent=indent,
                         subsequent_indent=" " * len(indent))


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
    print()
    _print_latest(conn, platform)
    return 0


SEVERITY_ORDER = ("high", "medium", "low")
QUOTE_CHARS = 200


def _cut(text: str, limit: int = QUOTE_CHARS) -> str:
    # one line, cut at a word boundary, "…" when shortened
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    cut = flat[:limit]
    if " " in cut[limit // 2:]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:") + "…"


def _group_by_severity(flags: list) -> list[tuple[str, list]]:
    # high, medium, low first; any other severity (old rubrics) after, in name order
    groups: dict[str, list] = {}
    for f in flags:
        groups.setdefault(f["severity"], []).append(f)
    order = [s for s in SEVERITY_ORDER if s in groups] + sorted(set(groups) - set(SEVERITY_ORDER))
    return [(s, groups[s]) for s in order]


def _print_latest(conn, platform, limit: int = 5) -> None:
    rows = db.latest_analyses(conn, platform["id"])
    if not rows:
        print(f"{platform['name']} ({platform['domain']}): no analyses yet")
        return
    titles = {f["id"]: f["title"] for f in analyzer.load_rubric()["flags"]}
    for n, a in enumerate(rows):
        flags = db.get_flags(conn, a["id"])
        groups = _group_by_severity(flags)
        score = f"  score {a['score']:g}" if a["score"] is not None else ""
        counts = ", ".join(f"{len(fs)} {sev}" for sev, fs in groups)
        if n:
            print()
        print(f"{platform['name']} {a['doc_type']}: {a['verdict'].upper()}{score}"
              f"  ({len(flags)} flag{'' if len(flags) == 1 else 's'}{': ' + counts if counts else ''})")
        served = f" (served as {a['served_model']})" if a["served_model"] and a["served_model"] != a["model"] else ""
        print(f"  {a['url']}")
        print(f"  rubric v{a['rubric_version']}  analyzed {a['created_at'][:10]}  sha {a['sha256'][:12]}")
        print(f"  model {a['model']}{served}")
        if a["summary"]:
            print(_wrap(a["summary"], "  "))
        for sev, fs in groups:
            print(f"\n  {sev.upper()} ({len(fs)})")
            shown = fs if limit == 0 else fs[:limit]
            for f in shown:
                title = titles.get(f["flag_id"], "")
                print(f"    {f['flag_id']}  {title}".rstrip())
                print(_wrap(f'"{_cut(f["quote"])}"' if f["quote"] else "(absence flag, no quote)", "      "))
                if f["explanation"]:
                    print(_wrap(f["explanation"], "      -> "))
            if len(fs) > len(shown):
                print(f"    … {len(fs) - len(shown)} more {sev} (--limit 0 shows all)")


def cmd_show(args, conn) -> int:
    platform = db.find_platform(conn, args.platform)
    if not platform:
        print(f"unknown platform: {args.platform}", file=sys.stderr)
        return 1
    _print_latest(conn, platform, args.limit)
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


def _non_negative(value: str) -> int:
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return n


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

    s = sub.add_parser("show", help="latest verdict and flags")
    s.add_argument("platform", help="platform name or domain")
    s.add_argument("--limit", type=_non_negative, default=5, metavar="N",
                   help="flags shown per severity (default 5, 0 = all)")

    h = sub.add_parser("history", help="stored document versions")
    h.add_argument("platform", help="platform name or domain")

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
