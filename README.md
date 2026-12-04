# Сервис трекинга автопарка

**Тема:** Разработка сервиса трекинга автопарка с валидацией геозон, скоростей и расчётом пробега/простоев.

REST API на Python/FastAPI, хранилище Firebase Firestore, GPS-симулятор, интерфейс на React/TypeScript с картой OpenStreetMap, файловый обмен с 1С.

Документы: [архитектура](docs/architecture.mmd), [схема Firestore](docs/firestore_schema.md), [решения и параметры](docs/decisions.md), [материалы к защите](docs/presentation.md), [пояснительная записка](docs/Пояснительная_записка.docx).

---

## Инструкция запуска (Windows)

### Что нужно

- Python 3.10+ (проверено на 3.12/3.14);
- Node.js 18+ (проверено на 24);
- интернет — для установки зависимостей и работы Firebase;
- Docker Desktop — **не обязательно**, нужен только для проверки в контейнере.

### Вариант 1. Полный режим (Firebase, как на защите)

1. Склонируйте репозиторий (или откройте существующую папку):
   ```
   git clone https://gitlab.com/n.gurov123/fleet-tracking-service.git
   cd fleet-tracking-service
   ```
2. Положите сервисный ключ Firebase в корень проекта под именем `service-account.json`.
   Ключ **не хранится в Git** — его нужно взять у автора проекта.
3. Запустите:
   ```
   start_demo.bat
   ```
   Скрипт сам создаст виртуальное окружение, установит зависимости, создаст `.env` из `.env.example`, поднимет API и интерфейс.
4. Откройте **http://localhost:5173**.
5. Войдите:
   - администратор: `<логин>` / `[удалено]`;
   - оператор: `<логин>` / `[удалено]`.

API-документация: **http://localhost:8000/docs**.

Остановка: закройте два окна консоли `Fleet API` и `Fleet UI`.

### Вариант 2. Демо без Firebase и без интернета

1. Не кладите `service-account.json` и удалите из `.env` строку `GOOGLE_APPLICATION_CREDENTIALS`.
2. Запустите `start_demo.bat`.
3. На экране входа нажмите **«Администратор»** или **«Оператор»** в блоке «Демо-режим».

В этом режиме данные хранятся в памяти процесса; после перезапуска вернётся исходный набор.

### Ручной запуск (если не хотите использовать .bat)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Во втором терминале:

```
cd frontend
npm install
npm run dev
```

---

## Слои

1. Вход: GPS-симулятор (`app/simulator.py`).
2. Проверка: обязательные поля, диапазоны, время, существование машины (`app/validation.py`).
3. Расчёт и правила: пробег, поездки, простои, скорость, геозоны (`app/rules/`, `app/services/`).
4. Хранение: Firebase Firestore (`app/repositories/`).
5. REST API и права: `admin` / `operator`, проверка на сервере (`app/api/`).
6. Отчёты: пробег, простои, нарушения, геозоны, платное ожидание (`app/services/reports.py`).
7. Тесты: pytest (`tests/`).

---

## Проверки

```
python -m pytest -q
python -m flake8 app tests --max-line-length=120
```

Ожидаемый результат: `53 passed, 1 skipped` и пустой вывод линтера.

Docker (проверка в контейнере):

```
docker compose build
docker compose run --rm --no-deps api python -m pytest -q
docker compose up --build -d
docker compose down
```

Для Firestore-эмулятора: задайте `FIRESTORE_EMULATOR_HOST=firestore:8080` в `.env` и запустите `docker compose --profile firebase up --build`. Интеграционный тест включается так:

```
$env:RUN_FIRESTORE_TESTS=1; $env:FIRESTORE_EMULATOR_HOST='localhost:8080'
python -m pytest -q
```

Pipeline GitLab требует верификации аккаунта, поэтому те же проверки запускаются локально — это допустимо по методичке 7. Файл `.gitlab-ci.yml` оставлен без изменений.

---

## Симулятор и отчёты

```
python -m app.simulator --api http://localhost:8000 --count 50 --seed 42 --email <логин> --password [удалено]
```

Точки помечаются `source="simulator"`. В наборе есть заведомо некорректные точки — API отклоняет их с причиной и сохраняет отдельно.

Отчёты: `/reports/summary`, `/reports/mileage`, `/reports/idle`, `/reports/speed-violations`, `/reports/geozone-events`, `/reports/forbidden-visits`, `/reports/trips`, `/reports/paid-waiting`.
Экспорт: `/reports/export?report=mileage` (CSV, `;`, UTF-8 с BOM).

---

## Обмен с 1С

- `POST /integration/import1c` с телом `{}` импортирует автомобили, с `{"kind":"drivers"}` — водителей.
- `POST /integration/export1c` создаёт `exchange/svodka_dlya_1c.csv`.
- Сервис не изменяет базу 1С; каждая операция пишется в `integration_logs`.
- Колонки CSV соответствуют реальным реквизитам конфигурации «Такси». Образцы — в `exchange/`, инструкция выгрузки — `docs/1c_export_processing.txt`.

---

## Firebase Auth

1. В Firebase Console включите **Authentication → Sign-in method → Email/Password**.
2. Web API Key уже указан в `.env.example`; при необходимости обновите `FIREBASE_WEB_API_KEY`.
3. Пользователи создаются через Admin SDK, роль хранится в custom claim `role` (`admin` / `operator`).
4. API проверяет ID-токен в заголовке `Authorization: Bearer ...`; при истечении фронтенд обновляет его через `/auth/refresh`.

---

## Структура

| Путь | Назначение |
|---|---|
| `app/` | код приложения; правила проверки не обращаются к БД |
| `app/rules/` | чистые правила расчёта |
| `app/services/` | сценарии приёма GPS, поездок, отчётов, управления |
| `app/repositories/` | интерфейс хранилища, in-memory и Firebase |
| `app/api/` | маршруты, авторизация и проверка ролей |
| `app/integration/` | импорт и экспорт CSV для 1С |
| `frontend/` | React + TypeScript + Leaflet |
| `tests/` | автотесты ядра, адаптеров и интеграции |
| `docs/` | архитектура, схема БД, решения, защита |
| `exchange/` | образцы и файлы обмена с 1С |
| `.gitlab/`, `.vscode/` | шаблоны GitLab и задачи VS Code |
| `start_demo.bat` | запуск всего стенда одной командой |
