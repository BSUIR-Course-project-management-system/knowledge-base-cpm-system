# User Service

Микросервис аутентификации и управления пользователями.

## Функционал

- регистрация студентов и преподавателей;
- вход по email (преподаватели) или номеру студенческого (студенты);
- выдача access- и refresh-токенов (JWT);
- ротация refresh-токенов и отзыв сессий;
- профили студентов и преподавателей;
- администрирование пользователей: список, просмотр, изменение, удаление;
- проверка состояния сервиса.

## Стек

| Компонент | Технология |
|---|---|
| Язык | Python 3.11 |
| API | FastAPI |
| ORM | SQLAlchemy 2 (async) |
| БД | PostgreSQL (`asyncpg`) |
| Миграции | Alembic |
| Токены | PyJWT |
| Пароли | pwdlib (Argon2) |
| Валидация | Pydantic 2 |
| Запуск | Uvicorn |

## Структура сервиса

```
app/
  main.py           # HTTP-эндпоинты
  service.py        # бизнес-логика
  schemas.py        # Pydantic-схемы
  models.py         # модели SQLAlchemy
  security.py       # JWT и хеширование паролей
  dependencies.py   # зависимости FastAPI
  repositories/     # работа с БД
migrations/         # миграции Alembic
scripts/            # entrypoint для Docker
tests/              # тесты
```

## Эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| POST | `/auth/register/student` | Регистрация студента |
| POST | `/auth/register/teacher` | Регистрация преподавателя |
| POST | `/auth/login` | Вход |
| POST | `/auth/refresh` | Обновление пары токенов |
| POST | `/auth/logout` | Отзыв текущей сессии |
| GET | `/admin/users` | Список пользователей |
| GET | `/admin/users/{user_id}` | Пользователь по ID |
| PATCH | `/admin/users/{user_id}` | Изменение пользователя |
| DELETE | `/admin/users/{user_id}` | Удаление пользователя |
| POST | `/admin/users/{user_id}/revoke-sessions` | Отзыв всех сессий |
| GET | `/me` | Свой профиль |
| PATCH | `/me` | Изменение своего профиля |
| GET | `/health` | Проверка сервиса |



## Запуск

Из каталога `user-service`:

```bash
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

Сервис доступен на `http://localhost:8001`, документация — на `/docs`.
