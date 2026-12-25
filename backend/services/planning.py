"""Modules 2 and 3: forward-looking cells (market x category x day x slot) and their evaluation."""
from functools import lru_cache

import pandas as pd

from . import config as C
from . import data, economics
from .engine import expected_fulfilled, jobs_per_slot

SLOT_DAY_PROB = {s: p * 6 / 7 for s, p in C.SLOT_WORK_PROB.items()}  # chance a new partner is rostered


def planning_dates() -> list[str]:
    start = pd.Timestamp(C.HISTORY_END) + pd.Timedelta(days=1)
    return [d.strftime("%Y-%m-%d") for d in pd.date_range(start, periods=C.PLANNING_DAYS)]


@lru_cache(maxsize=1)
def cells() -> tuple:
    """One record per market x category x day x slot for the planning week."""
    dates = planning_dates()
    fc = data.forecasts()
    fc = fc[fc.date.isin(dates)]
    av = data.availability()
    roster = av[av.date.isin(dates)].groupby(["date", "market", "category", "slot"]).size().to_dict()
    return tuple(dict(date=r.date, market=r.market, category=r.category, slot=r.slot, demand=float(r.forecast),
                      rostered=int(roster.get((r.date, r.market, r.category, r.slot), 0)))
                 for r in fc.itertuples())


@lru_cache(maxsize=1)
def rates() -> dict:
    """Cancellation rate, order value and incentive per job from the last 90 days of records."""
    bk = data.bookings()
    since = (pd.Timestamp(C.HISTORY_END) - pd.Timedelta(days=89)).strftime("%Y-%m-%d")
    recent = bk[bk.date >= since]
    done = recent[recent.status == "completed"]
    return dict(
        cancel=recent.assign(c=recent.status == "cancelled").groupby("market").c.mean().to_dict(),
        aov=done.groupby(["market", "category"]).order_value.mean().to_dict(),
        aov_cat=done.groupby("category").order_value.mean().to_dict(),
        incentive=done.groupby(["market", "category"]).incentive.mean().to_dict(),
    )


def evaluate(market: str, category: str, rows: list[dict], *, growth: float = 0.0, delta: float = 0.0,
             uplift: float = 0.0, extra_incentive: float = 0.0, partner_cost: float = 0.0) -> dict:
    """Expected week for one market x category.

    delta: change in partner headcount. uplift: proportional supply increase from incentives.
    """
    r = rates()
    cancel = r["cancel"].get(market, C.CANCEL_RATE)
    demand = fulfilled = capacity = present = 0.0
    for c in rows:
        lam = c["demand"] * (1 + growth)
        n = max(0.0, c["rostered"] + delta * SLOT_DAY_PROB[c["slot"]]) * (1 + uplift)
        demand += lam
        fulfilled += expected_fulfilled(lam * (1 - cancel), n, category)
        present += n * C.SHOW_UP
        capacity += n * C.SHOW_UP * jobs_per_slot(category)
    cancelled = demand * cancel
    aov = r["aov"].get((market, category), r["aov_cat"][category])
    incentive_per_job = r["incentive"].get((market, category), 0.0) + extra_incentive
    eco = economics.from_volumes(category, fulfilled, demand - fulfilled, fulfilled * aov,
                                 fulfilled * incentive_per_job, partner_cost)
    return dict(market=market, category=category, demand=demand, cancelled=cancelled, fulfilled=fulfilled,
                unfulfilled=max(0.0, demand - cancelled - fulfilled), capacity=capacity,
                job_minutes=fulfilled * C.CATEGORIES[category]["job"],
                available_minutes=present * C.SLOT_MINUTES, **eco)


def grouped_cells() -> dict:
    out: dict = {}
    for c in cells():
        out.setdefault((c["market"], c["category"]), []).append(c)
    return out


def summarise(results: list[dict]) -> dict:
    s = {k: sum(x[k] for x in results) for k in
         ["demand", "cancelled", "fulfilled", "unfulfilled", "capacity", "job_minutes", "available_minutes",
          *economics.LINES]}
    s["fulfilment_rate"] = s["fulfilled"] / s["demand"] if s["demand"] else None
    s["utilisation"] = s["job_minutes"] / s["available_minutes"] if s["available_minutes"] else None
    return s


@lru_cache(maxsize=1)
def baseline() -> tuple:
    return tuple(evaluate(m, c, rows) for (m, c), rows in grouped_cells().items())
