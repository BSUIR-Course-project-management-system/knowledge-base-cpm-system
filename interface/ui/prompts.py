"""Обёртки над questionary с поддержкой выхода и Ctrl+C."""

from __future__ import annotations

from typing import Any, Callable, Sequence

import questionary

SELECT_INSTRUCTION = "Используйте стрелочки(↑↓) — выбор, Enter — подтвердить"
CHECKBOX_INSTRUCTION = "Пробел — выбрать/снять, Enter — подтвердить"


class PromptCancelled(Exception):
    """Пользователь прервал диалог: ввёл ``exit``, нажал Ctrl+C или Ctrl+D."""


def _check(value: Any) -> Any:
    """Проверить результат диалога и прервать его при выходе.

    :param value: Значение, которое вернул questionary.
    :return: Исходное значение, если выход не запрошен.
    :raises PromptCancelled: Если диалог отменён или введён ``exit``.
    """
    if value is None:
        raise PromptCancelled
    if isinstance(value, str) and value.strip().lower() == "exit":
        raise PromptCancelled
    return value


def text(
    message: str,
    default: str = "",
    validate: Callable[[str], bool | str] | None = None,
) -> str:
    """Запросить строку.

    :param message: Текст вопроса.
    :param default: Значение по умолчанию.
    :param validate: Необязательная функция проверки ввода.
    :return: Введённая строка.
    :raises PromptCancelled: Если пользователь вышел из диалога.
    """
    try:
        value = questionary.text(message, default=default, validate=validate).ask()
    except KeyboardInterrupt:
        raise PromptCancelled from None
    return _check(value)


def password(
    message: str,
    validate: Callable[[str], bool | str] | None = None,
) -> str:
    """Запросить пароль без отображения символов.

    :param message: Текст вопроса.
    :param validate: Необязательная функция проверки ввода.
    :return: Введённый пароль.
    :raises PromptCancelled: Если пользователь вышел из диалога.
    """
    try:
        value = questionary.password(message, validate=validate).ask()
    except KeyboardInterrupt:
        raise PromptCancelled from None
    return _check(value)


def confirm(message: str, default: bool = True) -> bool:
    """Запросить подтверждение.

    :param message: Текст вопроса.
    :param default: Ответ по умолчанию.
    :return: Ответ пользователя.
    :raises PromptCancelled: Если пользователь вышел из диалога.
    """
    try:
        value = questionary.confirm(message, default=default).ask()
    except KeyboardInterrupt:
        raise PromptCancelled from None
    return bool(_check(value))


def select(message: str, choices: Sequence[Any]) -> Any:
    """Предложить выбрать один вариант.

    :param message: Текст вопроса.
    :param choices: Варианты выбора.
    :return: Выбранный вариант.
    :raises PromptCancelled: Если пользователь вышел из диалога.
    """
    try:
        value = questionary.select(
            message, choices=choices, instruction=SELECT_INSTRUCTION
        ).ask()
    except KeyboardInterrupt:
        raise PromptCancelled from None
    return _check(value)


def checkbox(message: str, choices: Sequence[Any]) -> list[Any]:
    """Предложить выбрать несколько вариантов.

    :param message: Текст вопроса.
    :param choices: Варианты выбора.
    :return: Список выбранных вариантов.
    :raises PromptCancelled: Если пользователь вышел из диалога.
    """
    try:
        value = questionary.checkbox(
            message, choices=choices, instruction=CHECKBOX_INSTRUCTION
        ).ask()
    except KeyboardInterrupt:
        raise PromptCancelled from None
    return list(_check(value))
