from pathlib import Path
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

ROOT = Path(__file__).parent
router = APIRouter(include_in_schema=False)


@router.get("/")
def index(task: UUID | None = None):
    if task:  # Existing checkpoints may still contain the original link.
        return RedirectResponse(f"/verify/{task}")
    return FileResponse(ROOT / "index.html")


@router.get("/verify/{task_id}")
def verify(task_id: UUID):
    return FileResponse(ROOT / "verify.html")


@router.get("/demo.js")
def script():
    return FileResponse(ROOT / "demo.js", media_type="text/javascript")
