-- OAuth 2.1 state for claude.ai / mobile clients (dynamic client registration,
-- authorization codes, access + refresh tokens). Persisted so that a container
-- restart no longer logs out the claude.ai connector (until 2026-11-26 the
-- state lived in memory only). Idempotent: runs on every start.

CREATE TABLE IF NOT EXISTS oauth_clients (
    client_id   TEXT PRIMARY KEY,
    data        JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS oauth_tokens (
    token       TEXT PRIMARY KEY,
    kind        TEXT NOT NULL CHECK (kind IN ('access', 'refresh', 'code')),
    data        JSONB NOT NULL,
    expires_at  TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS oauth_tokens_expires_at ON oauth_tokens (expires_at);
