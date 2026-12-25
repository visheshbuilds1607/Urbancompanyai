"""Module 1: observed KPIs and chart series."""
import pandas as pd

from . import config as C
from . import data, economics
from .engine import jobs_per_slot


def _filter(df, start, end, market, category):
    mask = (df.date >= start) & (df.date <= end)
    if market:
        mask &= df.market == market
    if category:
        mask &= df.category == category
    return df[mask]


def _ratio(a, b):
    return float(a) / float(b) if b else None


def kpis(b, a, f):
    done = b[b.status == "completed"]
    eco = economics.from_bookings(b)
    capacity = sum(len(g) * jobs_per_slot(cat) for cat, g in a.groupby("category"))
    return dict(
        total_bookings=int(len(b)),
        forecast_demand=float(f.forecast.sum()) if len(f) else None,
        capacity_jobs=int(capacity),
        fulfilment_rate=_ratio(len(done), len(b)),
        cancellation_rate=_ratio((b.status == "cancelled").sum(), len(b)),
        utilisation=_ratio(done.job_minutes.sum(), len(a) * C.SLOT_MINUTES),
        aov=_ratio(done.order_value.sum(), len(done)),
        gsv=eco["gsv"], revenue=eco["revenue"], contribution=eco["contribution"],
        contribution_pct_revenue=_ratio(eco["contribution"], eco["revenue"]),
    )


def _daily(b, a, f, start, end):
    dates = pd.date_range(start, end).strftime("%Y-%m-%d")
    status = b.groupby(["date", "status"]).size().unstack(fill_value=0).reindex(dates, fill_value=0)
    for col in ("completed", "cancelled", "unfulfilled"):
        if col not in status:
            status[col] = 0
    cap = (a.groupby(["date", "category"]).size() *
           a.groupby(["date", "category"]).size().index.get_level_values(1).map(jobs_per_slot))
    cap = cap.groupby(level=0).sum().reindex(dates, fill_value=0)
    slots = a.groupby("date").size().reindex(dates, fill_value=0)
    minutes = b.groupby("date").job_minutes.sum().reindex(dates, fill_value=0)
    fc = f.groupby("date").forecast.sum()
    rows = []
    for d in dates:
        demand = int(status.loc[d, ["completed", "cancelled", "unfulfilled"]].sum())
        rows.append(dict(
            date=d, completed=int(status.loc[d, "completed"]), cancelled=int(status.loc[d, "cancelled"]),
            unfulfilled=int(status.loc[d, "unfulfilled"]), demand=demand, capacity=int(cap[d]),
            forecast=round(float(fc[d]), 1) if d in fc.index else None,
            utilisation=_ratio(minutes[d], slots[d] * C.SLOT_MINUTES)))
    return rows


def overview(start=None, end=None, market=None, category=None):
    end = min(end or C.HISTORY_END, C.HISTORY_END)
    start = max(start or (pd.Timestamp(end) - pd.Timedelta(days=27)).strftime("%Y-%m-%d"), C.HISTORY_START)
    if start > end:
        start = end
    bk, av, fc = data.bookings(), data.availability(), data.forecasts()
    b, a, f = (_filter(x, start, end, market, category) for x in (bk, av, fc))

    # Previous period of equal length, for KPI deltas
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
    p_end = (pd.Timestamp(start) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    p_start = (pd.Timestamp(start) - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    previous = None
    if p_start >= C.HISTORY_START:
        previous = kpis(*(_filter(x, p_start, p_end, market, category) for x in (bk, av, fc)))

    categories = []
    for cat, g in b.groupby("category"):
        eco = economics.from_bookings(g)
        done = int((g.status == "completed").sum())
        categories.append(dict(category=cat, bookings=int(len(g)), fulfilment_rate=_ratio(done, len(g)),
                               revenue=eco["revenue"], contribution=eco["contribution"],
                               contribution_per_job=_ratio(eco["contribution"], done),
                               contribution_pct_revenue=_ratio(eco["contribution"], eco["revenue"])))

    # Market table ignores the market filter so markets can always be compared
    mb, ma = (_filter(x, start, end, None, category) for x in (bk, av))
    markets = []
    for m in C.MARKETS:
        g, s = mb[mb.market == m], ma[ma.market == m]
        k = kpis(g, s, fc.iloc[0:0])
        markets.append(dict(market=m, bookings=k["total_bookings"], fulfilment_rate=k["fulfilment_rate"],
                            cancellation_rate=k["cancellation_rate"], utilisation=k["utilisation"],
                            contribution=k["contribution"]))

    forecast_days = int(f.date.nunique())
    return dict(filters=dict(start=start, end=end, market=market, category=category),
                kpis=kpis(b, a, f), previous=previous, forecast_days=forecast_days, days=days,
                daily=_daily(b, a, f, start, end), categories=categories, markets=markets)
