# Сервис трекинга автопарка

**Тема:** Разработка сервиса трекинга автопарка с валидацией геозон, скоростей и расчётом пробега/простоев.

REST API на Python/FastAPI с хранилищем Firebase Firestore. Источник GPS-данных — встроенный симулятор. Обмен с 1С идёт файлами CSV.

> Реализованы валидация GPS, правила геозон/скорости/пробега/простоев, поездки с платным ожиданием, отчёты, симулятор, API с ролями, фронтенд и файловый обмен с 1С. Точный формат выгрузки 1С и Firebase-аккаунт предоставляются отдельно.

## Слои

1. Вход: GPS-симулятор (`app/simulator.py`).
2. Проверка: обязательные поля, диапазоны, время, существование машины (`app/validation.py`).
3. Расчёт и правила: пробег, поездки, простои, скорость, геозоны (`app/services/`, `app/rules/`).
4. Хранение: Firebase Firestore (`app/repositories/`).
5. REST API и права: `admin` / `operator`, проверка на сервере (`app/api/`).
6. Отчёты: пробег, простои, нарушения, геозоны, платное ожидание.
7. Тесты: pytest (`tests/`).

Детали: [архитектура](docs/architecture.mmd), [схема Firestore](docs/firestore_schema.md), [решения и параметры](docs/decisions.md).

## Подготовка

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Для локальной работы без Firebase тесты используют репозиторий в памяти. Для работы с Firestore задайте `GOOGLE_APPLICATION_CREDENTIALS` или `FIRESTORE_EMULATOR_HOST`.

## Запуск и проверка

```
python -m uvicorn app.main:app --reload
python -m pytest -v
python -m flake8 app tests --max-line-length=120
```

Docker (одна команда, локальный режим без Firebase):

```
docker compose up --build -d
docker compose run --rm --no-deps api python -m pytest -q
docker compose down
```

Для работы с Firestore: в `.env` задайте `FIRESTORE_EMULATOR_HOST=firestore:8080` и запустите `docker compose --profile firebase up --build`. Образ эмулятора тяжёлый — нужно несколько ГБ свободного места на диске. Интеграционный тест репозитория включается так:

```
$env:RUN_FIRESTORE_TESTS=1; $env:FIRESTORE_EMULATOR_HOST='localhost:8080'
python -m pytest -q
```

Документация API: http://localhost:8000/docs.

## Проверки вместо GitLab CI

Pipeline на gitlab.com не запускается, пока не пройдена верификация аккаунта GitLab (shared runners недоступны). Это ограничение учётной записи, а не ошибка проекта. Согласно методичке 7, те же проверки запускаются локально и являются доказательством работоспособности:

```
python -m flake8 app tests --max-line-length=120
python -m pytest -q
docker compose build
docker compose run --rm --no-deps api python -m pytest -q
```

Файл `.gitlab-ci.yml` оставлен: после верификации аккаунта pipeline запустится без изменений.

## Демонстрация на другом компьютере

Нужны: Python 3.10+, Node.js 18+, интернет для установки зависимостей.

**Полный режим (Firebase, как у автора):**
1. Склонируйте репозиторий: `git clone https://gitlab.com/n.gurov123/fleet-tracking-service.git`.
2. Скопируйте сервисный ключ Firebase в корень проекта под именем `service-account.json` (он не лежит в Git).
3. Запустите `start_demo.bat` — он создаст `.venv`, поставит зависимости, сделает `.env` из `.env.example`, поднимет API и фронтенд.
4. Откройте http://localhost:5173 и войдите как `<логин> / [удалено]` или `<логин> / [удалено]`.

**Демо без Firebase и интернета:** не кладите `service-account.json` и удалите строку `GOOGLE_APPLICATION_CREDENTIALS` из `.env`. На экране входа нажмите «Администратор» или «Оператор» в блоке «Демо-режим». Данные будут в памяти процесса и сбросятся после перезапуска.

**Проверка без UI:** `python -m pytest -q`, `python -m flake8 app tests --max-line-length=120`, `docker compose run --rm --no-deps api python -m pytest -q`.

## Firebase Auth

1. В Firebase Console включите **Authentication → Sign-in method → Email/Password**.
2. Скопируйте **Project settings → General → Web API Key** в `FIREBASE_WEB_API_KEY` в `.env`.
3. Создайте пользователей через Admin SDK и назначьте custom claim `role` (`admin` или `operator`). Без claim пользователь считается оператором.
4. Войдите через форму на фронтенде или `POST /auth/login`. API проверяет Firebase ID-токен в заголовке `Authorization: Bearer ...`; права проверяются на сервере.

Приложение использует сервисный ключ из `GOOGLE_APPLICATION_CREDENTIALS` и Firestore проекта `FIREBASE_PROJECT_ID`.


## Структура

| Путь | Назначение |
|---|---|
| `app/` | код приложения; правила проверки не обращаются к БД |
| `tests/` | автотесты ядра, адаптеров и интеграции |
| `docs/` | архитектура, схема БД, принятые решения |
| `exchange/` | образцы файлов обмена с 1С (формат: CSV, `;`, UTF-8) |
| `.gitlab/` | шаблоны задач и merge request |
| `.vscode/` | задачи запуска API и тестов |

## Симулятор и отчёты

```
python -m app.simulator --api http://localhost:8000 --count 50 --seed 42
```

Точки помечаются `source="simulator"`; в наборе есть заведомо некорректные точки, которые API отклоняет с причиной. Отчёты доступны через `/reports/summary`, `/reports/mileage`, `/reports/idle`, `/reports/speed-violations`, `/reports/geozone-events`, `/reports/trips`, `/reports/paid-waiting`. Экспорт: `/reports/export?report=mileage` (CSV, `;`, UTF-8 с BOM).

## Обмен с 1С

1С → сервис: `POST /integration/import1c` с телом `{}` (автомобили) или `{"kind":"drivers"}` (водители). Колонки CSV соответствуют реальным реквизитам конфигурации «Такси»; образцы лежат в `exchange/`. Сервис → файл `exchange/svodka_dlya_1c.csv`: `POST /integration/export1c`. Сервис не изменяет базу 1С напрямую. Каждая операция пишется в `integration_logs`.

## Фронтенд

```
cd frontend
npm install
npm run dev
```

Откройте http://localhost:5173. Для работы с удалённым API задайте `VITE_API_URL`. Интерфейс использует те же роли через заголовок `X-Role` (локальный режим без Firebase).
