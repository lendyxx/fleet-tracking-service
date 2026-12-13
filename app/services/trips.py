"""Ручной жизненный цикл поездки."""
from datetime import datetime, timezone
from uuid import uuid4

from app.domain import GpsPoint, InvalidGpsPoint
from app.rules.idle import find_idle_events
from app.rules.mileage import mileage_km
from app.rules.trip import paid_waiting_cost_rub, paid_waiting_minutes
from app.validation import parse_timestamp


def _now(value):
    return value or datetime.now(timezone.utc)


def start_trip(repo, vehicle_id, operator_uid, now=None):
    if repo.get("vehicles", vehicle_id) is None:
        raise InvalidGpsPoint("Неизвестное транспортное средство: %s" % vehicle_id)
    trip_id = uuid4().hex
    repo.add("trips", trip_id, {
        "trip_id": trip_id,
        "vehicle_id": vehicle_id,
        "operator_uid": operator_uid,
        "start_time": _now(now).isoformat(),
        "arrival_time": None,
        "end_time": None,
        "status": "active",
    })
    return trip_id


def arrive(repo, trip_id, now=None):
    trip = repo.get("trips", trip_id)
    if trip is None:
        raise InvalidGpsPoint("Поездка не найдена: %s" % trip_id)
    if trip["status"] != "active":
        raise InvalidGpsPoint("Поездка уже прибыла или завершена")
    stamp = _now(now).isoformat()
    repo.update("trips", trip_id, {"arrival_time": stamp, "status": "arrived"})
    return repo.get("trips", trip_id)


def finish_trip(repo, settings, trip_id, now=None):
    trip = repo.get("trips", trip_id)
    if trip is None:
        raise InvalidGpsPoint("Поездка не найдена: %s" % trip_id)
    if trip["status"] == "finished":
        raise InvalidGpsPoint("Поездка уже завершена")

    end = _now(now)
    points = repo.query("gps_points", "trip_id", trip_id)
    typed = [GpsPoint(
        vehicle_id=p["vehicle_id"], latitude=p["latitude"], longitude=p["longitude"],
        speed_kmh=p["speed_kmh"], timestamp=parse_timestamp(p["timestamp"]),
        source=p.get("source", "device"), trip_id=trip_id,
    ) for p in points]

    waiting = 0
    cost = 0.0
    if trip.get("arrival_time"):
        waiting = paid_waiting_minutes(
            parse_timestamp(trip["arrival_time"]), end, settings.paid_waiting_rounding
        )
        cost = paid_waiting_cost_rub(waiting, settings.paid_waiting_tariff_rub_per_minute)

    for event in find_idle_events(typed, settings):
        repo.add("idle_events", uuid4().hex, {
            "vehicle_id": event.vehicle_id,
            "trip_id": trip_id,
            "start_time": event.start_time.isoformat(),
            "end_time": event.end_time.isoformat(),
            "duration_minutes": event.duration_minutes,
            "latitude": event.latitude,
            "longitude": event.longitude,
        })

    repo.update("trips", trip_id, {
        "end_time": end.isoformat(),
        "status": "finished",
        "mileage_km": mileage_km(typed),
        "paid_waiting_minutes": waiting,
        "paid_waiting_cost_rub": cost,
    })
    return repo.get("trips", trip_id)
