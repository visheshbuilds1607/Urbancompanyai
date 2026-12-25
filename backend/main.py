"""UrbanOps AI API. Run locally:  uvicorn main:app --reload --port 8000"""
import os
import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from services import config as C
from services import copilot, intelligence, overview, planning, simulator

app = FastAPI(title="UrbanOps AI API", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)

# Only needed if the browser calls this API from another origin
origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])

DATE = r"^\d{4}-\d{2}-\d{2}$"


def check(market: str | None = None, category: str | None = None):
    if market and market not in C.MARKETS:
        raise HTTPException(422, "Unknown micro-market")
    if category and category not in C.CATEGORIES:
        raise HTTPException(422, "Unknown category")


@app.get("/api/health")
def health():
    return dict(status="ok", llm_configured=bool(os.getenv("ANTHROPIC_API_KEY")))


@app.get("/api/meta")
def meta():
    return dict(markets=list(C.MARKETS), categories=list(C.CATEGORIES), history_start=C.HISTORY_START,
                history_end=C.HISTORY_END, planning_dates=planning.planning_dates(),
                categories_config=C.CATEGORIES, sim=C.SIM, platform_fee=C.PLATFORM_FEE, gateway_pct=C.GATEWAY_PCT,
                support_cost=C.SUPPORT_COST, lost_booking_cost=C.LOST_BOOKING_COST)


@app.get("/api/overview")
def get_overview(start: str | None = Query(None, pattern=DATE), end: str | None = Query(None, pattern=DATE),
                 market: str | None = None, category: str | None = None):
    check(market, category)
    return overview.overview(start, end, market, category)


@app.get("/api/intelligence")
def get_intelligence(category: str | None = None):
    check(category=category)
    return intelligence.intelligence(category)


class Move(BaseModel):
    from_market: str
    category: str | None = None
    count: int = Field(ge=0, le=20)


class Scenario(BaseModel):
    market: str
    partners_delta: int = Field(0, ge=-20, le=30)
    category: str | None = None
    demand_growth: float = Field(0, ge=-0.5, le=1.0)
    growth_scope: Literal["market", "city"] = "market"
    incentive_per_job: float = Field(0, ge=0, le=300)
    moves: list[Move] = Field(default_factory=list, max_length=5)
    partner_weekly_cost: float | None = Field(None, ge=0, le=20000)
    incentive_elasticity: float | None = Field(None, ge=0, le=0.2)


@app.post("/api/simulate")
def post_simulate(s: Scenario):
    check(s.market, s.category)
    for m in s.moves:
        check(m.from_market, m.category)
    return simulator.simulate(**s.model_dump())


@app.get("/api/optimise")
def get_optimise(objective: Literal["contribution", "fulfilled"] = "contribution",
                 new_partners: int = Query(10, ge=0, le=30)):
    return simulator.optimise(objective, new_partners)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[Message] = Field(default_factory=list, max_length=20)


_hits: dict = defaultdict(deque)  # best-effort limit per serverless instance; also set a spend cap on the API key


@app.post("/api/copilot")
def post_copilot(body: Ask, request: Request):
    who = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
    hits, now = _hits[who], time.time()
    while hits and now - hits[0] > 60:
        hits.popleft()
    if len(hits) >= 12:
        raise HTTPException(429, "Too many questions. Please wait a minute.")
    hits.append(now)
    return copilot.ask(body.question, [m.model_dump() for m in body.history])
