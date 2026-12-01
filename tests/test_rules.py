from datetime import datetime, timedelta, timezone

import pytest

from app.domain import GeoZone, GpsPoint
from app.rules.geo import distance_m, point_in_circle, point_in_polygon, zone_containing
from app.rules.idle import find_idle_events
from app.rules.mileage import mileage_for_period, mileage_km
from app.rules.speed import check_speed
from app.rules.trip import paid_waiting_cost_rub, paid_waiting_minutes, trip_mileage_km
from app.settings import Settings
from app.validation import validate_gps_point

BASE = datetime(2026, 10, 24, 10, 0, tzinfo=timezone.utc)
SETTINGS = Settings()


def point(lat, lon, speed=40, minute=0, vehicle_id="car-001", trip_id=None):
    return GpsPoint(
        vehicle_id=vehicle_id,
        latitude=lat,
        longitude=lon,
        speed_kmh=speed,
        timestamp=BASE + timedelta(minutes=minute),
        trip_id=trip_id,
    )


def raw_point():
    return {
        "vehicle_id": "car-001",
        "latitude": 55.75,
        "longitude": 37.61,
        "speed": 40,
        "timestamp": "2026-10-24T10:00:00Z",
    }


# --- валидация: границы и ошибки ---

@pytest.mark.parametrize("lat,lon,ok", [
    (90, 180, True),
    (-90, -180, True),
    (90.1, 0, False),
    (0, -180.1, False),
])
def test_coordinate_boundaries(lat, lon, ok):
    p = raw_point()
    p["latitude"], p["longitude"] = lat, lon
    assert validate_gps_point(p, now=BASE)[0] is ok


def test_missing_required_field():
    p = raw_point()
    del p["speed"]
    ok, reason = validate_gps_point(p, now=BASE)
    assert not ok and "speed" in reason


def test_malformed_timestamp():
    p = raw_point()
    p["timestamp"] = "not-a-date"
    ok, reason = validate_gps_point(p, now=BASE)
    assert not ok and "метка" in reason


def test_future_timestamp():
    p = raw_point()
    p["timestamp"] = (BASE + timedelta(minutes=10)).isoformat()
    ok, reason = validate_gps_point(p, now=BASE)
    assert not ok and "будущего" in reason


def test_unknown_vehicle():
    ok, reason = validate_gps_point(raw_point(), now=BASE, vehicle_ids={"car-002"})
    assert not ok and "Неизвестное" in reason


def test_speed_above_plausible_limit():
    p = raw_point()
    p["speed"] = 300
    ok, reason = validate_gps_point(p, now=BASE)
    assert not ok and "выше допустимой" in reason


# --- геозоны ---

def test_distance_one_degree_latitude():
    assert distance_m(0, 0, 1, 0) == pytest.approx(111195, abs=20)


def test_circle_inside_and_outside():
    zone = GeoZone("z1", "Парк", "circle", center=(55.75, 37.61), radius_m=1000)
    assert point_in_circle(55.751, 37.61, zone)
    assert not point_in_circle(55.80, 37.61, zone)


def test_polygon_inside_and_outside():
    square = ((55.0, 37.0), (55.0, 38.0), (56.0, 38.0), (56.0, 37.0))
    zone = GeoZone("z2", "Квадрат", "polygon", vertices=square, forbidden=True)
    assert point_in_polygon(55.5, 37.5, square)
    assert not point_in_polygon(57.0, 37.5, square)
    assert zone_containing(55.5, 37.5, [zone]) is zone


# --- скорость ---

def test_speed_limit_boundary():
    assert check_speed(point(55.75, 37.61, 60), 60) is None
    violation = check_speed(point(55.75, 37.61, 61), 60, "z1")
    assert violation is not None
    assert violation.actual_kmh == 61 and violation.geozone_id == "z1"


# --- простой ---

def test_idle_detected_after_threshold():
    points = [point(55.75, 37.61, 0, minute) for minute in range(12)]
    events = find_idle_events(points, SETTINGS)
    assert len(events) == 1 and events[0].duration_minutes == 11


def test_short_stop_is_not_idle():
    points = [point(55.75, 37.61, 0, minute) for minute in range(5)]
    assert find_idle_events(points, SETTINGS) == []


# --- пробег ---

def test_mileage_sums_segments():
    points = [point(55.75, 37.61, minute=0), point(55.75, 37.62, minute=2)]
    assert mileage_km(points) == pytest.approx(0.627, abs=0.005)


def test_mileage_for_period_filters_points():
    points = [point(55.75, 37.61, minute=0), point(55.75, 37.62, minute=30)]
    assert mileage_for_period(points, BASE + timedelta(minutes=20), BASE + timedelta(minutes=40)) == 0


# --- поездка и платное ожидание ---

def test_paid_waiting_rounds_up_to_minutes():
    minutes = paid_waiting_minutes(BASE, BASE + timedelta(seconds=751), "ceil_minute")
    assert minutes == 13
    assert paid_waiting_cost_rub(minutes, 10) == 130


def test_paid_waiting_requires_correct_order():
    with pytest.raises(ValueError):
        paid_waiting_minutes(BASE, BASE - timedelta(minutes=1))


def test_trip_mileage_filters_by_trip_id():
    points = [
        point(55.75, 37.61, minute=0, trip_id="t1"),
        point(55.75, 37.62, minute=2, trip_id="t1"),
        point(55.75, 37.63, minute=4, trip_id="t2"),
    ]
    assert trip_mileage_km(points, "t1") == pytest.approx(0.627, abs=0.005)
