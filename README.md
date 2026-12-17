# Durable ID verification demo

Two FastAPI backends share the same two pages: a landing page to start a task, and a separate fake verification page at `/verify/{task_id}`. Neither uses Plaid, Kafka, or real documents.

| Version | Where the workflow lives | What Postgres stores |
|---|---|---|
| [`before/`](before/) | The API callback handlers update the verification row directly. | An application-owned row with the current phase and upload key. |
| [`after/`](after/) | The API emits events; a separate Absurd worker runs the workflow from start to finish. | Absurd's tasks, events, and step checkpoints. |

Both survive a process restart because they use Postgres. The difference is who coordinates the steps: the `before` app owns its state transitions; the `after` app expresses the flow in one function and Absurd handles checkpointing and resuming it.

## Set up once

You need [uv](https://docs.astral.sh/uv/), `curl`, and a running local PostgreSQL server with `createdb` and `psql`. These commands assume your local Postgres role can create a database. Set `DATABASE_URL` to match your local setup if needed.

```bash
# From the cloned durable-exec-demo directory:
uv sync --locked
createdb durable_exec_demo
export DATABASE_URL='postgresql://localhost/durable_exec_demo?sslmode=disable'
```

### Before: explicit state transitions

```bash
uv run --locked uvicorn before.app:app --port 8001
```

Open [the before demo](http://127.0.0.1:8001). Click **Create new ID verification** to open its verification page, then follow the prompts. No worker or Habitat is needed. SQLAlchemy creates the demo table on startup; there are no migrations. The guarded SQLAlchemy updates in [`before/app.py`](before/app.py) show how the app enforces callback order.

### After: Absurd setup

```bash
curl -fsSL https://github.com/earendil-works/absurd/releases/download/0.5.1/absurd.sql -o /tmp/durable-exec-absurd.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -1 -f /tmp/durable-exec-absurd.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -c "SELECT absurd.create_queue('idv-demo');"
```

## Run the Absurd version

From the demo directory, run each command in its own terminal. If you customized `DATABASE_URL`, export the same value in each terminal; otherwise the local URL above is the default.

```bash
uv run --locked uvicorn after.app:app   # http://127.0.0.1:8000
```

```bash
uv run --locked python -m after.workflow  # Separate worker process
```

### Run Habitat

Download the binary for your OS from [Absurd 0.5.1 releases](https://github.com/earendil-works/absurd/releases/tag/0.5.1). On Apple Silicon:

```bash
curl -fsSL https://github.com/earendil-works/absurd/releases/download/0.5.1/habitat-macos-arm64 -o ./habitat
chmod +x ./habitat
```

On Linux, use the `habitat-linux-arm64` or `habitat-linux-x86_64` asset instead. Then run:

```bash
./habitat run -db-url "${DATABASE_URL:-postgresql://localhost/durable_exec_demo?sslmode=disable}" -listen 127.0.0.1:7890
```

Open [Habitat](http://127.0.0.1:7890) and look for the `idv-demo` queue. Keep both the app and Habitat bound to localhost; this demo has no authentication.

## Show that it survives a restart

1. Open [the app](http://127.0.0.1:8000) and click **Create new ID verification**. The app opens the fake verification page. In Habitat, find the task using the ID shown there. It should be `sleeping` with a committed `create-link` checkpoint.
2. Stop only the worker with **Ctrl+C**. Click **Send verification callback**. The API records the event in Postgres even though the worker is offline.
3. Restart the worker. The **same task ID** resumes without recreating the `create-link` checkpoint. It checkpoints `bind-verification` and `submit-upload`, then goes back to sleep. Check Habitat to see which event it is waiting for.
4. Click **Confirm document upload**. The task checkpoints `confirm-upload` and `publish-idv-updated`, then completes. The app displays the fake `IDENTITY_VERIFICATION_UPDATED` event.

To see a failure in Habitat, start a fresh task and click **Simulate verification failure**, or send a successful verification callback and then click **Simulate upload failure**. The worker retries up to three total attempts, then the task is marked `failed`. The failure callback is checkpointed, so retries reuse it rather than waiting for another callback. Start a new task to try the other path.

The fake link and upload key are derived from the task ID, so the API doesn't read checkpoints or need a results table. The UI shows one action at a time and remembers callback receipts in the browser. Habitat shows when the worker actually processes those callbacks. If you send the upload callback first via the API, Absurd records it, but the workflow still waits for verification before consuming it.

Read [`after/workflow.py`](after/workflow.py) for the full workflow. `ctx.step()` checkpoints completed work and `ctx.await_event()` suspends the workflow until an event arrives. Habitat can show both without the API needing to read the checkpoints.
