# UrbanOps AI

Operations intelligence for a hyperlocal home-services marketplace: **how can it balance demand and partner supply, fulfil more orders, use partners better and keep unit economics healthy?**

> **Independent portfolio project.** All data is synthetic and all results are simulated. It is not affiliated with Urban Company and does not replicate its systems or figures.

![Overview](docs/screenshots/overview.png)

| Demand & Supply | Scenario Simulator | AI Copilot |
|---|---|---|
| ![Demand](docs/screenshots/demand-supply.png) | ![Simulator](docs/screenshots/simulator.png) | ![Copilot](docs/screenshots/copilot.png) |

## What it does
1. **Overview:** eight KPIs and six charts, filtered by date, micro-market and category.
2. **Demand & Supply:** 7-day demand forecast against rostered partners, a market × category heatmap, recommended actions and model accuracy.
3. **Scenario Simulator:** add partners, change demand, pay incentives or borrow partners from nearby markets, and see the effect on fulfilment and contribution. Includes a recommended allocation plan.
4. **AI Copilot:** answers questions from the app's own numbers. It works without an API key (rule-based).

See [business insights](docs/BUSINESS_INSIGHTS.md) and the [deployment guide](docs/DEPLOYMENT.md).

## Run it locally
Needs Python 3.12+ and Node.js 20+.

```bash
# Terminal 1: API
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn main:app --reload --port 8000

# Terminal 2: web app
cd frontend
npm install
npm run dev                        # open http://localhost:3000
```

Tests: `cd backend && pytest -q`. Type check and build: `cd frontend && npm run build`.

## Architecture
```
Browser ─ Next.js (frontend/) ── /api/* ──> FastAPI (backend/)
                                              ├─ data/*.csv.gz   synthetic, read-only
                                              ├─ services/       KPIs, capacity model, economics, copilot
                                              └─ (optional) LLM API
Offline: scripts/generate_data.py ──> scripts/train_forecast.py (scikit-learn)
```
The model is trained offline and its forecasts are committed as files, so the deployed API does not need scikit-learn and nothing is written at runtime.

To regenerate the data (fixed seed 42):
```bash
cd backend && python scripts/generate_data.py && python scripts/train_forecast.py
```

## Synthetic data
12 Gurugram micro-markets, 5 categories, 148 partners (one skill and one home market each), bookings from 1 June to 30 November 2026, three 4-hour slots a day. It includes weekday/weekend patterns, monthly seasonality, a pre-Diwali peak, market-level demand trends, weekly offs, unplanned leave and deliberately uneven partner supply. The app's "today" is 30 November 2026, so "tomorrow" means 1 December. Market coordinates are approximate.

## Metrics and formulas
| Metric | Definition |
|---|---|
| Valid bookings | Completed + cancelled + unfulfilled requests |
| Fulfilment rate | Completed / valid bookings |
| Cancellation rate | Cancelled / valid bookings |
| Partner utilisation | Job minutes on completed jobs / minutes partners were available (travel excluded) |
| Capacity (jobs) | Attending partner-slots × jobs that fit in a slot (job + travel time) |
| Gross service value (GSV) | Order value of completed bookings. **Not** platform revenue |
| Average order value | GSV / completed bookings |
| Commission | GSV × category commission rate (22–27%) |
| Partner payouts | GSV − commission |
| Revenue | Commission + ₹49 platform fee per completed job |
| Contribution margin | Revenue − incentives − gateway (2% of GSV) − ₹25 support per job − supplies − rework reserve − ₹20 per lost booking − added partner and move costs |

All rates live in `backend/services/config.py`.

## Forecasting
A Random Forest predicts requests per market, category, slot and day, relative to the historical weekday level. Every input is at least 14 days old. It is tested on nine rolling 14-day windows (August to November).

| Error | Model | Historical average |
|---|---|---|
| MAE, market × category × day | **2.44** | 2.61 |
| MAE, market × category × slot | **1.34** | 1.38 |
| Bias | **−0.1%** | −4.1% |
| City daily WAPE | 7.9% | **7.5%** |

The improvement is modest, and the baseline is slightly better on city totals. Small daily counts are mostly random noise. The model variant was chosen using these same test windows, so treat the gain as slightly optimistic.

## Capacity and simulation model
For each market, category, day and slot: demand served is Poisson(forecast × (1 − cancellation rate)); partners attending are Binomial(rostered, 95%); expected completed jobs = E[min(demand, capacity)]. More partners therefore give diminishing returns. Over the last 28 days the formula gives 78.2% fulfilment against 80.9% in the records. Both come from synthetic data with similar mechanics, so this is a consistency check, not real-world validation.

The allocation plan is greedy: take the best single partner move between markets within 8 km, repeat, then recruit where the gain is positive. It is a heuristic, not a proven optimum.

## Status thresholds
Critical: fulfilment below 80%. Watch: below 87%. Surplus: 93% or more, or 90% or more with utilisation under 45%.

## Environment variables
| Name | Where | Needed? | Purpose |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | backend | No | Enables the language-model copilot |
| `ANTHROPIC_MODEL` | backend | No | Defaults to `claude-haiku-5-5` |
| `BACKEND_URL` | frontend | Two-project setup only | Where Next.js forwards `/api/*` |
| `ALLOWED_ORIGINS` | backend | No | CORS, only for direct cross-origin calls |

## Limitations
- One skill and one home market per partner; no live dispatch or routing.
- The incentive response (+5% supply per ₹50) and partner cost (₹1,500 a week) are assumptions, not estimates from data.
- Scenarios are not saved. The copilot's rule mode matches keywords and can miss unusual phrasing.
- The copilot rate limit is per server instance. Set a spending limit on any API key.
