"""Готовые модели документа для тестов чекеров (без извлечения из файлов)."""

from __future__ import annotations

from app.note_checker.model import BibliographyEntry, Location


def loc(
    order: int,
    *,
    page: int | None = None,
    section: str | None = None,
    element: str | None = None,
    file: str | None = None,
    line: int | None = None,
) -> Location:
    return Location(
        page=page,
        section=section,
        element=element,
        file=file,
        line=line,
        order=order,
    )


def bibliography(count: int = 10, start_order: int = 31) -> list[BibliographyEntry]:
    entries: list[BibliographyEntry] = []
    for index in range(count):
        entries.append(
            BibliographyEntry(
                number=index + 1,
                text=(
                    f"Автор {index + 1}. Название книги. – М. : Наука, "
                    f"{2000 + index}. – 200 с."
                ),
                location=loc(start_order + index),
            )
        )
    return entries
