"""Anonymous demonstration capability. The only data source is a pinned aggregate release."""

import csv
import io
import json
import logging
from collections import deque
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field, JsonValue
from starlette.middleware.base import RequestResponseEndpoint

from intelligence.agents.schema import Strict
from intelligence.core.domain import Workflow
from intelligence.executive.contracts import (
    Answer,
    Catalog,
    Cell,
    Cohort,
    Query,
    Scope,
    Source,
)
from intelligence.executive.reporting import markdown
from intelligence.executive.service import Session
from intelligence.finance.forecast import scenarios
from intelligence.finance.model import Scenario
from intelligence.governance.desk import Desk

from .snapshot import DIGEST, Graph, Group, Snapshot, prepare

router = APIRouter(prefix="/api/v1")
log = logging.getLogger("demo")
window: deque[float] = deque()


@lru_cache(maxsize=1)
def data() -> Snapshot:
    return prepare()


class Replay(Desk):
    def __init__(self, correlation: str):
        self.correlation = correlation

    def clock(self) -> datetime:
        c = data().catalog
        return c.sources[c.rows["governance"][0].source].as_of

    def read(self, key: UUID, provider: str, model: str) -> tuple[str, Catalog]:
        if (provider, model) != ("mock", "ops-sim-v1"):
            raise PermissionError
        return DIGEST, data().catalog

    def finish(
        self,
        key: UUID,
        state: str,
        intent: str,
        tools: tuple[str, ...],
        status: str,
        latency: int,
        tokens: int | None,
        requests: int,
    ) -> None:
        if state != DIGEST:
            raise PermissionError
        log.info(
            "demo %s %s %s %s %s %s ms %s tokens",
            self.correlation,
            key,
            intent,
            tools,
            status,
            latency,
            tokens,
        )


class Turn(Strict):
    query: Query
    previous: Scope | None = None
    turn: int = Field(0, ge=0, le=3)


class Cited(Answer):
    references: list[str]


@router.post("/questions")
def question(body: Turn, request: Request) -> Cited:
    a = ask(body, request)
    return Cited.model_validate(
        a.model_dump() | {"references": [c.ref for c in a.claims]}
    )


def ask(body: Turn, request: Request) -> Answer:
    return Session(
        Replay(request.state.correlation), previous=body.previous if body.turn else None
    ).ask(body.query)


@router.get("/overview")
def overview() -> Snapshot:
    return data()


@router.get("/agents")
def agents(cohort: Cohort) -> dict[str, Group]:
    return data().samples[cohort].groups


@router.get("/agents/{role}")
def profile(role: Workflow, cohort: Cohort) -> Group:
    return agents(cohort)[role]


@router.get("/workflows")
def workflows(cohort: Cohort) -> list[Graph]:
    return data().samples[cohort].graphs


@router.get("/performance")
def performance(cohort: Cohort) -> tuple[Cell, ...]:
    return data().catalog.rows[cohort]


@router.get("/governance")
def governance() -> tuple[Cell, ...]:
    return data().catalog.rows["governance"]


@router.get("/health")
def telemetry() -> dict[str, JsonValue]:
    return data().telemetry


@router.get("/evidence")
def evidence() -> dict[str, Source]:
    return data().catalog.sources


type Amount = Annotated[
    Decimal, Field(ge=0, le=100000000, decimal_places=4, max_digits=12)
]
type Rate = Annotated[Decimal, Field(ge=0, le=1, decimal_places=4)]


class Inputs(Strict):
    volume: Amount = Decimal(2000)
    eligibility: Rate = Decimal(".8")
    adoption: Rate = Decimal(".7")
    success: Rate = Decimal(".95")
    hourly: Amount = Decimal(36)
    manual_minutes: Amount = Decimal(18)
    oversight: Amount = Decimal(1)
    inference: Amount = Decimal(".12")
    infrastructure: Amount = Decimal(500)
    development: Amount = Decimal(30000)
    discount: Rate = Decimal(".1")
    realization: Rate = Decimal(".75")


class Simulation(Strict):
    inputs: Inputs
    results: dict[str, JsonValue]


@lru_cache(maxsize=32)
def calculate(inputs: Inputs) -> Simulation:
    cfg = Scenario()
    raw = inputs.model_dump()
    raw["fixed"] = cfg.fixed.model_dump() | {
        "infrastructure": raw.pop("infrastructure")
    }
    raw["investment"] = cfg.investment.model_dump() | {
        "development": raw.pop("development")
    }
    return Simulation(
        inputs=inputs,
        results=json.loads(
            json.dumps(scenarios(Scenario.model_validate(raw)), default=str)
        ),
    )


@router.post("/scenarios")
def simulate(inputs: Inputs) -> Simulation:
    return calculate(inputs)


@router.get("/finance")
def finance(cohort: Cohort) -> list[Cell]:
    return [c for c in performance(cohort) if c.tool == "finance"]


