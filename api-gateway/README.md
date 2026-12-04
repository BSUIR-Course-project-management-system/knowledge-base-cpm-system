# API Gateway

Единая точка входа для клиентов: принимает запросы и проксирует их в нужный микросервис.

## Функционал

- проверяет JWT access-токен;
- проверяет роль пользователя (`student`, `teacher`, `admin`);
- передаёт запросы в сервисы пользователей, поиска, хранения, расписания, пояснительных записок и генерации тем;
- пробрасывает заголовки клиента во внутренние сервисы;
- возвращает клиенту коды и тела ошибок вышестоящих сервисов;
- отдаёт `503`, если внутренний сервис недоступен.

## Стек

| Компонент | Технология |
|---|---|
| Язык | Python 3.11 |
| API | FastAPI |
| HTTP-клиент | httpx |
| Токены | PyJWT |
| Валидация | Pydantic 2 |
| Запуск | Uvicorn |

## Структура

```
app/
  main.py              # приложение и /health
  auth.py              # проверка JWT
  dependencies.py      # текущий пользователь и проверка ролей
  api_client.py        # проксирование запросов
  utils.py             # проброс заголовков
  api/router.py        # подключение роутеров
  api/routers/         # группы эндпоинтов
  schemas/             # Pydantic-схемы
tests/                 # тесты
```

## Эндпоинты

Все прикладные маршруты начинаются с `/api`.

### Пользователи — `/api/users`

| Метод | Путь | Доступ |
|---|---|---|
| POST | `/register/students` | без токена |
| POST | `/register/teacher` | без токена |
| POST | `/auth/login` | без токена |
| POST | `/auth/logout` | любая роль |
| POST | `/auth/refresh` | любая роль |
| GET | `/admin/users` | admin |
| GET | `/admin/users/{user_id}` | admin |
| PATCH | `/admin/users/{user_id}` | admin |
| DELETE | `/admin/users/{user_id}` | admin |
| POST | `/admin/users/{user_id}/revoke-sessions` | admin |
| GET | `/me` | любая роль |
| PATCH | `/me` | любая роль |

### Поиск — `/api/search`

| Метод | Путь | Доступ |
|---|---|---|
| POST | `/topic` | любая роль |
| POST | `/documents` | student, admin |
| POST | `/interests` | student |
| POST | `/update-data` | admin |

### Хранилище — `/api/storage`

| Метод | Путь | Доступ |
|---|---|---|
| POST | `/refresh` | admin |
| GET | `/status` | admin |
| GET | `/groups` | любая роль |
| GET | `/groups/{group_id}` | любая роль |
| GET | `/topics` | любая роль |

### Расписание — `/api/schedule`

| Метод | Путь | Доступ |
|---|---|---|
| POST | `/milestones` | teacher |

### Пояснительные записки — `/api/notes`

| Метод | Путь | Доступ |
|---|---|---|
| GET | `/fields` | student, admin |
| GET | `/system` | admin |
| PUT | `/system` | admin |
| PATCH | `/system` | admin |
| POST | `/generate` | student, admin |
| GET | `/files` | student, admin |
| GET | `/files/{name}` | student, admin |
| POST | `/check` | student, admin |
| POST | `/check-file` | student, admin |
| GET | `/rules` | admin |

### Генерация тем — `/api/theme-generation`

| Метод | Путь | Доступ |
|---|---|---|
| GET | `/ready` | admin |
| POST | `/generate` | admin, student |

### Служебный

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/health` | Проверка сервиса |

## Запуск

Из каталога `api-gateway`:

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Сервис доступен на `http://localhost:8000`, документация — на `/docs`.
