"""Команды листа задания и проверки пояснительной записки."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from interface.client import GatewayClient
from interface.ui import prompts
from interface.ui.prompts import PromptCancelled

ACTION_GENERATE = "Заполнить лист задания и титульник"
ACTION_FILES = "Список файлов"
ACTION_DOWNLOAD = "Скачать файл"
ACTION_CHECK = "Проверить пояснительную записку"

ACTIONS = [ACTION_GENERATE, ACTION_FILES, ACTION_DOWNLOAD, ACTION_CHECK]

SUPPORTED_SUFFIXES = {".pdf", ".tex", ".zip"}

FIELD_LABELS = {
    "project_system_name": "Название проектируемой системы",
    "student_full_name_long": "ФИО студента полностью",
    "student_fio_short": "ФИО студента кратко",
    "student_group_code": "Код группы",
    "student_code": "Номер по списку",
    "curator_fio_short": "ФИО куратора кратко",
    "examiner_fio_short": "ФИО проверяющего кратко",
    "source_data_for_project": "Исходные данные для проекта",
    "note_sections": "Разделы пояснительной записки",
    "graphic_material": "Графический материал",
}


def prompt_action() -> str:
    """Выбрать действие с листом задания.

    :return: Название действия.
    """
    return prompts.select("Лист задания:", ACTIONS)


def fetch_fields(client: GatewayClient) -> dict[str, Any]:
    """Получить описание полей формы.

    :param client: Клиент шлюза.
    :return: Ответ с полями ``system`` и ``student``.
    """
    return client.get_note_fields()


def _row_validator(spec: dict[str, Any], required: bool):
    """Создать проверку строки многострочного поля.

    :param spec: Описание поля из ``fields.json``.
    :param required: Обязательна ли эта строка.
    :return: Функция проверки для questionary.
    """

    def validator(value: str) -> bool | str:
        text = value.strip()
        if required and not text:
            return "Значение не может быть пустым."
        max_chars = spec.get("max_chars")
        if max_chars and len(text) > int(max_chars):
            return f"Не больше {max_chars} символов."
        return True

    return validator


def _prompt_scalar(name: str, spec: dict[str, Any]) -> str:
    """Запросить одиночное поле.

    :param name: Имя поля.
    :param spec: Описание поля.
    :return: Введённое значение.
    """
    label = FIELD_LABELS.get(name, name)
    required = spec.get("type") == "req"
    return prompts.text(
        f"{label}:",
        validate=_row_validator(spec, required),
    ).strip()


def _prompt_rows(name: str, spec: dict[str, Any]) -> list[str]:
    """Запросить строки многострочного поля.

    :param name: Имя поля.
    :param spec: Описание поля.
    :return: Введённые строки без серверных значений по умолчанию.
    """
    label = FIELD_LABELS.get(name, name)
    default_rows = list(spec.get("default_rows") or [])
    max_rows = int(spec.get("max_rows") or 0)
    min_rows = int(spec.get("min_rows") or 0) if spec.get("required") else 0
    max_user_rows = max(0, max_rows - len(default_rows))

    rows: list[str] = []
    for index in range(1, max_user_rows + 1):
        required = index <= min_rows
        if name == "note_sections":
            message = f"{label}, раздел {index}:"
        elif required:
            message = f"{label}, строка {index}:"
        else:
            message = f"{label}, строка {index} (Enter — закончить):"

        value = prompts.text(
            message,
            validate=_row_validator(spec, required),
        ).strip()
        if not value and not required:
            break
        rows.append(value)
    return rows


def build_student_payload(fields: dict[str, Any]) -> dict[str, Any]:
    """Собрать поля студента по описанию формы.

    :param fields: Ответ ``GET /notes/fields``.
    :return: Тело запроса ``POST /notes/generate``.
    """
    specs = fields.get("student") or {}
    payload: dict[str, Any] = {}
    for name, spec in specs.items():
        if not isinstance(spec, dict):
            continue
        field_type = spec.get("type")
        if field_type in ("req", "opt"):
            payload[name] = _prompt_scalar(name, spec)
        elif field_type == "mltrow":
            payload[name] = _prompt_rows(name, spec)
    return payload


def generate(client: GatewayClient, payload: dict[str, Any]) -> dict[str, Any]:
    """Сгенерировать файлы листа задания.

    :param client: Клиент шлюза.
    :param payload: Поля студента.
    :return: Ответ с полем ``files``.
    """
    return client.generate_note(payload)


def list_files(client: GatewayClient) -> dict[str, Any]:
    """Получить список сгенерированных файлов.

    :param client: Клиент шлюза.
    :return: Ответ с полем ``files``.
    """
    return client.list_note_files()


def _validate_directory(value: str) -> bool | str:
    """Проверить, что папка существует.

    :param value: Введённый путь.
    :return: ``True`` либо текст ошибки.
    """
    path = Path(value).expanduser()
    if path.is_dir():
        return True
    return "Папка не найдена."


def prompt_download(client: GatewayClient) -> tuple[str, Path]:
    """Выбрать файл и сохранить его в папку.

    :param client: Клиент шлюза.
    :return: Имя файла и путь сохранения.
    :raises ValueError: Если файлов ещё нет.
    :raises PromptCancelled: Если пользователь отказался перезаписывать файл.
    """
    response = client.list_note_files()
    files = list(response.get("files") or [])
    if not files:
        raise ValueError("Файлы ещё не сгенерированы.")

    names = [str(item.get("name")) for item in files if item.get("name")]
    name = prompts.select("Выберите файл:", names)
    folder = prompts.text(
        "Папка для сохранения:",
        default=str(Path.cwd()),
        validate=_validate_directory,
    ).strip()

    target = Path(folder).expanduser() / name
    if target.exists() and not prompts.confirm(
        f"Файл {target} существует. Перезаписать?", default=False
    ):
        raise PromptCancelled

    target.write_bytes(client.download_note_file(name))
    return name, target


def _validate_note_path(value: str) -> bool | str:
    """Проверить путь к файлу записки.

    :param value: Введённый путь; пустая строка завершает ввод.
    :return: ``True`` либо текст ошибки.
    """
    if not value.strip():
        return True
    path = Path(value).expanduser()
    if not path.is_file():
        return "Файл не найден."
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        return "Поддерживаются файлы .pdf, .tex и .zip."
    return True


def _validate_required_note_path(value: str) -> bool | str:
    """Проверить путь к первому файлу записки.

    :param value: Введённый путь.
    :return: ``True`` либо текст ошибки.
    """
    if not value.strip():
        return "Укажите файл записки."
    return _validate_note_path(value)


def _validate_tex_path(value: str) -> bool | str:
    """Проверить дополнительный .tex-файл.

    :param value: Введённый путь.
    :return: ``True`` либо текст ошибки.
    """
    path = Path(value).expanduser()
    if not path.is_file():
        return "Файл не найден."
    if path.suffix.lower() != ".tex":
        return "Для набора разделов нужны файлы .tex."
    return True


def prompt_check_paths() -> list[Path]:
    """Запросить один файл записки и, при желании, дополнительные .tex.

    Для PDF и ZIP проверка выполняется одним файлом. Для .tex можно добавить
    остальные разделы — тогда используется multi-file проверка.

    :return: Непустой список существующих файлов.
    :raises ValueError: Если не выбран ни один файл.
    """
    raw = prompts.text(
        "Путь к файлу записки (PDF, .tex или .zip):",
        validate=_validate_required_note_path,
    ).strip()
    if not raw:
        raise ValueError("Не выбран ни один файл.")

    first = Path(raw).expanduser()
    paths = [first]

    while first.suffix.lower() == ".tex" and prompts.confirm(
        "Добавить ещё .tex-файл раздела?", default=False
    ):
        extra = prompts.text(
            "Путь к .tex-файлу:",
            validate=_validate_tex_path,
        ).strip()
        if extra:
            paths.append(Path(extra).expanduser())

    return paths


def check(client: GatewayClient, paths: list[Path]) -> dict[str, Any]:
    """Отправить записку на проверку.

    Один файл проверяется через ``/notes/check-file``, несколько .tex-разделов —
    через ``/notes/check``.

    :param client: Клиент шлюза.
    :param paths: Пути к файлам.
    :return: Ответ с замечаниями.
    """
    if len(paths) == 1:
        return client.check_note_file(paths[0])
    return client.check_note(paths)
