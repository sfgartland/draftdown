import pytest

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.rebuild import rebuild_unknown_baseline
from attribution.runtime_lock import WatcherActiveError, WatcherLock


def test_rebuild_requires_confirmation(tmp_vault):
    cfg = Config.load(tmp_vault)
    with pytest.raises(ValueError, match="--yes"):
        rebuild_unknown_baseline(cfg, confirmed=False)
    assert not (tmp_vault / ".attribution" / "ledger.git").exists()


def test_rebuild_refuses_while_watcher_lock_is_held(tmp_vault):
    cfg = Config.load(tmp_vault)
    with WatcherLock(tmp_vault):
        with pytest.raises(WatcherActiveError, match="watcher is active"):
            rebuild_unknown_baseline(cfg, confirmed=True)


def test_rebuild_discards_old_ledger_cache_and_claims(tmp_vault):
    cfg = Config.load(tmp_vault)
    old = Ledger(tmp_vault)
    old.init()
    path = tmp_vault / "drafts" / "old.md"
    path.write_text("old", encoding="utf-8")
    old.baseline(cfg)
    old_sha = old.tip()[0]
    cache = tmp_vault / ".attribution" / "cache"
    claims = tmp_vault / ".attribution" / "claims"
    cache.mkdir()
    claims.mkdir()
    (cache / "stale").write_text("x", encoding="utf-8")
    (claims / "stale.json").write_text("{}", encoding="utf-8")
    config_before = (tmp_vault / ".attribution" / "config.toml").read_bytes()
    path.write_text("current", encoding="utf-8")

    new_sha = rebuild_unknown_baseline(cfg, confirmed=True)

    rebuilt = Ledger(tmp_vault)
    assert new_sha != old_sha
    assert rebuilt.has_baseline()
    assert not cache.exists()
    assert not claims.exists()
    assert old_sha not in rebuilt._git("rev-list", "--all").stdout
    assert (tmp_vault / ".attribution" / "config.toml").read_bytes() == config_before
    assert rebuilt._git("show", "HEAD:drafts/old.md").stdout == "current"
