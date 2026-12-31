"""
Unit contract tests for SpellIndexCrystal: the record's membership map
(dispatch, replace-on-emit, eviction + tombstone capture, subtree sweep).
"""
import pytest

from melder.crystallizer.crystals.spell_index_crystal import (
    SpellIndexCrystal,
)
from melder.crystallizer.persistence.persistence_profile import PersistenceProfile


def _index(index_id="idx-1", book="book-1", selected="sha-a", members=("sha-a",)):
    """Build one membership twin."""
    return SpellIndexCrystal(
        index_id=index_id,
        spellbook_id=book,
        selected_spell_id=selected,
        member_spell_ids=list(members),
    )


def test_dispatch_and_describe_detachment():
    """
    Purpose:
        Verify record() routes index twins and describe() detaches.
    Contract:
        The twin lands in its level map (spell_index_count), a capture holds
        it under "spell_index", and mutating a described member list never
        touches the twin.
    Returns:
        None.
    Raises:
        AssertionError: If dispatch or detachment drifts.
    """
    profile = PersistenceProfile("p")
    twin = _index(members=("sha-a", "sha-b"))
    profile.record(twin)
    assert profile.describe()["spell_index_count"] == 1
    described = twin.describe()
    described["member_spell_ids"].append("sha-x")
    assert twin.describe()["member_spell_ids"] == ["sha-a", "sha-b"]
    assert profile.capture_whole() == {"spell_index": {"idx-1": twin.describe()}}


def test_replace_on_emit_keeps_one_snapshot_per_index():
    """
    Purpose:
        Verify membership snapshots replace by index_id.
    Contract:
        A re-emitted index displaces + cleans the previous snapshot; a
        capture reports the CURRENT membership.
    Returns:
        None.
    Raises:
        AssertionError: If stale snapshots survive.
    """
    profile = PersistenceProfile("p")
    first = _index(members=("sha-a",))
    profile.record(first)
    profile.record(_index(members=("sha-a", "sha-b"), selected="sha-b"))
    assert first.cleaned is True
    assert profile.describe()["spell_index_count"] == 1
    snapshot = profile.capture_whole()["spell_index"]["idx-1"]
    assert snapshot["member_spell_ids"] == ["sha-a", "sha-b"]
    assert snapshot["selected_spell_id"] == "sha-b"


def test_removal_evicts_the_index() -> None:
    """
    Purpose:
        Verify index destruction leaves the record truthfully.
    Contract:
        remove_spell_index_crystal cleans + evicts the twin, so no capture
        holds it any more, and tolerates an unrecorded index.
    Returns:
        None.
    Raises:
        AssertionError: If eviction or capture drifts.
    """
    profile = PersistenceProfile("p")
    twin = _index()
    profile.record(twin)
    profile.remove_spell_index_crystal("idx-1")
    assert twin.cleaned is True
    assert profile.describe()["spell_index_count"] == 0
    profile.remove_spell_index_crystal("ghost-idx")
    assert profile.capture_whole() == {}


def test_subtree_sweep_takes_index_twins_by_owner_edge():
    """
    Purpose:
        Verify book death sweeps its membership twins.
    Contract:
        remove_spellbook_subtree evicts index twins whose spellbook_id
        matches; a sibling book's index survives.
    Returns:
        None.
    Raises:
        AssertionError: If the sweep misses or over-reaches.
    """
    profile = PersistenceProfile("p")
    doomed = _index(index_id="idx-1", book="book-1")
    survivor = _index(index_id="idx-2", book="book-2")
    profile.record(doomed)
    profile.record(survivor)
    profile.remove_spellbook_subtree("book-1")
    assert doomed.cleaned is True
    assert survivor.cleaned is False
    assert profile.describe()["spell_index_count"] == 1
