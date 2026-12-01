# QuakeFareRelief

**A humane-pricing simulation for post-earthquake travel: real earthquake data, real scraped ticket prices, and a transparent ML model that computes what a discount *should* look like — without ever touching a real fare.**

![Overview](docs/overview.png)

---

## The idea

After a disaster, some dynamic-pricing systems let ticket prices *rise* with demand. QuakeFareRelief does the opposite, as a simulation: it watches Turkey's live earthquake feed, and for tickets **leaving** an affected city, it computes an ML-derived "urgency score" and shows what a fair discount could look like — layered on top of real, live-scraped ticket prices.

> **This project never modifies a real ticket price.** It reads real data from two live sources (AFAD, obilet.com) and computes a hypothetical discount for display purposes only. No booking, no payment, no real transaction of any kind. Built as a portfolio project to demonstrate a full real-data pipeline (ingestion → ML → explainability → API → UI), not as a production pricing system.

---

## Features

- **Live earthquake feed** from AFAD (Turkey's official disaster agency), refreshed automatically every 10 minutes
- **Real ticket prices** for 5 routes (bus + flight) scraped live from obilet.com every hour — real providers, real TRY prices, no synthetic fallback data anywhere
- **ML-driven urgency score** (scikit-learn) mapped to a bounded 5–35% discount range
- **SHAP explainability** — every discount comes with a "why" breakdown by feature
- **Interactive map + dashboard** (React + Leaflet) with live route/fare comparison
- **A test panel** to inject a clearly-flagged demo earthquake and watch the whole pipeline react live, without waiting for a real one
- **One-command deploy** via Docker Compose

---

## Architecture

```
quake-fare-relief/
├── backend/
│   ├── app/
│   │   ├── ingestion/
│   │   │   ├── afad_client.py       # live AFAD earthquake feed
│   │   │   └── obilet_scraper.py    # real obilet.com fare scraper (httpx)
│   │   ├── ml/
│   │   │   ├── features.py          # feature engineering (distance, recency, ...)
│   │   │   ├── train_urgency_model.py
│   │   │   ├── validate_urgency_model.py  # external validation against USGS data
│   │   │   ├── urgency_model.pkl    # trained RandomForestRegressor
│   │   │   ├── urgency_model_metrics.json     # model card: training metrics
│   │   │   ├── urgency_model_validation.json  # model card: USGS validation results
│   │   │   └── discount_engine.py   # eligibility rules + ML score -> discount %
│   │   ├── api/routes.py            # all REST endpoints
│   │   ├── scheduler.py             # periodic AFAD/fare refresh (APScheduler)
│   │   ├── models.py / db.py        # SQLAlchemy models + SQLite session
│   │   └── routes_config.py         # the 5 fixed routes (earthquake zone -> Istanbul)
│   ├── tests/                       # pytest suite, 40 tests
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/              # EarthquakeMap, FareTable, DiscountPanel, TestPanel...
│   │   ├── api/client.ts            # typed fetch wrapper for the backend API
│   │   └── App.tsx                  # data fetching, polling, layout
│   └── Dockerfile
└── docker-compose.yml
```

---

## Where the data actually comes from

**Earthquakes — AFAD.** `backend/app/ingestion/afad_client.py` calls AFAD's live public feed (`servisnet.afad.gov.tr/apigateway/deprem/apiv2/event/filter`) directly. Every event is parsed into a typed record; a malformed row is skipped and logged, never fabricated. A network failure raises an error — the app never invents an earthquake.

**Ticket prices — obilet.com, scraped live.** `backend/app/ingestion/obilet_scraper.py` fetches a route's obilet.com page with a plain HTTP GET (`httpx`). The page is server-rendered: embedded in the raw HTML is obilet's own JSON data block (`ob = { ..., page: { model: { bottomTable: { data: [...] } } } }`) with real per-provider prices. The scraper locates and parses just that JSON fragment — no OCR, no screenshots read by a vision model, just structured data extraction from a real webpage, no headless browser needed. The 10 route/transport pages are fetched once an hour, sequentially over one connection with a 2-second pause between requests, to keep the load on the site light. If the site changes shape or is unreachable, the scraper raises an error and that route's price is simply omitted — never replaced with a guess.

**Test/demo earthquakes.** A `POST /debug/mock-earthquake` endpoint lets you inject a clearly-flagged (`is_test=true`) demo earthquake for a chosen route, so the discount pipeline can be exercised without waiting for a real M6+ event. It runs through the *exact same* eligibility and scoring logic as real data — the only difference is a flag that the UI uses to badge it (🧪) everywhere, on the map and in the discount panel. `DELETE /debug/mock-earthquakes` clears it. It is never mixed with, or presented as, real AFAD data.

---

## How the discount is computed

1. **Eligibility**: a route qualifies only if its origin province had a real (or test) earthquake of **M6.0+** within the last **72 hours**. Smaller earthquakes are still ingested and shown (map, live feed, per-city panels) — they just don't trigger a discount.
2. **Features**: magnitude, depth, epicenter-to-city distance (haversine), and recency.
3. **Urgency score**: a `RandomForestRegressor` (trained via `python -m app.ml.train_urgency_model`) maps those features to a 0–1 score. Since no real labeled "urgency" dataset exists, the model is trained against a domain-rule-derived synthetic *training target* — documented transparently in the training script. This never touches real earthquake or price data; it only teaches the model the shape of the relationship (bigger/closer/shallower/more recent → more urgent).
4. **Discount %**: the score is linearly mapped into a **5–35%** guardrailed range.
5. **Explainability**: SHAP's `TreeExplainer` breaks the score down per-feature, surfaced via `GET /discount/explain/{route_id}` and rendered as a bar chart in the UI.

### Is the model any good? Validation beyond R²

The training script's R² only shows that the model can imitate its own rule, because the test set comes from the same rule. Three things go further:

- **Model card.** Training writes `urgency_model_metrics.json`: R², MAE, feature importances, hyperparameters, data ranges and *rule fidelity*. That last one shows the model pulls extreme scores toward the mean: it under-scores the most urgent cases by 0.03–0.08.
- **Behavioural tests.** `tests/test_model_behavior.py` checks domain expectations that need no labels. A stronger, shallower, closer or more recent earthquake must never lower urgency (worst measured wiggle: 0.0006). Scores stay in 0–1 even far outside the training ranges. The known no-extrapolation limit above M7.5 is documented as a test.
- **External validation against USGS.** `python -m app.ml.validate_urgency_model` scores 283 real M5+ earthquakes in and around Turkey since 2000. It then compares the ranking with independent USGS data: ShakeMap shaking intensity (MMI) and PAGER impact alerts. Latest run:

| Compared with | Model (Spearman ρ) | Magnitude alone | Noise-free rule |
|---|---|---|---|
| USGS max shaking intensity (MMI), n=117 | **0.77** | 0.59 | 0.79 |
| USGS PAGER alert level, n=59 | **0.71** | 0.75 | — |

Accounting for depth makes the model agree with real shaking intensity much better than magnitude alone. Mean urgency also rises monotonically from green to yellow to orange to red PAGER alerts. The scale is compressed, though: red-alert disasters average a 26.4% discount vs 23.1% for green. That is the clearest argument for a monotonic gradient-boosting model next.

What this validation does **not** cover is the distance and recency weights. USGS describes events, not their impact on a specific city.

Both reports are served at `GET /model/info`.

---

## Live in action

![Discount demo](docs/discount-demo.png)
*A test earthquake triggering a live discount — real scraped prices, ML-computed discount %, SHAP explanation, all end to end.*

---

## Tech stack

| Layer | Tech |
|---|---|
| Backend | FastAPI, SQLAlchemy, SQLite, APScheduler |
| Scraping | httpx (server-rendered page, embedded JSON) |
| ML | scikit-learn (RandomForestRegressor), SHAP |
| Frontend | React, TypeScript, Vite, Tailwind CSS v4, Leaflet / react-leaflet |
| Tests | pytest, pytest-asyncio (40 tests, no live-network dependency) |
| Deploy | Docker, Docker Compose |

---

## Quick start (Docker Compose)

```bash
git clone https://github.com/ogulcanzorba/Quake-Fare-Relief.git
cd Quake-Fare-Relief
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend + interactive API docs: http://localhost:8000/docs

Earthquake and fare data start populating automatically on startup — no manual step needed.

---

## Manual local setup (without Docker)

**Backend:**
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows; macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend** (separate terminal):
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The trained ML model (`backend/app/ml/urgency_model.pkl`) is committed to the repo and deterministic; retrain it anytime with:
```bash
python -m app.ml.train_urgency_model
```

Both `backend/.env.example` and `frontend/.env.example` list the available configuration (refresh intervals, freshness windows, API base URL) — copy to `.env` to override the defaults, which work out of the box.

---

## API reference

| Endpoint | Description |
|---|---|
| `GET /earthquakes` | Recent earthquakes from the DB (filter by hours / min magnitude) |
| `POST /earthquakes/refresh` | Force an immediate pull from the live AFAD feed |
| `GET /routes` | The 5 configured routes (origin/destination, coordinates) |
| `GET /fares/{route_id}/{transport_type}` | Latest real scraped fares (`bus` or `flight`) |
| `GET /routes/{route_id}/discount` | Whether a route currently qualifies for a discount, and why |
| `GET /fares/{route_id}/{transport_type}/discounted` | Real fares with the computed discount applied |
| `GET /discount/explain/{route_id}` | SHAP feature-contribution breakdown |
| `GET /model/info` | Model card: training metrics and external USGS validation |
| `POST /debug/mock-earthquake` | Inject a flagged test earthquake (`{route_id, magnitude}`) |
| `DELETE /debug/mock-earthquakes` | Clear all test earthquakes |

Full interactive docs at `/docs` (Swagger UI) once the backend is running.

---

## Testing

```bash
cd backend
pytest -v
```

40 tests covering the AFAD client, the obilet.com scraper's fetching and HTML parsing (against fixture pages and a mocked HTTP transport, no live network needed), the fare repository, the discount engine's eligibility/guardrail logic, behavioural checks on the trained model, and full API integration tests (in-memory SQLite, no network).

---

## Data refresh cadence

| What | Interval | Configurable via |
|---|---|---|
| Earthquakes (AFAD) | 10 min | `AFAD_REFRESH_INTERVAL_MINUTES` |
| Fares (obilet.com) | 60 min | `FARE_REFRESH_INTERVAL_MINUTES` |
| Fare freshness window | 3 h (older data is hidden, not shown as current) | `FARE_FRESHNESS_HOURS` |
| Frontend polling | 15 s | `AUTO_REFRESH_MS` in `frontend/src/App.tsx` |

---

## Possible next steps

- Swap SQLite for Postgres in `docker-compose.yml` for concurrent-write robustness
- Expand beyond the 5 fixed earthquake-zone routes
- A Jupyter notebook walking through EDA + model training + SHAP visualization for the data-science portfolio angle

---

## Disclaimer

Educational/portfolio project. It does not book tickets, does not affect real prices, and is not affiliated with AFAD or obilet.com. All discount figures are a simulation layered on top of real, live-fetched data.
