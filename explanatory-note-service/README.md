# explanatory-note-service

Сервис генерации листа задания и титульного листа (.tex) по Jinja-шаблонам, а также проверки пояснительной записки курсового проекта по методическим правилам: оформление таблиц, рисунков, списков, списка литературы, титульной части; орфография через Yandex Speller.

**Порт:** `8005` · **Health-check:** `GET /health` · **Документация:** `http://localhost:8005/docs`

## Перед запуском

### 1. Файлы, которые нужно добавить вручную

| Файл | Куда положить | Назначение |
|---|---|---|
| `.env` | `explanatory-note-service/.env` | Конфигурация сервиса. Шаблон — `.env.example`; достаточно задать `OUTPUT_DIR`, остальное опционально. |
| `course_task.tex.j2` | `explanatory-note-service/app/task_sheet_filler/templates/` | Jinja-шаблон листа задания. Каталог в репозитории пуст (только `.gitkeep`) — **без шаблонов генерация листа задания не работает**. |
| `course_title.tex.j2` | туда же | Jinja-шаблон титульного листа. |
| `rules.json` (опционально) | `explanatory-note-service/app/note_checker/rules/data/rules.json` | Машиночитаемый набор правил проверки записки. Путь переопределяется переменной `RULES_PATH`. Набор валидируется при старте: с повреждённым файлом сервис не поднимется. |
| `spelling_dictionary.txt` (опционально) | `explanatory-note-service/app/note_checker/spelling/data/spelling_dictionary.txt` | Словарь исключений орфографии: одно слово в строке, `#` — комментарий. Путь переопределяется `SPELLING_DICTIONARY_PATH`. |

### 2. Настройка `.env`

```env
# Куда писать результаты .tex (в контейнере — точка bind mount)
OUTPUT_DIR=/app/out
```

Опциональные переменные:

- `FIELDS_PATH`, `TEMPLATES_DIR`, `RULES_PATH` — переопределение путей к `fields.json`, шаблонам и правилам;
- `SYSTEM_JSON` — стартовые системные данные (шифр специальности, даты выдачи/сдачи, зав. кафедрой, префиксы разделов записки) одной JSON-строкой. Если не задано, используются встроенные значения; дальше данные меняются через API `PUT/PATCH /assignment-sheets/system`;
- `MAX_NOTE_BYTES`, `MAX_TEX_FILE_BYTES`, `MAX_NOTE_FILES` — лимиты входных файлов проверки.

### 3. Орфография (черновой модуль)

Проверка орфографии ходит во внешний Yandex Speller и может давать ложные срабатывания. Отключить её можно двумя способами:

- переменной `SPELLCHECK_ENABLED=false` в `.env`;
- удалением каталога `app/note_checker/spelling` — остальной сервис продолжит работать без этого правила.

Тонкая настройка: `SPELLER_URL`, `SPELLER_TIMEOUT_SECONDS`, `SPELLER_RETRIES`, `SPELLER_CHUNK_CHARS`, `SPELLER_PARALLEL_REQUESTS`.

## Запуск

### Docker Compose (рекомендуется)

Из корня репозитория:

```bash
docker compose up --build explanatory-note-service
```

Сгенерированные `.tex`-файлы появятся в каталоге `./generated-tex` в корне репозитория (bind mount на `/app/out`).

### Локально без Docker

Требуется Python 3.12+:

```bash
cd explanatory-note-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # задать OUTPUT_DIR, например ./out
uvicorn app.main:app --host 0.0.0.0 --port 8005
```

### Проверка

```bash
curl http://localhost:8005/health
curl http://localhost:8005/assignment-sheets/fields   # поля формы листа задания
curl http://localhost:8005/rules                      # действующий набор правил проверки
```

## Основные эндпоинты

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/health` | Проверка живости сервиса |
| `GET` | `/assignment-sheets/fields` | Поля формы листа задания |
| `POST` | `/assignment-sheets/generation` | Генерация `.tex` задания и титульного листа |
| `GET` | `/assignment-sheets/files`, `/files/{name}` | Список и скачивание сгенерированных файлов |
| `GET` / `PUT` / `PATCH` | `/assignment-sheets/system` | Системные данные (чтение/замена/обновление) |
| `POST` | `/notes:check` | Проверка записки (список `.tex`-файлов в теле) |
| `POST` | `/notes:check-file` | Проверка записки (загрузка `.tex`/`.pdf` файлом) |
| `GET` | `/rules` | Действующий набор правил проверки |

## Тестирование

```bash
pytest
```
