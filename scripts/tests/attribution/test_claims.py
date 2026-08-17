import time

from attribution.claims import TTL, Claims, content_hash


def test_content_hash_is_stable_hex():
    h = content_hash(b"one house")
    assert h == content_hash(b"one house")
    assert len(h) == 32  # blake2b digest_size=16 → 32 hex chars
    assert h != content_hash(b"two trees")


def test_write_then_consume_returns_claim_once(tmp_vault):
    claims = Claims(tmp_vault)
    digest = content_hash(b"abc")
    claims.write("drafts/a.md", digest, "claude", "sess-1")
    claim = claims.consume(digest)
    assert claim["agent"] == "claude"
    assert claim["path"] == "drafts/a.md"
    assert claims.consume(digest) is None  # consumed


def test_stale_claim_is_not_honoured(tmp_vault):
    claims = Claims(tmp_vault)
    digest = content_hash(b"abc")
    claims.write("drafts/a.md", digest, "claude", None)
    assert claims.consume(digest, now=time.time() + TTL + 1) is None


def test_gc_removes_only_stale(tmp_vault):
    claims = Claims(tmp_vault)
    claims.write("drafts/a.md", content_hash(b"old"), "claude", None)
    later = time.time() + TTL + 1
    claims_dir = tmp_vault / ".attribution" / "claims"
    assert len(list(claims_dir.glob("*.json"))) == 1
    assert claims.gc(now=later) == 1
    assert claims.pending_count() == 0
