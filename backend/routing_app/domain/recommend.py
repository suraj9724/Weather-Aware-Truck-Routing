from __future__ import annotations

from .models import RouteResult


def route_sort_key(route: RouteResult) -> tuple[int, int, int, float, float]:
    miles = route.summary.miles_by_level
    return (
        round(miles["no_travel"]),
        round(miles["severe"]),
        round(miles["high"]),
        round(route.summary.avg_risk, 2),
        route.duration_min,
    )


def _format_time_diff(winner: RouteResult, other: RouteResult) -> str:
    diff_min = round(winner.duration_min - other.duration_min)
    if diff_min > 0:
        return f"is {diff_min} min slower"
    if diff_min < 0:
        return f"is {abs(diff_min)} min faster"
    return "takes the same time"


def recommend(routes: list[RouteResult]) -> tuple[str, str]:
    """Return (recommended_route_id, recommendation_reason) using the ranking key."""
    if not routes:
        raise ValueError("Cannot recommend from an empty route list")

    ranked = sorted(routes, key=route_sort_key)
    winner = ranked[0]
    all_no_travel = all(r.summary.miles_by_level["no_travel"] > 0 for r in ranked)
    warning_prefix = (
        "Warning: All routes encounter No Travel conditions. Consider delaying departure. "
        if all_no_travel
        else ""
    )

    if len(ranked) == 1:
        reason = (
            f"{winner.label} is the only available route "
            f"({round(winner.distance_miles)} mi, {round(winner.duration_min)} min) "
            f"with {winner.summary.max_level.display_name.lower()} max risk."
        )
        return winner.id, warning_prefix + reason

    runner_up = ranked[1]
    w_key = route_sort_key(winner)
    r_key = route_sort_key(runner_up)
    time_phrase = _format_time_diff(winner, runner_up)

    if w_key[0] != r_key[0]:
        reason = (
            f"{winner.label} has {w_key[0]} no-travel miles vs {r_key[0]} on "
            f"{runner_up.label} and {time_phrase}."
        )
    elif w_key[1] != r_key[1]:
        reason = (
            f"{winner.label} has {w_key[1]} severe miles vs {r_key[1]} on "
            f"{runner_up.label} and {time_phrase}."
        )
    elif w_key[2] != r_key[2]:
        reason = (
            f"{winner.label} has {w_key[2]} high-risk miles vs {r_key[2]} on "
            f"{runner_up.label} and {time_phrase}."
        )
    elif w_key[3] != r_key[3]:
        reason = (
            f"{winner.label} has lower average risk ({w_key[3]:.2f} vs "
            f"{r_key[3]:.2f} on {runner_up.label}) and {time_phrase}."
        )
    else:
        reason = (
            f"{winner.label} matches {runner_up.label} on weather risk and "
            f"{time_phrase}."
        )

    return winner.id, warning_prefix + reason
