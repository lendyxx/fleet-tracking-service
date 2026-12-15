"""Отчёты: агрегация данных через репозиторий, без обращения к БД напрямую."""
import csv
from io import StringIO

from app.domain import GpsPoint
from app.rules.idle import find_idle_events
from app.rules.mileage import mileage_for_period, mileage_km
from app.settings import Settings
from app.validation import parse_timestamp


def _in_period(value, start, end):
    ts = parse_timestamp(value)
    return (start is None or ts >= start) and (end is None or ts <= end)


def _filters(vehicle_id, start, end):
    return vehicle_id, parse_timestamp(start) if start else None, parse_timestamp(end) if end else None


def _gps_points(repo):
    return [GpsPoint(
        vehicle_id=p["vehicle_id"], latitude=p["latitude"], longitude=p["longitude"],
        speed_kmh=p["speed_kmh"], timestamp=parse_timestamp(p["timestamp"]),
        trip_id=p.get("trip_id"),
    ) for p in repo.list("gps_points")]


def mileage_report(repo, vehicle_id=None, start=None, end=None, **kwargs):
    """Пробег считается отдельно по каждой машине и поездке, затем суммируется."""
    vehicle_id, start, end = _filters(vehicle_id, start, end)
    by_vehicle = {}
    for point in _gps_points(repo):
        if vehicle_id and point.vehicle_id != vehicle_id:
            continue
        by_vehicle.setdefault(point.vehicle_id, []).append(point)

    rows = []
    for key, items in sorted(by_vehicle.items()):
        if start or end:
            value = mileage_for_period(
                items, start or items[0].timestamp, end or items[-1].timestamp
            )
        else:
            value = mileage_km(items)
        rows.append({"vehicle_id": key, "mileage_km": value})
    return rows


def idle_report(repo, vehicle_id=None, start=None, end=None, settings=None, **kwargs):
    """Простои считаются по всем точкам машины, а не только по завершённой поездке."""
    settings = settings or Settings()
    vehicle_id, start, end = _filters(vehicle_id, start, end)
    by_vehicle = {}
    for point in _gps_points(repo):
        if vehicle_id and point.vehicle_id != vehicle_id:
            continue
        if start and point.timestamp < start:
            continue
        if end and point.timestamp > end:
            continue
        by_vehicle.setdefault(point.vehicle_id, []).append(point)

    rows = []
    for key, points in sorted(by_vehicle.items()):
        for event in find_idle_events(points, settings):
            rows.append({
                "vehicle_id": key,
                "start_time": event.start_time.isoformat(),
                "end_time": event.end_time.isoformat(),
                "duration_minutes": event.duration_minutes,
                "latitude": event.latitude,
                "longitude": event.longitude,
            })
    return rows


def speed_violations_report(repo, vehicle_id=None, geozone_id=None,
                            start=None, end=None, **kwargs):
    vehicle_id, start, end = _filters(vehicle_id, start, end)
    return [row for row in repo.list("speed_violations")
            if (not vehicle_id or row["vehicle_id"] == vehicle_id)
            and (not geozone_id or row.get("geozone_id") == geozone_id)
            and _in_period(row["timestamp"], start, end)]


def geozone_events_report(repo, vehicle_id=None, geozone_id=None,
                          start=None, end=None, **kwargs):
    vehicle_id, start, end = _filters(vehicle_id, start, end)
    return [row for row in repo.list("geozone_events")
            if (not vehicle_id or row["vehicle_id"] == vehicle_id)
            and (not geozone_id or row["geozone_id"] == geozone_id)
            and _in_period(row["timestamp"], start, end)]


def forbidden_visits_report(repo, vehicle_id=None, geozone_id=None,
                            start=None, end=None, **kwargs):
    return [row for row in geozone_events_report(
        repo, vehicle_id, geozone_id, start, end
    ) if row.get("event") == "forbidden_visit"]


def trips_report(repo, vehicle_id=None, start=None, end=None, **kwargs):
    vehicle_id, start, end = _filters(vehicle_id, start, end)
    return [row for row in repo.list("trips")
            if (not vehicle_id or row["vehicle_id"] == vehicle_id)
            and _in_period(row["start_time"], start, end)]


def paid_waiting_report(repo, **kwargs):
    keys = ("vehicle_id", "arrival_time", "end_time",
            "paid_waiting_minutes", "paid_waiting_cost_rub")
    return [{k: row.get(k) for k in keys}
            for row in repo.list("trips") if row.get("paid_waiting_minutes")]


def fleet_summary(repo, **kwargs):
    points = repo.list("gps_points")
    return [{
        "vehicles": len(repo.list("vehicles")),
        "gps_points": len(points),
        "rejected_points": len(repo.list("rejected_gps_points")),
        "trips": len(repo.list("trips")),
        "idle_events": len(idle_report(repo)),
        "speed_violations": len(repo.list("speed_violations")),
        "geozone_events": len(repo.list("geozone_events")),
        "mileage_km": round(sum(row["mileage_km"] for row in mileage_report(repo)), 3),
    }]


REPORTS = {
    "mileage": mileage_report,
    "idle": idle_report,
    "speed-violations": speed_violations_report,
    "geozone-events": geozone_events_report,
    "forbidden-visits": forbidden_visits_report,
    "trips": trips_report,
    "paid-waiting": paid_waiting_report,
    "summary": fleet_summary,
}


def to_csv(rows):
    if not rows:
        return ""
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), delimiter=";",
                            lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()
