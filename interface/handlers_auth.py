"""Обработчики входа, регистрации и профиля."""

from __future__ import annotations

from interface.commands import auth as auth_commands
from interface.ui import console as ui_console
from interface.ui import render


class AuthHandlersMixin:
    """Команды авторизации и профиля."""

    def login(self, argument: str = "") -> None:
        """Войти в систему.

        :param argument: Не используется.
        """
        auth_commands.prompt_login(self.gateway)
        self._after_authentication()

    def register(self, argument: str = "") -> None:
        """Зарегистрироваться.

        :param argument: Не используется.
        """
        auth_commands.prompt_register(self.gateway)
        self._after_authentication()

    def _after_authentication(self) -> None:
        """Обновить роль и сообщить об успешном входе."""
        self._role = self.gateway.role
        if not self._role:
            self._warn("Не удалось определить роль пользователя.")
            return
        label = render.ROLE_LABELS.get(self._role, self._role)
        self.console.print(f"[{ui_console.SUCCESS}]Вход выполнен. Роль: {label}.[/]")

    def logout(self, argument: str = "") -> None:
        """Выйти из аккаунта.

        :param argument: Не используется.
        """
        try:
            auth_commands.logout(self.gateway)
        finally:
            self._role = None
        self.console.print(f"[{ui_console.SUCCESS}]Вы вышли из системы.[/]")

    def whoami(self, argument: str = "") -> None:
        """Показать профиль текущего пользователя.

        :param argument: Не используется.
        """
        info = auth_commands.whoami(self.gateway)
        render.render_profile(self.console, info)

    def edit_profile(self, argument: str = "") -> None:
        """Изменить профиль текущего пользователя.

        :param argument: Не используется.
        """
        info = auth_commands.edit_profile(self.gateway)
        render.render_profile(self.console, info)
        self.console.print(f"[{ui_console.SUCCESS}]Профиль обновлён.[/]")
