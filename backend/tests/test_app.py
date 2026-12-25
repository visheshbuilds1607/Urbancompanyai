import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import _hits, app  # noqa: E402
from services import config as C, data, engine, planning, rules, simulator  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    _hits.clear()


def test_data_is_internally_consistent():
    b, a, p = data.bookings(), data.availability(), data.partners()
    done = b[b.status == "completed"]
    assert b.booking_id.is_unique and set(b.status) == {"completed", "cancelled", "unfulfilled"}
    assert b[b.status != "completed"][["partner_payout", "job_minutes", "incentive"]].sum().sum() == 0
    joined = done.merge(p, on="partner_id", suffixes=("", "_p"))
    assert (joined.market == joined.market_p).all() and (joined.category == joined.skill).all()
    worked = done.groupby(["date", "partner_id", "slot"]).job_minutes.sum()
    rostered = a.set_index(["date", "partner_id", "slot"]).index
    assert worked.index.isin(rostered).all() and worked.max() <= C.SLOT_MINUTES
    assert 100 <= len(p) <= 150


def test_kpi_identities():
    o = client.get("/api/overview").json()
    k, daily = o["kpis"], o["daily"]
    assert k["total_bookings"] == sum(d["demand"] for d in daily)
    assert k["fulfilment_rate"] == pytest.approx(sum(d["completed"] for d in daily) / k["total_bookings"])
    assert k["contribution"] < k["revenue"] < k["gsv"]
    assert sum(c["bookings"] for c in o["categories"]) == k["total_bookings"]


def test_filters_change_results():
    all_ = client.get("/api/overview").json()["kpis"]
    one = client.get("/api/overview", params={"market": "Sector 56", "category": "Beauty"}).json()["kpis"]
    assert 0 < one["total_bookings"] < all_["total_bookings"]
    assert client.get("/api/overview", params={"market": "Nowhere"}).status_code == 422
    assert client.get("/api/overview", params={"start": "2026-11-30", "end": "2026-06-01"}).status_code == 200
    assert client.get("/api/overview", params={"start": "2030-01-01", "end": "2030-02-01"}).status_code == 200


def test_capacity_model_behaves():
    assert engine.expected_fulfilled(5, 0, "Beauty") == 0
    values = [engine.expected_fulfilled(8, n, "Beauty") for n in range(8)]
    assert values == sorted(values) and values[-1] <= 8
    gains = [b - a for a, b in zip(values[2:], values[3:])]
    assert gains == sorted(gains, reverse=True)  # diminishing returns once demand binds


def test_no_change_scenario_equals_baseline():
    r = simulator.simulate("Sector 56")
    assert r["scenario"]["city"] == pytest.approx(r["baseline"]["city"])


def test_levers_move_in_the_right_direction():
    more = simulator.simulate("Sector 56", partners_delta=5)
    b, s = more["baseline"]["market"], more["scenario"]["market"]
    assert sum(more["added"].values()) == 5
    assert s["fulfilment_rate"] > b["fulfilment_rate"] and s["utilisation"] < b["utilisation"]
    assert s["partner_cost"] == 5 * C.SIM["partner_weekly_cost"]
    grow = simulator.simulate("Sector 56", demand_growth=0.2)
    assert grow["scenario"]["market"]["fulfilment_rate"] < b["fulfilment_rate"]
    inc = simulator.simulate("Sector 56", incentive_per_job=100)
    assert inc["scenario"]["market"]["incentives"] > b["incentives"]
    total = sum(x["contribution_change"] for x in inc["bridge"])
    assert total == pytest.approx(inc["scenario"]["city"]["contribution"] - inc["baseline"]["city"]["contribution"])


def test_moves_conserve_and_respect_distance():
    r = simulator.simulate("Sector 56", moves=[{"from_market": "Sector 57", "category": None, "count": 2}])
    assert len(r["moved"]) == 2
    far = simulator.simulate("Sector 56", moves=[{"from_market": "Palam Vihar", "count": 1}])
    assert far["moved"] == [] and far["notes"]


def test_optimiser_only_accepts_gains():
    p = simulator.optimise("contribution", 10)
    assert all(m["contribution_gain"] > 0 for m in p["moves"] + p["hires"])


@pytest.mark.parametrize("question,intent", [
    ("Which micro-markets require immediate operational intervention?", "interventions"),
    ("Why is fulfilment low in Sector 56?", "market_diagnosis"),
    ("Which service categories have the largest supply-demand gap?", "category_gap"),
    ("What happens if demand increases by 20%?", "demand_shock"),
    ("Where should additional partners be allocated?", "allocation"),
    ("Which categories have the weakest contribution margins?", "margins"),
    ("What are the three most important operational recommendations for tomorrow?", "recommendations"),
    ("What happens if we increase available partners in Sector 56 by five?", "add_partners"),
    ("What happens if we add five partners in Sector 56?", "add_partners"),
    ("Tell me a joke", "help"),
])
def test_rule_copilot_routes(question, intent):
    assert rules.answer(question)[0] == intent
    r = client.post("/api/copilot", json={"question": question})
    assert r.status_code == 200 and r.json()["mode"] == "rules" and r.json()["answer"]


def test_llm_failure_falls_back(monkeypatch):
    import httpx
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    def boom(*a, **k):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", boom)
    r = client.post("/api/copilot", json={"question": "Why is fulfilment low in Sector 56?"}).json()
    assert r["mode"] == "rules" and r["notice"]


def test_llm_success_uses_context(monkeypatch):
    import httpx
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    seen = {}

    def fake(url, **kwargs):
        seen.update(kwargs["json"])
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "ok"}]})

    monkeypatch.setattr(httpx, "post", fake)
    r = client.post("/api/copilot", json={"question": "Where is the gap?"}).json()
    assert r == {"answer": "ok", "mode": "llm", "notice": None}
    assert "simulated_markets" in seen["messages"][-1]["content"]


def test_other_endpoints():
    for path in ("/api/health", "/api/meta", "/api/intelligence", "/api/optimise"):
        assert client.get(path).status_code == 200
