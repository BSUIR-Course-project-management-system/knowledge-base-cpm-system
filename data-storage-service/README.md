# data-storage-service

Сервис загрузки данных из Google Sheets в локальный JSON-кэш и выдачи их по HTTP: темы курсовых/дипломных проектов, группы, расписание контрольных точек.

**Порт:** `8003` · **Health-check:** `GET /health` · **Документация:** `http://localhost:8003/docs`

## Перед запуском

### 1. Файлы, которые нужно добавить вручную

Эти файлы не хранятся в репозитории:

| Файл | Куда положить | Назначение |
|---|---|---|
| `credentials.json` | `data-storage-service/secrets/credentials.json` | JSON-ключ сервисного аккаунта Google Cloud. У аккаунта должны быть включены Drive API и Sheets API, а папке с таблицами — выдан доступ на email сервисного аккаунта. Обязателен в режиме `SOURCE_MODE=google`. |
| `.env` | `data-storage-service/.env` | Конфигурация сервиса. Шаблон — `.env.example`, достаточно скопировать и заполнить. |
| дамп таблиц (опционально) | путь из `FIXTURE_PATH` | JSON-дамп в формате `RawSpreadsheet` для режима `SOURCE_MODE=fixture` (работа без Google API). |

Ключ сервисного аккаунта получается в Google Cloud Console: APIs & Services → Credentials → Create Service Account → создать ключ в формате JSON. ID папки берётся из URL папки в Google Drive: `https://drive.google.com/drive/folders/<GOOGLE_DRIVE_FOLDER_ID>`.

### 2. Настройка `.env`

Минимальная конфигурация для режима Google Sheets:

```env
SOURCE_MODE=google
CREDENTIALS_FILE=/secrets/credentials.json
GOOGLE_DRIVE_FOLDER_ID=<id папки в Google Drive>
CACHE_DIR=/data
REFRESH_ON_STARTUP=true
LOG_LEVEL=INFO
```

Варианты работы без Google API (для разработки):

- `USE_STUB_STORAGE=true` — сервис стартует с заглушкой, параметры источника не требуются;
- `SOURCE_MODE=fixture` + `FIXTURE_PATH=<путь к JSON-дампу>` — данные читаются из локального файла.

При локальном запуске (без Docker) пути в `.env` должны быть локальными, например `CREDENTIALS_FILE=./secrets/credentials.json` и `CACHE_DIR=./data`.

## Запуск

### Docker Compose (рекомендуется)

Из корня репозитория:

```bash
docker compose up --build data-storage-service
```

Compose монтирует `./data-storage-service/secrets` → `/secrets` (только чтение) и `./data-storage-service/data` → `/data`. Каталог `data/` создаётся автоматически, а `secrets/credentials.json` нужно положить заранее.

### Локально без Docker

Требуется Python 3.11+:

```bash
cd data-storage-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # заполнить значения
uvicorn app.main:app --host 0.0.0.0 --port 8003
```

### Проверка

```bash
curl http://localhost:8003/health
curl -X POST http://localhost:8003/cache/refresh   # запустить обновление кэша
curl http://localhost:8003/cache/status            # статус обновления
```

## Основные эндпоинты

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/health` | Проверка живости сервиса |
| `GET` | `/topics` | Список тем (постранично) |
| `GET` | `/groups`, `/groups/{group_id}` | Группы и группа по ID |
| `GET` | `/schedule/milestones` | Расписание контрольных точек |
| `POST` | `/cache/refresh` | Запуск обновления кэша из источника |
| `GET` | `/cache/status` | Статус обновления |

## Тестирование

```bash
pip install -r requirements-dev.txt
pytest
```
