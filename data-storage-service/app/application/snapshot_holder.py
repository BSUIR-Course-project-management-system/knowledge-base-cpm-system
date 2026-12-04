import threading

from app.domain.snapshot import Snapshot


class SnapshotHolder:
    """Потокобезопасно хранит текущий опубликованный снимок."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshot: Snapshot | None = None

    def get(self) -> Snapshot | None:
        """Возвращает текущий снимок.

        :return: Снимок или ``None``, если он ещё не опубликован.
        :rtype: Snapshot | None
        """
        with self._lock:
            return self._snapshot

    def set(self, snapshot: Snapshot) -> None:
        """Атомарно заменяет текущий снимок.

        :param snapshot: Новый неизменяемый снимок.
        :type snapshot: Snapshot
        """
        with self._lock:
            self._snapshot = snapshot
