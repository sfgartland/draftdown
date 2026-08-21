import sqlite3
from dataclasses import replace

import pytest

from attribution import engine as engine_module
from attribution import store as store_module
from attribution.config import Config
from attribution.descent import content_norms
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.ledger_reader import (
    FileSnapshot,
    LedgerFormatError,
    LedgerReader,
    RevisionEvent,
)
from attribution.models import AnalysisResult, CaptureCaveat, CommitInfo, SourceRef
from attribution.reports import audit
from attribution.store import GraphStore, build_cache_key
from attribution.tokenizer import tokenize as real_tokenize


PHRASE_WORDS = (
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
)
PHRASE = " ".join(PHRASE_WORDS)
HUMAN_PHRASE_WORDS = (
    "amber",
    "bronze",
    "coral",
    "denim",
    "emerald",
    "fuchsia",
    "gold",
    "hazel",
    "indigo",
    "jade",
    "khaki",
    "lilac",
)
HUMAN_PHRASE = " ".join(HUMAN_PHRASE_WORDS)


def initialize(tmp_vault, baseline_files=None):
    baseline_files = baseline_files or {}
    for rel_path, content in baseline_files.items():
        path = tmp_vault / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    baseline = ledger.baseline(cfg)
    return cfg, ledger, baseline


def snapshot(cfg, ledger, rel_path, content, agent, capture="hook"):
    path = cfg.vault / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    commit = ledger.snapshot(
        cfg, rel_path, agent, cfg.agents[agent], capture, f"session-{agent}"
    )
    assert commit is not None
    return commit


def commit_paths(cfg, ledger, paths, agent, capture="watcher"):
    ledger._git("add", "-A", "--", *paths)
    message = (
        f"test event\n\nAttribution-Agent: {agent}\nAttribution-Capture: {capture}"
    )
    ledger._git("commit", f"--author={cfg.agents[agent]}", "-m", message)
    return ledger._git("rev-parse", "HEAD").stdout.strip()


def run_engine(cfg, ledger, *, force=False):
    path = cfg.vault / ".attribution" / "cache" / "graph.sqlite"
    with GraphStore(path) as store:
        return OriginEngine(cfg, ledger, store).analyze(force=force)


def test_engine_refuses_admin_only_ledger_and_invalid_empty_cache(tmp_vault):
    path = tmp_vault / "drafts" / "uncaptured.md"
    path.write_text("Covered prose without a baseline.\n", encoding="utf-8")
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    key = build_cache_key(cfg, ledger)
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"

    with GraphStore(cache_path) as store:
        store.replace(key, AnalysisResult(key.ledger_tip, (), (), ()))
        with pytest.raises(LedgerFormatError, match="unknown baseline"):
            OriginEngine(cfg, ledger, store).analyze()


def test_engine_validates_raw_ledger_before_returning_cached_baseline_result(tmp_vault):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/initial.md": "Initial.\n"})
    path = tmp_vault / "drafts" / "later-unknown.md"
    path.write_text("Invalid later unknown.\n", encoding="utf-8")
    ledger._git("add", "-A", "--", "drafts/later-unknown.md")
    ledger._git(
        "commit",
        f"--author={cfg.agents['unknown']}",
        "-m",
        "invalid later unknown\n\nAttribution-Agent: unknown\nAttribution-Capture: hook",
    )
    key = build_cache_key(cfg, ledger)
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"
    cached = AnalysisResult(
        key.ledger_tip,
        (),
        (CommitInfo(baseline, "2026-08-17T00:00:00Z", "unknown", "baseline"),),
        (),
    )

    with GraphStore(cache_path) as store:
        store.replace(key, cached)
        with pytest.raises(LedgerFormatError, match="unknown agent"):
            OriginEngine(cfg, ledger, store).analyze()


@pytest.mark.parametrize(
    "mutation",
    ("missing-path", "wrong-last-change", "mismatched-content-hash"),
)
def test_engine_rebuilds_cache_whose_current_file_manifest_disagrees(
    tmp_vault,
    mutation,
):
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(cfg, ledger, "drafts/a.md", "Claude-authored prose.", "claude")
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"

    with GraphStore(cache_path) as store:
        engine = OriginEngine(cfg, ledger, store)
        expected = engine.analyze()
        file = expected.files[0]
        if mutation == "missing-path":
            forged = replace(expected, files=())
        elif mutation == "wrong-last-change":
            forged = replace(
                expected,
                files=(replace(file, commit=expected.commits[0].commit),),
            )
        else:
            forged = replace(
                expected,
                files=(replace(file, content_sha256="0" * 64),),
            )
        store.replace(build_cache_key(cfg, ledger), forged)

        rebuilt = engine.analyze()

    assert rebuilt.to_json() == expected.to_json()


def analyzed_file(result, path):
    return next(item for item in result.files if item.path == path)


def origins(file):
    return tuple(token.origin for token in file.tokens)


def agents(file):
    return tuple(token.origin.agent for token in file.tokens)


def test_baseline_is_unknown_and_local_insertions_receive_event_agents(tmp_vault):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/a.md": "Alpha gamma."})

    human = snapshot(cfg, ledger, "drafts/a.md", "Alpha beta gamma.", "human")
    claude = snapshot(cfg, ledger, "drafts/a.md", "Alpha beta delta gamma.", "claude")

    result = run_engine(cfg, ledger)
    file = analyzed_file(result, "drafts/a.md")
    assert [token.token.text for token in file.tokens] == [
        "Alpha",
        "beta",
        "delta",
        "gamma",
        ".",
    ]
    assert agents(file) == ("unknown", "human", "claude", "unknown", "unknown")
    assert origins(file)[0].commit == baseline
    assert origins(file)[1].commit == human
    assert origins(file)[2].commit == claude
    assert origins(file)[3].commit == baseline
    assert origins(file)[4].commit == baseline


