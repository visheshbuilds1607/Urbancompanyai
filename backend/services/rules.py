"""Module 4, part 1: deterministic answers computed from the app's own numbers.

Used on its own when no API key is set, and as grounded facts for the LLM when one is.
Tags: [Observed] = records, [Forecast] = demand model, [Simulated] = capacity formula.
"""
import re

from . import config as C
from . import intelligence, overview, planning, simulator

CATEGORY_WORDS = {"Cleaning": ["clean"], "Beauty": ["beauty", "salon"], "Plumbing": ["plumb"],
                  "Electrical": ["electric"], "Appliance Repair": ["appliance", "ac repair", "ac servic"]}


def pct(x):
    return f"{x * 100:.1f}%"


def rs(x):
    return f"-₹{abs(x):,.0f}" if x < 0 else f"₹{x:,.0f}"


def find_markets(q: str) -> list[str]:
    text = re.sub(r"[-_]", " ", q.lower())
    return [m for m in C.MARKETS if re.search(rf"\b{re.escape(m.lower())}\b", text)]


def find_category(q: str):
    for cat, words in CATEGORY_WORDS.items():
        if any(w in q.lower() for w in words):
            return cat
    return None


def week() -> str:
    d = planning.planning_dates()
    return f"{d[0]} to {d[-1]}"


def interventions() -> str:
    rows = sorted(intelligence.intelligence()["markets"], key=lambda r: r["fulfilment_rate"])
    bad = [r for r in rows if r["status"] == "Critical"]
    if not bad:
        return "No micro-market is in the Critical band for the planning week."
    lines = [f"**{len(bad)} micro-markets need intervention** (fulfilment below {pct(C.STATUS['critical_below'])}, {week()}):"]
    for r in bad:
        lines.append(f"- **{r['market']}**: [Simulated] fulfilment {pct(r['fulfilment_rate'])}, about "
                     f"{r['unfulfilled']:.0f} unfulfilled requests on [Forecast] demand of {r['demand']:.0f}. {r['action']}")
    return "\n".join(lines)


def why_low(market: str) -> str:
    intel = intelligence.intelligence()
    row = next(r for r in intel["markets"] if r["market"] == market)
    city = intel["totals"]["fulfilment_rate"]
    observed = next(m for m in overview.overview()["markets"] if m["market"] == market)
    cats = sorted((c for c in intel["cells"] if c["market"] == market), key=lambda c: -c["unfulfilled"])[:3]
    slots = intelligence.worst_slots(market)
    side = "below" if row["fulfilment_rate"] < city else "above"
    lines = [
        f"**{market}** is {side} the city average: [Simulated] {pct(row['fulfilment_rate'])} vs {pct(city)} next week; "
        f"[Observed] {pct(observed['fulfilment_rate'])} over the last 28 days (cancellations {pct(observed['cancellation_rate'])}).",
        "Where the unfulfilled demand sits:",
        *[f"- {c['category']}: ~{c['unfulfilled']:.0f} requests unfulfilled, fulfilment {pct(c['fulfilment_rate'])}" for c in cats],
        "By time slot: " + ", ".join(f"{s['slot']} ~{s['shortfall']:.0f}" for s in slots) + ".",
        f"Partner utilisation is {pct(row['utilisation'])}. Weekly job capacity is {row['capacity']:.0f} against demand of "
        f"{row['demand']:.0f}, but capacity only counts if the skill and time slot match the request. Small teams "
        "(one or two partners per skill) leave gaps on weekly-off days.",
        f"**Action:** {row['action']}",
    ]
    return "\n".join(lines)


def category_gap() -> str:
    rows = sorted(intelligence.intelligence()["categories"], key=lambda r: -r["unfulfilled"])
    lines = [f"**Supply-demand gap by category** ([Simulated], {week()}):"]
    lines += [f"- **{r['category']}**: ~{r['unfulfilled']:.0f} unfulfilled of {r['demand']:.0f} forecast requests "
              f"(fulfilment {pct(r['fulfilment_rate'])})" for r in rows]
    return "\n".join(lines)


