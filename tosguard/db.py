import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# schema.sql is the v0 baseline; MIGRATIONS[i] upgrades to version i+1 (tracked in PRAGMA user_version)
MIGRATIONS = [
    # 1: analyses.model = requested model (LLM_MODEL, cache key); served_model = name the API reported.
    #    Old rows stored the served name in model; the requested name can't be recovered.
    """
    ALTER TABLE analyses ADD COLUMN served_model TEXT;
    UPDATE analyses SET served_model = model;
    """,
    # 2: eval metrics survive cache reuse
    """
    ALTER TABLE analyses ADD COLUMN dropped_count INTEGER;
    ALTER TABLE analyses ADD COLUMN duration_s REAL;
    """,
    # 3: rubric v3 verdict score; NULL for older rows (their verdict used the v1/v2 rule)
    """
    ALTER TABLE analyses ADD COLUMN score REAL;
    """,
    # 4: stability runs (eval --runs N) store their index 1..N; NULL = ordinary analysis
    """
    ALTER TABLE analyses ADD COLUMN run_index INTEGER;
    """,
]


def connect(path: str | os.PathLike | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or os.getenv("TOSGUARD_DB", "tosguard.db"))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    migrate(conn)
    return conn


def migrate(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for target, sql in enumerate(MIGRATIONS[version:], start=version + 1):
        conn.executescript(f"BEGIN; {sql} PRAGMA user_version = {target}; COMMIT;")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def find_platform(conn: sqlite3.Connection, key: str) -> sqlite3.Row | None:
    # match by name (case-insensitive) or by domain
    return conn.execute(
        "SELECT * FROM platforms WHERE lower(name) = lower(?) OR domain = lower(?) ORDER BY id LIMIT 1",
        (key, key),
    ).fetchone()


def get_or_create_platform(conn: sqlite3.Connection, name: str, domain: str) -> int:
    row = conn.execute("SELECT id FROM platforms WHERE lower(name) = lower(?)", (name,)).fetchone()
    row = row or conn.execute("SELECT id FROM platforms WHERE domain = ?", (domain.lower(),)).fetchone()
    if row:
        return row["id"]
    with conn:
        cur = conn.execute(
            "INSERT INTO platforms (name, domain, created_at) VALUES (?, ?, ?)",
            (name, domain.lower(), now()),
        )
    return cur.lastrowid


def upsert_document(conn: sqlite3.Connection, platform_id: int, doc_type: str, url: str, text: str) -> tuple[int, bool]:
    # sha256 is globally unique: identical text reuses the existing row
    digest = sha256(text)
    row = conn.execute("SELECT id FROM documents WHERE sha256 = ?", (digest,)).fetchone()
    if row:
        return row["id"], False
    with conn:
        cur = conn.execute(
            "INSERT INTO documents (platform_id, doc_type, url, text, sha256, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            (platform_id, doc_type, url, text, digest, now()),
        )
    return cur.lastrowid, True


def add_agreement(conn: sqlite3.Connection, platform_id: int, document_id: int, source: str = "manual") -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO agreements (platform_id, document_id, agreed_at, source) VALUES (?, ?, ?, ?)",
            (platform_id, document_id, now(), source),
        )
    return cur.lastrowid


def latest_document_by_url(conn: sqlite3.Connection, url: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM documents WHERE url = ? ORDER BY id DESC LIMIT 1", (url,)).fetchone()


def find_analysis(conn: sqlite3.Connection, document_id: int, rubric_version: str, model: str) -> sqlite3.Row | None:
    return conn.execute(
        # stability runs are never reused as the cached analysis
        "SELECT * FROM analyses WHERE document_id = ? AND rubric_version = ? AND model = ? AND run_index IS NULL"
        " ORDER BY id DESC LIMIT 1",
        (document_id, rubric_version, model),
    ).fetchone()


def save_analysis(conn: sqlite3.Connection, document_id: int, rubric_version: str, model: str,
                  verdict: str, summary: str, flags: list[dict], served_model: str | None = None,
                  dropped_count: int | None = None, duration_s: float | None = None,
                  score: float | None = None, run_index: int | None = None) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO analyses (document_id, rubric_version, model, served_model, verdict, summary, created_at,"
            " dropped_count, duration_s, score, run_index) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (document_id, rubric_version, model, served_model, verdict, summary, now(), dropped_count, duration_s,
             score, run_index),
        )
        analysis_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO flags (analysis_id, flag_id, severity, quote, explanation, start_offset, end_offset)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(analysis_id, f["flag_id"], f["severity"], f["quote"], f["explanation"], f["start_offset"], f["end_offset"])
             for f in flags],
        )
    return analysis_id


