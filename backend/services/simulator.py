"""Module 3: scenario simulator and greedy partner allocation (planning week)."""
from functools import lru_cache

from . import config as C
from . import data, planning
from .geo import nearby

KEEP = C.SIM["moved_partner_efficiency"]


@lru_cache(maxsize=1)
def headcount() -> dict:
    return data.partners().groupby(["market", "skill"]).size().to_dict()


def _value(result: dict, objective: str) -> float:
    return result["contribution"] if objective == "contribution" else result["fulfilled"]


class _State:
    """Partner changes per market x category on top of the current roster."""

    def __init__(self, growth_by_market: dict, uplift_by_market: dict, incentive_by_market: dict):
        self.cells = planning.grouped_cells()
        self.delta = {k: 0.0 for k in self.cells}     # effective headcount change
        self.cost = {k: 0.0 for k in self.cells}
        self.growth, self.uplift, self.incentive = growth_by_market, uplift_by_market, incentive_by_market

    def eval(self, key, extra_delta=0.0):
        m, c = key
        return planning.evaluate(m, c, self.cells[key], growth=self.growth.get(m, 0.0),
                                 delta=self.delta[key] + extra_delta, uplift=self.uplift.get(m, 0.0),
                                 extra_incentive=self.incentive.get(m, 0.0), partner_cost=self.cost[key])

    def all(self):
        return [self.eval(k) for k in self.cells]


def _snapshot(results, market):
    return dict(city=planning.summarise(results),
                market=planning.summarise([r for r in results if r["market"] == market]))


def simulate(market: str, partners_delta: int = 0, category: str | None = None, demand_growth: float = 0.0,
             growth_scope: str = "market", incentive_per_job: float = 0.0, moves: list | None = None,
             partner_weekly_cost: float | None = None, incentive_elasticity: float | None = None) -> dict:
    cost = C.SIM["partner_weekly_cost"] if partner_weekly_cost is None else partner_weekly_cost
    elasticity = C.SIM["incentive_uplift_per_50"] if incentive_elasticity is None else incentive_elasticity
    cats = [category] if category else list(C.CATEGORIES)
    growth = {m: demand_growth for m in (C.MARKETS if growth_scope == "city" else [market])}
    uplift = min(C.SIM["incentive_uplift_cap"], elasticity * incentive_per_job / 50)
    notes, added, moved = [], {}, []

    state = _State({}, {}, {})
    steps = [("Baseline", _snapshot(state.all(), market))]

    def record(label):
        steps.append((label, _snapshot(state.all(), market)))

    if demand_growth:
        state.growth = growth
        record("Demand change")

    if partners_delta:
        sign = 1 if partners_delta > 0 else -1
        current = {c: headcount().get((market, c), 0) for c in cats}
        for _ in range(abs(partners_delta)):
            options = [c for c in cats if sign > 0 or current[c] > 0]
            if not options:
                notes.append("No more partners to remove in this selection.")
                break
            best = max(options, key=lambda c: _value(state.eval((market, c), sign), "contribution")
                       - _value(state.eval((market, c)), "contribution"))
            state.delta[(market, best)] += sign
            current[best] += sign
            if sign > 0:
                state.cost[(market, best)] += cost
            added[best] = added.get(best, 0) + sign
        record("Partner headcount")

    for move in moves or []:
        source, count = move["from_market"], int(move["count"])
        if source == market or count <= 0:
            continue
        if source not in nearby(market):
            notes.append(f"{source} is more than {C.NEARBY_KM:.0f} km from {market}; move ignored.")
            continue
        options = [move["category"]] if move.get("category") else list(C.CATEGORIES)
        done = 0
        for _ in range(count):
            free = [c for c in options if headcount().get((source, c), 0) + state.delta[(source, c)] >= 1]
            if not free:
                notes.append(f"{source} has no further partners to lend in this category.")
                break

            def gain(c):
                return (state.eval((market, c), KEEP)["contribution"] - state.eval((market, c))["contribution"]
                        + state.eval((source, c), -1)["contribution"] - state.eval((source, c))["contribution"])

            best = max(free, key=gain)
            state.delta[(source, best)] -= 1
            state.delta[(market, best)] += KEEP
            state.cost[(market, best)] += C.SIM["move_weekly_allowance"]
            moved.append(dict(from_market=source, category=best))
            done += 1
        if done:
            record(f"Move from {source}")

    if incentive_per_job:
        state.uplift, state.incentive = {market: uplift}, {market: incentive_per_job}
        record("Incentive")

    base, final = steps[0][1], steps[-1][1]
    bridge = [dict(step=label, contribution_change=snap["city"]["contribution"] - steps[i][1]["city"]["contribution"],
                   fulfilled_change=snap["city"]["fulfilled"] - steps[i][1]["city"]["fulfilled"])
              for i, (label, snap) in enumerate(steps[1:])]

    final_results = state.all()
    base_results = [r for r in planning.baseline() if r["market"] == market]
    by_category = []
    for c in C.CATEGORIES:
        b = next(r for r in base_results if r["category"] == c)
        s = next(r for r in final_results if r["market"] == market and r["category"] == c)
        by_category.append(dict(category=c, partners=headcount().get((market, c), 0), partner_change=state.delta[(market, c)],
                                baseline_fulfilment=b["fulfilled"] / b["demand"], scenario_fulfilment=s["fulfilled"] / s["demand"],
                                baseline_contribution=b["contribution"], scenario_contribution=s["contribution"]))

    return dict(market=market, window=planning.planning_dates(), baseline=base, scenario=final, bridge=bridge,
                by_category=by_category, added=added, moved=moved, supply_uplift=uplift, notes=notes,
                curve=partner_curve(market, category, demand_growth, cost),
                nearby=nearby(market),
                assumptions=dict(partner_weekly_cost=cost, incentive_elasticity=elasticity,
                                 incentive_cap=C.SIM["incentive_uplift_cap"], moved_efficiency=KEEP,
                                 move_allowance=C.SIM["move_weekly_allowance"]))


