import logging
import sqlite3

from tosguard import analyzer, db
from tests.conftest import RF01_QUOTE, RF05_QUOTE, RF09_QUOTE, result

URL = "https://www.acme-notes.example/terms"


def test_planted_flags_stored_with_review_verdict(conn, policy_text, fake_llm):
    fake_llm["results"] = [result(("RF01", RF01_QUOTE), ("RF05", RF05_QUOTE), ("RF09", RF09_QUOTE))]

    out = analyzer.process(conn, "Acme Notes", "tos", URL, policy_text, agreed=True)

    assert out.verdict == "review"
    assert out.dropped == []
    analysis = conn.execute("SELECT * FROM analyses WHERE id = ?", (out.analysis_id,)).fetchone()
    assert analysis["verdict"] == "review"
    assert analysis["score"] == 7  # RF01 high 3 + RF05 high 3 + RF09 medium 1
    assert analysis["model"] == "test-model"
    assert analysis["served_model"] == "private/test-model-served"
    assert analysis["rubric_version"] == analyzer.load_rubric()["version"] == "4"

    flags = {f["flag_id"]: f for f in db.get_flags(conn, out.analysis_id)}
    assert set(flags) == {"RF01", "RF05", "RF09"}
    assert flags["RF01"]["severity"] == "high" and flags["RF09"]["severity"] == "medium"
    for f in flags.values():
        # offsets point at the original text, which matches the quote after normalization
        span = policy_text[f["start_offset"]:f["end_offset"]]
        assert span == f["quote"]
        assert analyzer.normalize(span) == analyzer.normalize(f["quote"])
    assert "\n" in flags["RF05"]["quote"]  # stored as in the document (line breaks kept)
    assert "”" in flags["RF09"]["quote"]  # curly quote matched a straight one

    platform = db.find_platform(conn, "acme-notes.example")
    assert platform["name"] == "Acme Notes"
    agreements = conn.execute("SELECT * FROM agreements").fetchall()
    assert len(agreements) == 1 and agreements[0]["source"] == "manual"


def test_hallucinated_quote_dropped(conn, policy_text, fake_llm, caplog):
    fake_quote = "We will sell your biometric data to any government that asks."
    fake_llm["results"] = [result(("RF09", RF09_QUOTE), ("RF07b", fake_quote))]

    with caplog.at_level(logging.WARNING):
        out = analyzer.process(conn, "Acme Notes", "tos", URL, policy_text)

    ids = [f["flag_id"] for f in db.get_flags(conn, out.analysis_id)]
    assert ids == ["RF09"]
    assert [d["flag_id"] for d in out.dropped] == ["RF07b"]
    assert "quote not found" in caplog.text
    assert out.verdict == "ok"  # one medium flag only


def test_sha256_dedupe(conn, policy_text, fake_llm):
    fake_llm["results"] = [result(("RF09", RF09_QUOTE))]

    first = analyzer.process(conn, "Acme Notes", "tos", URL, policy_text)
    second = analyzer.process(conn, "Acme Notes", "tos", URL + "?v=2", policy_text)

    assert first.new_document and not second.new_document
    assert first.document_id == second.document_id
    assert conn.execute("SELECT count(*) FROM documents").fetchone()[0] == 1
    # unchanged text: reused even though the API reported a different model name
    assert second.reused_analysis and len(fake_llm["calls"]) == 1

    forced = analyzer.process(conn, "Acme Notes", "tos", URL, policy_text, force=True)
    assert not forced.reused_analysis and len(fake_llm["calls"]) == 2
    assert conn.execute("SELECT count(*) FROM documents").fetchone()[0] == 1

    changed = analyzer.process(conn, "Acme Notes", "tos", URL, policy_text + "\nNew clause.")
    assert changed.new_document and changed.document_id != first.document_id


