from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from sqlalchemy import CheckConstraint, Column, MetaData, Table, Text, Uuid, select

from db import engine
from pages import router

metadata = MetaData()
verifications = Table(
    "demo_verifications",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("phase", Text, nullable=False),
    Column("upload_key", Text),
    CheckConstraint("phase IN ('awaiting_verification', 'awaiting_upload', 'completed')"),
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    metadata.create_all(engine)
    yield


app = FastAPI(title="ID verification demo without Absurd", lifespan=lifespan)

app.include_router(router)


@app.post("/tasks", status_code=202)
def start():
    task_id = uuid4()
    with engine.begin() as db:
        db.execute(verifications.insert().values(id=task_id, phase="awaiting_verification"))
    return {"id": task_id, "link": {"url": f"/verify/{task_id}"}}


@app.get("/tasks/{task_id}")
def status(task_id: UUID):
    with engine.connect() as db:
        row = db.execute(
            select(verifications.c.phase, verifications.c.upload_key).where(
                verifications.c.id == task_id
            )
        ).one_or_none()
    if row is None:
        raise HTTPException(404, "Verification not found")
    phase, upload_key = row
    result = {"event": "IDENTITY_VERIFICATION_UPDATED", "status": "verified"}
    return {
        "state": "completed" if phase == "completed" else "waiting",
        "link": {"url": f"/verify/{task_id}"},
        "can_verify": phase == "awaiting_verification",
        "upload": {"key": upload_key} if upload_key else None,
        "result": result if phase == "completed" else None,
    }


@app.post("/tasks/{task_id}/verification", status_code=202)
def fake_verification(task_id: UUID):
    with engine.begin() as db:
        updated = db.execute(
            verifications.update()
            .where(verifications.c.id == task_id, verifications.c.phase == "awaiting_verification")
            .values(phase="awaiting_upload", upload_key=f"{task_id}/fake-id.png")
        )
        if updated.rowcount == 0:
            raise HTTPException(409, "Not waiting for a verification callback")
    return {"accepted": True}


@app.post("/tasks/{task_id}/upload", status_code=202)
def fake_upload(task_id: UUID):
    # Confirm the fake upload. The status endpoint derives the fake result from this row.
    with engine.begin() as db:
        updated = db.execute(
            verifications.update()
            .where(verifications.c.id == task_id, verifications.c.phase == "awaiting_upload")
            .values(phase="completed")
        )
        if updated.rowcount == 0:
            raise HTTPException(409, "Not waiting for an upload callback")
    return {"accepted": True}
