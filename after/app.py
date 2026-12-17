from contextlib import closing
from uuid import UUID

from fastapi import FastAPI, HTTPException

from pages import router

from .workflow import QUEUE, TASK, client

app = FastAPI(title="Durable ID verification demo")
app.include_router(router)


@app.post("/tasks", status_code=202)
def start():
    with closing(client()) as absurd:
        task = absurd.spawn(TASK, {}, queue=QUEUE, max_attempts=3)
    task_id = task["task_id"]
    return {"id": task_id, "link": {"url": f"/verify/{task_id}"}}


@app.get("/tasks/{task_id}")
def status(task_id: UUID):
    with closing(client()) as absurd:
        task = absurd.fetch_task_result(str(task_id))
    if task is None:
        raise HTTPException(404, "Task not found")
    return {
        "state": task.state,
        "link": {"url": f"/verify/{task_id}"},
        "can_verify": True,
        "can_simulate_failure": True,
        "upload": {"key": f"{task_id}/fake-id.png"},
        "result": task.result,
    }


def emit_callback(task_id: UUID, event: str, payload: dict):
    with closing(client()) as absurd:
        if absurd.fetch_task_result(str(task_id)) is None:
            raise HTTPException(404, "Task not found")
        absurd.emit_event(event, payload)
    return {"accepted": True}


@app.post("/tasks/{task_id}/verification", status_code=202)
def fake_verification(task_id: UUID, fail: bool = False):
    status = "failed" if fail else "verified"
    return emit_callback(task_id, f"verification.ready:{task_id}", {"status": status})


@app.post("/tasks/{task_id}/upload", status_code=202)
def fake_upload(task_id: UUID, fail: bool = False):
    key = f"{task_id}/fake-id.png"
    status = "failed" if fail else "uploaded"
    return emit_callback(task_id, f"upload.ready:{key}", {"key": key, "status": status})
