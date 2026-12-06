# Weather-Aware Truck Routing — Spotter AI Assessment

A full-stack **React (Material UI + Leaflet)** and **Django (DRF)** web application that helps truck drivers choose the safest route based on weather forecasts, load weight, and travel time.

## Key Features

- **3 Route Options**: Uses the OSRM Driving API to generate 3 drivable routes (with deterministic detour generation if fewer than 3 natural alternatives exist).
- **Checkpoint Weather Sampling**: Samples checkpoints every **10 / 25 / 50 miles** along each route polyline using Haversine interpolation and computes each checkpoint's exact truck **ETA** (`departure_time + travel_duration`).
- **Batched & Cached Weather**: Uses Open-Meteo's multi-coordinate hourly forecast API + Django in-memory caching so all checkpoints and the 48-hour corridor heatmap load in minimal requests.
- **Risk & Load Rules Engine** (`backend/routing/risk.py`):
  - **Wind**: `<25` Low, `25–34` Moderate, `35–44` High, `45–54` Severe, `≥55 mph` No Travel
  - **Rain**: `<0.10` Low, `0.10–0.25` Moderate, `0.25–0.50` High, `0.50–1.00` Severe, `>1.00 in/hr` No Travel
  - **Snow**: `<0.5` Low, `0.5–1.0` Moderate, `1.0–2.0` High, `2.0–3.0` Severe, `>3.0 in/hr` No Travel
  - **Load Weight Rules**:
    - `≥55 mph` → **No Travel** for any load
    - `45–54 mph` + `>30,000 lb` → **No Travel**
    - `35–44 mph` + `>40,000 lb` → **Severe**
- **Route Recommendation Ranking**:
  1. Fewest No Travel miles
  2. Fewest Severe miles
  3. Fewest High miles
  4. Lowest average risk
  5. Shortest travel time
- **Interactive Map & 0–48h Weather Heatmap**:
  - All 3 routes plotted on Leaflet with risk-colored checkpoints and detailed ETA/weather/rule popups.
  - Smooth client-side **0–48 hour corridor weather heatmap** with Play/Pause animation and instant slider scrubbing.

## Project Structure

```text
Spotter/
├── backend/
│   ├── config/             # Django settings & root URLs
│   ├── routing/
│   │   ├── risk.py         # Weather thresholds, load rules, route ranking
│   │   ├── services.py     # Geocoding, OSRM routing, checkpoint sampler, Open-Meteo batching
│   │   ├── views.py        # /api/health/, /api/geocode/, /api/analyze-routes/
│   │   └── tests.py        # Unit tests for risk rules, load rules, ranking, sampling
│   ├── Procfile
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── api.js          # Backend API client
    │   ├── constants.js    # Risk colors, demo presets, formatters
    │   ├── App.jsx         # MUI layout & state
    │   └── components/
    │       ├── RouteForm.jsx
    │       ├── RouteCards.jsx
    │       └── TripMap.jsx
    └── vite.config.js
```

## Local Setup

### 1. Backend (Django)
```bash
cd backend
python -m venv venv
# Windows: .\venv\Scripts\activate  |  Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
python manage.py test
python manage.py runserver
```

### 2. Frontend (React + Vite + MUI)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

## Deployment
- **Backend (Render / Railway)**: Root directory `backend`, build command `pip install -r requirements.txt`, start command `gunicorn config.wsgi --log-file -`.
- **Frontend (Vercel / Netlify)**: Root directory `frontend`, build command `npm run build`, output directory `dist`, environment variable `VITE_API_BASE_URL=https://<your-backend-url>/api`.
