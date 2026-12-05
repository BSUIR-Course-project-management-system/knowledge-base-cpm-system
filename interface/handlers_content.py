"""Обработчики тем, поиска, генерации и записок."""

from __future__ import annotations

from interface.commands import generation as generation_commands
from interface.commands import notes as notes_commands
from interface.commands import schedule as schedule_commands
from interface.commands import search as search_commands
from interface.commands import topics as topics_commands
from interface.ui import console as ui_console
from interface.ui import render, render_notes
from interface.ui.prompts import confirm


class ContentHandlersMixin:
    """Команды работы с темами и учебными документами."""

    def list_topics(self, argument: str = "") -> None:
        """Показать темы с фильтрами и пагинацией.

        :param argument: Не используется.
        """
        filters = topics_commands.prompt_filters()
        offset = 0
        while True:
            page = topics_commands.fetch_topics(self.gateway, filters, offset=offset)
            render.render_topics(self.console, page, offset=offset)

            items = list(page.get("items") or [])
            total = int(page.get("total") or 0)
            next_offset = offset + len(items)
            if not items or next_offset >= total:
                break
            if not confirm("Показать следующую страницу?", default=False):
                break
            offset = next_offset

    def recommend(self, argument: str = "") -> None:
        """Подобрать темы по запросу.

        :param argument: Не используется.
        """
        while True:
            response = search_commands.prompt_recommend(self.gateway)
            render.render_search_results(self.console, response)
            if not confirm("Продолжить поиск?", default=True):
                break

    def interests(self, argument: str = "") -> None:
        """Подобрать темы по технологиям из профиля.

        :param argument: Не используется.
        """
        response = search_commands.prompt_interests(self.gateway)
        render.render_search_results(self.console, response)

    def documents(self, argument: str = "") -> None:
        """Найти литературу по теме.

        :param argument: Не используется.
        """
        response = search_commands.prompt_documents(self.gateway)
        render.render_papers(self.console, response)

    def generate_themes(self, argument: str = "") -> None:
        """Сгенерировать идеи тем проектов.

        :param argument: Не используется.
        """
        subject_area = generation_commands.prompt_subject_area()
        with self.console.status("[bold green]Генерация тем...", spinner="dots"):
            response = generation_commands.generate_ideas(self.gateway, subject_area)
        render_notes.render_ideas(self.console, response)

    def notes(self, argument: str = "") -> None:
        """Работа с листом задания и проверкой записки.

        :param argument: Не используется.
        """
        action = notes_commands.prompt_action()

        if action == notes_commands.ACTION_GENERATE:
            with self.console.status(
                "[bold green]Загрузка полей листа задания...", spinner="dots"
            ):
                fields = notes_commands.fetch_fields(self.gateway)
            payload = notes_commands.build_student_payload(fields)
            with self.console.status(
                "[bold green]Генерация листа задания и титульника...",
                spinner="dots",
            ):
                response = notes_commands.generate(self.gateway, payload)
            render_notes.render_files(self.console, response)
            return

        if action == notes_commands.ACTION_FILES:
            with self.console.status(
                "[bold green]Получение списка файлов...", spinner="dots"
            ):
                response = notes_commands.list_files(self.gateway)
            render_notes.render_files(self.console, response)
            return

        if action == notes_commands.ACTION_DOWNLOAD:
            name, target = notes_commands.prompt_download(self.gateway)
            self.console.print(
                f"[{ui_console.SUCCESS}]Файл {name} сохранён: {target}[/]"
            )
            return

        if action == notes_commands.ACTION_CHECK:
            paths = notes_commands.prompt_check_paths()
            with self.console.status(
                "[bold green]Проверка пояснительной записки...",
                spinner="dots",
            ):
                response = notes_commands.check(self.gateway, paths)
            render_notes.render_findings(self.console, response)

    def schedule_generate(self, argument: str = "") -> None:
        """Сгенерировать расписание опроцентовок.

        :param argument: Не используется.
        """
        payload = schedule_commands.prompt_schedule()
        with self.console.status("[bold green]Генерация расписания...", spinner="dots"):
            response = schedule_commands.generate_schedule(self.gateway, payload)
        render_notes.render_schedule(self.console, response, payload)
