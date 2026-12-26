"""The AgentTrace API: saves runs and gives them back, one project at a time."""

from contextlib import asynccontextmanager
from typing import Annotated, Any
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.types.json import Jsonb
from pydantic import AwareDatetime, BaseModel, Field

from .db import open_pool
from .keys import find_project


@asynccontextmanager
async def lifespan(app):
    app.state.pool = open_pool()  # when the backend starts
    yield
    app.state.pool.close()  # when it stops


app = FastAPI(title="AgentTrace", lifespan=lifespan)


# --- What a run must look like. FastAPI answers 422 if it doesn't match. ---


class Step(BaseModel):
    tool: str
    inputs: Any = None
    result: Any = None
    error: str | None = None
    duration_ms: float | None = None


class Run(BaseModel):
    id: UUID
    agent: str
    question: Any = None
    steps: list[Step] = []
    answer: Any = None
    error: str | None = None
    started_at: AwareDatetime  # must include a time zone
    duration_ms: float = Field(ge=0, allow_inf_nan=False)


# --- Things FastAPI prepares for a route before running it. ---


def get_db(request: Request):
    # Saves the changes if the route succeeds, and undoes them if it fails.
    with request.app.state.pool.connection() as db:
        yield db


Db = Annotated[psycopg.Connection, Depends(get_db)]
BearerKey = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def get_project(db: Db, credentials: BearerKey):
    """Find the project from the "Authorization: Bearer <key>" header."""
    project = find_project(db, credentials.credentials) if credentials else None
    if project is None:
        raise HTTPException(401, "Missing or invalid project key", {"WWW-Authenticate": "Bearer"})
    return project


Project = Annotated[dict, Depends(get_project)]


# --- Routes. Every query on runs includes project_id, so a key only ever ---
# --- reaches its own project's runs.                                     ---


@app.get("/health")
def health(db: Db):
    db.execute("SELECT 1")
    return {"status": "ok"}


@app.post("/runs", status_code=201)
def save_run(run: Run, project: Project, db: Db):
    try:
        db.execute(
            """
            INSERT INTO runs (project_id, id, agent, question, answer, steps,
                              error, started_at, duration_ms)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (project_id, id) DO NOTHING  -- the same run sent twice
            """,
            (
                project["id"],
                run.id,
                run.agent,
                Jsonb(run.question),
                Jsonb(run.answer),
                Jsonb([step.model_dump() for step in run.steps]),
                run.error,
                run.started_at,
                run.duration_ms,
            ),
        )
    except psycopg.DataError:
        # For example, PostgreSQL can't store the character \u0000 in text.
        raise HTTPException(422, "This run contains a value that can't be stored")
    return {"id": run.id}


@app.get("/runs")
def list_runs(
    project: Project,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    """The newest runs first, without their steps, to keep the list small."""
    return db.execute(
        """
        SELECT id, agent, question, answer, error, started_at, duration_ms,
               jsonb_array_length(steps) AS step_count
        FROM runs
        WHERE project_id = %s
        ORDER BY started_at DESC, id
        LIMIT %s OFFSET %s
        """,
        (project["id"], limit, offset),
    ).fetchall()


@app.get("/runs/{run_id}")
def get_run(run_id: UUID, project: Project, db: Db):
    run = db.execute(
        """
        SELECT id, agent, question, steps, answer, error, started_at, duration_ms
        FROM runs
        WHERE project_id = %s AND id = %s
        """,
        (project["id"], run_id),
    ).fetchone()
    if run is None:
        raise HTTPException(404, "Run not found")
    return run
