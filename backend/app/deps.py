"""Things FastAPI prepares for a route before running it."""

from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .keys import find_project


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
