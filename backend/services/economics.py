"""Unit economics. GSV (what customers pay for the service) is never treated as platform revenue.

revenue = GSV x commission rate + platform fee per completed job
contribution = revenue - incentives - gateway - support - supplies - rework - lost-booking cost - added partner cost
"""
import pandas as pd

from . import config as C

LINES = ["gsv", "partner_payouts", "commission", "platform_fees", "revenue", "incentives", "gateway",
         "support", "supplies", "rework", "lost_booking_cost", "partner_cost", "contribution"]


def from_volumes(category: str, completed: float, lost: float, gsv: float, incentives: float,
                 partner_cost: float = 0.0) -> dict:
    c = C.CATEGORIES[category]
    commission = gsv * c["take"]
    fees = completed * C.PLATFORM_FEE
    revenue = commission + fees
    costs = dict(incentives=incentives, gateway=gsv * C.GATEWAY_PCT, support=completed * C.SUPPORT_COST,
                 supplies=completed * c["supplies"], rework=gsv * c["rework"],
                 lost_booking_cost=lost * C.LOST_BOOKING_COST, partner_cost=partner_cost)
    return dict(gsv=gsv, partner_payouts=gsv - commission, commission=commission, platform_fees=fees,
                revenue=revenue, **costs, contribution=revenue - sum(costs.values()))


def total(rows: list[dict]) -> dict:
    return {k: sum(r[k] for r in rows) for k in LINES}


def from_bookings(df: pd.DataFrame) -> dict:
    """Observed economics for a set of booking records."""
    rows = []
    for cat, g in df.groupby("category"):
        done = g[g.status == "completed"]
        rows.append(from_volumes(cat, len(done), len(g) - len(done), float(done.order_value.sum()),
                                 float(done.incentive.sum())))
    return total(rows) if rows else {k: 0.0 for k in LINES}