def partner_curve(market: str, category: str | None, demand_growth: float, cost: float, up_to: int = 12) -> list[dict]:
    """Market fulfilment and contribution as partners are added one at a time (best category first)."""
    cats = [category] if category else list(C.CATEGORIES)
    state = _State({market: demand_growth}, {}, {})
    keys = [(market, c) for c in C.CATEGORIES]
    out = []
    for n in range(up_to + 1):
        s = planning.summarise([state.eval(k) for k in keys])
        out.append(dict(added=n, fulfilment_rate=s["fulfilment_rate"], utilisation=s["utilisation"],
                        contribution=s["contribution"]))
        best = max(cats, key=lambda c: state.eval((market, c), 1)["contribution"] - state.eval((market, c))["contribution"])
        state.delta[(market, best)] += 1
        state.cost[(market, best)] += cost
    return out


@lru_cache(maxsize=32)
def optimise(objective: str = "contribution", new_partners: int = 10, max_moves: int = 10) -> dict:
    """Greedy allocation: first rebalance existing partners between nearby markets, then hire."""
    base = planning.summarise(list(planning.baseline()))

    state = _State({}, {}, {})
    current = {k: state.eval(k) for k in state.cells}
    moves = []
    for _ in range(max_moves):
        gain_at = {k: state.eval(k, KEEP) for k in state.cells}
        loss_at = {k: state.eval(k, -1) for k in state.cells}
        best = None
        for (m, c) in state.cells:
            if headcount().get((m, c), 0) + state.delta[(m, c)] < 2:   # keep at least one partner at source
                continue
            for dest in nearby(m):
                key = (dest, c)
                gain = _value(gain_at[key], objective) - _value(current[key], objective)
                gain += _value(loss_at[(m, c)], objective) - _value(current[(m, c)], objective)
                if objective == "contribution":
                    gain -= C.SIM["move_weekly_allowance"]
                if gain > 0 and (best is None or gain > best[0]):
                    best = (gain, (m, c), key)
        if not best:
            break
        _, src, dst = best
        before = current[src]["contribution"] + current[dst]["contribution"], current[src]["fulfilled"] + current[dst]["fulfilled"]
        state.delta[src] -= 1
        state.delta[dst] += KEEP
        state.cost[dst] += C.SIM["move_weekly_allowance"]
        current[src], current[dst] = state.eval(src), state.eval(dst)
        moves.append(dict(category=src[1], from_market=src[0], to_market=dst[0],
                          contribution_gain=current[src]["contribution"] + current[dst]["contribution"] - before[0],
                          fulfilled_gain=current[src]["fulfilled"] + current[dst]["fulfilled"] - before[1]))
    after_moves = planning.summarise(list(current.values()))

    hires = []
    for _ in range(new_partners):
        best = None
        for key in state.cells:
            trial = state.eval(key, 1)
            gain = _value(trial, objective) - _value(current[key], objective)
            net = trial["contribution"] - current[key]["contribution"] - C.SIM["partner_weekly_cost"]
            if objective == "contribution":
                gain = net
            if gain > 0 and (best is None or gain > best[0]):
                best = (gain, key, net, trial["fulfilled"] - current[key]["fulfilled"])
        if not best:
            break
        _, key, net, jobs = best
        state.delta[key] += 1
        state.cost[key] += C.SIM["partner_weekly_cost"]
        current[key] = state.eval(key)
        hires.append(dict(market=key[0], category=key[1], contribution_gain=net, fulfilled_gain=jobs))

    return dict(objective=objective, baseline=base, after_moves=after_moves,
                after_hires=planning.summarise(list(current.values())), moves=moves, hires=hires)
