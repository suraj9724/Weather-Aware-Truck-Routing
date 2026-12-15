from __future__ import annotations

from datetime import timedelta

from django.utils import timezone as dj_timezone
from rest_framework import serializers


class LocationSerializer(serializers.Serializer):
    label = serializers.CharField(required=False, allow_blank=True, default="")
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lng = serializers.FloatField(min_value=-180.0, max_value=180.0)


class AnalyzeRequestSerializer(serializers.Serializer):
    origin = LocationSerializer()
    destination = LocationSerializer()
    departure_time = serializers.DateTimeField()
    load_lbs = serializers.FloatField(min_value=1.0, max_value=140_000.0)
    interval_miles = serializers.FloatField(
        required=False, allow_null=True, default=None, min_value=1.0, max_value=500.0
    )

    def validate_departure_time(self, value):
        raw = self.initial_data.get("departure_time")
        if isinstance(raw, str):
            has_tz = raw.endswith("Z") or raw.endswith("z") or (
                "+" in raw[10:] or "-" in raw[10:]
            )
            if not has_tz:
                raise serializers.ValidationError(
                    "departure_time must include an explicit timezone offset or 'Z'."
                )
        if value.tzinfo is None:
            raise serializers.ValidationError("departure_time must be timezone-aware.")

        now = dj_timezone.now()
        if value < now - timedelta(hours=1):
            raise serializers.ValidationError(
                "departure_time cannot be earlier than 1 hour ago."
            )
        if value > now + timedelta(days=6):
            raise serializers.ValidationError(
                "departure_time cannot be more than 6 days in the future."
            )
        return value
