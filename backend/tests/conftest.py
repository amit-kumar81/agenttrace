"""Tests use a real PostgreSQL, in a separate database called agenttrace_test,
so they never touch the runs you saved while trying things out."""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app.db import LOCAL_DATABASE
from app.keys import create_project
from app.main import app

TEST_DATABASE = "agenttrace_test"


@pytest.fixture(scope="session")
def client():
    # Deliberately not DATABASE_URL: that could point at a real server.
    server = os.environ.get("TEST_SERVER_URL", LOCAL_DATABASE)
    with psycopg.connect(server, autocommit=True, connect_timeout=5) as db:
        db.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
        db.execute(f"CREATE DATABASE {TEST_DATABASE}")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", make_conninfo(server, dbname=TEST_DATABASE))
        with TestClient(app) as test_client:
            yield test_client


@pytest.fixture
def new_headers(client):
    """Call it to make a new project; it returns the headers with its key."""

    def make(name="Test project"):
        with app.state.pool.connection() as db:
            return {"Authorization": "Bearer " + create_project(db, name)}

    return make
