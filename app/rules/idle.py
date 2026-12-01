"""Определение простоев по последовательности GPS-точек."""
from app.domain import IdleEvent
from app.rules.geo import distance_m


def find_idle_events(points, settings):
    """Простой — низкая скорость и неизменность координат дольше порога."""
    ordered = sorted(points, key=lambda p: p.timestamp)
    events = []
    group = []

    def flush():
        if len(group) < 2:
            return
        duration = (group[-1].timestamp - group[0].timestamp).total_seconds() / 60
        if duration >= settings.idle_threshold_minutes:
            events.append(IdleEvent(
                vehicle_id=group[0].vehicle_id,
                start_time=group[0].timestamp,
                end_time=group[-1].timestamp,
                duration_minutes=duration,
                latitude=group[0].latitude,
                longitude=group[0].longitude,
            ))

    for point in ordered:
        if point.speed_kmh > settings.idle_speed_kmh:
            flush()
            group = []
            continue
        if group and distance_m(
            group[0].latitude, group[0].longitude,
            point.latitude, point.longitude,
        ) > settings.idle_radius_meters:
            flush()
            group = []
        group.append(point)
    flush()
    return events
