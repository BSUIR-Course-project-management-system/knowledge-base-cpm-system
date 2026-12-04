"""Плагин pytest: запускает тесты каждого микросервиса в отдельном процессе.

Все микросервисы используют пакет ``app`` с одинаковым именем, поэтому их
тесты нельзя импортировать в одном процессе. Плагин берёт список каталогов
из ``testpaths`` в ``pytest.ini`` и для каждого каталога запускает отдельный
процесс pytest.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SERVICE_RUN_ENV = "KB_SERVICE_TEST_RUN"
SELECTED_ENV = "KB_SELECTED_SERVICES"
KEYWORD_ENV = "KB_SERVICE_KEYWORD"
SERVICE_RESULTS: dict[str, str] = {}
ROOT = Path(__file__).resolve().parent


def _root(config) -> Path:
    return Path(config.rootpath).resolve()


def _coverage_requested(config) -> bool:
    if getattr(config.option, "no_cov", False):
        return False

    source = getattr(config.option, "cov_source", [])
    if source is None:
        return True
    if isinstance(source, list):
        return any(source)
    return bool(source)


def _service_dirs(config) -> dict[Path, Path]:
    root = _root(config)
    services: dict[Path, Path] = {}

    for entry in config.getini("testpaths"):
        directory = Path(entry)
        if not directory.is_absolute():
            directory = root / directory
        directory = directory.resolve()
        if directory.is_dir() and (directory / "tests").is_dir():
            services[directory] = directory

    return services


def _is_service_run() -> bool:
    return os.environ.get(SERVICE_RUN_ENV) == "1"


class ServiceTestSuite(pytest.Item):
    def __init__(self, *, service: Path, **kwargs) -> None:
        super().__init__(**kwargs)
        self.service = service

    def runtest(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            filter(None, [str(self.service), env.get("PYTHONPATH")])
        )
        env[SERVICE_RUN_ENV] = "1"
        env.pop(SELECTED_ENV, None)
        env.setdefault("PYTHONUTF8", "1")

        command = [sys.executable, "-m", "pytest", "tests", "-o", "addopts="]
        keyword = os.environ.get(KEYWORD_ENV)
        if keyword:
            command += ["-k", keyword]
        if _coverage_requested(self.config):
            env["COVERAGE_FILE"] = str(ROOT / ".coverage")
            command += [
                "--cov=app",
                "--cov-append",
                f"--cov-config={ROOT / '.coveragerc'}",
                "--cov-report=",
            ]

        result = subprocess.run(
            command,
            cwd=self.service,
            env=env,
            capture_output=True,
            text=True,
        )
        output = f"{result.stdout}{result.stderr}".strip()
        if result.returncode != 0:
            SERVICE_RESULTS[self.service.name] = "FAILED"
            raise AssertionError(
                f"Тесты сервиса {self.service.name} завершились с ошибкой:\n{output}"
            )

        lines = output.splitlines()
        summary = next(
            (
                line
                for line in reversed(lines)
                if "passed" in line or "failed" in line or "no tests ran" in line
            ),
            lines[-1] if lines else "ok",
        )
        SERVICE_RESULTS[self.service.name] = summary.strip("= ")

    def reportinfo(self):
        return self.path, 0, f"Тесты сервиса {self.service.name}"


class ServiceTestDirectory(pytest.Directory):
    def __init__(self, *, service: Path, **kwargs) -> None:
        super().__init__(**kwargs)
        self.service = service

    def collect(self):
        selected = os.environ.get(SELECTED_ENV)
        if selected and self.service.name not in selected.split(","):
            return

        yield ServiceTestSuite.from_parent(
            self,
            name=self.service.name,
            service=self.service,
        )


def pytest_load_initial_conftests(early_config, parser, args):
    if _is_service_run():
        return

    root = _root(early_config)
    if Path.cwd().resolve() != root:
        return

    keyword = getattr(early_config.known_args_namespace, "keyword", "") or ""
    if keyword:
        os.environ[KEYWORD_ENV] = keyword
        early_config.known_args_namespace.keyword = ""
    else:
        os.environ.pop(KEYWORD_ENV, None)

    services = _service_dirs(early_config)
    requested = list(early_config.known_args_namespace.file_or_dir)
    selected: list[str] = []
    remaining: list[str] = []

    for entry in requested:
        path = Path(entry)
        if not path.is_absolute():
            path = root / path
        resolved = path.resolve()
        if resolved in services:
            selected.append(resolved.name)
        else:
            remaining.append(entry)

    if selected:
        os.environ[SELECTED_ENV] = ",".join(selected)
        early_config.known_args_namespace.file_or_dir = [str(root), *remaining]
    elif not requested:
        early_config.known_args_namespace.file_or_dir = [str(root)]


def pytest_configure(config):
    if _is_service_run():
        return
    if os.environ.get(KEYWORD_ENV):
        config.option.keyword = ""


def pytest_collect_directory(path, parent):
    if _is_service_run():
        return None

    config = parent.config
    if Path.cwd().resolve() != _root(config):
        return None

    service = _service_dirs(config).get(Path(path).resolve())
    if service is None:
        return None

    return ServiceTestDirectory.from_parent(
        parent,
        path=path,
        service=service,
    )


def pytest_terminal_summary(terminalreporter):
    if not SERVICE_RESULTS:
        return

    terminalreporter.write_sep("-", "Результаты по сервисам")
    for name in sorted(SERVICE_RESULTS):
        terminalreporter.write_line(f"{name}: {SERVICE_RESULTS[name]}")
