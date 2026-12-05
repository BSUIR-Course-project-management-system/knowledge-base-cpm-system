"""Результат рендера должен совпадать с эталоном, снятым до рефакторинга."""

from pathlib import Path

from app.config import Settings
from app.schemas import STUDENT_EXAMPLE
from app.task_sheet_filler.service import TaskSheetService

GOLDEN = Path(__file__).parent / "golden"
FILE_NAMES = ("course_task.tex", "course_title.tex")

SPECIAL_STUDENT = dict(STUDENT_EXAMPLE)
SPECIAL_STUDENT.update(
    {
        "project_system_name": r"Система A_B & $100% #1",
        "student_full_name_long": r"Петров Пётр Петрович (тест ~ ^)",
        "student_fio_short": "П.П.Петров",
        "curator_fio_short": "И.О.Иванов",
        "examiner_fio_short": "А. Б. Смирнов",
        "student_code": "42",
        "note_sections": ["Анализ_данных", "Синтез & проверка", "Реализация 100%"],
    }
)


def _generate(student, out_dir):
    service = TaskSheetService(Settings(output_dir=out_dir))
    result = service.generate(student)
    assert [file.name for file in result.files] == list(FILE_NAMES)
    return result


def test_basic_output_matches_golden(out_dir):
    _generate(STUDENT_EXAMPLE, out_dir)
    for name in FILE_NAMES:
        assert (out_dir / name).read_bytes() == (GOLDEN / "basic" / name).read_bytes()


def test_special_chars_output_matches_golden(out_dir):
    _generate(SPECIAL_STUDENT, out_dir)
    for name in FILE_NAMES:
        assert (out_dir / name).read_bytes() == (GOLDEN / "special" / name).read_bytes()