class Export(Strict):
    format: Literal["csv", "json", "md"]
    report: Literal[
        "briefing",
        "agent",
        "performance",
        "finance",
        "governance",
        "risk",
        "comparison",
        "workflows",
        "health",
    ]
    cohort: Cohort
    agent: Workflow | None = None
    inputs: Inputs | None = None
    against: Cohort | None = None


def flatten(obj: object, key: str = "") -> list[tuple[str, str]]:
    if isinstance(obj, list):
        return flatten(dict(enumerate(obj)), key)
    if isinstance(obj, dict):
        return [
            pair for k, v in obj.items() for pair in flatten(v, f"{key}.{k}".strip("."))
        ]
    return [(key, "unavailable" if obj is None else str(obj))]


@router.post("/exports")
def export(body: Export, request: Request) -> Response:
    kind = body.report
    scope = Scope(cohort=body.cohort, agent=body.agent, against=body.against)
    q = Query(
        question={
            "comparison": "compare configurations",
            "risk": "operational risks",
            "finance": "agent cost-effectiveness",
        }.get(kind, "executive summary"),
        scope=scope,
        briefing="agent"
        if kind == "agent"
        else "governance"
        if kind == "governance"
        else None,
    )
    a = ask(Turn(query=q), request)
    payload: dict[str, object] = {
        "disclosure": "Frozen synthetic demo. No live or realized outcomes.",
        "snapshot": DIGEST,
        "report": kind,
        "scope": scope.model_dump(),
        "as_of": telemetry()["as_of"],
    }
    if kind == "comparison":
        payload["comparison"] = data().comparison
    if kind == "finance":
        payload["scenario"] = calculate(body.inputs or Inputs()).model_dump(mode="json")
    if kind == "health":
        payload["telemetry"] = telemetry()
    if kind == "workflows":
        payload["workflows"] = [g.model_dump() for g in workflows(body.cohort)]
    if kind in ("performance", "agent"):
        payload["profiles"] = {
            k: g.model_dump()
            for k, g in agents(body.cohort).items()
            if not body.agent or k == body.agent
        }
    headers = {"Content-Disposition": f'attachment; filename="{kind}.{body.format}"'}
    if body.format == "md":
        return Response(
            markdown(a)
            + "\n## Scope and supporting measures\n\n"
            + "\n".join(f"- {k} — {v}" for k, v in flatten(payload)),
            headers=headers,
            media_type="text/markdown",
        )
    payload["answer"] = a.model_dump(mode="json")
    if body.format == "json":
        return JSONResponse(payload, headers=headers)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["field", "value"])
    for k, v in flatten(payload):
        writer.writerow(
            [
                k,
                "'" + v
                if v.startswith(("=", "+", "@", "-"))
                and not v.replace("-", "", 1).replace(".", "", 1).isdigit()
                else v,
            ]
        )
    return Response(output.getvalue(), headers=headers, media_type="text/csv")


def error(status: int) -> JSONResponse:
    return JSONResponse(
        {
            "error": "Request rejected" if status < 500 else "Snapshot unavailable",
            "status": status,
        },
        status_code=status,
    )


async def invalid(request: Request, exc: Exception) -> Response:
    return error(422)


async def boundary(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    request.state.correlation = str(uuid4())
    origin = request.headers.get("origin")
    cohort_route = request.url.path.split("/")[3:4] in (
        ["agents"],
        ["workflows"],
        ["performance"],
        ["finance"],
    )
    try:
        while window and window[0] < monotonic() - 60:
            window.popleft()
        if len(window) >= 180:
            response: Response = error(429)
        elif (
            len(request.headers.getlist("origin")) > 1
            or (origin is not None and origin != str(request.base_url).rstrip("/"))
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            response = error(403)
        elif (
            request.method == "POST"
            and (
                request.headers.get("content-type", "").split(";")[0]
                != "application/json"
                or not 0 < int(request.headers.get("content-length", "0")) <= 4096
                or "transfer-encoding" in request.headers
            )
            or request.method == "POST"
            and len(await request.body()) > 4096
        ):
            response = error(413)
        elif (
            (request.query_params and not cohort_route)
            or len(request.query_params.multi_items()) > 1
            or set(request.query_params) - {"cohort"}
        ):
            response = error(422)
        else:
            window.append(monotonic())
            response = await call_next(request)
    except (
        PermissionError,
        OSError,
        ValueError,
        KeyError,
        ArithmeticError,
        RuntimeError,
    ):
        response = error(503)
    response.headers.update(
        {
            "X-Correlation-ID": request.state.correlation,
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
        }
    )
    return response


def install(app: FastAPI) -> None:
    app.include_router(router)
    app.add_exception_handler(RequestValidationError, invalid)
    app.middleware("http")(boundary)