def import_analyses(dst: sqlite3.Connection, src: sqlite3.Connection, model: str,
                    rubric_version: str) -> list[dict]:
    """Copy src's newest analysis per document for (model, rubric_version), with its platform, document and
    flags, into dst. Stability runs are skipped. Idempotent: documents match by sha256, analyses by
    (document, rubric, model). Original timestamps are kept."""
    rows = src.execute(
        """
        SELECT a.*, d.doc_type, d.url, d.text, d.sha256, d.fetched_at, p.name AS platform, p.domain
        FROM analyses a JOIN documents d ON d.id = a.document_id JOIN platforms p ON p.id = d.platform_id
        WHERE a.id IN (SELECT max(id) FROM analyses WHERE model = ? AND rubric_version = ? AND run_index IS NULL
                       GROUP BY document_id)
        ORDER BY a.id
        """,
        (model, rubric_version),
    ).fetchall()
    results = []
    with dst:  # one transaction: all or nothing
        for r in rows:
            p = (dst.execute("SELECT id FROM platforms WHERE lower(name) = lower(?)", (r["platform"],)).fetchone()
                 or dst.execute("SELECT id FROM platforms WHERE domain = ?", (r["domain"].lower(),)).fetchone())
            platform_id = p["id"] if p else dst.execute(
                "INSERT INTO platforms (name, domain, created_at) VALUES (?, ?, ?)",
                (r["platform"], r["domain"].lower(), now())).lastrowid
            d = dst.execute("SELECT id FROM documents WHERE sha256 = ?", (r["sha256"],)).fetchone()
            document_id = d["id"] if d else dst.execute(
                "INSERT INTO documents (platform_id, doc_type, url, text, sha256, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
                (platform_id, r["doc_type"], r["url"], r["text"], r["sha256"], r["fetched_at"])).lastrowid
            existing = find_analysis(dst, document_id, rubric_version, model)
            if existing:
                results.append({"platform": r["platform"], "doc_type": r["doc_type"], "analysis_id": existing["id"],
                                 "verdict": existing["verdict"], "imported": False})
                continue
            analysis_id = dst.execute(
                "INSERT INTO analyses (document_id, rubric_version, model, served_model, verdict, summary, created_at,"
                " dropped_count, duration_s, score) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (document_id, rubric_version, model, r["served_model"], r["verdict"], r["summary"], r["created_at"],
                 r["dropped_count"], r["duration_s"], r["score"])).lastrowid
            dst.executemany(
                "INSERT INTO flags (analysis_id, flag_id, severity, quote, explanation, start_offset, end_offset)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(analysis_id, f["flag_id"], f["severity"], f["quote"], f["explanation"], f["start_offset"],
                  f["end_offset"]) for f in get_flags(src, r["id"])],
            )
            results.append({"platform": r["platform"], "doc_type": r["doc_type"], "analysis_id": analysis_id,
                            "verdict": r["verdict"], "imported": True})
    return results


def get_flags(conn: sqlite3.Connection, analysis_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM flags WHERE analysis_id = ? ORDER BY flag_id, start_offset", (analysis_id,)
    ).fetchall()


def latest_analyses(conn: sqlite3.Connection, platform_id: int) -> list[sqlite3.Row]:
    # newest analysis per doc_type
    return conn.execute(
        """
        SELECT a.*, d.doc_type, d.url, d.sha256, d.fetched_at
        FROM analyses a JOIN documents d ON d.id = a.document_id
        WHERE a.id IN (
            SELECT max(a2.id) FROM analyses a2 JOIN documents d2 ON d2.id = a2.document_id
            WHERE d2.platform_id = ? GROUP BY d2.doc_type
        )
        ORDER BY d.doc_type
        """,
        (platform_id,),
    ).fetchall()


def history(conn: sqlite3.Connection, platform_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT d.id, d.doc_type, d.url, d.sha256, d.fetched_at, length(d.text) AS chars,
               (SELECT verdict FROM analyses WHERE document_id = d.id ORDER BY id DESC LIMIT 1) AS verdict
        FROM documents d WHERE d.platform_id = ?
        ORDER BY d.fetched_at, d.id
        """,
        (platform_id,),
    ).fetchall()
