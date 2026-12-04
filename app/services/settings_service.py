"""Настройки, хранящиеся в Firestore и перекрывающие значения из окружения."""
from dataclasses import asdict, replace

from app.settings import Settings


def effective_settings(repo, base=None):
    base = base or Settings()
    stored = repo.get("settings", "runtime") or {}
    fields = {k: v for k, v in stored.items() if k in base.__dataclass_fields__}
    return replace(base, **fields)


def save_settings(repo, values):
    current = dict(repo.get("settings", "runtime") or {})
    allowed = Settings().__dataclass_fields__
    current.update({k: v for k, v in values.items() if k in allowed})
    repo.add("settings", "runtime", current)
    return {k: current[k] for k in allowed if k in current}


def public_settings(repo, base=None):
    return asdict(effective_settings(repo, base))
