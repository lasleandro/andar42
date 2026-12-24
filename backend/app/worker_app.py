"""The worker process: the flow worker's loop, with the Workspace intake and the alerts, in a background thread, behind one health
endpoint.

App Service checks `/health/live` and restarts an instance that fails it, so the endpoint answers 503 when the loop
has not reached the database for three poll intervals. The app has no other route and no public inbound traffic
(`deploy/terraform`, module `worker`). Started by `deploy/startup.sh` with `APP_ROLE=worker`, and locally by
`start_server.py`.
"""

from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .alert_worker import AlertWorker
from .config import Settings, get_settings
from .digest_worker import DigestWorker
from .flow_worker import FlowWorker, heartbeat_logger, open_checkpointer
from .intake_worker import IntakeWorker
from .services import templates
from .services.intake_actions import product_connectors

log = logging.getLogger("andar42.flow_worker")


def alive(last_heartbeat: float, poll_seconds: float, now: float) -> bool:
    """Live while the loop has reached the database within the last three poll intervals."""
    return now - last_heartbeat <= 3 * poll_seconds


def _work(settings: Settings, stop: threading.Event, state: dict) -> None:
    engine = create_engine(settings.database_url(), pool_pre_ping=True, hide_parameters=True)
    templates.configure(sessionmaker(bind=engine))  # template versions built in the editor (roadmap WB0)
    checkpointer = None
    try:
        while checkpointer is None and not stop.is_set():
            try:
                checkpointer = open_checkpointer(engine.url)
            except Exception as exc:  # the database is not up yet: the health check stays red until it is
                log.warning("flow worker cannot open its checkpointer (%s)", type(exc).__name__)
                stop.wait(settings.flow_worker_poll_seconds)
        if checkpointer is not None:
            worker = FlowWorker(engine, checkpointer, connectors=product_connectors(engine),
                                lease_seconds=settings.flow_wakeup_lease_seconds, max_attempts=settings.flow_max_attempts)
            intake = IntakeWorker(engine, settings)
            alerting = AlertWorker(engine, settings)
            summaries = DigestWorker(engine)
            worker.run(stop, settings.flow_worker_poll_seconds, heartbeat_logger(state),
                       jobs=(intake.tick, alerting.tick, summaries.tick))
    finally:
        if checkpointer is not None:
            checkpointer.conn.close()
        engine.dispose()


def create_worker_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    state: dict = {"heartbeat": float("-inf")}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = threading.Event()
        thread = threading.Thread(target=_work, args=(settings, stop, state), name="flow-worker", daemon=True)
        thread.start()
        yield
        stop.set()
        thread.join(timeout=30)

    app = FastAPI(title="Andar 42 worker", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health/live")
    def live(response: Response) -> dict:
        if not alive(state["heartbeat"], settings.flow_worker_poll_seconds, time.monotonic()):
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "stalled"}
        return {"status": "alive"}

    return app


app = create_worker_app()
