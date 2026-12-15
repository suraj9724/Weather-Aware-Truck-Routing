from __future__ import annotations

import math
from bisect import bisect_right

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two (lat, lng) points in statute miles."""
    lat1_r, lng1_r, lat2_r, lng2_r = map(math.radians, (lat1, lng1, lat2, lng2))
    dlat = lat2_r - lat1_r
    dlng = lng2_r - lng1_r
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlng / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(a)))


def cumulative_distances(
    coordinates: list[tuple[float, float]],
    target_total_miles: float | None = None,
) -> list[float]:
    """Compute cumulative distances along (lng, lat) coordinates, optionally scaled."""
    if not coordinates:
        return []
    cum = [0.0]
    for i in range(1, len(coordinates)):
        lng1, lat1 = coordinates[i - 1]
        lng2, lat2 = coordinates[i]
        cum.append(cum[-1] + haversine_miles(lat1, lng1, lat2, lng2))

    raw_total = cum[-1]
    if target_total_miles is not None and raw_total > 0:
        scale = target_total_miles / raw_total
        cum = [d * scale for d in cum]
        cum[-1] = float(target_total_miles)
    return cum


def _segment_index_and_t(cum_values: list[float], target: float) -> tuple[int, float]:
    if len(cum_values) <= 1 or target <= cum_values[0]:
        return 0, 0.0
    if target >= cum_values[-1]:
        return len(cum_values) - 2, 1.0

    idx = bisect_right(cum_values, target) - 1
    idx = max(0, min(idx, len(cum_values) - 2))
    start = cum_values[idx]
    end = cum_values[idx + 1]
    span = end - start
    if span <= 0:
        return idx, 0.0
    return idx, (target - start) / span


def interpolate_along_line(
    coordinates: list[tuple[float, float]],
    cum_miles: list[float],
    target_mile: float,
) -> tuple[float, float]:
    """Return interpolated (lng, lat) at target_mile along coordinates."""
    if not coordinates:
        raise ValueError("coordinates must not be empty")
    if len(coordinates) == 1:
        return coordinates[0]

    idx, t = _segment_index_and_t(cum_miles, target_mile)
    lng1, lat1 = coordinates[idx]
    lng2, lat2 = coordinates[idx + 1]
    return (lng1 + t * (lng2 - lng1), lat1 + t * (lat2 - lat1))


def interpolate_duration_sec(
    cum_miles: list[float],
    cum_durations_sec: list[float],
    target_mile: float,
) -> float:
    """Interpolate cumulative duration in seconds at target_mile."""
    if len(cum_durations_sec) <= 1:
        return cum_durations_sec[0] if cum_durations_sec else 0.0

    idx, t = _segment_index_and_t(cum_miles, target_mile)
    d1 = cum_durations_sec[idx]
    d2 = cum_durations_sec[idx + 1]
    return d1 + t * (d2 - d1)


def perpendicular_offsets(
    lat: float,
    lng: float,
    tangent_dlat: float,
    tangent_dlng: float,
    offset_miles: float,
) -> list[tuple[float, float]]:
    """Return left/right lateral (lat, lng) points offset perpendicular to route tangent."""
    cos_lat = max(0.1, math.cos(math.radians(lat)))
    # Convert tangent to approximate local miles (69.0 mi/deg lat, 69.0*cos_lat mi/deg lng)
    dy = tangent_dlat * 69.0
    dx = tangent_dlng * 69.0 * cos_lat
    norm = math.hypot(dx, dy)
    if norm <= 1e-9:
        return []
    # Perpendicular unit vector in local mile space: (-dy, dx) / norm
    px = (-dy / norm) * offset_miles
    py = (dx / norm) * offset_miles
    dlat = py / 69.0
    dlng = px / (69.0 * cos_lat)
    return [
        (lat + dlat, lng + dlng),
        (lat - dlat, lng - dlng),
    ]
