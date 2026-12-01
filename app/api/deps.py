"""Аутентификация и роли: проверка только на сервере."""
from dataclasses import dataclass

from fastapi import HTTPException


@dataclass(frozen=True)
class User:
    uid: str
    role: str


def firebase_verifier(token):
    from firebase_admin import auth

    try:
        decoded = auth.verify_id_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="Неверный или просроченный токен")
    return User(decoded["uid"], decoded.get("role", "operator"))


def dev_verifier(token):
    """Только для локального запуска без Firebase: заголовок X-Role."""
    if token not in ("admin", "operator"):
        raise HTTPException(status_code=401, detail="Укажите X-Role: admin или operator")
    return User("dev", token)
