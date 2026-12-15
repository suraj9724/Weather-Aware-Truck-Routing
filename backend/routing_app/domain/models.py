from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return _RISK_LABELS[self]

    @property
    def display_name(self) -> str:
        return _RISK_DISPLAY_NAMES[self]


_RISK_LABELS = {
    Risk.LOW: "low",
    Risk.MODERATE: "moderate",
    Risk.HIGH: "high",
    Risk.SEVERE: "severe",
    Risk.NO_TRAVEL: "no_travel",
}

_RISK_DISPLAY_NAMES = {
    Risk.LOW: "Low",
    Risk.MODERATE: "Moderate",
    Risk.HIGH: "High",
    Risk.SEVERE: "Severe",
    Risk.NO_TRAVEL: "No Travel",
}


@dataclass(frozen=True)
class Assessment:
    level: Risk
    wind: Risk
    rain: Risk
    snow: Risk
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LatLng:
    lat: float
    lng: float


@dataclass(frozen=True)
class HourlyWeather:
    forecast_hour: datetime
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True)
class WeatherSnapshot:
    wind_mph: float | None
    rain_in_hr: float | None
    snow_in_hr: float | None
    forecast_hour: datetime | None
    available: bool


@dataclass(frozen=True)
class Checkpoint:
    index: int
    mile: float
    lat: float
    lng: float
    eta: datetime
    weather: WeatherSnapshot | None = None
    assessment: Assessment | None = None


@dataclass(frozen=True)
class RouteSummary:
    miles_by_level: dict[str, float]
    avg_risk: float
    max_level: Risk


@dataclass(frozen=True)
class RawRoute:
    id: str
    label: str
    distance_miles: float
    duration_min: float
    coordinates: list[tuple[float, float]]  # (lng, lat) GeoJSON order
    segment_durations_sec: list[float]


@dataclass(frozen=True)
class RouteResult:
    id: str
    label: str
    distance_miles: float
    duration_min: float
    eta: datetime
    coordinates: list[tuple[float, float]]
    summary: RouteSummary
    checkpoints: list[Checkpoint]
