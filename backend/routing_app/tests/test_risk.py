import pytest

from routing_app.domain.models import Risk
from routing_app.domain.risk import (
    apply_load_rules,
    assess,
    classify_rain,
    classify_snow,
    classify_wind,
)


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0.0, Risk.LOW),
        (24.9, Risk.LOW),
        (25.0, Risk.MODERATE),
        (34.99, Risk.MODERATE),
        (35.0, Risk.HIGH),
        (44.99, Risk.HIGH),
        (45.0, Risk.SEVERE),
        (54.99, Risk.SEVERE),
        (55.0, Risk.NO_TRAVEL),
        (80.0, Risk.NO_TRAVEL),
    ],
)
def test_classify_wind_boundaries(mph, expected):
    assert classify_wind(mph) == expected


@pytest.mark.parametrize(
    ("in_hr", "expected"),
    [
        (0.0, Risk.LOW),
        (0.09, Risk.LOW),
        (0.10, Risk.MODERATE),
        (0.249, Risk.MODERATE),
        (0.25, Risk.HIGH),
        (0.499, Risk.HIGH),
        (0.50, Risk.SEVERE),
        (1.00, Risk.SEVERE),
        (1.01, Risk.NO_TRAVEL),
    ],
)
def test_classify_rain_boundaries(in_hr, expected):
    assert classify_rain(in_hr) == expected


@pytest.mark.parametrize(
    ("in_hr", "expected"),
    [
        (0.0, Risk.LOW),
        (0.49, Risk.LOW),
        (0.5, Risk.MODERATE),
        (0.99, Risk.MODERATE),
        (1.0, Risk.HIGH),
        (1.99, Risk.HIGH),
        (2.0, Risk.SEVERE),
        (3.0, Risk.SEVERE),
        (3.01, Risk.NO_TRAVEL),
    ],
)
def test_classify_snow_boundaries(in_hr, expected):
    assert classify_snow(in_hr) == expected


@pytest.mark.parametrize(
    ("wind_mph", "rain_in_hr", "snow_in_hr", "load_lbs", "expected"),
    [
        # Required spec boundary tests
        (24.9, 0.0, 0.0, 40_000, Risk.LOW),
        (25.0, 0.0, 0.0, 40_000, Risk.MODERATE),
        (35.0, 0.0, 0.0, 40_000, Risk.HIGH),
        (35.0, 0.0, 0.0, 40_001, Risk.SEVERE),
        (45.0, 0.0, 0.0, 30_000, Risk.SEVERE),
        (45.0, 0.0, 0.0, 30_001, Risk.NO_TRAVEL),
        (55.0, 0.0, 0.0, 0, Risk.NO_TRAVEL),
        # Load rules never lower an existing higher risk from rain/snow
        (35.0, 0.0, 3.01, 45_000, Risk.NO_TRAVEL),
        (20.0, 1.01, 0.0, 10_000, Risk.NO_TRAVEL),
    ],
)
def test_assess_boundaries_and_load_rules(
    wind_mph, rain_in_hr, snow_in_hr, load_lbs, expected
):
    result = assess(wind_mph, rain_in_hr, snow_in_hr, load_lbs)
    assert result.level == expected


def test_apply_load_rules_never_lowers():
    assert apply_load_rules(Risk.NO_TRAVEL, wind_mph=36.0, load_lbs=45_000) == Risk.NO_TRAVEL


def test_assess_reasons_formatting():
    low = assess(10.0, 0.0, 0.0, 35_000)
    assert low.reasons == []

    loaded = assess(47.0, 0.0, 0.0, 35_000)
    assert loaded.level == Risk.NO_TRAVEL
    assert "Wind 47 mph with 35,000 lb load: No Travel" in loaded.reasons
