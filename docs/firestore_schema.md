# Схема Firestore

 Firestore — документная БД, поэтому вместо `db/init.sql` схема фиксируется этим файлом и тестами репозитория. Связи — по `id` (строковый ключ документа), внешних ключей на уровне СУБД нет.

## Коллекции

| Коллекция | Ключ | Основные поля |
|---|---|---|
| `users` | `uid` Firebase Auth | `email`, `role` (`admin` / `operator`), `display_name`, `active` |
| `vehicles` | `vehicle_id` | `code` (ключ из 1С), `Наименование`, `ГосНомер`, `VIN`, `Марка`, `Модель`, `ГодВыпуска`, `ТипТС`, `ТипТоплива`, `ОбъемДвигателя`, `Статус`, `Водитель`, `Пробег`, `source` |
| `drivers` | `driver_id` | `code` (ключ из 1С), `ФИО`, `Телефон`, `НомерПрав`, `КатегорияПрав`, `ДатаПриема`, `Активен`, `source` |
| `geozones` | `geozone_id` | `name`, `type` (`circle` / `polygon`), `center`, `radius_m`, `vertices`, `speed_limit_kmh`, `forbidden` |
| `gps_points` | авто-ID | `vehicle_id`, `latitude`, `longitude`, `speed_kmh`, `timestamp`, `source` (`device` / `simulator`), `trip_id` |
| `rejected_gps_points` | авто-ID | те же поля + `reason`, `received_at` |
| `trips` | `trip_id` | `vehicle_id`, `operator_uid`, `start_time`, `arrival_time`, `end_time`, `status`, `mileage_km`, `paid_waiting_minutes`, `paid_waiting_cost_rub` |
| `idle_events` | авто-ID | `vehicle_id`, `start_time`, `end_time`, `duration_min`, `latitude`, `longitude` |
| `speed_violations` | авто-ID | `vehicle_id`, `actual_kmh`, `allowed_kmh`, `timestamp`, `latitude`, `longitude`, `geozone_id` |
| `geozone_events` | авто-ID | `vehicle_id`, `geozone_id`, `event` (`enter` / `exit`), `timestamp`, `duration_min` |
| `settings` | `name` | `value`, `updated_at` |
| `integration_logs` | авто-ID | `direction`, `file_name`, `processed`, `created`, `updated`, `errors`, `started_at`, `finished_at` |

## Связи (логические)

```mermaid
erDiagram
    VEHICLES ||--o{ GPS_POINTS : "vehicle_id"
    VEHICLES ||--o{ TRIPS : "vehicle_id"
    TRIPS ||--o{ IDLE_EVENTS : "trip_id"
    TRIPS ||--o{ SPEED_VIOLATIONS : "trip_id"
    GEOZONES ||--o{ GEOZONE_EVENTS : "geozone_id"
    GEOZONES ||--o{ SPEED_VIOLATIONS : "geozone_id"
    USERS ||--o{ TRIPS : "operator_uid"
```

## Правила хранения

- Отклонённые точки попадают только в `rejected_gps_points`, никогда — в `gps_points`.
- Точки симулятора помечаются `source="simulator"` и используют отдельные тестовые `vehicle_id` (префикс `sim-`).
- Импорт из 1С идемпотентен по `code`; результат каждой попытки пишется в `integration_logs`.
- Пользователи хранятся в Firebase Auth; роль дублируется в `users.role` и проверяется сервером.
