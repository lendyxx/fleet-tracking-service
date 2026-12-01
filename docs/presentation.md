# Материалы к защите

Репозиторий: https://gitlab.com/n.gurov123/fleet-tracking-service.git (Private, добавлен преподаватель).

## Проверка чистого клона (выполнена)

```
git clone https://gitlab.com/n.gurov123/fleet-tracking-service.git check
cd check
copy ..\fleet_tracking_service\.env .env
python -m pytest -q        # 47 passed, 1 skipped
docker compose up --build -d
docker compose run --rm --no-deps api python -m pytest -q
docker compose down
```

## Демонстрация (5–7 минут)

1. **Архитектура.** Показать `docs/architecture.mmd`: источник GPS → проверка → правила → Firestore → отчёты; отдельно симулятор, frontend и файловый обмен с 1С.
2. **Слои.** В `app/`: `validation.py` (чистая проверка), `rules/` (геозоны, скорость, пробег, простой, ожидание), `services/` (сценарии), `repositories/` (память/Firebase), `api/` (роли), `integration/` (1С).
3. **Сквозной сценарий.**
   - `docker compose up --build -d`;
   - `python -m app.simulator --api http://localhost:8000 --count 50 --seed 42`;
   - показать, что часть точек отклонена с причиной и лежит отдельно;
   - открыть http://localhost:8000/docs и выполнить `GET /reports/summary`.
4. **Правила.** Круг и полигон, вход/выход, зональный лимит скорости, простой 10 мин, платное ожидание после «Я на месте».
5. **Поездка.** `POST /trips/start` → `POST /trips/{id}/arrive` → `POST /trips/{id}/finish`; показать `paid_waiting_minutes` и стоимость.
6. **Отчёты и экспорт.** `/reports/export?report=mileage` — CSV с разделителем `;`.
7. **Тесты.** `python -m pytest -q` (47 passed, 1 skipped без эмулятора), `flake8`, запуск тестов в контейнере. Показать граничные случаи: широта 90/90.1, скорость 60/61, простой 11/5 минут. Pipeline в GitLab требует верификации аккаунта — показать локальный запуск тех же команд как доказательство (допущено методичкой 7).
8. **1С.** Показать образец CSV и журнал импорта. Отметить: точный формат ждём от реальной выгрузки.

## Возможные вопросы

- **Почему Firestore, а не SQL Server?** Выбор согласован с заказчиком; поэтому нет `db/init.sql`, схема описана в `docs/firestore_schema.md`.
- **Почему поездка ручная?** Так точнее моделируется платное ожидание; простой фиксируется отдельно и поездку не завершает. Расхождение с документом по теме зафиксировано в `docs/decisions.md`.
- **Где проверяются права?** В FastAPI-зависимостях на сервере; интерфейс только скрывает кнопки.
- **Откуда числа (60 км/ч, 10 ₽/мин)?** Это решения автора, вынесенные в настройки, а не требования методички.
- **Смешиваются ли тестовые данные с рабочими?** Нет: точки симулятора помечены `source="simulator"` и используют префикс `sim-`.
