"""Пробег по последовательным GPS-точкам."""
from app.rules.geo import distance_m


def mileage_km(points):
    ordered = sorted(points, key=lambda p: p.timestamp)
    if len(ordered) < 2:
        return 0.0
    total = sum(
        distance_m(a.latitude, a.longitude, b.latitude, b.longitude)
        for a, b in zip(ordered, ordered[1:])
    )
    return round(total / 1000, 3)


def mileage_for_period(points, start, end):
    selected = [p for p in points if start <= p.timestamp <= end]
    return mileage_km(selected)
