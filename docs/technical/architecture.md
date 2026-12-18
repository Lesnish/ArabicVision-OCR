# Архитектура ArabicVision

[Схемы приложения и базы данных](../architecture.md)

Браузер загружает React и TypeScript, собранные esbuild. В основном режиме FastAPI выполняет обработку в одном приложении рядом с PostgreSQL. Для ноутбука это уменьшает число процессов. В отдельном режиме API делегирует распознавание и перевод двум внутренним HTTP-сервисам.

```mermaid
flowchart TD
 UI["React · личный кабинет"] --> API["FastAPI · проверка сессии"]
 API --> DB["PostgreSQL 17"]
 API --> OCR["OCR · обработка фото"]
 OCR --> Detect["PP-OCRv5 mobile det"]
 Detect --> Lines["Группировка по строкам"]
 Lines --> Rec["Arabic PP-OCRv5 mobile rec"]
 OCR --> Block["Tesseract · книжная страница"]
 API --> Search["Словарь · отбор и ранжирование"]
 Search --> DB
 API --> MT["NLLB-200 · перевод"]
```

## Поток данных

1. При регистрации пароль хешируется через scrypt с отдельной солью. Браузер получает HttpOnly cookie с непрозрачным идентификатором сессии. Сервер хранит хеш идентификатора.
2. При ручном вводе пользователь пропускает OCR. При загрузке FastAPI проверяет тип изображения, размер до 8 МБ и площадь до 16 Мп.
3. В авторежиме OpenCV подготавливает картинку. Детектор выдаёт карту вероятностей. Контуры группируются по вертикальному перекрытию и сортируются сверху вниз. Модель читает каждую область. При отсутствии строк используется Tesseract. Режим рассчитан на одну колонку, сложные таблицы и смешанная письменность требуют отдельной обработки.
4. Словарь возвращает максимум три подсказки для каждого слова. В интерфейсе видны число правок, триграммное сходство и частота Zipf. Выбранная замена применяется ко всем одинаковым вхождениям. Обязательно проверить имена и неоднозначные слова.
5. Перевод выполняется после подтверждения текста. Длинные строки делятся по словам до 256 токенов. Лимит запроса 2 000 символов, до 60 частей. Успешный перевод записывается в историю текущего пользователя.

## Схема БД

```mermaid
erDiagram
 USERS ||--o{ SESSIONS : owns
 USERS ||--o{ HISTORY : saves
 USERS {
  bigint id PK
  text login UK
  text password_hash
 }
 SESSIONS {
  text token PK
  bigint uid FK
  timestamptz expires
 }
 HISTORY {
  bigint id PK
  bigint uid FK
  text source
  text result
  timestamptz created
 }
 DICTIONARY {
  text word PK
  text ru
  real frequency
 }
 LEXICON_IMPORTS {
  text version PK
  timestamptz loaded
 }
```

## Вариант с раздельными сервисами

После сборки обычной версии выполните из корня проекта:

```powershell
docker compose -f compose.yaml -f split.yaml up -d --no-build --pull never
docker compose -f compose.yaml -f split.yaml ps
```

Внутренние сервисы /read и /run не публикуют порты. Наружу доступен только localhost:8000. К обычному режиму возвращаются через docker compose -f compose.yaml -f split.yaml down и docker compose up -d --no-build. Тома сохраняются. Оба режима проверены через Uvicorn на Linux, упаковку Docker новой ветки ещё нужно проверить. RabbitMQ, MinIO и Grafana пока остаются возможными расширениями. Сейчас запросы синхронные.
