"""Точка входа консольного интерфейса."""

from __future__ import annotations

from interface.app import Application


def main() -> None:
    """Запустить консольный интерфейс."""
    Application().run()


if __name__ == "__main__":
    main()
