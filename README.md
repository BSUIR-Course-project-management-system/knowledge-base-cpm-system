<h1 align="center">knowledge-base-cpm-system</h1>

[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
[![Questionary](https://img.shields.io/pypi/v/questionary?label=questionary&color=blue&logo=python)](https://pypi.org/project/questionary/)

![Google Sheets](https://img.shields.io/badge/Google%20Sheets-34A853?style=for-the-badge&logo=google-sheets&logoColor=white)
![Pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Gspread](https://img.shields.io/badge/Gspread-4285F4?style=for-the-badge&logo=python&logoColor=white)
![Chroma](https://img.shields.io/badge/ChromaDB-FFA500?style=for-the-badge&logoColor=white)
![Sentence Transformers](https://img.shields.io/badge/Sentence%20Transformers-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)
![FastAPI](https://img.shields.io/badge/fastapi-%23009688.svg?style=for-the-badge&logo=fastapi&logoColor=white)
![Postgres](https://img.shields.io/badge/postgres-%23316192.svg?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white)

## Описание:

Cистема для хранения историй курсовых/дипломных проектов, тем, руководителей, требований, а также для поддержки подбора
тем и контроля статуса работ.

## Архитектура (Микросервисы)

Система состоит из следующих контейнеров, взаимодействующих через API Gateway:

| Сервис                     | Порт  | Назначение                                        |
|----------------------------|-------|---------------------------------------------------|
| `api-gateway`              | 8000  | Единая точка входа, маршрутизация запросов        |
| `user-service`             | 8001  | Управление пользователями и сессиями (JWT)        |
| `search-service`           | 8002  | Семантический поиск и подбор тем (ChromaDB)       |
| `data-storage-service`     | 8003  | Хранение данных (кэш, интеграция с Google Sheets) |
| `schedule-service`         | 8004  | Управление расписанием                            |
| `explanatory-note-service` | 8005  | Работа с пояснительными записками (LaTeX)           |
| `theme-generator-service`  | 8006  | Генерация тем с помощью LLM                       |
| `ollama`                   | 11434 | Локальный LLM-сервер                              |

## Запуск

Для запуска всей системы необходим **Docker** и **Docker Compose**.

1. В корне проекта должен быть создан файл `.env` и в нем заданы переменные для базы данных:

```env
POSTGRES_DB=course_db
POSTGRES_USER=your_user
POSTGRES_PASSWORD=your_password
```

Некоторым сервисам требуются дополнительные файлы конфигурации и шаблоны:

**Для `data-storage-service`:**

* `secrets/credentials.json` — ключ сервисного аккаунта Google (обязателен в режиме `google`).
* `.env` с переменными `GOOGLE_DRIVE_FOLDER_ID` и `CREDENTIALS_FILE`.
* *Опционально:* JSON-дамп таблиц для режима `fixture`. Если внешние файлы не нужны, можно установить
  `USE_STUB_STORAGE=true`.

**Для `explanatory-note-service`:**

* `.env` (достаточно указать `OUTPUT_DIR`).
* Шаблоны `course_task.tex.j2` и `course_title.tex.j2` в каталоге `app/task_sheet_filler/templates/`. Каталог в
  репозитории пуст, без них генерация листа задания работать не будет.
* *Опционально:* `rules/data/rules.json` (набор правил проверки) и `spelling/data/spelling_dictionary.txt` (словарь
  исключений). Проверку орфографии можно отключить через `SPELLCHECK_ENABLED=false`.


2. Соберите и запустите все сервисы:

```bash
docker compose up -d --build
```

3. При первом запуске `model-init` автоматически скачает необходимую LLM-модель (по умолчанию `qwen3:4b`) для
   `theme-generator-service`.

Система будет доступна через API Gateway по адресу `http://localhost:8000`. Документация Swagger UI - на `/docs`.

### Остановка

```bash
docker compose down
```

## Тестирование

Для тестирования программы использовалась библиотека **Pytest**. Для запуска тестов необходимо в терминале выполнить
команду (в предварительно активированном виртуальном окружении).

* Linux/macOS/Windows

```bash
pytest
```

## Авторы

GitHub: [@Artemdjdj](https://github.com/Artemdjdj), [@Frostnout](https://github.com/dBurbas), [@Aratakrr1](https://github.com/suyeatolog), [@Gen1us02](https://github.com/Gen1us02)

## Лицензия

Данный проект распространяется по лицензии в соответствии с [MIT License](https://opensource.org/license/mit/)
