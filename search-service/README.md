# Search Service

Микросервис для семантического поиска научных публикаций и подбора тем.

## Функционал

- поиск тем по тематике (семантический поиск);
- подбор тем по интересам/набору технологий;
- поиск научных публикаций по смысловой близости (через OpenAlex);
- обновление индекса данных (ChromaDB) из микросервиса `data-storage`;
- получение списка всех тем в сыром виде;
- проверка состояния сервиса (health check).

## Стек

| Компонент | Технология |
|---|---|
| Язык | Python 3.11+ |
| API | FastAPI |
| Векторная БД | ChromaDB |
| HTTP-клиент | httpx |
| Валидация | Pydantic 2 |
| Запуск | Uvicorn |
| Контейнеризация | Docker |

## Структура сервиса

```
app/
  api/               # HTTP-эндпоинты (endpoints.py)
  core/              # Конфигурация (config.py)
  search_module/     # Модуль поиска и работы с векторной БД
    chroma_db/       # Данные ChromaDB
    logs/            # Логи
    models/          # Модели данных
    src/             # Ядро поиска (data_manager, theme_finder и др.)
  services/          # Бизнес-логика (embedding, openalex, search)
  main.py            # Точка входа в приложение
  schemas.py         # Pydantic-схемы
tests/               # Тесты (pytest)
Dockerfile           # Инструкция для сборки Docker-образа
requirements.txt     # Зависимости проекта
```

## Эндпоинты

| Метод | Путь | Назначение                                |
|---|---|-------------------------------------------|
| POST | `/search/topic` | Поиск темы по запросу (тематике)          |
| POST | `/search/interests` | Подбор темы по набору интересов/технологий |
| POST | `/search/documents` | Поиск научных публикаций по смысловой близости |
| POST | `/update-data` | Обновление данных в ChromaDB из data-storage |
| GET | `/topics` | Получить все темы и информацию о каждой   |
| GET | `/health` | Проверка работоспособности сервиса        |

## Особенности работы

- При старте приложения (через `lifespan`) инициализируется модель эмбеддингов, асинхронный клиент для `data-storage` и `ThemeFinderManager`.
- При запуске через `python app/main.py` Uvicorn автоматически исключает папку с базой данных ChromaDB из режима `reload`, чтобы избежать циклической перезагрузки при записи файлов БД.

## Запуск

Из каталога `search-service`:

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

или

```bash
python app/main.py
```

Сервис будет доступен на `http://localhost:8002`, документация (Swagger UI) — на `/docs`.

### Запуск через Docker
```bash
docker build -t search-service .
docker run -p 8002:8002 search-service
```