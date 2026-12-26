-- Runs every time the backend starts. "IF NOT EXISTS" makes that safe.

CREATE TABLE IF NOT EXISTS projects (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       TEXT NOT NULL,
    key_hash   TEXT NOT NULL UNIQUE,  -- never the key itself, see keys.py
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS runs (
    project_id  BIGINT NOT NULL REFERENCES projects (id),
    id          UUID NOT NULL,         -- made by the Python package
    agent       TEXT NOT NULL,
    question    JSONB,                 -- JSONB holds any JSON value, so a question
    answer      JSONB,                 -- or answer can be text, a list and so on
    steps       JSONB NOT NULL,        -- the tool calls, always read together
    error       TEXT,
    started_at  TIMESTAMPTZ NOT NULL,
    duration_ms DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (project_id, id)
);

-- Lets PostgreSQL find a project's newest runs without reading the whole table.
CREATE INDEX IF NOT EXISTS runs_newest ON runs (project_id, started_at DESC, id);