def margins() -> str:
    rows = planning.baseline()
    out = []
    for cat in C.CATEGORIES:
        s = planning.summarise([r for r in rows if r["category"] == cat])
        out.append((cat, s["contribution"] / s["fulfilled"], s["contribution"] / s["revenue"], s["contribution"]))
    out.sort(key=lambda x: x[1])
    lines = [f"**Contribution margin by category, weakest first** ([Simulated], {week()}):"]
    lines += [f"- **{c}**: {rs(per)} per job, {pct(share)} of revenue, {rs(tot)} for the week" for c, per, share, tot in out]
    lines.append("Low-priced services leave few rupees per job to cover the cost of another partner. Test a visit fee, job bundling "
                 "or higher commission before adding partners in the weakest categories.")
    return "\n".join(lines)


def demand_shock(change: float) -> str:
    base = planning.summarise(list(planning.baseline()))
    results = [planning.evaluate(m, c, rows, growth=change) for (m, c), rows in planning.grouped_cells().items()]
    new = planning.summarise(results)
    worst = sorted(((m, planning.summarise([r for r in results if r["market"] == m])) for m in C.MARKETS),
                   key=lambda x: x[1]["fulfilment_rate"])[:3]
    return "\n".join([
        f"**If city-wide demand changes by {change * 100:+.0f}%** ([Simulated], same roster, {week()}):",
        f"- Requests: {base['demand']:.0f} → {new['demand']:.0f}; completed: {base['fulfilled']:.0f} → {new['fulfilled']:.0f}",
        f"- Fulfilment: {pct(base['fulfilment_rate'])} → {pct(new['fulfilment_rate'])}",
        f"- Utilisation: {pct(base['utilisation'])} → {pct(new['utilisation'])}",
        f"- Contribution: {rs(base['contribution'])} → {rs(new['contribution'])}",
        "Most exposed: " + ", ".join(f"{m} ({pct(s['fulfilment_rate'])})" for m, s in worst) + ".",
    ])


def market_demand(market: str, change: float) -> str:
    r = simulator.simulate(market, demand_growth=change)
    b, s = r["baseline"]["market"], r["scenario"]["market"]
    return "\n".join([
        f"**If demand in {market} changes by {change * 100:+.0f}%** ([Simulated], same roster, {week()}):",
        f"- Requests: {b['demand']:.0f} → {s['demand']:.0f}; completed: {b['fulfilled']:.0f} → {s['fulfilled']:.0f}",
        f"- Fulfilment: {pct(b['fulfilment_rate'])} → {pct(s['fulfilment_rate'])}",
        f"- Utilisation: {pct(b['utilisation'])} → {pct(s['utilisation'])}",
        f"- Contribution: {rs(b['contribution'])} → {rs(s['contribution'])}",
    ])


def add_partners(market: str, n: int, category: str | None) -> str:
    r = simulator.simulate(market, partners_delta=n, category=category)
    b, s = r["baseline"]["market"], r["scenario"]["market"]
    mix = ", ".join(f"{v:+d} {k}" for k, v in r["added"].items()) or "no change"
    return "\n".join([
        f"**{n:+d} partners in {market}** ([Simulated], {week()}; skill mix: {mix}):",
        f"- Fulfilment: {pct(b['fulfilment_rate'])} → {pct(s['fulfilment_rate'])}",
        f"- Completed jobs: {b['fulfilled']:.0f} → {s['fulfilled']:.0f}",
        f"- Utilisation: {pct(b['utilisation'])} → {pct(s['utilisation'])}",
        f"- Weekly contribution after partner cost of {rs(r['assumptions']['partner_weekly_cost'])} each: "
        f"{rs(b['contribution'])} → {rs(s['contribution'])}",
    ])


def allocation(n: int = 10) -> str:
    p = simulator.optimise("contribution", n)
    lines = [f"**Recommended allocation** ([Simulated], {week()}, optimised for contribution)."]
    if p["moves"]:
        lines.append("Move existing partners first:")
        lines += [f"- 1 {m['category']} partner: {m['from_market']} → {m['to_market']} "
                  f"({rs(m['contribution_gain'])}/week)" for m in p["moves"]]
    if p["hires"]:
        lines.append(f"Then recruit (only where the gain exceeds the cost; up to {n}):")
        lines += [f"- 1 {h['category']} partner in {h['market']} ({rs(h['contribution_gain'])}/week net)" for h in p["hires"]]
    b, a = p["baseline"], p["after_hires"]
    lines.append(f"Combined: fulfilment {pct(b['fulfilment_rate'])} → {pct(a['fulfilment_rate'])}, "
                 f"contribution {rs(b['contribution'])} → {rs(a['contribution'])} per week.")
    return "\n".join(lines)


