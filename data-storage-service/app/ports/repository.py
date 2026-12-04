from typing import Protocol

from app.domain.snapshot import Snapshot


class SnapshotRepository(Protocol):
    """Хранилище единственного снимка данных."""

    def load(self) -> Snapshot | None:
        """Загружает сохранённый снимок.

        :return: Снимок или ``None``, если кэш отсутствует или несовместим.
        :rtype: Snapshot | None
        """
        ...

    def save(self, snapshot: Snapshot) -> None:
        """Сохраняет снимок, заменяя предыдущий.

        :param snapshot: Новый снимок.
        :type snapshot: Snapshot
        :raises SaveError: если сохранить снимок не удалось.
        """
        ...
