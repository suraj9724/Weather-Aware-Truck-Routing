from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from .geometry import (
    cumulative_distances,
    interpolate_along_line,
    interpolate_duration_sec,
)
from .models import Checkpoint, RawRoute

MAX_CHECKPOINTS_PER_ROUTE = 120


def pick_interval_miles(
    distance_miles: float,
    override_miles: float | None = None,
    max_checkpoints: int = MAX_CHECKPOINTS_PER_ROUTE,
) -> float:
    """Pick checkpoint spacing by route length unless overridden, capping total checkpoints."""
    if override_miles is not None and override_miles > 0:
        interval = float(override_miles)
    elif distance_miles < 100:
        interval = 10.0
    elif distance_miles <= 500:
        interval = 25.0
    else:
        interval = 50.0

    if distance_miles > 0 and max_checkpoints > 2:
        # Ensure mile 0 + intermediates + final <= max_checkpoints
        min_interval = distance_miles / (max_checkpoints - 1)
        if interval < min_interval:
            interval = math.ceil(min_interval / 5.0) * 5.0
    return interval


def _build_cumulative_durations(
    route: RawRoute, cum_miles: list[float]
) -> list[float]:
    if len(route.segment_durations_sec) == len(route.coordinates) - 1 and route.segment_durations_sec:
        cum_dur = [0.0]
        for dur in route.segment_durations_sec:
            cum_dur.append(cum_dur[-1] + max(0.0, float(dur)))
        if cum_dur[-1] > 0 or route.duration_min <= 0:
            return cum_dur

    total_sec = max(0.0, float(route.duration_min) * 60.0)
    total_miles = cum_miles[-1] if cum_miles else 0.0
    if total_miles <= 0:
        return [0.0 for _ in cum_miles]
    return [total_sec * (m / total_miles) for m in cum_miles]


def build_checkpoints(
    route: RawRoute,
    departure_time: datetime,
    interval_miles: float | None = None,
    truck_duration_factor: float = 1.10,
    max_checkpoints: int = MAX_CHECKPOINTS_PER_ROUTE,
) -> tuple[list[Checkpoint], float]:
    """Generate evenly spaced checkpoints with interpolated coordinates and truck ETAs."""
    if departure_time.tzinfo is None:
        raise ValueError("departure_time must be timezone-aware")
    departure_utc = departure_time.astimezone(timezone.utc)

    chosen_interval = pick_interval_miles(
        route.distance_miles,
        override_miles=interval_miles,
        max_checkpoints=max_checkpoints,
    )

    if len(route.coordinates) == 0:
        return [], chosen_interval

    if len(route.coordinates) == 1 or route.distance_miles <= 0:
        lng, lat = route.coordinates[0]
        return (
            [
                Checkpoint(
                    index=0,
                    mile=0.0,
                    lat=lat,
                    lng=lng,
                    eta=departure_utc,
                )
            ],
            chosen_interval,
        )

    cum_miles = cumulative_distances(
        route.coordinates, target_total_miles=route.distance_miles
    )
    cum_durations_sec = _build_cumulative_durations(route, cum_miles)

    sample_miles: list[float] = [0.0]
    m = chosen_interval
    while m < route.distance_miles - 1e-6:
        sample_miles.append(m)
        m += chosen_interval
    sample_miles.append(float(route.distance_miles))

    checkpoints: list[Checkpoint] = []
    for idx, mile in enumerate(sample_miles):
        lng, lat = interpolate_along_line(route.coordinates, cum_miles, mile)
        raw_sec = interpolate_duration_sec(cum_miles, cum_durations_sec, mile)
        eta = departure_utc + timedelta(seconds=raw_sec * truck_duration_factor)
        checkpoints.append(
            Checkpoint(
                index=idx,
                mile=round(mile, 2),
                lat=round(lat, 6),
                lng=round(lng, 6),
                eta=eta,
            )
        )
    return checkpoints, chosen_interval
