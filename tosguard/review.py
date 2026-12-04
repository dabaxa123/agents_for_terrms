"""Labeling sheets: eval/review/<platform>.md, built from cached eval analyses (no LLM calls)."""
import argparse
import re
import sys
from pathlib import Path

from tosguard import analyzer, db
from tosguard import eval as tg_eval

MAX_SENTENCES = 2

# search terms for flags no model raised, so a human can check the text by hand
KEYWORDS = {
    "RF01": ["sell", "sale of personal", "valuable consideration", "share for", "monetize"],
    "RF02": ["advertis", "targeted", "personalized ads", "interest-based", "marketing partners"],
    "RF03": ["across devices", "pixel", "SDK", "data broker", "third-party sources"],
    "RF04": ["retain", "retention", "as long as necessary", "after you delete", "backup"],
    "RF05": ["arbitration", "class action", "jury", "waive"],
    "RF06": ["license", "perpetual", "irrevocable", "sublicens", "royalty-free"],
    "RF07a": ["biometric", "verification", "fraud", "explicit consent", "authenticat"],
    "RF07b": ["biometric", "precise location", "health", "government ID", "children"],
    "RF08": ["train", "machine learning", "artificial intelligence", "model", "opt out"],
    "RF09": ["changes to this", "continued use", "update this policy", "notify you", "revised"],
    "RF10": ["delete your", "access your", "object", "privacy@", "data protection officer"],
    "RF11": ["transfer", "outside", "Standard Contractual Clauses", "adequacy", "Data Privacy Framework"],
    "RF12": ["terminate", "suspend", "sole discretion", "refund", "forfeit"],
    "RF13": ["auto-renew", "automatically renew", "cancel", "subscription", "non-refundable"],
    "RF14": ["unauthorized access", "breach", "not responsible", "security", "hack"],
    "RF15": ["law enforcement", "government", "legal process", "subpoena", "authorities"],
}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def short_model(model: str) -> str:
    return model.rsplit("/", 1)[-1]


def excerpt(quote: str) -> str:
    # at most MAX_SENTENCES sentences, on one line
    flat = " ".join(quote.split())
    parts = re.split(r"(?<=[.!?])\s+", flat)
    text = " ".join(parts[:MAX_SENTENCES])
    return text + (" [...]" if len(parts) > MAX_SENTENCES else "")


def collect(conn, text: str, models: list[str]) -> tuple[dict, dict]:
    """-> ({flag_id: [{quote, models}]}, {model: analysis row or None})"""
    found: dict[str, list[dict]] = {}
    analyses = {}
    for m in models:
        a = tg_eval._cached(conn, text, m)
        analyses[m] = a
        if a is None:
            continue
        for f in db.get_flags(conn, a["id"]):
            quotes = found.setdefault(f["flag_id"], [])
            key = analyzer.normalize(f["quote"])
            # same passage from several models: merge when one quote contains the other
            match = next((q for q in quotes if key and (key in q["key"] or q["key"] in key)), None)
            if match is None and not key:
                match = next((q for q in quotes if not q["key"]), None)
            if match is None:
                quotes.append({"key": key, "quote": f["quote"], "explanation": f["explanation"], "models": [m]})
            else:
                if len(key) > len(match["key"]):
                    match.update(key=key, quote=f["quote"])
                if m not in match["models"]:
                    match["models"].append(m)
    return found, analyses


def render_sheet(policy: dict, text: str, models: list[str], found: dict, analyses: dict, rubric: dict) -> str:
    lines = [
        f"# {policy['platform']}: labeling sheet",
        "",
        f"Policy id `{policy['id']}` in eval/labels.yaml, {policy['doc_type']}, {len(text):,} chars, "
        f"sha256 {policy['text_sha256'][:12]}. Rubric v{rubric['version']}.",
        "",
        "Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids "
        f"into `expected_flags` for `{policy['id']}`. Use `[]` if nothing applies.",
        "",
        "| Model | Verdict | Score | Flags | Dropped quotes |",
        "|---|---|---|---|---|",
    ]
    for m in models:
        a = analyses[m]
        if a is None:
            lines.append(f"| {short_model(m)} | no analysis (failed run) | - | - | - |")
            continue
        score = "-" if a["score"] is None else f"{a['score']:g}"
        n = len({fid for fid, qs in found.items() if any(m in q["models"] for q in qs)})
        lines.append(f"| {short_model(m)} | {a['verdict']} | {score} | {n} | {a['dropped_count']} |")

    raised = [f for f in rubric["flags"] if f["id"] in found]
    missing = [f for f in rubric["flags"] if f["id"] not in found]
    lines += ["", "## Raised by at least one model", ""]
    if not raised:
        lines.append("None.")
    for f in raised:
        quotes = found[f["id"]]
        who = sorted({short_model(m) for q in quotes for m in q["models"]})
        lines += [f"### {f['id']} [{f['severity']}] {f['title']}", "",
                  f"- [ ] confirmed", f"- raised by: {', '.join(who)} ({len(who)}/{len(models)})", ""]
        for q in quotes:
            by = ", ".join(short_model(m) for m in q["models"])
            if q["key"]:
                lines.append(f"> {excerpt(q['quote'])}")
            else:
                lines.append(f"> (absence flag, no quote) {excerpt(q['explanation'])}")
            lines += ["", f"  found by: {by}", ""]

    lines += ["## Not raised by any model: check manually", ""]
    if not missing:
        lines.append("None.")
    for f in missing:
        kw = ", ".join(f"`{k}`" for k in KEYWORDS[f["id"]])
        lines.append(f"- [ ] present in text: {f['id']} [{f['severity']}] {f['title']}. Search: {kw}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="tosguard.review", description="Write labeling sheets from cached analyses.")
    ap.add_argument("--models", default=",".join(tg_eval.CANDIDATES))
    ap.add_argument("--labels", type=Path, default=tg_eval.EVAL_DIR / "labels.yaml")
    ap.add_argument("--db", type=Path, default=tg_eval.EVAL_DIR / "eval.db")
    ap.add_argument("--out-dir", type=Path, default=tg_eval.EVAL_DIR / "review")
    args = ap.parse_args(argv)

    policies = tg_eval.load_labels(args.labels)
    texts, problems = tg_eval.check_texts(policies)
    if problems:
        print("refusing to run, inputs are not frozen:", *problems, sep="\n  - ", file=sys.stderr)
        return 2
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    rubric = analyzer.load_rubric()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    conn = db.connect(args.db)
    try:
        for p in policies:
            found, analyses = collect(conn, texts[p["id"]], models)
            path = args.out_dir / f"{slug(p['platform'])}.md"
            path.write_text(render_sheet(p, texts[p["id"]], models, found, analyses, rubric), encoding="utf-8")
            ran = sum(a is not None for a in analyses.values())
            print(f"{path}  raised {len(found)}/{len(rubric['flags'])} flags, {ran}/{len(models)} models")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
