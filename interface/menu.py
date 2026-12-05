"""Реестр команд меню и правила доступа по ролям."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

AUTH_ROLES = ("student", "teacher", "admin")


@dataclass(frozen=True)
class Command:
    """Описание команды меню.

    :param name: Имя команды.
    :param description: Короткое описание для быстрого старта.
    :param handler: Функция, выполняющая команду; получает строку аргументов.
    :param aliases: Дополнительные имена команды.
    :param roles: Роли, которым доступна команда; ``("*",)`` — всем,
        ``("guest",)`` — только до входа.
    """

    name: str
    description: str
    handler: Callable[[str], None]
    aliases: tuple[str, ...] = ()
    roles: tuple[str, ...] = ("*",)


def build_commands(application: Any) -> list[Command]:
    """Собрать команды для приложения.

    :param application: Экземпляр :class:`interface.app.Application`.
    :return: Список команд в порядке показа.
    """
    return [
        Command(
            name="login",
            description="войти в систему",
            handler=application.login,
            roles=("guest",),
        ),
        Command(
            name="register",
            description="зарегистрироваться",
            handler=application.register,
            roles=("guest",),
        ),
        Command(
            name="list_topics",
            description="вывести список тем",
            handler=application.list_topics,
            roles=AUTH_ROLES,
        ),
        Command(
            name="recommend",
            description="рекомендация темы проекта",
            handler=application.recommend,
            roles=AUTH_ROLES,
        ),
        Command(
            name="interests",
            description="подобрать темы по моим технологиям",
            handler=application.interests,
            roles=("student",),
        ),
        Command(
            name="documents",
            description="найти литературу по теме",
            handler=application.documents,
            roles=("student", "admin"),
        ),
        Command(
            name="generate_themes",
            description="сгенерировать идеи тем проектов",
            handler=application.generate_themes,
            roles=("student", "admin"),
        ),
        Command(
            name="notes",
            description="лист задания, титульник и проверка записки",
            handler=application.notes,
            roles=("student", "admin"),
        ),
        Command(
            name="schedule_generate",
            description=(
                "сгенерировать расписание приёма опроцентовок "
                "для преподавателя (проверяющего)"
            ),
            handler=application.schedule_generate,
            roles=("teacher",),
        ),
        Command(
            name="whoami",
            description="показать профиль",
            handler=application.whoami,
            roles=AUTH_ROLES,
        ),
        Command(
            name="edit_profile",
            description="изменить профиль",
            handler=application.edit_profile,
            roles=("student", "teacher"),
        ),
        Command(
            name="admin",
            description="администрирование системы",
            handler=application.admin,
            roles=("admin",),
        ),
        Command(
            name="logout",
            description="выйти из аккаунта",
            handler=application.logout,
            roles=AUTH_ROLES,
        ),
        Command(
            name="help",
            description="показать список команд",
            handler=application.show_help,
            aliases=("?",),
        ),
        Command(
            name="exit",
            description="выйти из программы",
            handler=application.exit,
            aliases=("quit",),
        ),
    ]
