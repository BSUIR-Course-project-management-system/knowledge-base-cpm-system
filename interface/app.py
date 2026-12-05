"""Приложение CLI: баннер, меню по роли и диспетчеризация команд."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field

from rich.console import Console

from interface.client import GatewayClient
from interface.errors import ApiError, AuthError, ServiceUnavailable
from interface.handlers_admin import AdminHandlersMixin
from interface.handlers_auth import AuthHandlersMixin
from interface.handlers_content import ContentHandlersMixin
from interface.menu import Command, build_commands
from interface.session import Session
from interface.ui import console as ui_console
from interface.ui.banner import print_banner
from interface.ui.prompts import PromptCancelled

COMMAND_PROMPT = " [bold cyan]◉ ввод:[/] "
GOODBYE = "[bold red]Выход из программы...[/bold red]\n[bold]До новых встреч![/]\n"


@dataclass
class Application(AuthHandlersMixin, ContentHandlersMixin, AdminHandlersMixin):
    """Консольное приложение системы курсовых и дипломных проектов.

    :param console: Консоль для вывода; по умолчанию общая консоль приложения.
    :param client: Клиент шлюза; по умолчанию создаётся по настройкам.
    :param session: Хранилище токенов.
    """

    console: Console = field(default_factory=lambda: ui_console.console)
    client: GatewayClient | None = None
    session: Session = field(default_factory=Session)
    _commands: dict[str, Command] = field(default_factory=dict, init=False)
    _aliases: dict[str, str] = field(default_factory=dict, init=False)
    _running: bool = field(default=True, init=False)
    _role: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = GatewayClient(session=self.session)

        self._role = self.client.role
        if self.client.is_authenticated and self._role is None:
            self.client.clear_auth()

        self._register_commands()

    @property
    def gateway(self) -> GatewayClient:
        """Клиент шлюза (после инициализации всегда существует)."""
        assert self.client is not None
        return self.client

    def _register_commands(self) -> None:
        """Зарегистрировать доступные команды."""
        for command in build_commands(self):
            self._register(command)

    def _register(self, command: Command) -> None:
        """Добавить команду в меню.

        :param command: Описание команды.
        """
        self._commands[command.name] = command
        for alias in command.aliases:
            self._aliases[alias] = command.name

    def _role_key(self) -> str:
        """Роль для проверки доступа; до входа — ``guest``."""
        return self._role or "guest"

    def _visible_commands(self) -> list[Command]:
        """Вернуть команды, доступные текущей роли.

        :return: Список команд в порядке регистрации.
        """
        return [
            command
            for command in self._commands.values()
            if "*" in command.roles or self._role_key() in command.roles
        ]

    def run(self) -> None:
        """Показать баннер и запустить цикл ввода команд."""
        print_banner(self.console)
        self._setup_readline()
        while self._running:
            try:
                raw = self.console.input(COMMAND_PROMPT)
            except KeyboardInterrupt:
                self.console.print()
                self._warn("Для выхода введите exit.")
                continue
            except EOFError:
                self.console.print()
                break

            line = raw.strip()
            if not line:
                continue

            try:
                self.dispatch(line)
            except PromptCancelled:
                self.console.print()
                self._warn("Действие отменено.")
            except AuthError as exc:
                self._expire_session()
                self._warn(str(exc))
            except ServiceUnavailable as exc:
                self._error(str(exc))
            except ApiError as exc:
                self._error(str(exc))
            except KeyboardInterrupt:
                self.console.print()
                self._warn("Действие прервано пользователем.")
            except Exception as exc:  # noqa: BLE001 - CLI не должен падать с traceback
                self._error(f"Ошибка: {exc}")

        self.console.print(GOODBYE)

    def dispatch(self, line: str) -> None:
        """Выполнить команду по строке ввода.

        :param line: Строка, введённая пользователем.
        """
        name, _, argument = line.partition(" ")
        command = self._resolve(name)
        if command is None:
            self._error(f"Неизвестная команда: {name}")
            self.console.print(
                "Напишите [dodger_blue1]help[/] или [dodger_blue1]?[/] "
                "для списка команд."
            )
            return

        if "*" not in command.roles and self._role_key() not in command.roles:
            if self._role is None:
                self._warn("Сначала войдите в систему командой login.")
            else:
                self._error("Недостаточно прав для этой команды.")
            return

        command.handler(argument.strip())

    def _resolve(self, name: str) -> Command | None:
        """Найти команду по имени или псевдониму.

        :param name: Введённое имя команды.
        :return: Команда либо ``None``, если имя неизвестно.
        """
        key = name.strip().lower()
        key = self._aliases.get(key, key)
        return self._commands.get(key)

    def show_help(self, argument: str = "") -> None:
        """Показать быстрый старт или справку по одной команде.

        :param argument: Имя команды для подробной справки.
        """
        if argument:
            command = self._resolve(argument)
            if command is None:
                self._error(f"Неизвестная команда: {argument}")
                return
            self.console.print(f"[green]⦿ {command.name}[/]   — {command.description}")
            return

        self.console.print()
        self.console.print("[bold cyan]Быстрый старт:[/bold cyan]")
        for command in self._visible_commands():
            self.console.print(f"[green]⦿ {command.name}[/]   — {command.description}")
        self.console.print()

    def exit(self, argument: str = "") -> None:
        """Остановить цикл команд.

        :param argument: Не используется.
        """
        self._running = False

    def _expire_session(self) -> None:
        """Сбросить локальную сессию после ошибки авторизации."""
        if not self.gateway.is_authenticated:
            self._role = None

    def _warn(self, message: str) -> None:
        """Показать предупреждение в консоли приложения.

        :param message: Текст сообщения.
        """
        self.console.print(f"[{ui_console.WARNING}]{message}[/]")

    def _error(self, message: str) -> None:
        """Показать ошибку в консоли приложения.

        :param message: Текст сообщения.
        """
        self.console.print(f"[{ui_console.ERROR}]{message}[/]")

    def _setup_readline(self) -> None:
        """Включить автодополнение команд по Tab (кроме Windows)."""
        if sys.platform == "win32":
            return

        try:
            import readline
        except ImportError:
            return

        names = sorted(list(self._commands) + list(self._aliases))

        def completer(text: str, state: int) -> str | None:
            options = [name for name in names if name.startswith(text)]
            return options[state] if state < len(options) else None

        readline.set_completer(completer)
        readline.set_completer_delims(" ")
        if readline.__doc__ and "libedit" in readline.__doc__:
            readline.parse_and_bind("bind ^I rl_complete")
        else:
            readline.parse_and_bind("tab: complete")