def test_local_diff_excludes_previous_range_consumed_by_exact_paragraph(tmp_vault):
    path = "drafts/a.md"
    cfg, ledger, _ = initialize(tmp_vault, {path: "Alpha beta."})
    claude = snapshot(
        cfg,
        ledger,
        path,
        "Alpha beta.\n\nAlpha delta.",
        "claude",
    )
    human = snapshot(
        cfg,
        ledger,
        path,
        "Alpha beta.\n\nAlpha epsilon.",
        "human",
    )

    result = run_engine(cfg, ledger)
    file = analyzed_file(result, path)
    assert agents(file) == (
        "unknown",
        "unknown",
        "unknown",
        "claude",
        "human",
        "claude",
    )
    assert origins(file)[3].commit == claude
    assert origins(file)[4].commit == human
    assert origins(file)[5].commit == claude
    report = audit(result, (path,), False, hooked_agents=("claude", "codex"))
    assert report.known_agent_tokens == 2
    assert report.exit_code == 1


def test_repeated_exact_unit_reserves_corresponding_previous_occurrence(tmp_vault):
    path = "drafts/a.md"
    cfg, ledger, _ = initialize(tmp_vault)
    claude = snapshot(
        cfg,
        ledger,
        path,
        "Repeat alpha.\n\nRepeat alpha.",
        "claude",
    )
    human = snapshot(
        cfg,
        ledger,
        path,
        "Repeat alpha.\n\nRepeat beta.",
        "human",
    )

    file = analyzed_file(run_engine(cfg, ledger), path)
    assert agents(file) == (
        "claude",
        "claude",
        "claude",
        "claude",
        "human",
        "claude",
    )
    assert origins(file)[3].commit == claude
    assert origins(file)[3].token_index == 3
    assert origins(file)[4].commit == human
    assert origins(file)[5].commit == claude
    assert origins(file)[5].token_index == 5


def test_origins_align_across_a_changed_inline_comment(tmp_vault):
    """Two snapshots differing only in an inline comment inherit origins
    position-for-position across the prose: the comment's own token-count
    change must not slip the offsets of the surrounding sentence."""
    path = "drafts/a.md"
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(cfg, ledger, path, "The whole precedes the part `? one`.\n", "claude")
    snapshot(cfg, ledger, path, "The whole precedes the part `? two`.\n", "human")

    file = analyzed_file(run_engine(cfg, ledger), path)
    prose = [t for t in file.tokens if t.token.bucket == "body"]
    assert {t.origin.agent for t in prose} == {"claude"}


def test_duplicate_prose_with_colliding_comments_keeps_correct_token_agents(
    tmp_vault,
):
    """Prose-only hashing (Task 3) makes two sentences with identical prose
    but different inline comments hash identically -- reproduced here with
    the collision from the design spec's own worked example (both sentences
    hash to `47dbb7cc...`). Regardless of that collision, every prose token
    of both copies must still read as the agent that actually wrote it: the
    token layer is where INV-1 (agent presence never reads as clean) lives,
    and it must hold even when unit-level identity is ambiguous."""
    path = "drafts/a.md"
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(cfg, ledger, path, "The organism precedes its parts.\n", "claude")
    snapshot(
        cfg,
        ledger,
        path,
        "The organism precedes its parts `? check A`.\n\n"
        "The organism precedes its parts `? check B, totally different comment`.\n",
        "human",
    )

    result = run_engine(cfg, ledger)
    file = analyzed_file(result, path)
    assert {u.norm_hash for u in file.sentences} == {"47dbb7ccba743d5f5b6458d4e0b4c168"}
    prose = [t for t in file.tokens if t.token.bucket == "body"]
    assert {t.origin.agent for t in prose} == {"claude"}
    report = audit(result, (path,), False, hooked_agents=("claude", "codex"))
    assert report.known_agent_tokens == 12


def test_duplicate_prose_with_colliding_comments_both_keep_their_lineage(tmp_vault):
    """Design spec section 12's open risk, now actually pinned.

    The risk: '_consume_previous_unit consumes the single previous unit for
    one copy of a duplicated unit and returns None for the other, so _parents
    returns () and the [lineage] record vanishes.' The two sentences below
    are prose-identical (the sibling test above pins the shared hash), so
    only one same-path previous occurrence exists to reserve and exactly one
    copy comes back with `parents == ()`.

    What rescues it is Part 3's carriage: both duplicates query the same
    `exact_index[("sentence", norm_hash)]` bucket, which holds one candidate
    carrying the claude root, so `observe()`'s `if not parents and candidate
    is not None:` branch adopts it for whichever copy has no local parent
    (instrumented while writing this test: `sent#0 parents=(0,)`, `sent#1
    parents=() carried=True`). Both land on the SAME root, and section 12's
    loss does not occur.

    The `sentence_index == 0` assertion is what gives this test teeth.
    Root PRESENCE alone would not: the second copy is verbatim, so it
    exact-rematches back to claude at the token layer, and with carriage
    disabled the mint loop simply anchors a FRESH root at `sentence_index=1`
    -- same commit, same agent, so a commit-only assertion passes either
    way. Verified by stubbing out the carriage branch: the run then yields
    `roots=[TaintRoot(..., sentence_index=1, ...)]` for the second copy and
    this test fails.

    This test previously carried `xfail(strict=True)` naming section 12 as
    its reason, but the reason was stale (final review, item 5): its prose
    ("The organism precedes its parts") carries three NON-STOPWORD tokens
    against `root_min_tokens`'s default floor of 4, so the FIRST commit
    minted no root at all and `result.lineages` was empty before duplication
    entered the picture. Replaying it at floors 3 and 2 made it XPASS --
    which, being strict, would have turned the suite red the moment Task 17's
    deferred 2/3/4/6/8 floor sweep ran. The prose here is widened to five
    content words so the floor is clear of the question, and the assertions
    now pin carriage's real behaviour instead of an accident of the floor.
    """
    path = "drafts/a.md"
    cfg, ledger, _ = initialize(tmp_vault)
    sentence = "The organism genuinely precedes its constituent parts"
    claude = snapshot(cfg, ledger, path, sentence + ".\n", "claude")
    snapshot(
        cfg,
        ledger,
        path,
        f"{sentence} `? check A`.\n\n"
        f"{sentence} `? check B, totally different comment`.\n",
        "human",
    )

    result = run_engine(cfg, ledger)
    lineages = {
        lineage.sentence_index: lineage
        for lineage in result.lineages
        if lineage.path == path
    }
    assert set(lineages) == {0, 1}
    for lineage in lineages.values():
        assert [root.commit for root in lineage.roots] == [claude]
        # Both copies share the ONE root minted where the machine text was
        # actually authored -- claude's own sentence 0 -- not a fresh root
        # re-anchored at the copy's own position.
        assert [root.sentence_index for root in lineage.roots] == [0]
        assert content_norms(lineage.roots[0].norms) == (
            "organism",
            "genuinely",
            "precedes",
            "constituent",
            "parts",
        )


