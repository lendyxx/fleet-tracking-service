"""Контроль скорости по точке."""
from app.domain import SpeedViolation


def check_speed(point, limit_kmh, geozone_id=None):
    if point.speed_kmh <= limit_kmh:
        return None
    return SpeedViolation(
        vehicle_id=point.vehicle_id,
        actual_kmh=point.speed_kmh,
        allowed_kmh=limit_kmh,
        timestamp=point.timestamp,
        latitude=point.latitude,
        longitude=point.longitude,
        geozone_id=geozone_id,
    )
