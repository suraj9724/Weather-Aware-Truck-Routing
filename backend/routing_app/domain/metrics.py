from __future__ import annotations

from .models import Checkpoint, Risk, RouteSummary


def compute_route_summary(checkpoints: list[Checkpoint]) -> RouteSummary:
    """Compute distance-owned miles per risk level and distance-weighted average risk."""
    miles_by_level = {level.label: 0.0 for level in Risk}

    if not checkpoints:
        return RouteSummary(
            miles_by_level=miles_by_level,
            avg_risk=0.0,
            max_level=Risk.LOW,
        )

    if len(checkpoints) == 1:
        cp = checkpoints[0]
        level = cp.assessment.level if cp.assessment is not None else Risk.LOW
        return RouteSummary(
            miles_by_level=miles_by_level,
            avg_risk=float(level.value) if cp.assessment is not None else 0.0,
            max_level=level,
        )

    weighted_risk_sum = 0.0
    available_miles = 0.0
    max_level = Risk.LOW

    for i, cp in enumerate(checkpoints):
        left = (cp.mile - checkpoints[i - 1].mile) / 2.0 if i > 0 else 0.0
        right = (
            (checkpoints[i + 1].mile - cp.mile) / 2.0
            if i < len(checkpoints) - 1
            else 0.0
        )
        owned_miles = max(0.0, left + right)

        if cp.assessment is not None:
            level = cp.assessment.level
            miles_by_level[level.label] += owned_miles
            weighted_risk_sum += owned_miles * level.value
            available_miles += owned_miles
            if level > max_level:
                max_level = level
        else:
            miles_by_level[Risk.LOW.label] += owned_miles

    miles_by_level = {k: round(v, 2) for k, v in miles_by_level.items()}
    avg_risk = round(weighted_risk_sum / available_miles, 2) if available_miles > 0 else 0.0

    return RouteSummary(
        miles_by_level=miles_by_level,
        avg_risk=avg_risk,
        max_level=max_level,
    )