def top_recommendations() -> str:
    intel = intelligence.intelligence()
    tomorrow = planning.planning_dates()[0]
    cells = [c for c in planning.cells() if c["date"] == tomorrow]
    cancel = planning.rates()["cancel"]
    from .engine import expected_fulfilled
    short = sorted(((max(0.0, c["demand"] * (1 - cancel[c["market"]]) -
                         expected_fulfilled(c["demand"] * (1 - cancel[c["market"]]), c["rostered"], c["category"])), c)
                    for c in cells), key=lambda x: -x[0])[:3]
    plan = simulator.optimise("contribution", 10)
    worst = min(intel["markets"], key=lambda r: r["fulfilment_rate"])
    lines = [f"**Top 3 priorities for {tomorrow}** (first forecast day):",
             "1. **Cover the biggest slot gaps** by calling in off-roster partners: " +
             "; ".join(f"{c['market']} {c['category']} {c['slot'].lower()} (~{g:.1f} jobs short)" for g, c in short) + "."]
    if plan["moves"]:
        m = plan["moves"][0]
        lines.append(f"2. **Rebalance supply:** move one {m['category']} partner from {m['from_market']} to "
                     f"{m['to_market']} (~{rs(m['contribution_gain'])} extra contribution per week).")
    else:
        lines.append("2. **Hold allocation:** no partner move currently pays for its travel allowance.")
    lines.append(f"3. **Start a recovery plan in {worst['market']}** ([Simulated] weekly fulfilment "
                 f"{pct(worst['fulfilment_rate'])}). {worst['action']}")
    return "\n".join(lines)


HELP = ("I can answer from this app's data about: which micro-markets need intervention, why fulfilment is low in a "
        "named market, category supply-demand gaps, contribution margins, demand changes (\"what if demand rises 20%\"), "
        "adding partners to a market, where to allocate partners, and priorities for tomorrow.")


def answer(question: str) -> tuple[str, str]:
    """Return (intent, answer). Keyword routing, checked from most to least specific."""
    q = question.lower()
    markets, category = find_markets(q), find_category(q)
    percent = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", q)
    count = re.search(r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\b(?=[^.?]{0,25}partner|[^.?]{0,25}professional)", q)
    words = "one two three four five six seven eight nine ten".split()
    if not count and re.search(r"partner|professional", q):  # "increase partners in X by five"
        count = re.search(rf"\bby (\d{{1,2}}|{'|'.join(words)})\b(?!\s*(?:%|percent))", q)

    if "demand" in q and percent:
        sign = -1 if re.search(r"drop|fall|decreas|declin|reduc|lower", q) else 1
        change = sign * min(float(percent.group(1)), 100 if sign > 0 else 50) / 100
        return "demand_shock", market_demand(markets[0], change) if markets else demand_shock(change)
    if markets and count and re.search(r"add|increas|more|extra|remov|reduc|fewer|hire|recruit", q):
        n = int(count.group(1)) if count.group(1).isdigit() else words.index(count.group(1)) + 1
        sign = -1 if re.search(r"remov|reduc|fewer|lose", q) else 1
        return "add_partners", add_partners(markets[0], sign * min(n, 30), category)
    if re.search(r"tomorrow|recommend|priorit|action plan", q):
        return "recommendations", top_recommendations()
    if re.search(r"allocat|where should|rebalanc|hire|recruit|additional partner", q):
        return "allocation", allocation(int(count.group(1)) if count and count.group(1).isdigit() else 10)
    if re.search(r"margin|contribution|profit|unit econom", q):
        return "margins", margins()
    if markets:
        return "market_diagnosis", "\n\n".join(why_low(m) for m in markets[:2])
    if re.search(r"categor|service|gap", q):
        return "category_gap", category_gap()
    if re.search(r"intervention|attention|which (micro.?)?market|undersuppl|shortage|critical", q):
        return "interventions", interventions()
    return "help", HELP
