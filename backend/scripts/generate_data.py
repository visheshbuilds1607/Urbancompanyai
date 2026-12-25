"""Regenerate the synthetic dataset:  python scripts/generate_data.py  (then train_forecast.py)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import config as C  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"


def jobs_per_slot(cat: str) -> int:
    c = C.CATEGORIES[cat]
    return C.SLOT_MINUTES // (c["job"] + c["travel"])


PLANNED_LOAD = 0.5


def make_partners(rng, rates):
    """Allocate partners to market x category in proportion to need x the market's supply factor."""
    rows, pid = [], 1
    mean_slots = sum(C.SLOT_WORK_PROB.values()) / 3
    for m, (_, _, _, factor) in C.MARKETS.items():
        # Market headcount = requirement x supply factor, split across skills by largest remainder
        need = {cat: rates[(m, cat)] / (jobs_per_slot(cat) * 3 * mean_slots * (6 / 7) * C.SHOW_UP) / PLANNED_LOAD
                for cat in C.CATEGORIES}
        total = max(len(need), round(sum(need.values()) * factor))
        share = {cat: total * v / sum(need.values()) for cat, v in need.items()}
        count = {cat: max(1, int(v)) for cat, v in share.items()}
        while sum(count.values()) < total:
            count[max(share, key=lambda c: share[c] - count[c])] += 1
        for cat, n in count.items():
            first_off = int(rng.integers(0, 4))
            for k in range(n):
                slots = [s for s in C.SLOTS if rng.random() < C.SLOT_WORK_PROB[s]] or ["Evening"]
                rows.append(dict(partner_id=f"P{pid:03d}", market=m, skill=cat, shifts="|".join(slots),
                                 weekly_off=(first_off + k) % 4,   # staggered Mon-Thu, weekends worked
                                 rating=round(float(rng.uniform(4.2, 4.95)), 2)))
                pid += 1
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(C.SEED)
    DATA.mkdir(exist_ok=True)
    weights = {m: v[2] for m, v in C.MARKETS.items()}
    total_w = sum(weights.values())
    rates = {(m, cat): C.BASE_DAILY_DEMAND * weights[m] / total_w * c["share"] * rng.uniform(0.82, 1.18)
             for m in C.MARKETS for cat, c in C.CATEGORIES.items()}
    growth = {m: rng.uniform(-0.04, 0.14) for m in C.MARKETS}           # 6-month demand trend
    cancel = {m: C.CANCEL_RATE * rng.uniform(0.8, 1.25) for m in C.MARKETS}
    partners = make_partners(rng, rates)

    days = pd.date_range(C.HISTORY_START, C.HISTORY_END)
    all_days = pd.date_range(days[0], days[-1] + pd.Timedelta(days=C.HORIZON_DAYS))

    # Availability: history = actual attendance; future = planned roster (weekly offs only)
    avail = []
    for i, d in enumerate(all_days):
        for p in partners.itertuples():
            if d.dayofweek == p.weekly_off:
                continue
            if d <= days[-1] and rng.random() < C.UNPLANNED_LEAVE:
                continue
            for s in p.shifts.split("|"):
                avail.append((d.date().isoformat(), p.partner_id, p.market, p.skill, s))
    avail = pd.DataFrame(avail, columns=["date", "partner_id", "market", "category", "slot"])
    roster = {k: list(v) for k, v in avail.groupby(["date", "market", "category", "slot"])["partner_id"]}

    bookings, bid = [], 1
    for i, d in enumerate(days):
        ds, weekend = d.date().isoformat(), d.dayofweek >= 5
        festive = d.month in (10, 11)
        for m in C.MARKETS:
            trend = 1 + growth[m] * (i / len(days) - 0.5)
            for cat, c in C.CATEGORIES.items():
                wk = c["weekend"] if weekend else (7 - 2 * c["weekend"]) / 5
                wk *= {4: 1.08, 1: 0.94}.get(d.dayofweek, 1.0)
                payday = 1.08 if d.day <= 5 else 1.0
                diwali = 1.35 if cat in ("Cleaning", "Beauty") and pd.Timestamp("2026-10-28") <= d <= pd.Timestamp("2026-11-07") else 1.0
                day_rate = rates[(m, cat)] * trend * wk * C.MONTH_SEASON[cat][d.month] * payday * diwali
                for s in C.SLOTS:
                    share = C.SLOT_DEMAND_SHARE[s]
                    if weekend:
                        share *= {"Morning": 1.1, "Afternoon": 1.0, "Evening": 0.9}[s]
                    n = rng.poisson(day_rate * share)
                    team = roster.get((ds, m, cat, s), [])
                    queue = [p for p in team for _ in range(jobs_per_slot(cat))]
                    rng.shuffle(queue)
                    for _ in range(n):
                        value = int(round(c["price"] * rng.lognormal(0, 0.22) / 10) * 10)
                        pid, incentive, payout = "", 0, 0
                        if rng.random() < cancel[m]:
                            status = "cancelled"
                        elif queue:
                            status, pid = "completed", queue.pop()
                            payout = round(value * (1 - c["take"]), 2)
                            if weekend and s == "Evening":
                                incentive += C.PEAK_BONUS
                            if festive and C.MARKETS[m][3] < 0.8:
                                incentive += C.FESTIVE_BONUS
                        else:
                            status = "unfulfilled"
                        bookings.append((f"B{bid:06d}", ds, s, m, cat, status, pid, value,
                                         c["job"] if status == "completed" else 0, payout, incentive))
                        bid += 1
    bookings = pd.DataFrame(bookings, columns=["booking_id", "date", "slot", "market", "category", "status",
                                               "partner_id", "order_value", "job_minutes", "partner_payout", "incentive"])
    partners.to_csv(DATA / "partners.csv", index=False)
    avail.to_csv(DATA / "availability.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    bookings.to_csv(DATA / "bookings.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    print(f"partners={len(partners)} bookings={len(bookings)} availability={len(avail)}")
    print(bookings.status.value_counts(normalize=True).round(3).to_dict())


if __name__ == "__main__":
    main()
