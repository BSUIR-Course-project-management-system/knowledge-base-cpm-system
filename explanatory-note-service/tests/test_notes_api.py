from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient
from pdf_factory import build_clean_note

TEX = r"""
\section{1 АНАЛИЗ}
Ошипка в тексте и ссылка [1].
"""

CLEAN_TEX = r"""
\section*{СОДЕРЖАНИЕ}
Содержание.
\section*{ВВЕДЕНИЕ}
Введение.
\section{1 АНАЛИЗ}
См. таблицу 1.1 и рисунок 1.1 [1].
\subsection{1.1 Вывод}
Вывод по разделу.
\begin{table}[h]
\caption{Таблица 1.1 – Сравнение}
\begin{tabular}{|c|c|}
\hline
A & 5 \\
\hline
\end{tabular}
\end{table}
\begin{figure}[h]
\includegraphics{scheme.pdf}
\caption{Рисунок 1.1 – Схема}
\end{figure}
\begin{itemize}
\item Первый элемент;
\item Второй элемент.
\end{itemize}
\section*{ЗАКЛЮЧЕНИЕ}
Итоги.
\section*{СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ}
[1] Иванов И. И. Книга. – М. : Наука, 2020. – 200 с.
[2] Петров П. П. Книга. – М. : Наука, 2021. – 200 с.
[3] Сидоров С. С. Книга. – М. : Наука, 2019. – 200 с.
[4] А. Книга. – М. : Наука, 2018. – 200 с.
[5] Б. Книга. – М. : Наука, 2017. – 200 с.
[6] В. Книга. – М. : Наука, 2016. – 200 с.
[7] Г. Книга. – М. : Наука, 2015. – 200 с.
[8] Д. Книга. – М. : Наука, 2014. – 200 с.
[9] Е. Книга. – М. : Наука, 2013. – 200 с.
[10] Ж. Книга. – М. : Наука, 2012. – 200 с.
"""


def _tex_files(content: bytes | str, name: str = "note.tex"):
    data = content.encode("utf-8") if isinstance(content, str) else content
    return [("files", (name, data, "text/x-tex"))]


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def test_check_tex_returns_findings(client):
    response = client.post("/notes/check", files=_tex_files(TEX))
    assert response.status_code == 200
    payload = response.json()

    assert payload["document"]["source_type"] == "tex"
    assert payload["document"]["files"] == ["note.tex"]
    assert payload["rule_set_version"] == "stp-01-2024@2.2.0"
    assert "BIB-MIN-001" in {item["rule_id"] for item in payload["findings"]}


def test_single_file_field_is_accepted(client):
    response = client.post(
        "/notes/check",
        files={"file": ("note.tex", TEX.encode(), "text/x-tex")},
    )
    assert response.status_code == 200
    assert response.json()["document"]["files"] == ["note.tex"]


