"""Module 2: forecast demand vs rostered capacity for the next 7 days."""
from functools import lru_cache

from . import config as C
from . import data, planning
from .engine import expected_fulfilled
from .geo import nearby


def status_for(fulfilment: float, utilisation: float) -> str:
    s = C.STATUS
    if fulfilment < s["critical_below"]:
        return "Critical"
    if fulfilment < s["watch_below"]:
        return "Watch"
    if fulfilment >= s["surplus_fulfilment"] or (utilisation < s["surplus_utilisation"] and fulfilment >= 0.90):
        return "Surplus"
    return "Healthy"


def _row(label: dict, results: list[dict]) -> dict:
    s = planning.summarise(results)
    return dict(**label, demand=s["demand"], capacity=s["capacity"], fulfilled=s["fulfilled"],
                unfulfilled=s["unfulfilled"], cover=s["capacity"] / s["demand"] if s["demand"] else None,
                fulfilment_rate=s["fulfilment_rate"], utilisation=s["utilisation"],
                contribution=s["contribution"], status=status_for(s["fulfilment_rate"], s["utilisation"]))


def worst_slots(market: str, category: str | None = None) -> list[dict]:
    """Expected shortfall by time slot for one market."""
    cancel = planning.rates()["cancel"][market]
    out = {s: dict(slot=s, demand=0.0, shortfall=0.0) for s in C.SLOTS}
    for c in planning.cells():
        if c["market"] != market or (category and c["category"] != category):
            continue
        served = c["demand"] * (1 - cancel)
        out[c["slot"]]["demand"] += c["demand"]
        out[c["slot"]]["shortfall"] += max(0.0, served - expected_fulfilled(served, c["rostered"], c["category"]))
    return sorted(out.values(), key=lambda x: -x["shortfall"])


def _action(row: dict, cats: list[dict]) -> str:
    short = sorted((c for c in cats if c["market"] == row["market"]), key=lambda c: -c["unfulfilled"])[:2]
    names = " and ".join(c["category"] for c in short)
    if row["status"] in ("Critical", "Watch"):
        slot = worst_slots(row["market"])[0]["slot"].lower()
        donors = [m for m in nearby(row["market"])
                  if status_for(*_rates_for(m)) in ("Surplus", "Healthy")][:2]
        source = f"; check spare partners in {' / '.join(donors)}" if donors else "; recruit locally"
        return f"Add {names} supply, especially {slot}{source}."
    if row["status"] == "Surplus":
        return "Spare capacity: lend partners to nearby shortage markets or drive demand."
    return "No intervention needed; monitor."


@lru_cache(maxsize=64)
def _rates_for(market: str) -> tuple:
    s = planning.summarise([x for x in planning.baseline() if x["market"] == market])
    return s["fulfilment_rate"], s["utilisation"]


def validation() -> dict:
    """How well the capacity formula reproduces observed fulfilment over the last 28 backtest days."""
    fc = data.forecasts()
    days = sorted(fc[fc.actual.notna()].date.unique())[-28:]
    fc = fc[fc.date.isin(days)]
    av = data.availability()
    roster = av[av.date.isin(days)].groupby(["date", "market", "category", "slot"]).size().to_dict()
    cancel = planning.rates()["cancel"]
    # Use attendance as recorded: show-up is already reflected, so scale back to a rostered count
    predicted = sum(expected_fulfilled(r.forecast * (1 - cancel[r.market]),
                                       roster.get((r.date, r.market, r.category, r.slot), 0) / C.SHOW_UP, r.category)
                    for r in fc.itertuples())
    bk = data.bookings()
    bk = bk[bk.date.isin(days)]
    return dict(days=len(days), predicted_fulfilment=predicted / fc.forecast.sum(),
                observed_fulfilment=float((bk.status == "completed").mean()))


@lru_cache(maxsize=8)
def intelligence(category: str | None = None) -> dict:
    base = [x for x in planning.baseline() if not category or x["category"] == category]
    cells = [_row(dict(market=x["market"], category=x["category"]), [x]) for x in base]
    markets = [_row(dict(market=m), [x for x in base if x["market"] == m]) for m in C.MARKETS]
    cats = [_row(dict(category=c), [x for x in base if x["category"] == c])
            for c in C.CATEGORIES if not category or c == category]
    for row in markets:
        row["action"] = _action(row, cells)
        row["nearby"] = nearby(row["market"])

    fc = data.forecasts()
    if category:
        fc = fc[fc.category == category]
    series = fc.groupby("date")[["actual", "forecast", "baseline"]].sum(min_count=1).reset_index().tail(56 + C.HORIZON_DAYS)
    series = [{k: (None if v != v else v) for k, v in r.items()} for r in series.to_dict("records")]
    return dict(window=planning.planning_dates(), totals=planning.summarise(base), markets=markets,
                categories=cats, cells=cells, series=series, metrics=data.model_metrics(),
                validation=validation(), thresholds=C.STATUS)
