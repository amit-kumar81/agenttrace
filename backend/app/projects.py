"""Routes for creating and opening a project."""

import os

from fastapi import APIRouter, HTTPException

from .deps import Db, Project
from .keys import create_project
from .models import NewProject

router = APIRouter()


@router.post("/projects", status_code=201)
def add_project(new: NewProject, db: Db):
    # Anyone who can open the website can do this. On a public server, set
    # ALLOW_NEW_PROJECTS=false and use "python -m app.create_project" instead.
    if os.environ.get("ALLOW_NEW_PROJECTS", "true").lower() != "true":
        raise HTTPException(403, "Creating projects is turned off on this server")
    return {"name": new.name, "key": create_project(db, new.name)}


@router.get("/project")
def get_my_project(project: Project):
    return {"name": project["name"]}
