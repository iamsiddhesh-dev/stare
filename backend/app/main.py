"""The HTTP API (docs/api.md).

uv run uvicorn backend.app.main:app --port 8000
"""

import json
import logging
import secrets
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j.exceptions import DriverError, Neo4jError
from starlette.exceptions import HTTPException

from backend.app import ROOT, packs, settings
from backend.app.engine import Engine
from backend.app.errors import ApiFailure
from backend.app.models import AnalyzeRequest, MatterPatch, NewMatter, NewNote, VerifyRequest
from backend.app.seed import seed
from backend.app.store import Store
from core.embed import train_labels
from core.retrievers.rag import train_facts

log = logging.getLogger("stare")
BENCHMARK = ROOT / "backend" / "app" / "data" / "benchmark.json"


def failure(error: ApiFailure) -> JSONResponse:
    return JSONResponse(error.body(), status_code=error.status)


def create_app(
    config: settings.Settings | None = None,
    engine: Engine | None = None,
    store: Store | None = None,
    warm: bool = True,
) -> FastAPI:
    config = config or settings.load()
    engine = engine or Engine(config)
    state: dict[str, Store] = {} if store is None else {"store": store}

    opening = threading.Lock()

    def db() -> Store:
        """Opened on first use: seeding reads the law's dates, which needs the graph."""
        with opening:
            if "store" not in state:
                opened = Store(config.state_dir / "stare.db")
                if opened.is_empty():
                    seed(opened)
                state["store"] = opened
            return state["store"]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
        if warm:
            engine.start_warming()
        yield

    app = FastAPI(title="Stare", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def errors(request: Request, call_next):
        # Inside the CORS middleware, so the web app can read every error.
        try:
            return await call_next(request)
        except ApiFailure as error:
            return failure(error)
        except (DriverError, Neo4jError):
            log.exception("graph query failed")
            return failure(ApiFailure("engine_unavailable", "The graph did not answer."))
        except Exception:
            log.exception("request failed")
            return failure(ApiFailure("unknown", "Something went wrong."))

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.cors_origins),
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["content-type"],
    )

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError):
        first = error.errors()[0]
        where = ".".join(str(p) for p in first["loc"][1:]) or "body"
        return failure(ApiFailure("bad_request", f"{where}: {first['msg']}"))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        code = "not_found" if error.status_code == 404 else "bad_request"
        body = ApiFailure(code, str(error.detail)).body()
        return JSONResponse(body, status_code=error.status_code)

    # ----- analysis -----

    @app.get("/health")
    def health():
        return engine.health()

    @app.post("/analyze")
    def analyze(request: AnalyzeRequest):
        if request.pack != "echr":
            raise ApiFailure(
                "pack_unavailable",
                "The India preview pack maps section numbers by date; it does not analyse "
                "facts yet. See Law packs.",
            )
        response = engine.analyze(request.facts, request.date.isoformat(), request.mode)
        response = {"run_id": f"run_{secrets.token_hex(4)}", "matter_id": None, **response}
        db().save_run(response)
        return response

    @app.get("/analyses/{run_id}")
    def analysis(run_id: str):
        return db().run(run_id)

    @app.post("/audit/{run_id}/verify")
    def verify(run_id: str, request: VerifyRequest):
        return db().verify(
            run_id, request.provision_id, request.decision, request.reason, request.by
        )

    @app.get("/cases/{number}")
    def case(number: int):
        labels = train_labels()
        if not 0 <= number < len(labels):
            raise ApiFailure("not_found", "No past case has this number.")
        return {
            "id": f"case:{number}",
            "number": number,
            "facts": train_facts(number),
            "alleged": labels[number]["labels_b"],
            "violated": labels[number]["labels_a"],
            "source": "LexGLUE ECtHR training split (CC BY 4.0)",
        }

    # ----- matters -----

    @app.get("/matters")
    def matters():
        return db().matters()

    @app.post("/matters")
    def create_matter(request: NewMatter):
        return db().create_matter(**request.model_dump(mode="json"))

    @app.get("/matters/{matter_id}")
    def matter(matter_id: str):
        return db().matter(matter_id)

    @app.patch("/matters/{matter_id}")
    def update_matter(matter_id: str, request: MatterPatch):
        return db().update_matter(matter_id, request.model_dump(mode="json", exclude_unset=True))

    @app.post("/matters/{matter_id}/notes")
    def add_note(matter_id: str, request: NewNote):
        return db().add_note(matter_id, request.by, request.text)

    @app.get("/matters/{matter_id}/law-watch")
    def law_watch(matter_id: str):
        return db().law_watch(matter_id)

    # ----- static -----

    @app.get("/benchmark")
    def benchmark():
        return json.loads(BENCHMARK.read_text(encoding="utf-8"))

    @app.get("/packs/in-bns")
    def india():
        return packs.india_pack()

    return app


app = create_app()
