from __future__ import annotations

import pytest

from app.core.exceptions import DocumentExtractionError
from app.note_checker.extraction.tex_cleaner import extract_tex, merge_tex_documents

SAMPLE = r"""
\section*{СОДЕРЖАНИЕ}
Содержание записки.

\section*{ВВЕДЕНИЕ}
Актуальность темы подтверждается источниками \cite{ivanov}.

\section{1 АНАЛИЗ}
Формула $E = mc^2$ не должна попасть в текст, как и адрес \url{http://example.org}.
См. таблицу 1.1 и рисунок 1.1 \cite{petrov}.

\begin{table}[h]
\caption{Таблица 1.1 – Сравнение подходов}
\begin{tabular}{|c|c|}
\hline
Подход & Оценка \\
\hline
A & 5 \\
\hline
\end{tabular}
\end{table}

\begin{figure}[h]
\includegraphics{scheme.pdf}
\caption{Рисунок 1.1 – Схема системы}
\end{figure}

\begin{lstlisting}
secret_listing_code()
\end{lstlisting}

\begin{itemize}
\item Первый элемент;
\item Второй элемент.
\end{itemize}

\begin{thebibliography}{9}
\bibitem{ivanov} Иванов И. И. Книга. – Минск : БГУИР, 2020. – 200 с.
\bibitem{petrov} Петров П. П. Статья // Журнал. – 2021. – № 3. – С. 10–15.
\end{thebibliography}
"""


def test_extracts_structure_and_cleans_markup():
    document = extract_tex(SAMPLE, "note.tex")

    assert document.source_type.value == "tex"
    assert [heading.number for heading in document.headings] == [
        None,
        None,
        "1",
    ]
    assert document.headings[2].title == "АНАЛИЗ"

    assert len(document.tables) == 1
    table = document.tables[0]
    assert table.number == "1.1"
    assert table.caption_position == "above"
    assert table.cells == [["Подход", "Оценка"], ["A", "5"]]

    assert len(document.figures) == 1
    assert document.figures[0].caption_position == "below"

    assert len(document.lists) == 1
    assert [item.marker for item in document.lists[0].items] == ["–", "–"]

    text = " ".join(fragment.text for fragment in document.fragments)
    assert "E = mc" not in text
    assert "http://example.org" not in text
    assert "secret_listing_code" not in text
    assert "Актуальность темы подтверждается" in text


def test_locations_have_file_and_line():
    document = extract_tex(SAMPLE, "30-design.tex")
    heading = next(item for item in document.headings if item.title == "АНАЛИЗ")
    assert heading.location.file == "30-design.tex"
    assert heading.location.line and heading.location.line > 1
    paragraph = next(
        fragment
        for fragment in document.fragments
        if "Формула" in fragment.text
    )
    assert paragraph.location.file == "30-design.tex"
    assert paragraph.location.line


def test_bibliography_section_is_parsed_without_environment():
    source = r"""
\section*{СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ}
[1] Иванов И. И. Книга. – М. : Наука, 2020. – 200 с.
[2] Петров П. П. Статья // Журнал. – 2021. – № 3. – С. 10–15.
"""
    document = extract_tex(source, "bib.tex")
    assert [entry.number for entry in document.bibliography] == [1, 2]
    assert document.bibliography[0].text.startswith("Иванов")


def test_multifile_merge_preserves_order():
    first = extract_tex(r"\section{1 АНАЛИЗ}Текст.", "10-analysis.tex")
    second = extract_tex(r"\section{2 ПРОЕКТИРОВАНИЕ}Текст.", "20-design.tex")
    merged = merge_tex_documents([first, second])

    assert [item.location.file for item in merged.headings] == [
        "10-analysis.tex",
        "20-design.tex",
    ]
    orders = [item.location.order for item in merged.headings]
    assert orders == sorted(orders)
    assert all(file for file in (item.location.file for item in merged.fragments))


def test_empty_tex_is_rejected():
    with pytest.raises(DocumentExtractionError, match="пуст"):
        extract_tex("   \n", "empty.tex")
