# Weather-Aware Truck Routing

A React + Django web application that evaluates candidate driving routes for commercial trucks against hourly wind, rain, snowfall, and load-weight risk thresholds, recommends the safest drivable route, and renders an interactive 48-hour weather risk heatmap along the corridor.

## Hosted App & Demo

- **Hosted URL:** _(Deploy via `render.yaml` on Render or Railway and add your live URL here)_
- **Demo Mode:** Set `WEATHER_PROVIDER=mock` to use a deterministic moving-storm generator when testing without external weather rate limits or for repeatable demos.

## Local Setup

```bash
git clone <repo-url> && cd truck-weather-router
cp backend/.env.example backend/.env      # add MAPBOX_SECRET_TOKEN & VITE_MAPBOX_PUBLIC_TOKEN
python -m venv backend/.venv
backend\.venv\Scripts\activate           # on macOS/Linux: source backend/.venv/bin/activate
pip install -r backend/requirements.txt
npm --prefix frontend install
python backend/manage.py runserver 8000  # terminal 1: Django API
npm --prefix frontend run dev            # terminal 2: Vite dev server (http://localhost:5173)
```

### Environment Variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `MAPBOX_SECRET_TOKEN` | Yes (live routing) | — | Server-side Mapbox Directions & Geocoding token (`sk.*`) |
| `VITE_MAPBOX_PUBLIC_TOKEN` | Optional | — | Browser Mapbox GL tiles token (`pk.*`); falls back to OSM raster tiles if unset |
| `WEATHER_PROVIDER` | No | `open_meteo` | `open_meteo` for live forecasts or `mock` for deterministic moving storm |
| `TRUCK_DURATION_FACTOR` | No | `1.10` | Multiplier applied to car routing durations to approximate loaded truck speeds |
| `DJANGO_SECRET_KEY` | Prod | dev key | Django cryptographic secret key |
| `DJANGO_DEBUG` | No | `false` | Enables Django debug mode when `true` |
| `ALLOWED_HOSTS` | Prod | `localhost,127.0.0.1` | Comma-separated allowed hostnames |

## Architecture & Request Pipeline

One click on **Analyze Routes** sends `POST /api/analyze` and executes the pipeline:

```text
POST /api/analyze
  │
  ├─► 1. Validate request (coordinates, UTC/offset departure time, load 1–140,000 lb)
  ├─► 2. Mapbox Directions API (up to 3 alternatives, GeoJSON + duration annotations)
  ├─► 3. Sample checkpoints every N miles along each route with truck-adjusted ETAs
  ├─► 4. Sample ~15 mi corridor + ±8 mi lateral heatmap points (capped at 150)
  ├─► 5. Snap to 0.1° grid, check 30-min LocMemCache, fetch Open-Meteo in parallel batches of 50
  ├─► 6. Classify wind, rain, snow + apply load-weight floors per checkpoint
  ├─► 7. Compute half-segment owned miles per risk level and distance-weighted avg risk
  ├─► 8. Rank routes and generate plain-language recommendation reason
  ├─► 9. Build 48-hour numeric risk arrays per heatmap point (no extra API calls)
  └─► 10. Return single JSON payload; React/Mapbox GL renders routes, popups, and slider
```

## Assumptions & Domain Rules

- **Checkpoint interval rule:** Auto-selected by route distance (`< 100 mi`: 10 mi, `100–500 mi`: 25 mi, `> 500 mi`: 50 mi) with a dropdown override (`10`, `25`, `50` mi). Very long routes raise the interval automatically to cap checkpoints at 120 per route.
- **Boundary convention:** Lower bounds are inclusive and upper bounds are exclusive (`25 <= wind < 35` is Moderate), except the top of Severe for rain (`<= 1.00 in/hr`) and snow (`<= 3.0 in/hr`) because No Travel is defined as strictly greater (`> 1.00`, `> 3.0`).
- **Wind variable:** Uses 10-meter sustained wind speed (`wind_speed_10m`) in mph.
- **Load rules (floor only, never lowers risk):**
  - Wind `>= 55 mph`: **No Travel** for any load.
  - Wind `45–55 mph` and load `> 30,000 lb`: **No Travel**.
  - Wind `35–45 mph` and load `> 40,000 lb`: at least **Severe**.
- **Truck duration factor:** Route segment durations are multiplied by `TRUCK_DURATION_FACTOR` (`1.10` default) because Mapbox driving durations reflect passenger cars.
- **0.1° weather grid:** Coordinates snap to `0.1°` (~7 miles) for caching and Open-Meteo batching, matching coarse NWP model resolution and avoiding duplicate calls.

## Route Ranking

Routes are sorted ascending by:

```python
(round(no_travel_miles), round(severe_miles), round(high_miles), round(avg_risk, 2), duration_min)
```

**Why No Travel miles come first:** A route with impassable/illegal conditions (`No Travel`) must lose to any drivable route regardless of travel time. Rounding mile counts to the nearest integer prevents sub-mile noise from overriding later tie-breakers. If every route contains No Travel miles, the app still returns the least-hazardous winner with a clear warning suggesting a delayed departure.

## Testing

### Backend (`pytest`)

```bash
backend\.venv\Scripts\pytest.exe -v
```

Tests cover:
- All risk classification boundaries and load-rule floors (`test_risk.py`)
- Haversine scaling, linear interpolation, and truck ETA sampling (`test_geometry_sampling.py`)
- Half-segment owned miles, tie-breaking chain, and all-No-Travel warnings (`test_metrics_recommend.py`)
- Mapbox & Open-Meteo providers with `requests-mock`, caching, and 429 retries (`test_providers.py`)
- Full `/api/analyze` JSON contract, validation errors, and edge cases (`test_analyze_api.py`)

### Mock Weather Mode

When `WEATHER_PROVIDER=mock`, `MockWeatherProvider` generates a deterministic moving storm cell drifting eastward across hours `0..167` without external weather calls, ensuring the recommendation logic and 48-hour heatmap slider demonstrate clear risk differences and storm movement.

### Frontend (`vitest`)

```bash
npm --prefix frontend run test
```

## Production Build (Single-Service Deploy)

```bash
pip install -r backend/requirements.txt
npm --prefix frontend ci && npm --prefix frontend run build
python backend/manage.py collectstatic --noinput
gunicorn --chdir backend config.wsgi:application
```

WhiteNoise serves the compiled `frontend/dist` bundle alongside Django's `/api/` endpoints (see `render.yaml` and `Procfile`).

## Known Limitations

- **No commercial truck restrictions:** Mapbox `driving` profile does not enforce bridge heights, axle weights, hazmat restrictions, or truck-prohibited roads.
- **No Hours of Service (HOS):** ETAs use continuous driving time × `1.10` without mandatory FMCSA rest breaks.
- **Forecast horizon:** Open-Meteo hourly forecasts cover 7 days; checkpoints beyond the window are flagged `available: false` ("Forecast unavailable").
- **Free-tier rate limits:** Open-Meteo free tier is non-commercial and rate-limited (mitigated by 0.1° grid snapping, 50-point batching, and a 150-point heatmap cap).
- **In-memory cache:** Uses Django `LocMemCache` for single-process simplicity; swap to Redis (`django-redis`) for multi-worker horizontal scaling.
