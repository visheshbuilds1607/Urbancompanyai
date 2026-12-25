"""Module 4, part 2: optional LLM layer over the rule engine, with automatic fallback."""
import json
import logging
import os

import httpx

from . import config as C
from . import intelligence, overview, rules, simulator

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-haiku-5-5"

SYSTEM = """You are the operations copilot in UrbanOps AI, a portfolio demo of a home-services marketplace in Gurugram.
All data is synthetic. Answer only from the JSON context. If it does not contain the answer, say so plainly.
Label figures as observed (records), forecast (demand model) or simulated (capacity formula) and never mix them up.
Gross service value is not platform revenue. Quantify impact where the context allows, explain why, and be concise:
at most 200 words, short bullets allowed. Do not invent numbers or claim a link to any real company."""


def context(question: str) -> dict:
    intel = intelligence.intelligence()
    obs = overview.overview()
    keep = lambda rows, keys: [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k in keys}
                               for r in rows]
    fields = {"market", "category", "demand", "capacity", "unfulfilled", "fulfilment_rate", "utilisation",
              "contribution", "status", "action"}
    plan = simulator.optimise("contribution", 10)
    intent, computed = rules.answer(question)
    return dict(
        observed_last_28_days=obs["kpis"],
        planning_week=intel["window"],
        simulated_markets=keep(intel["markets"], fields),
        simulated_categories=keep(intel["categories"], fields),
        worst_market_category_cells=keep(sorted(intel["cells"], key=lambda r: -r["unfulfilled"])[:10], fields),
        recommended_moves=plan["moves"], recommended_hires=plan["hires"],
        forecast_model=intel["metrics"], assumptions=dict(SIM=C.SIM, status_thresholds=C.STATUS),
        computed_analysis_for_this_question=computed if intent != "help" else None,
    )


def ask(question: str, history: list[dict] | None = None) -> dict:
    key = os.getenv("ANTHROPIC_API_KEY")
    notice = None
    if key:
        try:
            messages = [{"role": m["role"], "content": m["content"]} for m in (history or [])[-6:]]
            while messages and messages[0]["role"] != "user":
                messages.pop(0)
            prompt = f"Context:\n{json.dumps(context(question), default=float)}\n\nQuestion: {question}"
            messages.append({"role": "user", "content": prompt})
            response = httpx.post(
                API_URL, timeout=45,
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                # Thinking tokens count toward max_tokens, so leave headroom
                json=dict(model=os.getenv("ANTHROPIC_MODEL", DEFAULT_MODEL), max_tokens=4000,
                          system=SYSTEM, messages=messages))
            response.raise_for_status()
            text = "".join(b.get("text", "") for b in response.json()["content"] if b.get("type") == "text").strip()
            if not text:
                raise ValueError("empty response")
            return dict(answer=text, mode="llm", notice=None)
        except Exception as exc:  # any API problem falls back to the rule engine
            logging.warning("LLM call failed: %s", type(exc).__name__)
            notice = "The AI service did not respond, so this answer comes from the rule-based engine."
    return dict(answer=rules.answer(question)[1], mode="rules", notice=notice)