def test_exact_paragraphs_then_remaining_sentences_precede_local_diff(tmp_vault):
    original = "First sentence. Second sentence."
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(cfg, ledger, "drafts/a.md", original, "claude")
    source = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        "First sentence. Added words. Second sentence.",
        "human",
    )
    changed = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    assert agents(changed) == (
        "claude",
        "claude",
        "claude",
        "human",
        "human",
        "human",
        "claude",
        "claude",
        "claude",
    )
    assert origins(changed)[:3] == origins(source)[:3]
    assert origins(changed)[6:] == origins(source)[3:]
    assert all(origin.commit == source_commit for origin in origins(source))


def test_reflow_and_intra_file_paragraph_move_preserve_origin_refs(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        "First paragraph has words.\n\nSecond paragraph has others.",
        "claude",
    )
    before = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        "Second paragraph\n  has others.\n\nFirst paragraph\n has words.",
        "human",
    )
    after = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    assert origins(after)[:5] == origins(before)[5:]
    assert origins(after)[5:] == origins(before)[:5]


def test_exact_paragraph_move_does_not_block_local_diff_of_edited_paragraph(
    tmp_vault,
):
    edited_before = "Alpha beta gamma delta."
    exact = (
        "Moved exact paragraph has one two three four five six seven eight nine "
        "ten words."
    )
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        f"{edited_before}\n\n{exact}",
        "claude",
    )
    before = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    edit_commit = snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        f"{exact}\n\nAlpha beta inserted gamma delta.",
        "human",
    )
    after = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")
    before_by_text = {token.token.text: token.origin for token in before.tokens}
    after_by_text = {token.token.text: token.origin for token in after.tokens}

    for text in ("Alpha", "beta", "gamma", "delta"):
        assert after_by_text[text] == before_by_text[text]
        assert after_by_text[text].commit == source_commit
    assert after_by_text["inserted"].agent == "human"
    assert after_by_text["inserted"].commit == edit_commit


def test_cross_file_exact_copy_inherits_claude_and_mixed_origin_vectors(tmp_vault):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/mixed.md": "Alpha gamma."})
    claude_commit = snapshot(
        cfg, ledger, "drafts/claude.md", "Entire paragraph came from Claude.", "claude"
    )
    human_commit = snapshot(
        cfg, ledger, "drafts/mixed.md", "Alpha beta gamma.", "human"
    )
    snapshot(
        cfg,
        ledger,
        "drafts/destination.md",
        "Entire paragraph came from Claude.\n\nAlpha beta gamma.",
        "human",
    )

    result = run_engine(cfg, ledger)
    destination = analyzed_file(result, "drafts/destination.md")
    assert agents(destination) == (
        "claude",
        "claude",
        "claude",
        "claude",
        "claude",
        "claude",
        "unknown",
        "human",
        "unknown",
        "unknown",
    )
    assert all(origin.commit == claude_commit for origin in origins(destination)[:6])
    assert origins(destination)[6].commit == baseline
    assert origins(destination)[7].commit == human_commit


def test_cross_file_exact_sentence_copy_with_a_comment_inherits_via_unit_matching(
    tmp_vault, monkeypatch
):
    """A sentence carrying an inline comment, copied verbatim (prose-wise)
    into a new file, must still inherit its source agent via *exact-unit*
    matching -- the primary inheritance mechanism and the backbone of INV-1
    for cross-file copies. `_publish` used to store a unit's norms/origins
    over its raw token range (apparatus included), so the prose-only query
    `_inherit_units` builds could never equal it once a unit carried
    apparatus: the match silently never fired.

    To prove this passes via exact-unit matching and not incidentally via
    span/partial matching, `SpanIndex.matches` is monkeypatched to always
    return no matches -- span matching is the only other mechanism that
    could inherit an origin into a brand-new file (there is no same-path
    `previous` for `_inherit_local` to work from here). The destination's
    comment also differs from the source's, so even an (incorrect) literal
    full-token match could not explain a pass.
    """
    from attribution.span_match import SpanIndex

    monkeypatch.setattr(SpanIndex, "matches", lambda self, destination: ())

    cfg, ledger, _ = initialize(tmp_vault)
    claude_commit = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        "The organism precedes its parts and every part depends on the living "
        "whole `? check this claim`.\n",
        "claude",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/dest.md",
        "The organism precedes its parts and every part depends on the living "
        "whole `? worth citing here instead`.\n",
        "human",
    )

    result = run_engine(cfg, ledger)
    dest = analyzed_file(result, "drafts/dest.md")
    prose = [t for t in dest.tokens if t.token.bucket == "body"]
    assert {t.origin.agent for t in prose} == {"claude"}
    assert all(t.origin.commit == claude_commit for t in prose)


