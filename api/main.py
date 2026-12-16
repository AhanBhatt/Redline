"""Single-process, loopback-only web application."""

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import mock
from .importers import LIMIT, Case, example, ingest
from .report import pdf
from .service import Service, config
from .store import Conflict, one


class RunSpec(BaseModel):
    mode: Literal["rules", "ollama", "hybrid", "regex"] = "rules"
    retry: bool = False
    manual: str = Field("", max_length=4000)
    evidence: str = Field("", max_length=4000)


class Decision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    revision: str
    actor: str = Field(min_length=1, max_length=80)
    action: Literal["approve", "correct", "clarify", "reject"]
    reason: str = Field(min_length=1, max_length=2000)
    draft: str = Field("", max_length=6000)
    previous: str | None = None


def create_app(root=None):
    @asynccontextmanager
    async def lifespan(app):
        nonlocal service, store
        service = Service(root or os.getenv("REDLINE_HOME", "local"))
        store = service.store
        service.start()
        try:
            yield
        finally:
            service.close()

    service = store = None
    app = FastAPI(title="Redline", lifespan=lifespan)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method == "POST":
            if origin and urlsplit(origin).netloc != request.headers.get("host"):
                return JSONResponse({"detail": "Open this action in Redline."}, 403)
            length = request.headers.get("content-length", "")
            if not length.isdigit() or int(length) > 2 * LIMIT + 65536:
                return JSONResponse({"detail": "Upload two STEP files of at most 8 MiB each."}, 413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(Conflict)
    @app.exception_handler(LookupError)
    @app.exception_handler(OverflowError)
    @app.exception_handler(ValueError)
    async def problem(_, e):
        code = (
            409
            if isinstance(e, Conflict)
            else 404
            if isinstance(e, LookupError)
            else 429
            if isinstance(e, OverflowError)
            else 422
        )
        if isinstance(e, ValidationError):
            first = e.errors()[0]
            detail = f"{'.'.join(map(str, first['loc']))} · {first['msg']}"
        else:
            detail = str(e)
        return JSONResponse({"detail": detail}, status_code=code)

    @app.get("/api/cases")
    def index():
        return {
            "cases": store.history(),
            "watch": service.errors,
            "mode": os.getenv("REDLINE_MODE", "rules"),
        }

    @app.post("/api/cases")
    async def create(request: Request):
        if request.headers.get("content-type", "").startswith("application/json"):
            data = await request.json()
            if not isinstance(data, dict):
                raise ValueError("Supply a fixture name or two STEP files.")
            return ingest(store, *example(data.get("fixture")), sample=True)
        async with request.form(max_files=2, max_fields=3) as fields:
            meta = Case.model_validate({k: fields.get(k) for k in ("project", "revision", "note")})
            parts = []
            for k in ("original", "revised"):
                item = fields.get(k)
                if not isinstance(item, UploadFile) or Path(
                    item.filename or ""
                ).suffix.lower() not in (".step", ".stp"):
                    raise ValueError(f"Choose a .step or .stp file for {k}.")
                parts.append(await item.read(LIMIT + 1))
            return ingest(store, meta, *parts)

    @app.post("/api/cases/{cid}/runs")
    def start(cid: str, spec: RunSpec):
        if spec.manual.strip():
            with store.db() as db:
                note = one(db, "SELECT note FROM cases WHERE id=?", cid)["note"]
            if not spec.evidence.strip() or spec.evidence.strip() not in note:
                raise ValueError("Quote the original request exactly for manual entry.")
        rid = store.schedule(
            cid, config(spec.mode, spec.manual.strip(), spec.evidence.strip()), spec.retry
        )
        return store.run(rid)

    @app.get("/api/runs/{rid}")
    def get_run(rid: str):
        return store.run(rid)

    @app.post("/api/runs/{rid}/cancel")
    def cancel(rid: str):
        if not any(store.transition(rid, state, "cancelled") for state in ("queued", "running")):
            raise Conflict("This run is no longer active.")
        return store.run(rid)

    @app.post("/api/runs/{rid}/reviews")
    def review(rid: str, decision: Decision):
        key = store.review(rid, **decision.model_dump())
        mock.deliver(store, key, failures=int(os.getenv("REDLINE_MOCK_FAILURES", "0")))
        return store.run(rid)

    @app.get("/api/runs/{rid}/report.{ext}")
    def report(rid: str, ext: Literal["json", "pdf"]):
        row = store.run(rid)
        if not row["result"]:
            raise Conflict("Wait for the analysis to finish.")
        data = pdf(row) if ext == "pdf" else json.dumps(row, ensure_ascii=False, indent=2).encode()
        return Response(
            data,
            media_type=f"application/{ext}",
            headers={"Content-Disposition": f'attachment; filename="redline-{row["id"]}.{ext}"'},
        )

    @app.get("/api/cases/{cid}/runs")
    def versions(cid: str):
        with store.db() as db:
            return [
                dict(r)
                for r in db.execute(
                    """SELECT id,created_utc,state,json_extract(config,'$.mode') mode,
            json_extract(result,'$.decision') decision FROM runs WHERE case_id=? ORDER BY rowid DESC""",
                    (cid,),
                )
            ]

    @app.post("/api/outbox/{key}/retry")
    def retry(key: str):
        return {"status": mock.deliver(store, key, manual=True)}

    @app.post("/api/mock/{destination}")
    def simulate(
        destination: str, payload: dict, idempotency_key: str = Header(min_length=1, max_length=100)
    ):
        if destination != "purchasing":
            raise HTTPException(404, "Unknown simulator.")
        with store.db(True) as db:
            return {"receipt": mock.receive(db, idempotency_key, payload)}

    @app.get("/api/inbox")
    def inbox():
        with store.db() as db:
            return [
                dict(dict(r), payload=json.loads(r["payload"]))
                for r in db.execute("SELECT * FROM inbox ORDER BY rowid DESC")
            ]

    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "web", html=True))
    return app


app = create_app()
