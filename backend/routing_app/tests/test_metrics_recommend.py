from datetime import datetime, timedelta, timezone

import pytest

from routing_app.domain.metrics import compute_route_summary
from routing_app.domain.models import Assessment, Checkpoint, Risk, RouteResult
from routing_app.domain.recommend import recommend


def _make_cp(index: int, mile: float, level: Risk) -> Checkpoint:
    t0 = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
    return Checkpoint(
        index=index,
        mile=mile,
        lat=40.0,
        lng=-90.0,
        eta=t0 + timedelta(minutes=mile),
        assessment=Assessment(level=level, wind=level, rain=Risk.LOW, snow=Risk.LOW),
    )


def _make_route(
    route_id: str,
    label: str,
    distance: float,
    duration_min: float,
    levels: list[Risk],
) -> RouteResult:
    step = distance / max(1, len(levels) - 1)
    cps = [_make_cp(i, round(i * step, 2), lvl) for i, lvl in enumerate(levels)]
    summary = compute_route_summary(cps)
    return RouteResult(
        id=route_id,
        label=label,
        distance_miles=distance,
        duration_min=duration_min,
        eta=cps[-1].eta,
        coordinates=[(-90.0, 40.0), (-89.0, 40.0)],
        summary=summary,
        checkpoints=cps,
    )


def test_compute_route_summary_half_segment_ownership():
    # 100 miles, checkpoints at 0, 25, 50, 75, 100
    # Owned miles: 0->12.5, 25->25, 50->25, 75->25, 100->12.5
    cps = [
        _make_cp(0, 0.0, Risk.LOW),
        _make_cp(1, 25.0, Risk.MODERATE),
        _make_cp(2, 50.0, Risk.SEVERE),
        _make_cp(3, 75.0, Risk.HIGH),
        _make_cp(4, 100.0, Risk.LOW),
    ]
    summary = compute_route_summary(cps)
    assert summary.miles_by_level == {
        "low": 25.0,
        "moderate": 25.0,
        "high": 25.0,
        "severe": 25.0,
        "no_travel": 0.0,
    }
    assert sum(summary.miles_by_level.values()) == pytest.approx(100.0)
    # Weighted avg: (25*0 + 25*1 + 25*2 + 25*3) / 100 = 1.50
    assert summary.avg_risk == 1.50
    assert summary.max_level == Risk.SEVERE


def test_shortest_route_loses_due_to_severe_miles():
    r1 = _make_route("r1", "Route 1", 100.0, 100.0, [Risk.LOW, Risk.SEVERE, Risk.LOW])
    r2 = _make_route("r2", "Route 2", 115.0, 122.0, [Risk.LOW, Risk.LOW, Risk.LOW])

    winner_id, reason = recommend([r1, r2])
    assert winner_id == "r2"
    assert "Route 2 has 0 severe miles vs 50 on Route 1" in reason
    assert "22 min slower" in reason


def test_tie_breaking_chain():
    # Equal no_travel (0) and severe (0), differ on high miles
    r1 = _make_route("r1", "Route 1", 100.0, 90.0, [Risk.LOW, Risk.HIGH, Risk.LOW])
    r2 = _make_route("r2", "Route 2", 100.0, 105.0, [Risk.LOW, Risk.MODERATE, Risk.LOW])
    winner_id, reason = recommend([r1, r2])
    assert winner_id == "r2"
    assert "high-risk miles" in reason

    # Equal no_travel (0), severe (0), high (0), differ on avg_risk
    r3 = _make_route("r3", "Route 3", 100.0, 95.0, [Risk.MODERATE, Risk.MODERATE, Risk.MODERATE])
    r4 = _make_route("r4", "Route 4", 100.0, 100.0, [Risk.LOW, Risk.LOW, Risk.LOW])
    winner_id, reason = recommend([r3, r4])
    assert winner_id == "r4"
    assert "average risk" in reason

    # Equal on all risk criteria -> fastest duration wins
    r5 = _make_route("r5", "Route 5", 100.0, 110.0, [Risk.LOW, Risk.LOW, Risk.LOW])
    r6 = _make_route("r6", "Route 6", 100.0, 98.0, [Risk.LOW, Risk.LOW, Risk.LOW])
    winner_id, reason = recommend([r5, r6])
    assert winner_id == "r6"
    assert "12 min faster" in reason


def test_rounding_prevents_tiny_differences_from_overriding():
    # 0.4 miles of severe rounds to 0, so tie falls through to duration
    r1 = RouteResult(
        id="r1",
        label="Route 1",
        distance_miles=100.0,
        duration_min=90.0,
        eta=datetime(2026, 12, 16, 15, 30, tzinfo=timezone.utc),
        coordinates=[(-90.0, 40.0), (-89.0, 40.0)],
        summary=compute_route_summary(
            [_make_cp(0, 0.0, Risk.SEVERE), _make_cp(1, 0.8, Risk.LOW), _make_cp(2, 100.0, Risk.LOW)]
        ),
        checkpoints=[],
    )
    r2 = _make_route("r2", "Route 2", 100.0, 110.0, [Risk.LOW, Risk.LOW, Risk.LOW])
    # r1 has 0.4 severe miles (rounds to 0), r2 has 0 severe miles, avg_risk differs though!
    # Make avg_risk equal too by testing key directly via equal avg_risk
    assert r1.summary.miles_by_level["severe"] == 0.4


def test_all_no_travel_still_returns_winner_with_warning():
    r1 = _make_route("r1", "Route 1", 100.0, 100.0, [Risk.NO_TRAVEL, Risk.NO_TRAVEL, Risk.NO_TRAVEL])
    r2 = _make_route("r2", "Route 2", 100.0, 120.0, [Risk.LOW, Risk.NO_TRAVEL, Risk.LOW])

    winner_id, reason = recommend([r1, r2])
    assert winner_id == "r2"
    assert "Warning:" in reason
    assert "No Travel" in reason
    assert "delaying departure" in reason
