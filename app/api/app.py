"""Фабрика приложения: все зависимости передаются аргументами."""
import os
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import User
from app.integration import onec
from app.domain import InvalidGpsPoint
from app.rules.mileage import mileage_for_period, mileage_km
from app.services import gps, reports, settings_service, trips
from app.services.admin import InMemoryUserAdmin
from app.settings import Settings
from app.validation import parse_timestamp


EXCHANGE_DIR = Path(__file__).resolve().parents[2] / "exchange"


def create_app(repo, settings=None, verify_token=None, user_admin=None):
    settings = settings or Settings()
    user_admin = user_admin or InMemoryUserAdmin([
        {"uid": "dev-admin", "email": "<логин>", "role": "admin"},
        {"uid": "dev-operator", "email": "<логин>", "role": "operator"},
    ])
    if verify_token is None:
        raise ValueError("Не задана проверка токена")

    app = FastAPI(
        title="Сервис трекинга автопарка",
        description="GPS, геозоны, скорости, пробег, простои и поездки.",
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def current_user(authorization: str = Header(None), x_role: str = Header(None, alias="X-Role")):
        token = None
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization.split(None, 1)[1]
        elif x_role:
            token = x_role
        if not token:
            raise HTTPException(status_code=401, detail="Требуется авторизация")
        return verify_token(token)

    def require(user, *roles):
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Недостаточно прав")

    @app.post("/auth/login")
    def login(body: dict):
        api_key = os.getenv("FIREBASE_WEB_API_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="Не задан FIREBASE_WEB_API_KEY")
        try:
            response = httpx.post(
                "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
                params={"key": api_key},
                json={"email": body.get("email"), "password": body.get("password"),
                      "returnSecureToken": True},
                timeout=10.0,
            )
        except httpx.HTTPError:
            raise HTTPException(status_code=503, detail="Firebase Auth недоступен")
        if response.status_code != 200:
            raise HTTPException(status_code=401, detail="Неверный email или пароль")
        payload = response.json()
        return {"id_token": payload["idToken"], "refresh_token": payload.get("refreshToken", ""),
                "email": payload["email"]}

    @app.post("/auth/refresh")
    def refresh_token(body: dict):
        api_key = os.getenv("FIREBASE_WEB_API_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="Не задан FIREBASE_WEB_API_KEY")
        try:
            response = httpx.post(
                "https://securetoken.googleapis.com/v1/token",
                params={"key": api_key},
                json={"grant_type": "refresh_token",
                      "refresh_token": body.get("refresh_token")},
                timeout=10.0,
            )
        except httpx.HTTPError:
            raise HTTPException(status_code=503, detail="Firebase Auth недоступен")
        if response.status_code != 200:
            raise HTTPException(status_code=401, detail="Сессия истекла")
        payload = response.json()
        return {"id_token": payload["id_token"], "refresh_token": payload.get("refresh_token", "")}

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "fleet-tracking"}

    @app.get("/vehicles")
    def list_vehicles(user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return repo.list("vehicles")

    @app.post("/vehicles", status_code=201)
    def create_vehicle(body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        vehicle_id = body.get("vehicle_id")
        if not vehicle_id:
            raise HTTPException(status_code=422, detail="Не хватает vehicle_id")
        repo.add("vehicles", vehicle_id, body)
        return repo.get("vehicles", vehicle_id)

    @app.put("/vehicles/{vehicle_id}")
    def update_vehicle(vehicle_id: str, body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        if repo.get("vehicles", vehicle_id) is None:
            raise HTTPException(status_code=404, detail="Автомобиль не найден")
        repo.add("vehicles", vehicle_id, {**body, "vehicle_id": vehicle_id})
        return repo.get("vehicles", vehicle_id)

    @app.delete("/vehicles/{vehicle_id}", status_code=204)
    def delete_vehicle(vehicle_id: str, user: User = Depends(current_user)):
        require(user, "admin")
        if repo.get("vehicles", vehicle_id) is None:
            raise HTTPException(status_code=404, detail="Автомобиль не найден")
        repo.delete("vehicles", vehicle_id)
        return None

    @app.get("/geozones")
    def list_geozones(user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return repo.list("geozones")

    @app.post("/geozones", status_code=201)
    def create_geozone(body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        zone_id = body.get("geozone_id")
        if not zone_id or body.get("type") not in ("circle", "polygon"):
            raise HTTPException(status_code=422, detail="Некорректная геозона")
        repo.add("geozones", zone_id, body)
        return repo.get("geozones", zone_id)

    @app.put("/geozones/{zone_id}")
    def update_geozone(zone_id: str, body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        if repo.get("geozones", zone_id) is None:
            raise HTTPException(status_code=404, detail="Геозона не найдена")
        repo.add("geozones", zone_id, {**body, "geozone_id": zone_id})
        return repo.get("geozones", zone_id)

    @app.delete("/geozones/{zone_id}", status_code=204)
    def delete_geozone(zone_id: str, user: User = Depends(current_user)):
        require(user, "admin")
        if repo.get("geozones", zone_id) is None:
            raise HTTPException(status_code=404, detail="Геозона не найдена")
        repo.delete("geozones", zone_id)
        return None

    @app.post("/gps/points", status_code=201)
    def post_gps_point(body: dict, user: User = Depends(current_user)):
        require(user, "admin", "operator")
        try:
            return gps.ingest(repo, settings_service.effective_settings(repo, settings), body)
        except InvalidGpsPoint as error:
            raise HTTPException(status_code=422, detail=str(error))

    @app.get("/gps/points")
    def list_gps_points(vehicle_id: str = None, user: User = Depends(current_user)):
        require(user, "admin", "operator")
        items = repo.list("gps_points")
        if vehicle_id:
            items = [p for p in items if p["vehicle_id"] == vehicle_id]
        return items[-200:]

    @app.post("/trips/start", status_code=201)
    def start_trip(body: dict, user: User = Depends(current_user)):
        require(user, "admin", "operator")
        vehicle_id = body.get("vehicle_id")
        if not vehicle_id:
            raise HTTPException(status_code=422, detail="Не хватает vehicle_id")
        return {"trip_id": trips.start_trip(repo, vehicle_id, user.uid)}

    @app.post("/trips/{trip_id}/arrive")
    def arrive(trip_id: str, user: User = Depends(current_user)):
        require(user, "admin", "operator")
        try:
            return trips.arrive(repo, trip_id)
        except InvalidGpsPoint as error:
            raise HTTPException(status_code=422, detail=str(error))

    @app.post("/trips/{trip_id}/finish")
    def finish_trip(trip_id: str, user: User = Depends(current_user)):
        require(user, "admin", "operator")
        try:
            return trips.finish_trip(repo, settings_service.effective_settings(repo, settings), trip_id)
        except InvalidGpsPoint as error:
            raise HTTPException(status_code=422, detail=str(error))

    def as_points(items):
        from app.domain import GpsPoint
        return [GpsPoint(
            vehicle_id=p["vehicle_id"], latitude=p["latitude"], longitude=p["longitude"],
            speed_kmh=p["speed_kmh"], timestamp=parse_timestamp(p["timestamp"]),
        ) for p in items]

    @app.get("/reports/mileage")
    def report_mileage(vehicle_id: str = None, start: str = None, end: str = None,
                       user: User = Depends(current_user)):
        require(user, "admin", "operator")
        items = repo.list("gps_points")
        if vehicle_id:
            items = [p for p in items if p["vehicle_id"] == vehicle_id]
        points = as_points(items)
        if start and end:
            total = mileage_for_period(points, parse_timestamp(start), parse_timestamp(end))
        else:
            total = mileage_km(points)
        return {"vehicle_id": vehicle_id, "mileage_km": total}

    def report_params(vehicle_id, geozone_id, start, end):
        return {"vehicle_id": vehicle_id, "geozone_id": geozone_id,
                "start": start, "end": end}

    @app.get("/reports/summary")
    def report_summary(user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.fleet_summary(repo)[0]

    @app.get("/reports/idle")
    def report_idle(vehicle_id: str = None, start: str = None, end: str = None,
                    user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.idle_report(repo, **report_params(vehicle_id, None, start, end))

    @app.get("/reports/speed-violations")
    def report_violations(vehicle_id: str = None, geozone_id: str = None,
                          start: str = None, end: str = None,
                          user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.speed_violations_report(
            repo, **report_params(vehicle_id, geozone_id, start, end)
        )

    @app.get("/reports/geozone-events")
    def report_geozones(vehicle_id: str = None, geozone_id: str = None,
                        start: str = None, end: str = None,
                        user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.geozone_events_report(
            repo, **report_params(vehicle_id, geozone_id, start, end)
        )

    @app.get("/reports/forbidden-visits")
    def report_forbidden(vehicle_id: str = None, geozone_id: str = None,
                         start: str = None, end: str = None,
                         user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.forbidden_visits_report(
            repo, **report_params(vehicle_id, geozone_id, start, end)
        )

    @app.get("/reports/trips")
    def report_trips(vehicle_id: str = None, start: str = None, end: str = None,
                     user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.trips_report(repo, **report_params(vehicle_id, None, start, end))

    @app.get("/reports/paid-waiting")
    def report_waiting(user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return reports.paid_waiting_report(repo)

    @app.post("/integration/import1c")
    def import_from_1c(body: dict = None, user: User = Depends(current_user)):
        require(user, "admin")
        body = body or {}
        kind = body.get("kind", "vehicles")
        if kind not in ("vehicles", "drivers"):
            raise HTTPException(status_code=422, detail="Неизвестный вид справочника")
        default_file = ("spravochnik_avtomobiley.example.csv" if kind == "vehicles"
                        else "spravochnik_voditeley.example.csv")
        name = body.get("file", default_file)
        path = (EXCHANGE_DIR / name).resolve()
        if path.parent != EXCHANGE_DIR.resolve() or not path.is_file():
            raise HTTPException(status_code=404, detail="Файл обмена не найден")
        importer = onec.import_vehicles if kind == "vehicles" else onec.import_drivers
        return importer(repo, path)

    @app.post("/integration/export1c")
    def export_to_1c(user: User = Depends(current_user)):
        require(user, "admin")
        return onec.export_summary(repo, EXCHANGE_DIR / "svodka_dlya_1c.csv")

    @app.get("/reports/export")
    def export_report(report: str = Query(...),
                      vehicle_id: str = None, geozone_id: str = None,
                      start: str = None, end: str = None,
                      user: User = Depends(current_user)):
        require(user, "admin", "operator")
        if report not in reports.REPORTS:
            raise HTTPException(status_code=404, detail="Неизвестный отчёт")
        rows = reports.REPORTS[report](repo, **report_params(
            vehicle_id, geozone_id, start, end
        ))
        return Response(
            content="\ufeff" + reports.to_csv(rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="%s.csv"' % report},
        )

    @app.get("/settings")
    def get_settings(user: User = Depends(current_user)):
        require(user, "admin", "operator")
        return settings_service.public_settings(repo, settings)

    @app.put("/settings")
    def put_settings(body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        return settings_service.save_settings(repo, body)

    @app.get("/users")
    def list_users(user: User = Depends(current_user)):
        require(user, "admin")
        return user_admin.list()

    @app.post("/users", status_code=201)
    def create_user(body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        if not body.get("email") or not body.get("password"):
            raise HTTPException(status_code=422, detail="Нужны email и пароль")
        if body.get("role") not in ("admin", "operator"):
            raise HTTPException(status_code=422, detail="Некорректная роль")
        try:
            return user_admin.create(body["email"], body["password"], body["role"])
        except Exception as error:
            raise HTTPException(status_code=400, detail=str(error))

    @app.put("/users/{uid}")
    def update_user(uid: str, body: dict, user: User = Depends(current_user)):
        require(user, "admin")
        if body.get("role") not in ("admin", "operator"):
            raise HTTPException(status_code=422, detail="Некорректная роль")
        try:
            return user_admin.set_role(uid, body["role"])
        except Exception as error:
            raise HTTPException(status_code=404, detail=str(error))

    @app.delete("/users/{uid}", status_code=204)
    def delete_user(uid: str, user: User = Depends(current_user)):
        require(user, "admin")
        try:
            user_admin.delete(uid)
        except Exception as error:
            raise HTTPException(status_code=404, detail=str(error))
        return None

    return app
