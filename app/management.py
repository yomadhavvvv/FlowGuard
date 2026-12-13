"""Personal workspace and investigation resource operations."""

from uuid import UUID
from fastapi import APIRouter, HTTPException, Request
from pydantic import Field
from .db import db
from .schemas import Name, Strict
from .security import access, user

router = APIRouter(prefix="/api/v1")


class Note(Strict):
    body: str = Field(min_length=1, max_length=1200)


@router.get("/workspaces")
def workspaces(request: Request):
    with db() as c:
        who = user(c, request)
        return c.execute(
            "SELECT id,workspace_name AS name FROM users WHERE id=%s", (who["id"],)
        ).fetchall()


@router.patch("/workspaces/{wid}")
def rename_workspace(wid: UUID, body: Name, request: Request):
    with db() as c:
        who = user(c, request)
        if who["id"] != wid:
            raise HTTPException(404, "Workspace unavailable")
        return c.execute(
            "UPDATE users SET workspace_name=%s WHERE id=%s RETURNING id,workspace_name AS name",
            (body.name, wid),
        ).fetchone()


@router.patch("/applications/{aid}")
def rename(aid: UUID, body: Name, request: Request):
    with db() as c:
        if access(c, request, aid, True)["mode"] != "connected":
            raise HTTPException(403, "Connected application required")
        return c.execute(
            "UPDATE applications SET name=%s WHERE id=%s RETURNING id,name,mode",
            (body.name, aid),
        ).fetchone()


@router.delete("/applications/{aid}")
def remove(aid: UUID, request: Request):
    with db() as c:
        if access(c, request, aid, True)["mode"] != "connected":
            raise HTTPException(403, "Connected application required")
        c.execute("DELETE FROM applications WHERE id=%s", (aid,))
        return {"removed": True}


@router.post("/applications/{aid}/incidents/{iid}/notes", status_code=201)
def add_note(aid: UUID, iid: int, body: Note, request: Request):
    with db() as c:
        row = access(c, request, aid, True)
        if not c.execute(
            "SELECT 1 FROM incidents WHERE app=%s AND id=%s", (aid, iid)
        ).fetchone():
            raise HTTPException(404, "Incident unavailable")
        return c.execute(
            "INSERT INTO analyst_notes(incident,author,body) VALUES(%s,%s,%s) RETURNING id,body,created",
            (iid, row["owner"], body.body),
        ).fetchone()
