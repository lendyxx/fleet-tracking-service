"""Настройки: только окружение, без внешних библиотек в ядре."""
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    speed_limit_kmh: float = 60.0
    max_plausible_speed_kmh: float = 200.0
    max_future_timestamp_minutes: float = 5.0
    idle_threshold_minutes: float = 10.0
    idle_speed_kmh: float = 2.0
    idle_radius_meters: float = 50.0
    paid_waiting_tariff_rub_per_minute: float = 10.0
    paid_waiting_rounding: str = "ceil_minute"
    simulator_interval_seconds: float = 2.0

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env

        def number(name, default):
            return float(env.get(name, default))

        return cls(
            speed_limit_kmh=number("SPEED_LIMIT_KMH", cls.speed_limit_kmh),
            max_plausible_speed_kmh=number(
                "MAX_PLAUSIBLE_SPEED_KMH", cls.max_plausible_speed_kmh
            ),
            max_future_timestamp_minutes=number(
                "MAX_FUTURE_TIMESTAMP_MINUTES", cls.max_future_timestamp_minutes
            ),
            idle_threshold_minutes=number(
                "IDLE_THRESHOLD_MINUTES", cls.idle_threshold_minutes
            ),
            idle_speed_kmh=number("IDLE_SPEED_KMH", cls.idle_speed_kmh),
            idle_radius_meters=number("IDLE_RADIUS_METERS", cls.idle_radius_meters),
            paid_waiting_tariff_rub_per_minute=number(
                "PAID_WAITING_TARIFF_RUB_PER_MINUTE",
                cls.paid_waiting_tariff_rub_per_minute,
            ),
            paid_waiting_rounding=env.get(
                "PAID_WAITING_ROUNDING", cls.paid_waiting_rounding
            ),
            simulator_interval_seconds=number(
                "SIMULATOR_INTERVAL_SECONDS", cls.simulator_interval_seconds
            ),
        )
