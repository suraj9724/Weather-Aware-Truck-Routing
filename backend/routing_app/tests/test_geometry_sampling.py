from datetime import datetime, timedelta, timezone

import pytest

from routing_app.domain.geometry import (
    cumulative_distances,
    haversine_miles,
    interpolate_along_line,
)
from routing_app.domain.models import RawRoute
from routing_app.domain.sampling import build_checkpoints, pick_interval_miles


def test_haversine_known_distance():
    # 1 degree of latitude is ~69.09 miles
    dist = haversine_miles(40.0, -90.0, 41.0, -90.0)
    assert 68.5 < dist < 69.5


def test_cumulative_distances_scaled_to_api_distance():
    coords = [(-90.0, 40.0), (-90.0, 41.0), (-90.0, 42.0)]
    cum = cumulative_distances(coords, target_total_miles=150.0)
    assert cum[0] == 0.0
    assert cum[1] == pytest.approx(75.0, rel=1e-3)
    assert cum[-1] == 150.0


def test_interpolate_along_line():
    coords = [(-90.0, 40.0), (-90.0, 42.0)]
    cum = [0.0, 100.0]
    lng, lat = interpolate_along_line(coords, cum, 25.0)
    assert lng == pytest.approx(-90.0)
    assert lat == pytest.approx(40.5)


def test_pick_interval_miles_auto_and_override():
    assert pick_interval_miles(80) == 10.0
    assert pick_interval_miles(100) == 25.0
    assert pick_interval_miles(500) == 25.0
    assert pick_interval_miles(501) == 50.0
    assert pick_interval_miles(80, override_miles=25) == 25.0
    # Cap very long route checkpoints at <= 120
    capped = pick_interval_miles(3000, override_miles=10)
    assert 3000 / capped + 1 <= 120


def test_build_checkpoints_100_mile_synthetic_route():
    route = RawRoute(
        id="r1",
        label="Route 1",
        distance_miles=100.0,
        duration_min=100.0,
        coordinates=[
            (-90.0, 40.0),
            (-90.0, 40.5),
            (-90.0, 41.0),
            (-90.0, 41.5),
        ],
        # 3 equal segments of 2000s each (6000s = 100 min total)
        segment_durations_sec=[2000.0, 2000.0, 2000.0],
    )
    dep = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
    checkpoints, interval = build_checkpoints(
        route,
        departure_time=dep,
        interval_miles=25.0,
        truck_duration_factor=1.10,
    )

    assert interval == 25.0
    assert [cp.mile for cp in checkpoints] == [0.0, 25.0, 50.0, 75.0, 100.0]
    # Total duration with 1.10 factor = 110 min -> 27.5 min per 25-mile step
    expected_etas = [dep + timedelta(minutes=27.5 * i) for i in range(5)]
    for cp, exp_eta in zip(checkpoints, expected_etas):
        assert abs((cp.eta - exp_eta).total_seconds()) < 1.0


def test_build_checkpoints_zero_distance_route():
    route = RawRoute(
        id="r1",
        label="Route 1",
        distance_miles=0.0,
        duration_min=0.0,
        coordinates=[(-87.63, 41.88)],
        segment_durations_sec=[],
    )
    dep = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
    checkpoints, _ = build_checkpoints(route, dep)
    assert len(checkpoints) == 1
    assert checkpoints[0].mile == 0.0
    assert checkpoints[0].eta == dep
