# ArabicVision

[![Проверка данных и сборка интерфейса](https://github.com/Lesnish/ArabicVision-OCR/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/Lesnish/ArabicVision-OCR/actions/workflows/checks.yml)
[![API и PostgreSQL](https://github.com/Lesnish/ArabicVision-OCR/actions/workflows/backend.yml/badge.svg?branch=main)](https://github.com/Lesnish/ArabicVision-OCR/actions/workflows/backend.yml)
[![Docker Compose](https://github.com/Lesnish/ArabicVision-OCR/actions/workflows/docker.yml/badge.svg?event=pull_request)](https://github.com/Lesnish/ArabicVision-OCR/actions/workflows/docker.yml)

ArabicVision распознаёт печатный арабский текст на фотографиях и страницах PDF и переводит его на русский. Выберите строку перевода, чтобы увидеть исходный фрагмент на скане и проверить, где возникла ошибка.

[Быстрый старт](#первый-запуск-на-windows) · [Архитектура](docs/technical/architecture.md) · [Пример работы](docs/workflow.md) · [Тестирование](docs/testing.md) · [Пароли и обновление](docs/security.md)

## Практика и курсовая работа

Проект объединяет две учебные работы в одном приложении. На практике решалась задача чтения печатной арабской вязи. В курсовой исследовалось, как найти слово в PostgreSQL, если при распознавании или ручном вводе появилась ошибка.

| Работа | Что реализовано | Результат эксперимента |
| --- | --- | --- |
| [Практика · Распознавание арабской вязи](docs/practice/README.md) | [Поиск строк и выбор варианта OCR](backend/ocr/), дообучение PaddleOCR V1–V3, сравнение с Tesseract | Гибрид точно распознал **4 678 из 5 000 строк** (93,56 %) до ручных правок. [Отчёт](docs/practice/report.md) · [Измерения](frontend/hybrid.json) |
| [Курсовая · Нечёткий поиск и исправление опечаток](docs/coursework/README.md) | [SQL-запросы](sql/) к 30 000 словоформам через psycopg без ORM, расширения pg_trgm и fuzzystrmatch | Исходное слово попало в тройку подсказок в **350 из 396 запросов** с ошибкой (88,38 %). [Отчёт](docs/coursework/report.md) · [Измерения](docs/coursework/optimized.csv) |

В первом опыте использовались готовые синтетические строки, во втором ошибки вносились искусственно. Для каждого опыта есть своя тестовая выборка. Качество перевода оценивать по этим числам нельзя.

## От скана к переводу

![Одна строка выделена на скане, в арабском тексте и русском переводе](docs/screenshots/translate.jpg)

| [Студия OCR](docs/screenshots/ocr.jpg) | [Параллельное чтение](docs/screenshots/reading.jpg) |
| --- | --- |
| [![Сверка спорной строки с вариантами распознавания](docs/screenshots/ocr.jpg)](docs/screenshots/ocr.jpg) | [![Арабский оригинал и перевод с общей нумерацией строк](docs/screenshots/reading.jpg)](docs/screenshots/reading.jpg) |
| Сравните варианты моделей и внесите правку в выбранную строку. | Читайте оригинал и перевод рядом, меняйте размер шрифта и выделяйте нужную пару. |

Снимки сделаны в Chromium на [демонстрационных данных](tests/workspace_ui.py). Тест подставляет ответы API, поэтому по этим снимкам нельзя оценить скорость или точность моделей.

## Первый запуск на Windows

Для установки используйте актуальную ветку `main`. Архив v1.0.0 содержит устаревшие настройки доступа. Установите Git и Docker Desktop, запустите Docker Desktop в режиме Linux-контейнеров. В PowerShell перейдите в каталог, где хотите создать папку проекта. Если уже скачали ZIP с исходным кодом, распакуйте его и откройте PowerShell рядом с `compose.yaml`. В этом случае пропустите первые две команды.

```powershell
git clone https://github.com/Lesnish/ArabicVision-OCR.git
Set-Location ArabicVision-OCR
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\start.ps1
```

Сценарий создаёт локальный секрет PostgreSQL. [Обновление старой базы и смена паролей](docs/security.md). При первой сборке нужен интернет. Если переводчика ещё нет в кеше, при первом переводе загрузится около 2,46 ГБ. Дождитесь открытия [приложения](http://localhost:8000), зарегистрируйтесь и выберите «Попробовать на примере». Для первого опыта выберите базовую PaddleOCR и нажмите «Распознать». Сверьте пять строк с изображением, затем нажмите «Перевести».

**Что доступно без обучения.** Для базовой PaddleOCR, Tesseract и словаря не нужны локальные веса V1, V2 и V3. Они не входят в Git. Без этих весов нельзя воспроизвести сравнение всех четырёх моделей PaddleOCR. Для просмотра измерений откройте [результаты OCR](docs/practice/v3.csv) и [результаты поиска](docs/coursework/README.md).

## Как устроен сервис

```mermaid
flowchart TD
    UI["React и TypeScript"] -->|Файл или текст| API["FastAPI"]
    API -->|Изображение| OCR["PaddleOCR или Tesseract"]
    OCR -->|Строки и координаты| API
    API -->|Проверенный текст| MT["NLLB-200"]
    MT -->|Русский перевод| API
    API -->|SQL через psycopg| DB[("PostgreSQL 17")]
    DB --- Dictionary["Словарь · pg_trgm и fuzzystrmatch"]
    DB --- History["Пользователи, сессии и история"]
```

При ручном вводе сервис пропускает распознавание. В стандартной конфигурации OCR и перевод работают внутри приложения. В [раздельной конфигурации](split.yaml) API вызывает их по HTTP. [Подробнее об архитектуре](docs/technical/architecture.md).

[Схемы приложения и базы данных](docs/architecture.md) · [API и структура кода](docs/technical/README.md) · [Карта документации](docs/README.md)

## Запуск и разработка

- [Обновление, откат и запуск без Docker](docs/technical/setup.md)
- [Функциональные проверки и повторение экспериментов](docs/testing.md)
- [Обучение и экспорт моделей](docs/technical/training.md)
- [Правила разработки и выпуска версий](CONTRIBUTING.md)

Приложение рассчитано на локальный запуск. Для проверки используйте обезличенные документы. Изображения после запроса не сохраняются. Исходный текст и перевод остаются в истории пользователя в PostgreSQL.

## Источники и ограничения

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR), [Tesseract Arabic](https://github.com/tesseract-ocr/tessdata_fast/blob/main/ara.traineddata).
- [NLLB-200 distilled 600M](https://huggingface.co/facebook/nllb-200-distilled-600M) используется в учебном режиме. Результат требует проверки.
- [wordfreq 3.1.1](https://github.com/rspeer/wordfreq) с частотными данными CC BY-SA 4.0. Словарь формируется локально при запуске. Учитывайте лицензии исходных данных при распространении.
- [Книжные сканы freococo](https://huggingface.co/datasets/freococo/ocr_arabic_books) использованы только для проверки. Изображения и тексты не включены в репозиторий.
