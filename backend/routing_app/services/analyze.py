from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from routing_app.domain.metrics import compute_route_summary
from routing_app.domain.models import (
    Checkpoint,
    LatLng,
    RouteResult,
    WeatherSnapshot,
)
from routing_app.domain.recommend import recommend
from routing_app.domain.risk import Risk, assess
from routing_app.domain.sampling import build_checkpoints
from routing_app.providers.base import (
    ProviderError,
    RoutingProvider,
    WeatherProvider,
    snap_coord,
)

from .heatmap import (
    build_heatmap_payload,
    find_closest_weather,
    sample_corridor_points,
)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def analyze_trip(
    *,
    origin: LatLng,
    destination: LatLng,
    departure_time: datetime,
    load_lbs: float,
    interval_miles: float | None,
    routing_provider: RoutingProvider,
    weather_provider: WeatherProvider,
    truck_duration_factor: float = 1.10,
) -> dict[str, Any]:
    """Run the full weather-aware routing analysis pipeline."""
    departure_utc = departure_time.astimezone(timezone.utc)
    raw_routes = routing_provider.get_routes(origin, destination)
    if not raw_routes:
        raise ProviderError(
            "no_route_found",
            "No routes found between origin and destination.",
            status_code=404,
        )

    # Generate checkpoints per route
    raw_checkpoints: list[tuple[Any, list[Checkpoint], float]] = []
    for raw_route in raw_routes:
        cps, used_interval = build_checkpoints(
            raw_route,
            departure_time=departure_utc,
            interval_miles=interval_miles,
            truck_duration_factor=truck_duration_factor,
        )
        raw_checkpoints.append((raw_route, cps, used_interval))

    # Sample heatmap corridor points and fetch all weather in one batched call
    corridor_points = sample_corridor_points(raw_routes)
    all_weather_points: list[LatLng] = [
        LatLng(cp.lat, cp.lng)
        for _, cps, _ in raw_checkpoints
        for cp in cps
    ] + [LatLng(pt.lat, pt.lng) for pt in corridor_points]

    weather_series = weather_provider.get_series(
        all_weather_points, start_time=departure_utc
    )

    # Assess weather risk at each checkpoint and compute route summaries
    route_results: list[RouteResult] = []
    for raw_route, cps, _ in raw_checkpoints:
        assessed_cps: list[Checkpoint] = []
        for cp in cps:
            series = weather_series.get(snap_coord(cp.lat, cp.lng))
            hw = find_closest_weather(series, cp.eta)
            if hw is None:
                snapshot = WeatherSnapshot(
                    wind_mph=None,
                    rain_in_hr=None,
                    snow_in_hr=None,
                    forecast_hour=None,
                    available=False,
                )
                assessed_cps.append(
                    Checkpoint(
                        index=cp.index,
                        mile=cp.mile,
                        lat=cp.lat,
                        lng=cp.lng,
                        eta=cp.eta,
                        weather=snapshot,
                        assessment=None,
                    )
                )
            else:
                snapshot = WeatherSnapshot(
                    wind_mph=round(hw.wind_mph, 1),
                    rain_in_hr=round(hw.rain_in_hr, 2),
                    snow_in_hr=round(hw.snow_in_hr, 2),
                    forecast_hour=hw.forecast_hour,
                    available=True,
                )
                assessment = assess(
                    hw.wind_mph, hw.rain_in_hr, hw.snow_in_hr, load_lbs
                )
                assessed_cps.append(
                    Checkpoint(
                        index=cp.index,
                        mile=cp.mile,
                        lat=cp.lat,
                        lng=cp.lng,
                        eta=cp.eta,
                        weather=snapshot,
                        assessment=assessment,
                    )
                )

        summary = compute_route_summary(assessed_cps)
        truck_duration_min = round(raw_route.duration_min * truck_duration_factor)
        route_eta = (
            assessed_cps[-1].eta
            if assessed_cps
            else departure_utc + timedelta(minutes=truck_duration_min)
        )
        route_results.append(
            RouteResult(
                id=raw_route.id,
                label=raw_route.label,
                distance_miles=round(raw_route.distance_miles, 1),
                duration_min=truck_duration_min,
                eta=route_eta,
                coordinates=raw_route.coordinates,
                summary=summary,
                checkpoints=assessed_cps,
            )
        )

    recommended_id, recommendation_reason = recommend(route_results)
    heatmap_payload = build_heatmap_payload(
        corridor_points,
        weather_series,
        start_time=departure_utc,
        load_lbs=load_lbs,
    )

    primary_interval = raw_checkpoints[0][2]

    return {
        "meta": {
            "interval_miles": int(primary_interval)
            if primary_interval.is_integer()
            else primary_interval,
            "weather_source": weather_provider.source_name,
            "generated_at": _format_utc(datetime.now(timezone.utc)),
            "route_count": len(route_results),
            "fewer_than_3_routes": len(route_results) < 3,
        },
        "recommended_route_id": recommended_id,
        "recommendation_reason": recommendation_reason,
        "routes": [_serialize_route(r) for r in route_results],
        "heatmap": heatmap_payload,
    }


def _serialize_route(route: RouteResult) -> dict[str, Any]:
    return {
        "id": route.id,
        "label": route.label,
        "distance_miles": route.distance_miles,
        "duration_min": route.duration_min,
        "eta": _format_utc(route.eta),
        "geometry": {
            "type": "LineString",
            "coordinates": [[lng, lat] for lng, lat in route.coordinates],
        },
        "summary": {
            "miles_by_level": route.summary.miles_by_level,
            "avg_risk": route.summary.avg_risk,
            "max_level": route.summary.max_level.label,
        },
        "checkpoints": [_serialize_checkpoint(cp) for cp in route.checkpoints],
    }


def _serialize_checkpoint(cp: Checkpoint) -> dict[str, Any]:
    weather = cp.weather
    if weather is None or not weather.available:
        weather_json = {
            "wind_mph": None,
            "rain_in_hr": None,
            "snow_in_hr": None,
            "forecast_hour": None,
            "available": False,
        }
        risk_json = {
            "wind": Risk.LOW.label,
            "rain": Risk.LOW.label,
            "snow": Risk.LOW.label,
            "final": Risk.LOW.label,
            "reasons": ["Forecast unavailable"],
        }
    else:
        weather_json = {
            "wind_mph": weather.wind_mph,
            "rain_in_hr": weather.rain_in_hr,
            "snow_in_hr": weather.snow_in_hr,
            "forecast_hour": _format_utc(weather.forecast_hour)
            if weather.forecast_hour
            else None,
            "available": True,
        }
        a = cp.assessment
        risk_json = {
            "wind": a.wind.label if a else Risk.LOW.label,
            "rain": a.rain.label if a else Risk.LOW.label,
            "snow": a.snow.label if a else Risk.LOW.label,
            "final": a.level.label if a else Risk.LOW.label,
            "reasons": list(a.reasons) if a else [],
        }

    return {
        "index": cp.index,
        "mile": cp.mile,
        "lat": cp.lat,
        "lng": cp.lng,
        "eta": _format_utc(cp.eta),
        "weather": weather_json,
        "risk": risk_json,
    }
