from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from routing_app.domain.geometry import (
    cumulative_distances,
    interpolate_along_line,
    perpendicular_offsets,
)
from routing_app.domain.models import HourlyWeather, LatLng, RawRoute
from routing_app.domain.risk import assess
from routing_app.providers.base import SnappedCoord, snap_coord

MAX_HEATMAP_POINTS = 150
HEATMAP_HOURS = 48
DEFAULT_CORRIDOR_STEP_MILES = 15.0
LATERAL_OFFSET_MILES = 8.0


@dataclass
class CorridorPoint:
    lat: float
    lng: float
    route_ids: list[str] = field(default_factory=list)


def find_closest_weather(
    series: list[HourlyWeather] | None,
    target_time: datetime,
    max_delta_minutes: int = 90,
) -> HourlyWeather | None:
    if not series:
        return None
    target_utc = target_time.astimezone(timezone.utc)
    closest = min(series, key=lambda hw: abs((hw.forecast_hour - target_utc).total_seconds()))
    if abs((closest.forecast_hour - target_utc).total_seconds()) > max_delta_minutes * 60:
        return None
    return closest


def sample_corridor_points(
    routes: list[RawRoute],
    step_miles: float = DEFAULT_CORRIDOR_STEP_MILES,
    lateral_miles: float = LATERAL_OFFSET_MILES,
    max_points: int = MAX_HEATMAP_POINTS,
) -> list[CorridorPoint]:
    """Sample centerline + lateral corridor points across all routes, capped at max_points."""
    total_miles = sum(max(0.0, r.distance_miles) for r in routes)
    if total_miles <= 0:
        if routes and routes[0].coordinates:
            lng, lat = routes[0].coordinates[0]
            return [CorridorPoint(round(lat, 4), round(lng, 4), [r.id for r in routes])]
        return []

    # 3 points per step (center + left + right) -> adapt step if total points would exceed cap
    max_steps = max(1, max_points // 3)
    effective_step = max(step_miles, total_miles / max_steps)

    sampled: list[CorridorPoint] = []
    seen_grid: dict[tuple[float, float], CorridorPoint] = {}

    def _add_point(lat: float, lng: float, route_id: str) -> None:
        key = (round(lat, 2), round(lng, 2))
        existing = seen_grid.get(key)
        if existing is not None:
            if route_id not in existing.route_ids:
                existing.route_ids.append(route_id)
            return
        if len(sampled) >= max_points:
            return
        pt = CorridorPoint(lat=round(lat, 4), lng=round(lng, 4), route_ids=[route_id])
        seen_grid[key] = pt
        sampled.append(pt)

    for route in routes:
        if len(route.coordinates) < 2 or route.distance_miles <= 0:
            continue
        cum_miles = cumulative_distances(
            route.coordinates, target_total_miles=route.distance_miles
        )
        m = 0.0
        while m <= route.distance_miles + 1e-6:
            sample_m = min(m, route.distance_miles)
            lng, lat = interpolate_along_line(route.coordinates, cum_miles, sample_m)
            _add_point(lat, lng, route.id)

            # Estimate local tangent using a small delta along the route
            m_prev = max(0.0, sample_m - 2.0)
            m_next = min(route.distance_miles, sample_m + 2.0)
            lng_p, lat_p = interpolate_along_line(route.coordinates, cum_miles, m_prev)
            lng_n, lat_n = interpolate_along_line(route.coordinates, cum_miles, m_next)
            for lat_o, lng_o in perpendicular_offsets(
                lat, lng, lat_n - lat_p, lng_n - lng_p, lateral_miles
            ):
                _add_point(lat_o, lng_o, route.id)

            if len(sampled) >= max_points and m >= route.distance_miles:
                break
            m += effective_step

    return sampled[:max_points]


def build_heatmap_payload(
    corridor_points: list[CorridorPoint],
    weather_series: dict[SnappedCoord, list[HourlyWeather]],
    start_time: datetime,
    load_lbs: float,
    hours: int = HEATMAP_HOURS,
) -> dict[str, Any]:
    """Build 48-hour numeric risk arrays for each corridor point."""
    start_hour = start_time.astimezone(timezone.utc).replace(
        minute=0, second=0, microsecond=0
    )

    points_payload: list[dict[str, Any]] = []
    for pt in corridor_points:
        series = weather_series.get(snap_coord(pt.lat, pt.lng))
        risks: list[int] = []
        for h in range(hours):
            target = start_hour + timedelta(hours=h)
            hw = find_closest_weather(series, target)
            if hw is None:
                risks.append(0)
            else:
                assessment = assess(
                    hw.wind_mph, hw.rain_in_hr, hw.snow_in_hr, load_lbs
                )
                risks.append(int(assessment.level.value))
        points_payload.append(
            {
                "lat": pt.lat,
                "lng": pt.lng,
                "route_ids": pt.route_ids,
                "risk": risks,
            }
        )

    return {
        "start_time": start_hour.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hours": hours,
        "points": points_payload,
    }
