"""Единая консоль и цветовые константы интерфейса."""

from __future__ import annotations

from rich.console import Console

console = Console()

PRIMARY = "dodger_blue1"
HEADING = "bold cyan"
SUCCESS = "bold green"
WARNING = "bold yellow"
ERROR = "bold red"
DETAIL = "bold magenta"


def success(message: str) -> None:
    """Показать сообщение об успехе.

    :param message: Текст сообщения.
    """
    console.print(f"[{SUCCESS}]{message}[/]")


def warning(message: str) -> None:
    """Показать предупреждение.

    :param message: Текст сообщения.
    """
    console.print(f"[{WARNING}]{message}[/]")


def error(message: str) -> None:
    """Показать сообщение об ошибке.

    :param message: Текст сообщения.
    """
    console.print(f"[{ERROR}]{message}[/]")


def detail(message: str) -> None:
    """Показать подробное описание.

    :param message: Текст сообщения.
    """
    console.print(f"[{DETAIL}]{message}[/]")
