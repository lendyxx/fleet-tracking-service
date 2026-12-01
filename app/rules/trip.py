"""Правила поездки: платное ожидание начинается только после «Я на месте»."""
import math

from app.rules.mileage import mileage_km


def paid_waiting_minutes(arrival_time, end_time, rounding="ceil_minute"):
    if end_time < arrival_time:
        raise ValueError("Время завершения раньше времени прибытия")
    seconds = (end_time - arrival_time).total_seconds()
    if rounding == "ceil_minute":
        return math.ceil(seconds / 60)
    if rounding == "round_minute":
        return round(seconds / 60)
    raise ValueError("Неизвестное правило округления: %s" % rounding)


def paid_waiting_cost_rub(minutes, tariff_rub_per_minute):
    return round(minutes * tariff_rub_per_minute, 2)


def trip_mileage_km(points, trip_id):
    return mileage_km([p for p in points if p.trip_id == trip_id])
