CREATE TABLE IF NOT EXISTS platforms (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    domain      TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id           INTEGER PRIMARY KEY,
    platform_id  INTEGER NOT NULL REFERENCES platforms(id),
    doc_type     TEXT NOT NULL CHECK (doc_type IN ('tos', 'privacy')),
    url          TEXT NOT NULL,
    text         TEXT NOT NULL,
    sha256       TEXT NOT NULL UNIQUE,
    fetched_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agreements (
    id           INTEGER PRIMARY KEY,
    platform_id  INTEGER NOT NULL REFERENCES platforms(id),
    document_id  INTEGER NOT NULL REFERENCES documents(id),
    agreed_at    TEXT NOT NULL,
    source       TEXT NOT NULL CHECK (source IN ('extension', 'inbox', 'manual', 'google_connections'))
);

CREATE TABLE IF NOT EXISTS analyses (
    id              INTEGER PRIMARY KEY,
    document_id     INTEGER NOT NULL REFERENCES documents(id),
    rubric_version  TEXT NOT NULL,
    model           TEXT NOT NULL,
    verdict         TEXT NOT NULL CHECK (verdict IN ('ok', 'caution', 'review')),
    summary         TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS flags (
    id            INTEGER PRIMARY KEY,
    analysis_id   INTEGER NOT NULL REFERENCES analyses(id),
    flag_id       TEXT NOT NULL,
    severity      TEXT NOT NULL,
    quote         TEXT NOT NULL,
    explanation   TEXT,
    start_offset  INTEGER,
    end_offset    INTEGER
);

CREATE INDEX IF NOT EXISTS idx_documents_platform ON documents(platform_id);
CREATE INDEX IF NOT EXISTS idx_agreements_platform ON agreements(platform_id);
CREATE INDEX IF NOT EXISTS idx_analyses_document ON analyses(document_id);
CREATE INDEX IF NOT EXISTS idx_flags_analysis ON flags(analysis_id);
