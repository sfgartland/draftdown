"""Randomised edit sequences asserting the invariants the audit claim rests on.

Design §8 asks for these and names `hypothesis`. This project has no dependency
manifest -- no pyproject.toml, no requirements.txt -- so adding hypothesis would
be an undeclared dev dependency that breaks on a fresh venv. These use stdlib
`random` with fixed seeds instead: the same idea (random edit sequences, asserted
invariants), reproducible from the printed seed, at the cost of shrinking.

Two real defects reached the working system before anyone probed for them, so
these target the properties whose violation would make the integrity claim wrong
rather than the ones that are merely tidy.
"""
import random

import pytest

from test_engine import (
    analyzed_file,
    initialize,
    run_engine,
    snapshot,
)

SEEDS = (11, 29, 47, 83)

SENTENCES = (
    "The categories structure every possible experience.",
    "Intuition without concepts remains blind.",
    "A quiet walk cleared my head before the seminar.",
    "Judgment mediates between sense and understanding.",
    "The schematism chapter resists paraphrase.",
    "Nothing in the deduction settles this question.",
    "Apperception is not itself an object of experience.",
    "This paragraph was written late at night.",
)
AGENTS = ("human", "claude", "codex")


def _document(rng, count):
    return "\n\n".join(rng.sample(SENTENCES, count)) + "\n"


def _edit_sequence(cfg, ledger, rng, rounds):
    """Apply a random but legal series of snapshots; return the paths touched."""
    paths = ["drafts/a.md", "drafts/b.md"]
    contents = {p: _document(rng, 3) for p in paths}
    for path, text in contents.items():
        snapshot(cfg, ledger, path, text, rng.choice(AGENTS))
    for _ in range(rounds):
        path = rng.choice(paths)
        body = [p for p in contents[path].split("\n\n") if p.strip()]
        action = rng.choice(("insert", "delete", "replace", "reorder", "copy"))
        if action == "insert" or not body:
            body.insert(rng.randrange(len(body) + 1), rng.choice(SENTENCES))
        elif action == "delete" and len(body) > 1:
            body.pop(rng.randrange(len(body)))
        elif action == "replace":
            body[rng.randrange(len(body))] = rng.choice(SENTENCES)
        elif action == "reorder" and len(body) > 1:
            rng.shuffle(body)
        elif action == "copy":
            other = contents[paths[1 - paths.index(path)]]
            chunk = [p for p in other.split("\n\n") if p.strip()]
            if chunk:
                body.append(rng.choice(chunk))
        contents[path] = "\n\n".join(body) + "\n"
        snapshot(cfg, ledger, path, contents[path], rng.choice(AGENTS))
    return paths


@pytest.mark.parametrize("seed", SEEDS)
def test_every_token_has_a_valid_origin(tmp_vault, seed):
    """No token may be left without an origin, or carry an unconfigured agent."""
    rng = random.Random(seed)
    cfg, ledger, _ = initialize(tmp_vault)
    paths = _edit_sequence(cfg, ledger, rng, rounds=10)
    result = run_engine(cfg, ledger, force=True)

    commits = {c.commit for c in result.commits}
    for path in paths:
        file = analyzed_file(result, path)
        assert file.tokens, f"seed={seed}: {path} analysed to nothing"
        for index, attributed in enumerate(file.tokens):
            origin = attributed.origin
            assert origin is not None, f"seed={seed}: token {index} unattributed"
            assert origin.agent in cfg.agents, (
                f"seed={seed}: token {index} has agent {origin.agent!r}"
            )
            assert origin.commit in commits, (
                f"seed={seed}: origin commit {origin.commit[:8]} is not in the ledger"
            )


@pytest.mark.parametrize("seed", SEEDS)
def test_a_rebuild_equals_a_cache_hit(tmp_vault, seed):
    """Design §8's determinism property, and a live test of the store format.

    A cached result is reconstructed from origin runs plus re-tokenized content,
    so this asserts that reconstruction is exact on randomly generated prose
    rather than on hand-picked fixtures.
    """
    rng = random.Random(seed)
    cfg, ledger, _ = initialize(tmp_vault)
    _edit_sequence(cfg, ledger, rng, rounds=8)

    rebuilt = run_engine(cfg, ledger, force=True)
    cached = run_engine(cfg, ledger)

    assert cached == rebuilt, f"seed={seed}: cache hit differs from rebuild"


@pytest.mark.parametrize("seed", SEEDS)
def test_replay_is_deterministic(tmp_vault, seed):
    rng = random.Random(seed)
    cfg, ledger, _ = initialize(tmp_vault)
    _edit_sequence(cfg, ledger, rng, rounds=8)

    first = run_engine(cfg, ledger, force=True)
    second = run_engine(cfg, ledger, force=True)

    assert first == second, f"seed={seed}: two replays of one ledger disagree"


@pytest.mark.parametrize("seed", SEEDS)
def test_untouched_agent_prose_survives_edits_to_another_file(tmp_vault, seed):
    """R3: editing one file must not rewrite the attribution of another.

    Cross-file inheritance is the machinery most likely to leak, and a leak here
    would silently move authorship between documents.
    """
    rng = random.Random(seed)
    cfg, ledger, _ = initialize(tmp_vault)
    settled = "Apperception is not itself an object of experience.\n"
    snapshot(cfg, ledger, "drafts/settled.md", settled, "claude")
    before = tuple(
        token.origin.agent
        for token in analyzed_file(
            run_engine(cfg, ledger, force=True), "drafts/settled.md"
        ).tokens
    )
    assert set(before) == {"claude"}, f"seed={seed}: setup did not attribute cleanly"

    for _ in range(6):
        snapshot(cfg, ledger, "drafts/noise.md", _document(rng, 3),
                 rng.choice(AGENTS))

    after = tuple(
        token.origin.agent
        for token in analyzed_file(
            run_engine(cfg, ledger, force=True), "drafts/settled.md"
        ).tokens
    )
    assert after == before, f"seed={seed}: untouched file changed attribution"


@pytest.mark.parametrize("seed", SEEDS)
def test_baseline_prose_is_never_promoted_to_human_or_agent(tmp_vault, seed):
    """R2/R7: pre-existing text is an inseparable mixture and stays `unknown`."""
    rng = random.Random(seed)
    pre_existing = "The schematism chapter resists paraphrase.\n"
    cfg, ledger, _ = initialize(tmp_vault, {"drafts/old.md": pre_existing})

    for _ in range(6):
        snapshot(cfg, ledger, "drafts/other.md", _document(rng, 3),
                 rng.choice(AGENTS))

    file = analyzed_file(run_engine(cfg, ledger, force=True), "drafts/old.md")
    agents_seen = {token.origin.agent for token in file.tokens}
    assert agents_seen == {"unknown"}, (
        f"seed={seed}: baseline prose became {agents_seen - {'unknown'}}"
    )