def test_cross_file_exact_paragraph_copy_with_a_comment_inherits_via_unit_matching(
    tmp_vault, monkeypatch
):
    """Paragraph-level equivalent of the sentence test above: paragraphs are
    the worse-hit unit kind (apparatus sits between sentences, or trails a
    paragraph, far more often than it sits inside a single sentence), so
    they need their own direct coverage of the same `_publish` fix. Two
    sentences form one paragraph here, with the differing comment sitting
    between them, so the paragraph-level exact match must span both
    sentences and the comment to succeed. Span matching is disabled the
    same way, for the same reason -- to rule it out as the actual source of
    a passing result.
    """
    from attribution.span_match import SpanIndex

    monkeypatch.setattr(SpanIndex, "matches", lambda self, destination: ())

    cfg, ledger, _ = initialize(tmp_vault)
    claude_commit = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        "The whole precedes its parts and unifies them into a single living "
        "organism. `? note this idea` Each part depends on that whole for its "
        "own continued reality.\n",
        "claude",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/dest.md",
        "The whole precedes its parts and unifies them into a single living "
        "organism. `? this needs a citation` Each part depends on that whole "
        "for its own continued reality.\n",
        "human",
    )

    result = run_engine(cfg, ledger)
    dest = analyzed_file(result, "drafts/dest.md")
    assert len(dest.paragraphs) == 1
    assert len(dest.sentences) == 2
    prose = [t for t in dest.tokens if t.token.bucket == "body"]
    assert {t.origin.agent for t in prose} == {"claude"}
    assert all(t.origin.commit == claude_commit for t in prose)


