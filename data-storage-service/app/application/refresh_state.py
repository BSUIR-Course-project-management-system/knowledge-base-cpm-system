import threading
from datetime import datetime
from typing import Literal

from app.core.exceptions import RefreshInProgressError
from app.schemas import RefreshResponse

Status = Literal["started", "running", "ok", "failed"]


class RefreshState:
    """Состояние фонового обновления снимка."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._status: Status = "started"
        self._record_count = 0
        self._updated_at: datetime | None = None

    def try_start(self) -> None:
        """Помечает обновление как выполняющееся.

        :raises RefreshInProgressError: если обновление уже идёт.
        """
        with self._lock:
            if self._running:
                raise RefreshInProgressError("Обновление уже идёт")
            self._running = True
            self._status = "running"

    def finish_ok(self, record_count: int, updated_at: datetime) -> None:
        """Фиксирует успешное завершение обновления.

        :param record_count: Количество записей в новом снимке.
        :type record_count: int
        :param updated_at: Время формирования снимка.
        :type updated_at: datetime
        """
        with self._lock:
            self._status = "ok"
            self._record_count = record_count
            self._updated_at = updated_at

    def finish_failed(self) -> None:
        """Фиксирует неуспешное завершение, сохраняя метаданные последнего успеха."""
        with self._lock:
            self._status = "failed"

    def restore_ok(self, record_count: int, updated_at: datetime) -> None:
        """Восстанавливает успешное состояние из загруженного кэша.

        :param record_count: Количество записей в загруженном снимке.
        :type record_count: int
        :param updated_at: Время загруженного снимка.
        :type updated_at: datetime
        """
        with self._lock:
            self._status = "ok"
            self._record_count = record_count
            self._updated_at = updated_at

    def release_running(self) -> None:
        """Снимает признак выполнения, не меняя итоговый статус.

        Используется в ``finally``, чтобы гарантированно разблокировать
        повторный запуск даже при неожиданной ошибке.
        """
        with self._lock:
            self._running = False

    def status(self) -> RefreshResponse:
        """Возвращает текущее состояние обновления.

        :return: Ответ со статусом и метаданными последнего успеха.
        :rtype: RefreshResponse
        """
        with self._lock:
            return RefreshResponse(
                status=self._status,
                record_count=self._record_count,
                updated_at=self._updated_at,
            )
