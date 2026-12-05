from datetime import datetime, timezone

import pytest

from app.application.refresh_state import RefreshState
from app.application.snapshot_holder import SnapshotHolder
from app.core.exceptions import RefreshInProgressError
from app.domain.snapshot import Snapshot

UPDATED_AT = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def _snapshot() -> Snapshot:
    return Snapshot(
        topics=(),
        groups=(),
        milestones={},
        updated_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
    )


class TestRefreshState:
    def test_initial_status(self) -> None:
        state = RefreshState()

        status = state.status()

        assert status.status == "started"
        assert status.record_count == 0
        assert status.updated_at is None

    def test_try_start_sets_running(self) -> None:
        state = RefreshState()

        state.try_start()

        assert state.status().status == "running"

    def test_try_start_twice_raises(self) -> None:
        state = RefreshState()
        state.try_start()

        with pytest.raises(RefreshInProgressError):
            state.try_start()

    def test_finish_ok_sets_metadata(self) -> None:
        state = RefreshState()
        state.try_start()

        state.finish_ok(record_count=5, updated_at=UPDATED_AT)

        status = state.status()
        assert status.status == "ok"
        assert status.record_count == 5
        assert status.updated_at == UPDATED_AT

    def test_finish_failed_before_first_success(self) -> None:
        state = RefreshState()
        state.try_start()

        state.finish_failed()

        status = state.status()
        assert status.status == "failed"
        assert status.record_count == 0
        assert status.updated_at is None

    def test_finish_failed_keeps_last_success_metadata(self) -> None:
        state = RefreshState()
        state.try_start()
        state.finish_ok(record_count=5, updated_at=UPDATED_AT)
        state.release_running()

        state.try_start()
        state.finish_failed()

        status = state.status()
        assert status.status == "failed"
        assert status.record_count == 5
        assert status.updated_at == UPDATED_AT

    def test_restore_ok(self) -> None:
        state = RefreshState()

        state.restore_ok(record_count=3, updated_at=UPDATED_AT)

        status = state.status()
        assert status.status == "ok"
        assert status.record_count == 3
        assert status.updated_at == UPDATED_AT

    def test_try_start_keeps_last_success_metadata(self) -> None:
        state = RefreshState()
        state.restore_ok(record_count=3, updated_at=UPDATED_AT)

        state.try_start()

        status = state.status()
        assert status.status == "running"
        assert status.record_count == 3
        assert status.updated_at == UPDATED_AT

    def test_release_running_does_not_change_status(self) -> None:
        state = RefreshState()
        state.try_start()

        state.release_running()

        assert state.status().status == "running"
        state.try_start()
        assert state.status().status == "running"


class TestSnapshotHolder:
    def test_empty_holder_returns_none(self) -> None:
        assert SnapshotHolder().get() is None

    def test_sets_and_replaces_snapshot(self) -> None:
        holder = SnapshotHolder()
        first = _snapshot()
        second = _snapshot()

        holder.set(first)
        assert holder.get() is first

        holder.set(second)
        assert holder.get() is second