def test_same_commit_files_cannot_attribute_one_another(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    text = "The same new paragraph appears in both files."
    for name in ("z.md", "a.md"):
        (tmp_vault / "drafts" / name).write_text(text, encoding="utf-8")
    event = commit_paths(cfg, ledger, ("drafts/z.md", "drafts/a.md"), "human")

    result = run_engine(cfg, ledger)
    a_file = analyzed_file(result, "drafts/a.md")
    z_file = analyzed_file(result, "drafts/z.md")
    assert set(agents(a_file)) == {"human"}
    assert set(agents(z_file)) == {"human"}
    assert {origin.path for origin in origins(a_file)} == {"drafts/a.md"}
    assert {origin.path for origin in origins(z_file)} == {"drafts/z.md"}
    assert {origin.commit for origin in origins(a_file) + origins(z_file)} == {event}


def test_partial_cross_file_copies_inherit_in_both_agent_directions(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    claude = snapshot(
        cfg,
        ledger,
        "drafts/claude-source.md",
        f"Claude source: {PHRASE}; source tail.",
        "claude",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/human-destination.md",
        f"Human destination ({PHRASE}) destination tail.",
        "human",
    )
    human = snapshot(
        cfg,
        ledger,
        "drafts/human-source.md",
        f"Human source: {HUMAN_PHRASE}; another tail.",
        "human",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/claude-destination.md",
        f"Claude destination [{HUMAN_PHRASE}] final tail.",
        "claude",
    )

    first = run_engine(cfg, ledger)
    human_destination = analyzed_file(first, "drafts/human-destination.md")
    claude_destination = analyzed_file(first, "drafts/claude-destination.md")
    human_phrase = [
        token for token in human_destination.tokens if token.token.text in PHRASE_WORDS
    ]
    claude_phrase = [
        token
        for token in claude_destination.tokens
        if token.token.text in HUMAN_PHRASE_WORDS
    ]

    assert {(token.origin.agent, token.origin.commit) for token in human_phrase} == {
        ("claude", claude)
    }
    assert {(token.origin.agent, token.origin.commit) for token in claude_phrase} == {
        ("human", human)
    }
    assert run_engine(cfg, ledger, force=True).to_json() == first.to_json()


def test_partial_copy_preserves_a_mixed_origin_vector(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    first_eleven = " ".join(PHRASE_WORDS[:11])
    claude = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        f"Source: {first_eleven} obsolete; tail.",
        "claude",
    )
    human = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        f"Source: {PHRASE}; tail.",
        "human",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/destination.md",
        f"Destination ({PHRASE}) done.",
        "codex",
    )

    destination = analyzed_file(run_engine(cfg, ledger), "drafts/destination.md")
    copied = [token for token in destination.tokens if token.token.text in PHRASE_WORDS]

    assert [(token.origin.agent, token.origin.commit) for token in copied] == [
        *(("claude", claude) for _ in range(11)),
        ("human", human),
    ]


def test_deleted_partial_phrase_can_be_reintroduced_in_another_file(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    source = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        f"Source: {PHRASE}; tail.",
        "claude",
    )
    snapshot(cfg, ledger, "drafts/source.md", None, "human")
    snapshot(
        cfg,
        ledger,
        "drafts/reintroduced.md",
        f"Reintroduced ({PHRASE}) elsewhere.",
        "human",
    )

    file = analyzed_file(run_engine(cfg, ledger), "drafts/reintroduced.md")
    copied = [token for token in file.tokens if token.token.text in PHRASE_WORDS]
    assert {(token.origin.agent, token.origin.commit) for token in copied} == {
        ("claude", source)
    }


def test_partial_conflict_becomes_unknown_without_overwriting_local_inheritance(
    tmp_vault,
):
    cfg, ledger, _ = initialize(tmp_vault)
    claude = snapshot(
        cfg,
        ledger,
        "drafts/claude.md",
        f"Claude: {PHRASE}; tail.",
        "claude",
    )
    first_eleven = " ".join(PHRASE_WORDS[:11])
    human_first = snapshot(
        cfg,
        ledger,
        "drafts/human.md",
        f"Human: {first_eleven}; tail.",
        "human",
    )
    human_twelfth = snapshot(
        cfg,
        ledger,
        "drafts/human.md",
        f"Human: {PHRASE}; tail.",
        "human",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/human.md",
        f"Edited human context ({PHRASE}) remains.",
        "human",
    )
    local = analyzed_file(run_engine(cfg, ledger), "drafts/human.md")
    local_phrase = [token for token in local.tokens if token.token.text in PHRASE_WORDS]
    assert [token.origin.agent for token in local_phrase] == ["human"] * 12
    assert [token.origin.commit for token in local_phrase] == [
        *([human_first] * 11),
        human_twelfth,
    ]

    destination_commit = snapshot(
        cfg,
        ledger,
        "drafts/destination.md",
        f"Destination [{PHRASE}] done.",
        "codex",
    )
    destination = analyzed_file(run_engine(cfg, ledger), "drafts/destination.md")
    copied = [token for token in destination.tokens if token.token.text in PHRASE_WORDS]

    assert [token.origin.agent for token in copied] == ["unknown"] * 12
    assert all(token.origin.commit == destination_commit for token in copied)
    assert copied[0].origin.candidates == (
        SourceRef("claude", claude, "drafts/claude.md", 2),
        SourceRef("human", human_first, "drafts/human.md", 2),
    )


@pytest.mark.parametrize(
    ("longer_agent", "shorter_agent"),
    (("human", "claude"), ("claude", "human")),
)
def test_overlapping_partial_histories_conflict_only_on_their_shared_tokens(
    tmp_vault,
    longer_agent,
    shorter_agent,
):
    cfg, ledger, _ = initialize(tmp_vault)
    longer_commit = snapshot(
        cfg,
        ledger,
        "drafts/longer.md",
        f"Long source: borderleft {PHRASE} borderright; tail.",
        longer_agent,
    )
    first_eleven = " ".join(PHRASE_WORDS[:11])
    shorter_first = snapshot(
        cfg,
        ledger,
        "drafts/shorter.md",
        f"Short source: {first_eleven}; tail.",
        shorter_agent,
    )
    shorter_twelfth = snapshot(
        cfg,
        ledger,
        "drafts/shorter.md",
        f"Short source: {PHRASE}; tail.",
        shorter_agent,
    )
    destination_commit = snapshot(
        cfg,
        ledger,
        "drafts/destination.md",
        f"Destination opening: borderleft {PHRASE} borderright; different.",
        "codex",
    )

    destination = analyzed_file(run_engine(cfg, ledger), "drafts/destination.md")
    shared = [token for token in destination.tokens if token.token.text in PHRASE_WORDS]
    longer_only = [
        token
        for token in destination.tokens
        if token.token.text in {"borderleft", "borderright"}
    ]

    assert [token.origin.agent for token in shared] == ["unknown"] * 12
    assert all(token.origin.commit == destination_commit for token in shared)
    assert [token.origin.agent for token in longer_only] == [longer_agent] * 2
    assert all(token.origin.commit == longer_commit for token in longer_only)
    assert shared[0].origin.candidates == tuple(
        sorted(
            (
                SourceRef(longer_agent, longer_commit, "drafts/longer.md", 4),
                SourceRef(shorter_agent, shorter_first, "drafts/shorter.md", 3),
            ),
            key=lambda ref: (ref.agent, ref.commit, ref.path, ref.token_index),
        )
    )
    assert shared[-1].origin.candidates == tuple(
        sorted(
            (
                SourceRef(longer_agent, longer_commit, "drafts/longer.md", 15),
                SourceRef(shorter_agent, shorter_twelfth, "drafts/shorter.md", 14),
            ),
            key=lambda ref: (ref.agent, ref.commit, ref.path, ref.token_index),
        )
    )


def test_partial_matching_is_same_commit_isolated_and_respects_threshold(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    eleven = " ".join(PHRASE_WORDS[:11])
    snapshot(
        cfg,
        ledger,
        "drafts/prior.md",
        f"Prior: {eleven}; tail.",
        "claude",
    )
    below = snapshot(
        cfg,
        ledger,
        "drafts/below.md",
        f"Below ({eleven}) tail.",
        "human",
    )
    for name, content in (
        ("a.md", f"Alpha: {PHRASE}; tail."),
        ("z.md", f"Zeta ({PHRASE}) tail."),
    ):
        (tmp_vault / "drafts" / name).write_text(content, encoding="utf-8")
    event = commit_paths(cfg, ledger, ("drafts/z.md", "drafts/a.md"), "human")

    result = run_engine(cfg, ledger)
    below_file = analyzed_file(result, "drafts/below.md")
    below_words = [
        token for token in below_file.tokens if token.token.text in PHRASE_WORDS
    ]
    assert {(token.origin.agent, token.origin.commit) for token in below_words} == {
        ("human", below)
    }
    for path in ("drafts/a.md", "drafts/z.md"):
        file = analyzed_file(result, path)
        copied = [token for token in file.tokens if token.token.text in PHRASE_WORDS]
        assert {(token.origin.agent, token.origin.commit) for token in copied} == {
            ("human", event)
        }
        assert {token.origin.path for token in copied} == {path}

    snapshot(
        cfg,
        ledger,
        "drafts/later.md",
        f"Later [{PHRASE}] copy.",
        "codex",
    )
    later = analyzed_file(run_engine(cfg, ledger), "drafts/later.md")
    inherited = [token for token in later.tokens if token.token.text in PHRASE_WORDS]
    assert {(token.origin.agent, token.origin.commit) for token in inherited} == {
        ("human", event)
    }
    assert {token.origin.path for token in inherited} == {"drafts/a.md"}


def test_conflicting_prior_exact_vectors_become_unknown_with_sorted_candidates(
    tmp_vault,
):
    cfg, ledger, _ = initialize(tmp_vault)
    human = snapshot(cfg, ledger, "drafts/a.md", "Alpha beta gamma.", "human")
    claude = snapshot(cfg, ledger, "drafts/b.md", "Alpha beta delta.", "claude")

    target = "Alpha beta epsilon."
    for name in ("b.md", "a.md"):
        (tmp_vault / "drafts" / name).write_text(target, encoding="utf-8")
    convergence = commit_paths(cfg, ledger, ("drafts/b.md", "drafts/a.md"), "human")
    destination_commit = snapshot(
        cfg, ledger, "drafts/destination.md", target, "claude"
    )

    destination = analyzed_file(run_engine(cfg, ledger), "drafts/destination.md")
    assert agents(destination) == ("unknown", "unknown", "human", "unknown")
    assert origins(destination)[0].candidates == (
        SourceRef("claude", claude, "drafts/b.md", 0),
        SourceRef("human", human, "drafts/a.md", 0),
    )
    assert origins(destination)[0].commit == destination_commit
    assert origins(destination)[0].path == "drafts/destination.md"
    assert origins(destination)[0].token_index == 0
    assert origins(destination)[2].commit == convergence
    assert origins(destination)[2].path == "drafts/a.md"
    assert not origins(destination)[2].candidates


def test_hash_collision_does_not_count_as_an_exact_match(tmp_vault, monkeypatch):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/a.md": "Alpha sentence."})
    human = snapshot(cfg, ledger, "drafts/a.md", "Beta sentence.", "human")

    def colliding_tokenize(text):
        document = real_tokenize(text)
        return replace(
            document,
            sentences=tuple(
                replace(unit, norm_hash="collision") for unit in document.sentences
            ),
            paragraphs=tuple(
                replace(unit, norm_hash="collision") for unit in document.paragraphs
            ),
        )

    monkeypatch.setattr("attribution.engine.tokenize", colliding_tokenize)
    file = analyzed_file(run_engine(cfg, ledger, force=True), "drafts/a.md")

    assert agents(file) == ("human", "unknown", "unknown")
    assert origins(file)[0].commit == human
    assert origins(file)[1].commit == baseline


def test_rename_delete_and_reintroduction_preserve_historical_origins(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(
        cfg, ledger, "drafts/source.md", "Persistent paragraph text.", "claude"
    )

    (tmp_vault / "drafts" / "source.md").rename(tmp_vault / "drafts" / "renamed.md")
    renamed_commit = commit_paths(cfg, ledger, ("drafts",), "human", "catchup")
    renamed = analyzed_file(run_engine(cfg, ledger), "drafts/renamed.md")
    assert set(agents(renamed)) == {"claude"}
    assert all(origin.commit == source_commit for origin in origins(renamed))

    snapshot(cfg, ledger, "drafts/renamed.md", None, "human", "watcher")
    deleted = run_engine(cfg, ledger)
    assert not deleted.files

    snapshot(
        cfg,
        ledger,
        "drafts/reintroduced.md",
        "Persistent paragraph text.",
        "human",
    )
    reintroduced = analyzed_file(run_engine(cfg, ledger), "drafts/reintroduced.md")
    assert set(agents(reintroduced)) == {"claude"}
    assert all(origin.commit == source_commit for origin in origins(reintroduced))
    assert renamed_commit in {caveat.commit for caveat in deleted.caveats}


def test_rename_out_of_scope_clears_the_file_from_the_derived_state(tmp_vault):
    """Archiving a covered draft must not leave a phantom in the current state."""
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(cfg, ledger, "projects/live/paper.md", "Archived paragraph text.", "claude")
    assert [file.path for file in run_engine(cfg, ledger).files] == [
        "projects/live/paper.md"
    ]

    archive = tmp_vault / "projects" / "_Archive"
    archive.mkdir(parents=True)
    (tmp_vault / "projects" / "live" / "paper.md").rename(archive / "paper.md")
    commit_paths(cfg, ledger, ("projects",), "human", "catchup")

    result = run_engine(cfg, ledger)

    assert not [path for path in cfg.vault.glob("projects/live/*.md")]
    assert result.files == ()
    assert audit(result, None, False, hooked_agents=("claude", "codex")).exit_code == 0


def test_edited_rename_uses_the_previous_path_as_local_diff_source(tmp_vault):
    original = "\n".join(
        (
            "Alpha one.",
            "Second line.",
            "Third line.",
            "Fourth line.",
            "Fifth line.",
            "Sixth line.",
            "Seventh line.",
            "Eighth line.",
            "Ninth line.",
            "Tenth line.",
        )
    )
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/source.md": original})
    source = tmp_vault / "drafts" / "source.md"
    renamed = tmp_vault / "drafts" / "renamed.md"
    source.rename(renamed)
    renamed.write_text(
        original.replace("Alpha one.", "Alpha beta one."), encoding="utf-8"
    )
    rename_commit = commit_paths(cfg, ledger, ("drafts",), "human", "catchup")

    file = analyzed_file(run_engine(cfg, ledger), "drafts/renamed.md")
    human_tokens = [token for token in file.tokens if token.origin.agent == "human"]
    assert [(token.token.text, token.origin.commit) for token in human_tokens] == [
        ("beta", rename_commit)
    ]
    assert all(
        token.origin.commit == baseline
        for token in file.tokens
        if token.token.text != "beta"
    )


def test_catchup_and_codex_watcher_events_only_add_sorted_caveats(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Alpha seed.", encoding="utf-8")
    (tmp_vault / "drafts" / "z.md").write_text("Zeta seed.", encoding="utf-8")
    catchup = commit_paths(
        cfg, ledger, ("drafts/z.md", "drafts/a.md"), "human", "catchup"
    )
    codex = snapshot(
        cfg, ledger, "drafts/a.md", "Alpha seed codexword.", "codex", "watcher"
    )
    snapshot(cfg, ledger, "drafts/z.md", "Zeta seed humanword.", "human", "watcher")

    result = run_engine(cfg, ledger)
    assert result.caveats == (
        CaptureCaveat(
            catchup,
            "catchup",
            "human",
            ("drafts/a.md", "drafts/z.md"),
        ),
        CaptureCaveat(
            codex,
            "watcher",
            "codex",
            ("drafts/a.md",),
        ),
    )
    a_file = analyzed_file(result, "drafts/a.md")
    z_file = analyzed_file(result, "drafts/z.md")
    assert (
        next(
            token.origin.agent
            for token in a_file.tokens
            if token.token.text == "codexword"
        )
        == "codex"
    )
    assert (
        next(
            token.origin.agent
            for token in z_file.tokens
            if token.token.text == "humanword"
        )
        == "human"
    )


def test_caveats_follow_renamed_file_lineage_in_engine_and_audit(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    first = "drafts/a.md"
    second = "drafts/b.md"
    third = "drafts/c.md"
    unrelated = "drafts/unrelated.md"
    (tmp_vault / first).write_text("Seed prose.", encoding="utf-8")
    catchup = commit_paths(cfg, ledger, (first,), "human", "catchup")
    marker = snapshot(cfg, ledger, first, "Seed prose codex.", "codex", "watcher")

    (tmp_vault / first).rename(tmp_vault / second)
    commit_paths(cfg, ledger, ("drafts",), "human")
    (tmp_vault / second).rename(tmp_vault / third)
    commit_paths(cfg, ledger, ("drafts",), "human")
    snapshot(cfg, ledger, unrelated, "Separate prose.", "human", "watcher")

    result = run_engine(cfg, ledger)
    expected_paths = (third,)
    assert result.caveats == (
        CaptureCaveat(catchup, "catchup", "human", expected_paths),
        CaptureCaveat(marker, "watcher", "codex", expected_paths),
    )

    renamed = audit(result, (third,), False, hooked_agents=("claude", "codex"))
    assert [caveat["commit"] for caveat in renamed.caveats] == [catchup, marker]
    assert all(caveat["paths"] == list(expected_paths) for caveat in renamed.caveats)
    assert renamed.to_dict()["caveats"] == list(renamed.caveats)
    assert "CAVEAT: catchup" in renamed.text
    assert "CAVEAT: marker-mode Codex watcher" in renamed.text

    other = audit(result, (unrelated,), False, hooked_agents=("claude", "codex"))
    assert other.caveats == ()


def test_caveats_do_not_alias_a_recreated_path_after_rename(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    original = "drafts/a.md"
    renamed = "drafts/b.md"
    (tmp_vault / original).write_text("Original caveated prose.", encoding="utf-8")
    catchup = commit_paths(cfg, ledger, (original,), "human", "catchup")

    (tmp_vault / original).rename(tmp_vault / renamed)
    commit_paths(cfg, ledger, ("drafts",), "human")
    (tmp_vault / original).write_text(
        "Independent replacement prose.", encoding="utf-8"
    )
    snapshot(
        cfg, ledger, original, "Independent replacement prose.", "human", "watcher"
    )

    result = run_engine(cfg, ledger)
    assert result.caveats == (CaptureCaveat(catchup, "catchup", "human", (renamed,)),)
    retained = audit(result, (renamed,), False, hooked_agents=("claude", "codex"))
    replacement = audit(result, (original,), False, hooked_agents=("claude", "codex"))
    assert [caveat["commit"] for caveat in retained.caveats] == [catchup]
    assert replacement.caveats == ()


def test_caveat_path_update_handles_a_rename_and_reuse_in_one_event():
    caveats = [CaptureCaveat("catchup", "catchup", "human", ("drafts/a.md",))]
    event = RevisionEvent(
        "rename-and-reuse",
        "parent",
        "2026-08-17T00:00:00Z",
        "human",
        "watcher",
        None,
        (
            FileSnapshot("drafts/a.md", None, "Independent replacement prose."),
            FileSnapshot("drafts/b.md", "drafts/a.md", "Original caveated prose."),
        ),
    )

    OriginEngine._update_caveat_paths(caveats, event)

    assert caveats == [CaptureCaveat("catchup", "catchup", "human", ("drafts/b.md",))]


def test_caveats_do_not_alias_a_path_recreated_after_deletion(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    path = "drafts/a.md"
    (tmp_vault / path).write_text("Original caveated prose.", encoding="utf-8")
    catchup = commit_paths(cfg, ledger, (path,), "human", "catchup")
    snapshot(cfg, ledger, path, None, "human", "watcher")
    snapshot(cfg, ledger, path, "Independent replacement prose.", "human", "watcher")

    result = run_engine(cfg, ledger)
    assert result.caveats == (CaptureCaveat(catchup, "catchup", "human", ()),)
    assert (
        audit(result, (path,), False, hooked_agents=("claude", "codex")).caveats == ()
    )


def test_warm_report_cost_does_not_grow_with_ledger_history(tmp_vault, monkeypatch):
    """`attr report` runs at session start; a cache hit must not re-walk history.

    The count is asserted rather than the wall clock: the defect was one git
    subprocess per commit, so a constant call count is the invariant that
    actually holds as the ledger grows for the life of a project.
    """
    cfg, ledger, _ = initialize(tmp_vault, {"drafts/a.md": "Baseline paragraph.\n"})
    calls: list[tuple] = []
    original = LedgerReader._git

    def counting(reader, *args, **kwargs):
        calls.append(args)
        return original(reader, *args, **kwargs)

    monkeypatch.setattr(LedgerReader, "_git", counting)

    for step in range(4):
        snapshot(cfg, ledger, "drafts/a.md", f"Paragraph revision {step}.\n", "human")
    run_engine(cfg, ledger)
    calls.clear()
    short_history = run_engine(cfg, ledger)
    short_calls = len(calls)

    for step in range(4, 24):
        snapshot(cfg, ledger, "drafts/a.md", f"Paragraph revision {step}.\n", "human")
    run_engine(cfg, ledger)
    calls.clear()
    long_history = run_engine(cfg, ledger)
    long_calls = len(calls)

    assert len(long_history.commits) > 4 * len(short_history.commits)
    assert short_calls == long_calls
    assert long_calls <= 4


def test_cache_hit_through_full_analyze_does_not_tokenize(tmp_vault, monkeypatch):
    """A warm cache hit through the public `analyze()` path must not tokenize.

    Content-hash comparison (`_current_contents`) replaced the previous
    per-surviving-file re-tokenization, so a hit here costs zero `tokenize`
    calls -- not one per surviving file as before.
    """
    cfg, ledger, _ = initialize(tmp_vault, {"drafts/a.md": "Baseline paragraph.\n"})
    for step in range(6):
        snapshot(cfg, ledger, "drafts/a.md", f"Paragraph revision {step}.\n", "human")
    snapshot(cfg, ledger, "drafts/b.md", "A second surviving file.\n", "human")
    run_engine(cfg, ledger)

    tokenized: list[str] = []
    real = engine_module.tokenize

    def counting(text):
        tokenized.append(text)
        return real(text)

    monkeypatch.setattr(engine_module, "tokenize", counting)
    result = run_engine(cfg, ledger)

    assert len(result.files) == 2
    assert tokenized == []


def test_cache_validation_does_not_tokenize(monkeypatch, tmp_vault):
    """A cache hit must not re-tokenize the corpus (46.5s of warm-path waste)."""
    cfg, ledger, _ = initialize(tmp_vault, {"drafts/a.md": "alpha beta gamma\n"})
    events = LedgerReader(ledger).events(tip=ledger.tip()[0])
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"
    with GraphStore(cache_path) as store:
        cached = OriginEngine(cfg, ledger, store).analyze()

    calls: list[str] = []
    real_tokenize = engine_module.tokenize
    monkeypatch.setattr(
        engine_module,
        "tokenize",
        lambda text: (calls.append(text), real_tokenize(text))[1],
    )

    assert OriginEngine._cache_matches_events(cached, events) is True
    assert calls == []


def test_cache_reuse_force_rebuild_and_clear_are_deterministic(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(cfg, ledger, "drafts/a.md", "Deterministic origin graph.", "claude")
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"

    with GraphStore(cache_path) as store:
        engine = OriginEngine(cfg, ledger, store)
        first = engine.analyze()
        sentinel = AnalysisResult(first.ledger_tip, (), (), ())
        store.replace(build_cache_key(cfg, ledger), sentinel)
        assert engine.analyze() == first

        forced = engine.analyze(force=True)
        assert forced.to_json() == first.to_json()
        assert store.load(build_cache_key(cfg, ledger)) == forced

        store.clear()
        rebuilt = engine.analyze()
        assert rebuilt.to_json() == first.to_json()


def test_analyze_rebuilds_a_pre_task_cache_with_a_legacy_files_table(tmp_vault):
    """A cache DB written before this task lacks `files.content_sha256` entirely.

    `_discard_incompatible_schema` must catch that drift on ANY owned table,
    not just `cache_meta` -- otherwise `analyze()` misses cleanly on `load()`
    (that path already tolerated it) but then crashes inside `replace()` with
    `sqlite3.OperationalError: table files has no column named content_sha256`
    instead of gracefully rebuilding, taking the whole report path down.
    """
    cfg, ledger, _ = initialize(tmp_vault, {"drafts/a.md": "Legacy cache prose.\n"})
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    legacy_schema = store_module._SCHEMA.replace(
        "    content_sha256 TEXT NOT NULL DEFAULT '',\n", ""
    )
    assert legacy_schema != store_module._SCHEMA
    with sqlite3.connect(cache_path) as connection:
        connection.executescript(legacy_schema)
        legacy_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(files)")
        }
    assert "content_sha256" not in legacy_columns

    result = run_engine(cfg, ledger)

    assert [file.path for file in result.files] == ["drafts/a.md"]
    assert len(result.files[0].content_sha256) == 64
    with GraphStore(cache_path) as store:
        assert store.load(build_cache_key(cfg, ledger)) == result


def test_analysis_replays_and_caches_the_tip_captured_before_main_advances(
    monkeypatch,
    tmp_vault,
):
    cfg, ledger, _ = initialize(tmp_vault)
    frozen_tip = snapshot(
        cfg, ledger, "drafts/race.md", "Content at the frozen tip.", "human"
    )
    frozen_key = build_cache_key(cfg, ledger)
    real_events = LedgerReader.events
    advanced_tips = []

    def advance_main_then_replay(reader, *args, **kwargs):
        if not advanced_tips:
            advanced_tips.append(
                snapshot(
                    cfg,
                    ledger,
                    "drafts/race.md",
                    "Content committed after key capture.",
                    "claude",
                )
            )
        return real_events(reader, *args, **kwargs)

    monkeypatch.setattr(LedgerReader, "events", advance_main_then_replay)
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"
    with GraphStore(cache_path) as store:
        result = OriginEngine(cfg, ledger, store).analyze()
        cached = store.load(frozen_key)

    assert advanced_tips and advanced_tips[0] != frozen_tip
    assert result.ledger_tip == frozen_tip
    assert result.commits[-1].commit == frozen_tip
    assert analyzed_file(result, "drafts/race.md").commit == frozen_tip
    assert cached == result
