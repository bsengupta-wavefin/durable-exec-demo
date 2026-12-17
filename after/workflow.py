import signal

from absurd_sdk import Absurd, TaskContext

from db import DATABASE_URL

QUEUE = "idv-demo"
TASK = "verify-identity"


def client() -> Absurd:
    return Absurd(DATABASE_URL, queue_name=QUEUE)


def create_link(task_id: str) -> dict:
    return {"url": f"/verify/{task_id}"}


def bind_verification(verification: dict) -> dict:
    return verification


def submit_upload(task_id: str) -> dict:
    return {"key": f"{task_id}/fake-id.png"}


def confirm_upload(receipt: dict) -> dict:
    return receipt


def publish_idv_updated() -> dict:
    # Return a fake event instead of publishing to Kafka.
    return {"event": "IDENTITY_VERIFICATION_UPDATED", "status": "verified"}


def verify_identity(_params: dict, ctx: TaskContext) -> dict:
    ctx.step("create-link", lambda: create_link(ctx.task_id))

    verification = ctx.await_event(f"verification.ready:{ctx.task_id}", timeout=3600)
    if verification["status"] == "failed":
        raise RuntimeError("Simulated verification failure")
    ctx.step("bind-verification", lambda: bind_verification(verification))

    upload = ctx.step("submit-upload", lambda: submit_upload(ctx.task_id))
    receipt = ctx.await_event(f"upload.ready:{upload['key']}", timeout=3600)
    if receipt.get("status") == "failed":
        raise RuntimeError("Simulated document upload failure")
    ctx.step("confirm-upload", lambda: confirm_upload(receipt))

    return ctx.step("publish-idv-updated", publish_idv_updated)


def main() -> None:
    worker = client()
    worker.register_task(TASK)(verify_identity)
    signal.signal(signal.SIGINT, lambda *_: worker.stop_worker())
    signal.signal(signal.SIGTERM, lambda *_: worker.stop_worker())
    try:
        print(f"Listening on {QUEUE}", flush=True)
        worker.start_worker(poll_interval=0.25)
    finally:
        worker.close()


if __name__ == "__main__":
    main()
