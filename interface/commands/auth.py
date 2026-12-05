"""Команды входа, регистрации, выхода и профиля."""

from __future__ import annotations

import re
from typing import Any

from interface.client import GatewayClient
from interface.errors import AuthError
from interface.ui import prompts

GROUP_PATTERN = r"^(?:[1-9][0-9]{5}|0[1-9][0-9]{4})$"
STUDENT_NUMBER_PATTERN = r"^(?:[1-9][0-9]{7}|0[1-9][0-9]{6})$"
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

STUDENT = "Студент"
TEACHER = "Преподаватель"


def validate_required(value: str) -> bool | str:
    """Проверить, что строка не пустая.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if value.strip():
        return True
    return "Значение не может быть пустым."


def validate_group(value: str) -> bool | str:
    """Проверить формат группы (6 цифр).

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if re.fullmatch(GROUP_PATTERN, value.strip()):
        return True
    return "Группа должна состоять из 6 цифр (можно с ведущим нулём)."


def validate_student_number(value: str) -> bool | str:
    """Проверить формат номера зачётки (8 цифр).

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if re.fullmatch(STUDENT_NUMBER_PATTERN, value.strip()):
        return True
    return "Номер зачётки должен состоять из 8 цифр (можно с ведущим нулём)."


def validate_email(value: str) -> bool | str:
    """Проверить формат email.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if re.fullmatch(EMAIL_PATTERN, value.strip()):
        return True
    return "Введите корректный email."


def _validate_password_confirmation(password: str):
    """Создать проверку совпадения паролей.

    :param password: Первый введённый пароль.
    :return: Функция проверки для questionary.
    """

    def validator(value: str) -> bool | str:
        if value != password:
            return "Пароли не совпадают."
        return True

    return validator


def prompt_login(client: GatewayClient) -> None:
    """Запросить логин и пароль и выполнить вход.

    :param client: Клиент шлюза.
    """
    login = prompts.text(
        "Логин (email или номер зачётки):", validate=validate_required
    ).strip()
    password = prompts.password("Пароль:", validate=validate_required)
    client.login(login, password)


def _student_payload() -> dict[str, Any]:
    """Собрать данные регистрации студента.

    :return: Тело запроса регистрации.
    """
    first_name = prompts.text("Имя:", validate=validate_required).strip()
    surname = prompts.text("Фамилия:", validate=validate_required).strip()
    middle_name = prompts.text("Отчество (необязательно):").strip() or None
    group = prompts.text("Группа (6 цифр):", validate=validate_group).strip()
    student_number = prompts.text(
        "Номер зачётки (8 цифр):", validate=validate_student_number
    ).strip()
    email = prompts.text("Email:", validate=validate_email).strip()
    password = prompts.password("Пароль:", validate=validate_required)
    prompts.password(
        "Повторите пароль:", validate=_validate_password_confirmation(password)
    )

    return {
        "first_name": first_name,
        "surname": surname,
        "middle_name": middle_name,
        "group": group,
        "student_number": student_number,
        "email": email,
        "password": password,
        "password_confirm": password,
        "role": "student",
    }


def _teacher_payload() -> dict[str, Any]:
    """Собрать данные регистрации преподавателя.

    :return: Тело запроса регистрации.
    """
    first_name = prompts.text("Имя:", validate=validate_required).strip()
    surname = prompts.text("Фамилия:", validate=validate_required).strip()
    middle_name = prompts.text("Отчество (необязательно):").strip() or None
    email = prompts.text("Email:", validate=validate_email).strip()
    password = prompts.password("Пароль:", validate=validate_required)
    prompts.password(
        "Повторите пароль:", validate=_validate_password_confirmation(password)
    )

    return {
        "first_name": first_name,
        "surname": surname,
        "middle_name": middle_name,
        "email": email,
        "password": password,
        "password_confirm": password,
        "role": "teacher",
    }


def prompt_register(client: GatewayClient) -> None:
    """Запросить данные и зарегистрировать студента или преподавателя.

    :param client: Клиент шлюза.
    """
    role = prompts.select("Кого регистрируем?", [STUDENT, TEACHER])
    if role == STUDENT:
        client.register_student(_student_payload())
    else:
        client.register_teacher(_teacher_payload())


def logout(client: GatewayClient) -> None:
    """Выйти из системы.

    :param client: Клиент шлюза.
    """
    client.logout()


def whoami(client: GatewayClient) -> dict[str, Any]:
    """Собрать информацию о текущем пользователе.

    :param client: Клиент шлюза.
    :return: Роль, идентификатор и профиль (для студента и преподавателя).
    :raises AuthError: Если токен отсутствует или не содержит роль.
    """
    role = client.role
    if not client.is_authenticated or not role:
        raise AuthError

    profile: dict[str, Any] | None = None
    if role in ("student", "teacher"):
        profile = client.get_me()

    return {
        "role": role,
        "user_id": client.user_id,
        "profile": profile,
    }


def _validate_optional_email(value: str) -> bool | str:
    """Проверить email, разрешая пустое значение.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if not value.strip():
        return True
    return validate_email(value)


def edit_profile(client: GatewayClient) -> dict[str, Any]:
    """Изменить профиль студента или преподавателя.

    :param client: Клиент шлюза.
    :return: Обновлённая информация о пользователе.
    :raises ValueError: Для роли без профиля.
    """
    info = whoami(client)
    role = info["role"]
    profile = info.get("profile") or {}
    if role not in ("student", "teacher"):
        raise ValueError("Для этой роли профиль не предусмотрен.")

    payload: dict[str, Any] = {}
    email = prompts.text(
        "Новый email (Enter — не менять):", validate=_validate_optional_email
    ).strip()
    if email:
        payload["email"] = email

    for name, label in (
        ("surname", "Фамилия"),
        ("first_name", "Имя"),
        ("middle_name", "Отчество"),
    ):
        current = str(profile.get(name) or "")
        value = prompts.text(
            f"{label}:",
            default=current,
            validate=validate_required if name != "middle_name" else None,
        ).strip()
        if value != current:
            payload[name] = value

    if role == "student":
        current_group = str(profile.get("group") or "")
        group = prompts.text(
            "Группа (6 цифр):", default=current_group, validate=validate_group
        ).strip()
        if group != current_group:
            payload["group"] = group

        technologies = profile.get("technologies") or []
        current_technologies = ", ".join(str(item) for item in technologies)
        raw = prompts.text(
            "Технологии (через запятую):", default=current_technologies
        ).strip()
        new_technologies = [item.strip() for item in raw.split(",") if item.strip()]
        if new_technologies != list(technologies):
            payload["technologies"] = new_technologies

    if not payload:
        return info

    updated = client.update_me(payload)
    return {
        "role": role,
        "user_id": client.user_id,
        "profile": updated,
    }
