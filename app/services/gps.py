"""Приём GPS-точки: проверка -> правила -> запись."""
from datetime import datetime, timezone
from uuid import uuid4

from app.domain import GeoZone, GpsPoint, InvalidGpsPoint
from app.rules.geo import point_in_zone
from app.rules.speed import check_speed
from app.validation import parse_timestamp, validate_gps_point


def _zone_from_dict(item):
    return GeoZone(
        geozone_id=item["geozone_id"],
        name=item.get("name", ""),
        type=item["type"],
        center=tuple(item["center"]) if item.get("center") else None,
        radius_m=item.get("radius_m", 0.0),
        vertices=tuple(tuple(v) for v in item.get("vertices", ())),
        speed_limit_kmh=item.get("speed_limit_kmh"),
        forbidden=item.get("forbidden", False),
    )


def ingest(repo, settings, raw, now=None):
    """Возвращает описание принятой точки или поднимает InvalidGpsPoint."""
    vehicles = {item["vehicle_id"] for item in repo.list("vehicles")}
    ok, reason = validate_gps_point(raw, settings, now=now, vehicle_ids=vehicles)
    if not ok:
        repo.add("rejected_gps_points", uuid4().hex, {
            **raw,
            "reason": reason,
            "received_at": (now or datetime.now(timezone.utc)).isoformat(),
        })
        raise InvalidGpsPoint(reason)

    ts = parse_timestamp(raw["timestamp"])
    point = GpsPoint(
        vehicle_id=raw["vehicle_id"],
        latitude=float(raw["latitude"]),
        longitude=float(raw["longitude"]),
        speed_kmh=float(raw["speed"]),
        timestamp=ts,
        source=raw.get("source", "device"),
        trip_id=raw.get("trip_id"),
    )

    zones = [_zone_from_dict(item) for item in repo.list("geozones")]
    matched = [z for z in zones if point_in_zone(point.latitude, point.longitude, z)]
    zone = next((z for z in matched if z.forbidden), matched[0] if matched else None)
    limit = zone.speed_limit_kmh if zone and zone.speed_limit_kmh else settings.speed_limit_kmh
    violation = check_speed(point, limit, zone.geozone_id if zone else None)

    repo.add("gps_points", uuid4().hex, {
        "vehicle_id": point.vehicle_id,
        "latitude": point.latitude,
        "longitude": point.longitude,
        "speed_kmh": point.speed_kmh,
        "timestamp": ts.isoformat(),
        "source": point.source,
        "trip_id": point.trip_id,
    })

    if violation:
        repo.add("speed_violations", uuid4().hex, {
            "vehicle_id": violation.vehicle_id,
            "actual_kmh": violation.actual_kmh,
            "allowed_kmh": violation.allowed_kmh,
            "timestamp": violation.timestamp.isoformat(),
            "latitude": violation.latitude,
            "longitude": violation.longitude,
            "geozone_id": violation.geozone_id,
        })

    _track_geozone_events(repo, point, zone)

    return {
        "accepted": 1,
        "geozone_id": zone.geozone_id if zone else None,
        "speed_violation": violation is not None,
    }


def _track_geozone_events(repo, point, zone):
    zone_id = zone.geozone_id if zone else None
    previous = [item for item in repo.list("geozone_events")
                if item["vehicle_id"] == point.vehicle_id]
    last = max(previous, key=lambda e: e["timestamp"], default=None)
    last_id = (last["geozone_id"] if last and last["event"] in ("enter", "forbidden_visit")
               else None)
    if last_id == zone_id:
        return

    if last_id:
        duration = max(
            (parse_timestamp(point.timestamp) - parse_timestamp(last["timestamp"])).total_seconds() / 60,
            0.0,
        )
        repo.add("geozone_events", uuid4().hex, {
            "vehicle_id": point.vehicle_id,
            "geozone_id": last_id,
            "event": "exit",
            "timestamp": point.timestamp.isoformat(),
            "duration_minutes": round(duration, 2),
        })

    if zone_id:
        event = "forbidden_visit" if zone.forbidden else "enter"
        repo.add("geozone_events", uuid4().hex, {
            "vehicle_id": point.vehicle_id,
            "geozone_id": zone_id,
            "event": event,
            "timestamp": point.timestamp.isoformat(),
            "duration_minutes": 0.0,
            "forbidden": bool(zone.forbidden),
        })
