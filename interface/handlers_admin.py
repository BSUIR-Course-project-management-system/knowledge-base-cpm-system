"""Обработчики административного меню."""

from __future__ import annotations

import time

from interface.commands import admin as admin_commands
from interface.ui import console as ui_console
from interface.ui import render_admin
from interface.ui.prompts import confirm


class AdminHandlersMixin:
    """Команды администратора."""

    def admin(self, argument: str = "") -> None:
        """Открыть административное меню.

        :param argument: Не используется.
        """
        action = admin_commands.prompt_action()

        if action == admin_commands.STORAGE_REFRESH:
            self._admin_refresh()
        elif action == admin_commands.STORAGE_STATUS:
            with self.console.status(
                "[bold green]Получение статуса...", spinner="dots"
            ):
                response = admin_commands.storage_status(self.gateway)
            render_admin.render_refresh(self.console, response)
        elif action == admin_commands.USERS:
            self._admin_users()
        elif action == admin_commands.SYSTEM:
            self._admin_system()
        elif action == admin_commands.RULES:
            with self.console.status("[bold green]Загрузка правил...", spinner="dots"):
                response = admin_commands.get_rules(self.gateway)
            render_admin.render_rules(self.console, response)
        elif action == admin_commands.GROUPS:
            self._admin_groups()
        elif action == admin_commands.SEARCH_UPDATE:
            self._admin_search_update()
        elif action == admin_commands.THEME_READY:
            with self.console.status(
                "[bold green]Проверка генератора тем...", spinner="dots"
            ):
                payload = admin_commands.theme_ready(self.gateway)
            render_admin.render_theme_ready(self.console, payload)

    def _admin_refresh(self) -> None:
        """Запустить обновление данных и дождаться результата."""
        with self.console.status(
            "[bold green]Запуск обновления данных...", spinner="dots"
        ):
            response = admin_commands.refresh_storage(self.gateway)
        render_admin.render_refresh(self.console, response)

        if not admin_commands.is_refresh_running(response):
            return

        attempts = 0
        while admin_commands.is_refresh_running(response) and attempts < 60:
            time.sleep(2)
            with self.console.status(
                "[bold green]Ожидание обновления данных...", spinner="dots"
            ):
                response = admin_commands.storage_status(self.gateway)
            attempts += 1

        if admin_commands.is_refresh_running(response):
            self._warn("Обновление ещё выполняется. Проверьте статус позже.")
        else:
            render_admin.render_refresh(self.console, response)

    def _admin_users(self) -> None:
        """Показать пользователей и выполнить действие."""
        while True:
            with self.console.status(
                "[bold green]Загрузка пользователей...", spinner="dots"
            ):
                users = admin_commands.list_users(self.gateway)
            render_admin.render_users(self.console, users)

            action = admin_commands.prompt_user_action()
            if action == admin_commands.USER_BACK:
                return

            user_id = admin_commands.prompt_user_id()

            if action == admin_commands.USER_VIEW:
                with self.console.status(
                    "[bold green]Загрузка пользователя...", spinner="dots"
                ):
                    user = admin_commands.get_user(self.gateway, user_id)
                render_admin.render_users(self.console, [user])
                continue

            if action == admin_commands.USER_ROLE:
                role = admin_commands.prompt_role()
                if not confirm(
                    f"Изменить роль пользователя {user_id} на {role}?",
                    default=False,
                ):
                    continue
                with self.console.status(
                    "[bold green]Изменение роли...", spinner="dots"
                ):
                    user = admin_commands.update_user_role(self.gateway, user_id, role)
                self.console.print(f"[{ui_console.SUCCESS}]Роль изменена.[/]")
                render_admin.render_users(self.console, [user])
                continue

            if action == admin_commands.USER_REVOKE:
                if not confirm(
                    f"Отозвать все сессии пользователя {user_id}?",
                    default=False,
                ):
                    continue
                with self.console.status("[bold green]Отзыв сессий...", spinner="dots"):
                    result = admin_commands.revoke_user_sessions(self.gateway, user_id)
                revoked = (
                    result.get("revoked", 0) if isinstance(result, dict) else result
                )
                self.console.print(
                    f"[{ui_console.SUCCESS}]Отозвано сессий: {revoked}.[/]"
                )
                continue

            if action == admin_commands.USER_DELETE:
                if not confirm(
                    f"Удалить пользователя {user_id} без возможности восстановления?",
                    default=False,
                ):
                    continue
                with self.console.status(
                    "[bold green]Удаление пользователя...", spinner="dots"
                ):
                    admin_commands.delete_user(self.gateway, user_id)
                self.console.print(f"[{ui_console.SUCCESS}]Пользователь удалён.[/]")

    def _admin_system(self) -> None:
        """Показать и изменить системные данные листа задания."""
        with self.console.status(
            "[bold green]Загрузка системных данных...", spinner="dots"
        ):
            current = admin_commands.get_system(self.gateway)
        render_admin.render_system_values(self.console, current)

        action = admin_commands.prompt_system_action()
        if action == admin_commands.SYSTEM_BACK:
            return

        fields = admin_commands.get_system_fields(self.gateway)
        values = current.get("values") or {}

        if action == admin_commands.SYSTEM_PATCH:
            changes = admin_commands.prompt_system_patch(fields, values)
            if not changes:
                self._warn("Изменений нет.")
                return
            with self.console.status(
                "[bold green]Сохранение системных данных...", spinner="dots"
            ):
                updated = admin_commands.patch_system(self.gateway, changes)
            render_admin.render_system_values(self.console, updated)
            return

        if action == admin_commands.SYSTEM_REPLACE:
            replacement = admin_commands.prompt_system_replace(fields, values)
            if not confirm("Заменить все системные данные?", default=False):
                return
            with self.console.status(
                "[bold green]Сохранение системных данных...", spinner="dots"
            ):
                updated = admin_commands.replace_system(self.gateway, replacement)
            render_admin.render_system_values(self.console, updated)

    def _admin_groups(self) -> None:
        """Показать группы и студентов выбранной группы."""
        with self.console.status("[bold green]Загрузка групп...", spinner="dots"):
            groups = admin_commands.list_groups(self.gateway)
        render_admin.render_groups(self.console, groups)
        if not groups:
            return

        group_id = admin_commands.prompt_group_id(groups)
        with self.console.status("[bold green]Загрузка группы...", spinner="dots"):
            group = admin_commands.get_group(self.gateway, group_id)
        render_admin.render_group(self.console, group)

    def _admin_search_update(self) -> None:
        """Обновить поисковый индекс."""
        if not confirm("Обновить поисковый индекс?", default=False):
            return
        with self.console.status(
            "[bold green]Обновление поискового индекса...", spinner="dots"
        ):
            response = admin_commands.update_search_data(self.gateway)
        render_admin.render_search_update(self.console, response)
