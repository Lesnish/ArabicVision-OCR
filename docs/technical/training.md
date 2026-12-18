# Обучение и проверка моделей

Проверка сайта и пробное обучение запускаются отдельно. Для Windows используется Docker Desktop с Linux-контейнерами и WSL 2. Отдельная сборка Dockerfile.train содержит Python 3.12 и PaddlePaddle GPU 3.3.1 из репозитория cu126. Поддержку GPU внутри контейнера нужно проверить на ноутбуке. Заранее подключите питание и освободите место для CUDA, моделей, изображений и контрольных точек.

## Проверка готовых моделей

После запуска приложения выполните из корня проекта в PowerShell

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\verify.ps1
```

Сценарий проверяет HTTP, выводит расширения PostgreSQL и размер словаря, затем распознаёт контрольную страницу сначала базовой моделью, затем каждым установленным экспортом V1, V2 и V3. Ожидается пять строк на модель. Отсутствующая папка дополнительной модели даёт отметку skipped, неполный экспорт вызывает ошибку. Число найденных строк подтверждает работоспособность, для оценки точности нужны эталоны.

Подготовка данных и обучение находятся в [training](../../training/), измерения и сравнение моделей в [experiments](../../experiments/). Для проверки команд без записи данных выполните

```powershell
docker compose exec -T web python -m training.generate --help
docker compose exec -T web python -m experiments.bench_hybrid --help
```

## Пробное обучение для воспроизведения эксперимента

Из каталога проекта в PowerShell после проверки сайта выполните:

```powershell
docker compose stop
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\train.ps1 smoke
```

Команда создаёт отдельный образ, проверяет доступность GPU и выполняет вычисление на GPU. Создаёт 100 строк в data/pilot, использует 8 тренировочных и 4 валидационных примера для проверки конвейера. После одной короткой эпохи экспортирует модель в artifacts/smoke/export. Если сборка или проверка CUDA останавливается, не запускайте full. При нехватке видеопамяти измените аргумент --batch в training/gpu.py с 2 на 1. Контрольные точки одного режима при повторном запуске могут быть перезаписаны.

## Основной эксперимент

После успешной проверки выполните:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\train.ps1 full
```

Сценарий воссоздаёт data/large на ноутбуке при отсутствии набора, читает все изображения, проверяет уникальность фраз и создаёт отдельные подписи PaddleOCR. Файлы большого набора не отправляются в Git. Используются 40 000 тренировочных строк, 5 000 для валидации, 5 000 для теста, batch 2 и 3 эпохи. Это длительная операция. Длительность и потребление памяти на RTX 3050 Ti пока не измерены.

Веса сохраняются в artifacts/paddle. После завершения обучения сравните исходную модель и экспортированную на одном тесте. Команды запускают оценку на CPU в образе приложения.

```powershell
docker compose run --rm --no-deps web python -m experiments.paddle_eval models/arabic_PP-OCRv5_mobile_rec_infer data/large
docker compose run --rm --no-deps web python -m experiments.paddle_eval artifacts/paddle/export data/large
docker compose up -d --no-build
```

Старый тест на 100 строк нельзя использовать как независимую оценку после обучения на большом наборе. Генератор использует одно и то же перемешивание и старые тестовые фразы попадают в новый train. Скрипт не подменяет веса сайта автоматически.

## Проверка без GPU

Для повторения первоначальной проверки в Linux установите зависимости PaddleOCR и CPU PaddlePaddle 3.3.1 в отдельное окружение. Нужны шрифты Noto Naskh Arabic, Noto Kufi Arabic, DejaVu Sans и поддержка RAQM в Pillow.

```bash
git clone https://github.com/PaddlePaddle/PaddleOCR.git ../PaddleOCR
git -C ../PaddleOCR checkout 5cf92330404ea5860077b488557bdce2268e980e
python -m training.generate --count 1000
python models.py --training
python -m training.prepare_paddle ../PaddleOCR --cpu --smoke
cd ../PaddleOCR
OMP_NUM_THREADS=1 python tools/train.py -c arabicvision.yaml
```

В этой версии кодировщик читает символы в порядке их записи, а декодер разворачивает арабскую последовательность. Для сгенерированных строк без цифр и латиницы prepare_paddle.py формирует копии в визуальном порядке. Исходные подписи остаются в логическом порядке. Для смешанных алфавитов нужен отдельный алгоритм.

## CRNN

В окружении с PyTorch при наличии CUDA скрипт выбирает GPU автоматически. Отдельно проверено продолжение обучения на CPU с загруженными весами. Для воспроизведения старого результата нужен набор 1 000 строк.

```bash
python -m experiments.crnn_eval checkpoints/crnn.pt
python -m training.train --data data/large --weights checkpoints/crnn.pt --lr 0.0002 --epochs 3 --batch 16 --out artifacts/crnn-large.pt
python -m experiments.crnn_eval artifacts/crnn-large.pt data/large
```

Это инициализация из сохранённых весов с новым оптимизатором. Историю шагов оптимизатора старый файл не содержит.
