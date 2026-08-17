import pytest

from attribution.runtime_lock import WatcherActiveError, WatcherLock


def test_second_runtime_lock_is_rejected(tmp_vault):
    with WatcherLock(tmp_vault):
        with pytest.raises(WatcherActiveError, match="watcher is active"):
            with WatcherLock(tmp_vault):
                pass


def test_lock_is_reusable_after_release(tmp_vault):
    with WatcherLock(tmp_vault):
        pass
    with WatcherLock(tmp_vault):
        pass
