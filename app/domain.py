"""Предметные объекты. Только стандартная библиотека."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class GpsPoint:
    vehicle_id: str
    latitude: float
    longitude: float
    speed_kmh: float
    timestamp: datetime
    source: str = "device"
    trip_id: str = None


@dataclass(frozen=True)
class GeoZone:
    geozone_id: str
    name: str
    type: str                      # circle | polygon
    center: tuple = None           # (lat, lon) для circle
    radius_m: float = 0.0
    vertices: tuple = ()           # ((lat, lon), ...) для polygon
    speed_limit_kmh: float = None
    forbidden: bool = False


@dataclass(frozen=True)
class SpeedViolation:
    vehicle_id: str
    actual_kmh: float
    allowed_kmh: float
    timestamp: datetime
    latitude: float
    longitude: float
    geozone_id: str = None


@dataclass(frozen=True)
class IdleEvent:
    vehicle_id: str
    start_time: datetime
    end_time: datetime
    duration_minutes: float
    latitude: float
    longitude: float


@dataclass(frozen=True)
class GeozoneEvent:
    vehicle_id: str
    geozone_id: str
    event: str                     # enter | exit
    timestamp: datetime
    duration_minutes: float = 0.0


@dataclass(frozen=True)
class Trip:
    vehicle_id: str
    operator_uid: str
    start_time: datetime
    arrival_time: datetime = None
    end_time: datetime = None
    status: str = "active"         # active | arrived | finished
    mileage_km: float = 0.0
    paid_waiting_minutes: int = 0
    paid_waiting_cost_rub: float = 0.0


class UnknownVehicle(Exception):
    pass


class InvalidGpsPoint(Exception):
    pass