def test_verdict_rules():
    def f(fid, sev):
        return {"flag_id": fid, "severity": sev}

    def check(flags, score, verdict):
        assert analyzer.compute_score(flags) == score
        assert analyzer.compute_verdict(flags) == verdict

    check([], 0, "ok")
    check([f("RF15", "low"), f("RF09", "medium"), f("RF13", "medium")], 2.5, "ok")
    check([f("RF05", "high")], 3, "caution")  # threshold is inclusive
    check([f("RF05", "high"), f("RF05", "high")], 3, "caution")  # same id quoted twice counts once
    check([f("RF05", "high"), f("RF09", "medium"), f("RF13", "medium"), f("RF15", "low")], 5.5, "caution")
    check([f("RF05", "high"), f("RF02", "high")], 6, "review")
    check([f(fid, "medium") for fid in ("RF08", "RF09", "RF10", "RF11", "RF12", "RF13")], 6, "review")


def test_rf10_absence_flag_kept_without_quote(conn, policy_text, fake_llm):
    fake_llm["results"] = [result(("RF10", ""), ("RF13", "invented renewal clause"))]

    out = analyzer.process(conn, "Acme Notes", "privacy", URL, policy_text)

    flags = db.get_flags(conn, out.analysis_id)
    assert [f["flag_id"] for f in flags] == ["RF10"]
    assert flags[0]["quote"] == "" and flags[0]["start_offset"] is None


def test_long_document_chunked_and_deduped(monkeypatch, policy_text, fake_llm):
    monkeypatch.setattr(analyzer, "MAX_CHARS", 800)
    monkeypatch.setattr(analyzer, "OVERLAP", 100)
    # same flag returned by every chunk; RF10 reported by only one chunk
    fake_llm["results"] = [result(("RF05", RF05_QUOTE), ("RF10", ""), summary="part one"),
                           result(("RF05", RF05_QUOTE), summary="part two"),
                           result(("RF05", RF05_QUOTE))]

    out = analyzer.analyze_text(policy_text, "tos")

    assert len(fake_llm["calls"]) == len(analyzer.split_chunks(policy_text)) > 1
    assert [f["flag_id"] for f in out.flags] == ["RF05"]
    assert out.verdict == "caution" and out.score == 3


def test_split_chunks_cover_text_with_overlap(monkeypatch, policy_text):
    monkeypatch.setattr(analyzer, "MAX_CHARS", 500)
    monkeypatch.setattr(analyzer, "OVERLAP", 50)
    chunks = analyzer.split_chunks(policy_text)
    assert len(chunks) > 1
    assert chunks[0] == policy_text[:len(chunks[0])]
    assert chunks[-1] == policy_text[-len(chunks[-1]):]
    assert all(len(c) <= 500 for c in chunks)


def test_migration_adds_served_model(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(db.SCHEMA_PATH.read_text(encoding="utf-8"))  # v0 schema, user_version 0
    old.executescript("""
        INSERT INTO platforms (name, domain, created_at) VALUES ('P', 'p.example', 't');
        INSERT INTO documents (platform_id, doc_type, url, text, sha256, fetched_at) VALUES (1, 'tos', 'u', 'x', 'h', 't');
        INSERT INTO analyses (document_id, rubric_version, model, verdict, summary, created_at)
            VALUES (1, '1', 'private/served-name', 'ok', 's', 't');
    """)
    old.close()

    conn = db.connect(path)
    row = conn.execute("SELECT model, served_model, score FROM analyses").fetchone()
    assert tuple(row) == ("private/served-name", "private/served-name", None)  # old verdicts get no score
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)
    conn.close()
    db.connect(path).close()  # re-connecting is a no-op


def test_rubric_scoring_covers_every_severity():
    rubric = analyzer.load_rubric()
    assert {f["severity"] for f in rubric["flags"]} <= set(rubric["scoring"]["weights"])
    assert rubric["scoring"]["thresholds"] == {"caution": 3, "review": 6}


def test_flag_ids_match_rubric():
    from typing import get_args
    rubric_ids = [f["id"] for f in analyzer.load_rubric()["flags"]]
    assert list(get_args(analyzer.FlagId)) == rubric_ids
    assert set(rubric_ids) == set(__import__("tosguard.review", fromlist=["KEYWORDS"]).KEYWORDS)
    sev = {f["id"]: f["severity"] for f in analyzer.load_rubric()["flags"]}
    assert "RF07" not in sev and sev["RF07a"] == "low" and sev["RF07b"] == "high"