def test_single_file_field_accepts_pdf(client, tmp_path):
    path = build_clean_note(tmp_path / "clean.pdf")
    response = client.post(
        "/notes/check",
        files={"file": ("clean.pdf", path.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["document"]["source_type"] == "pdf"


def test_single_file_endpoint_accepts_tex(client):
    response = client.post(
        "/notes/check-file",
        files={"file": ("note.tex", TEX.encode(), "text/x-tex")},
    )
    assert response.status_code == 200
    assert response.json()["document"]["files"] == ["note.tex"]


def test_single_file_endpoint_accepts_pdf(client, tmp_path):
    path = build_clean_note(tmp_path / "clean.pdf")
    response = client.post(
        "/notes/check-file",
        files={"file": ("clean.pdf", path.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["document"]["source_type"] == "pdf"


def test_openapi_exposes_binary_file_fields(client):
    schema = client.get("/openapi.json").json()
    components = schema["components"]["schemas"]
    body = next(
        component
        for component in components.values()
        if "files" in (component.get("properties") or {})
        and "file" in (component.get("properties") or {})
    )
    file_prop = body["properties"]["file"]
    file_variants = file_prop.get("anyOf") or [file_prop]
    assert any(variant.get("format") == "binary" for variant in file_variants)
    files = body["properties"]["files"]
    array = next(
        variant for variant in files["anyOf"] if variant.get("type") == "array"
    )
    assert array["items"]["format"] == "binary"


def test_check_multiple_tex_files_keeps_upload_order(client):
    files = [
        (
            "files",
            ("1-analysis.tex", r"\section{1 АНАЛИЗ}Текст.".encode(), "text/x-tex"),
        ),
        (
            "files",
            (
                "2-design.tex",
                r"\section{2 ПРОЕКТИРОВАНИЕ}Текст.".encode(),
                "text/x-tex",
            ),
        ),
    ]
    response = client.post("/notes/check", files=files)
    assert response.status_code == 200
    assert response.json()["document"]["files"] == ["1-analysis.tex", "2-design.tex"]


def test_check_zip_with_tex_sections(client):
    data = _zip_bytes(
        {
            "20-design.tex": r"\section{2 ПРОЕКТИРОВАНИЕ}Текст.".encode(),
            "10-analysis.tex": r"\section{1 АНАЛИЗ}Текст.".encode(),
            "readme.txt": b"ignored",
        }
    )
    response = client.post(
        "/notes/check", files=[("files", ("note.zip", data, "application/zip"))]
    )
    assert response.status_code == 200
    assert response.json()["document"]["files"] == [
        "10-analysis.tex",
        "20-design.tex",
    ]


def test_check_pdf_returns_pages(client, tmp_path):
    path = build_clean_note(tmp_path / "clean.pdf")
    response = client.post(
        "/notes/check",
        files=[("files", ("clean.pdf", path.read_bytes(), "application/pdf"))],
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["document"]["source_type"] == "pdf"
    assert payload["document"]["pages"] == 1
    assert payload["document"]["physical_pages"] == 1
    assert payload["document"]["files"] == ["clean.pdf"]


def test_mixed_pdf_and_tex_is_rejected(client, tmp_path):
    path = build_clean_note(tmp_path / "clean.pdf")
    files = [
        ("files", ("clean.pdf", path.read_bytes(), "application/pdf")),
        ("files", ("note.tex", TEX.encode(), "text/x-tex")),
    ]
    response = client.post("/notes/check", files=files)
    assert response.status_code == 422
    assert "не смешивая" in response.json()["detail"]


def test_unsupported_format_is_rejected(client):
    response = client.post(
        "/notes/check",
        files=[("files", ("note.docx", b"...", "application/msword"))],
    )
    assert response.status_code == 415
    assert "Неподдерживаемый формат" in response.json()["detail"]


def test_missing_files_are_rejected(client):
    response = client.post("/notes/check")
    assert response.status_code == 422
    assert "Приложите файл" in response.json()["detail"]


def test_broken_zip_is_rejected(client):
    response = client.post(
        "/notes/check",
        files=[("files", ("note.zip", b"not a zip", "application/zip"))],
    )
    assert response.status_code == 400
    assert "корректным ZIP" in response.json()["detail"]


def test_zip_without_tex_is_rejected(client):
    data = _zip_bytes({"readme.txt": b"no tex here"})
    response = client.post(
        "/notes/check", files=[("files", ("note.zip", data, "application/zip"))]
    )
    assert response.status_code == 422
    assert ".tex" in response.json()["detail"]


def test_zip_path_traversal_is_rejected(client):
    data = _zip_bytes({"../evil.tex": b"\\section{1 A}Text"})
    response = client.post(
        "/notes/check", files=[("files", ("note.zip", data, "application/zip"))]
    )
    assert response.status_code == 400
    assert "недопустимый путь" in response.json()["detail"]


def test_corrupt_pdf_is_rejected(client):
    response = client.post(
        "/notes/check",
        files=[("files", ("broken.pdf", b"not a pdf", "application/pdf"))],
    )
    assert response.status_code == 422
    assert "PDF" in response.json()["detail"]


def test_binary_tex_is_rejected(client):
    response = client.post(
        "/notes/check",
        files=[("files", ("note.tex", b"\x00\x01\x02binary", "text/x-tex"))],
    )
    assert response.status_code == 422
    assert "текстовым" in response.json()["detail"]


def test_response_contains_bibliography_statistics(client):
    response = client.post("/notes/check", files=_tex_files(CLEAN_TEX))
    assert response.status_code == 200
    stats = response.json()["stats"]["bibliography"]
    assert stats["total"] == 10
    assert stats["books_articles"] == 10
    assert stats["books_articles_share"] == 1.0


def test_repeated_check_is_identical(client):
    first = client.post("/notes/check", files=_tex_files(TEX)).json()
    second = client.post("/notes/check", files=_tex_files(TEX)).json()
    assert first == second


def test_clean_tex_has_no_findings(client):
    response = client.post("/notes/check", files=_tex_files(CLEAN_TEX))
    assert response.status_code == 200
    assert response.json()["findings"] == []


def test_total_size_limit(monkeypatch, tmp_path):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("MAX_NOTE_BYTES", "10")
    from app.main import app

    with TestClient(app) as test_client:
        response = test_client.post(
            "/notes/check",
            files=_tex_files(r"\section{1 АНАЛИЗ}Слишком длинный текст."),
        )
    assert response.status_code == 413
    assert "превышает" in response.json()["detail"]
