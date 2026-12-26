"""The AgentTrace backend. This file starts the app and joins the parts together."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import projects, rules, runs, saved_tests
from .db import open_pool
from .deps import Db
from .limits import LimitBodySize


@asynccontextmanager
async def lifespan(app):
    app.state.pool = open_pool()  # when the backend starts
    yield
    app.state.pool.close()  # when it stops


app = FastAPI(title="AgentTrace", lifespan=lifespan)
app.add_middleware(LimitBodySize)
app.include_router(projects.router)
app.include_router(runs.router)
app.include_router(rules.router)
app.include_router(saved_tests.router)


@app.get("/health")
def health(db: Db):
    db.execute("SELECT 1")
    return {"status": "ok"}


@app.exception_handler(psycopg.DataError)
def cannot_store(request, error):
    # For example, PostgreSQL can't store the character \u0000 in text.
    return JSONResponse({"detail": "This contains a value that can't be stored"}, 422)


# Serve the built website too, so one address has everything. This comes last,
# because it answers every address the routes above didn't.
website = Path(os.environ.get("WEBSITE_DIR", Path(__file__).parents[2] / "frontend" / "dist"))
if website.is_dir():
    app.mount("/", StaticFiles(directory=website, html=True))
