"""
Unit contract tests for PersistenceProfile: custody locations, removal
eviction, state switches, the emission counter, and what a capture holds.
How captures share their payloads is in `test_whole_checkpoints.py`.

The profile is pure in-memory record structure (no melder runtime world), so
these are isolated unit tests; the only stand-in is a light spell-custody
crystal (the real SpellCrystal requires a live spell + AST walk, which is
integration scope).
"""
import pytest

from melder.crystallizer.crystals.aether_crystal import AetherCrystal
from melder.crystallizer.crystals.aetheric_frame_crystal import (
    AethericFrameCrystal,
)
from melder.crystallizer.crystals.conduit_crystal import ConduitCrystal
from melder.crystallizer.crystals.mutation_research_crystal import (
    MutationResearchCrystal,
)
from melder.crystallizer.crystals.nexus_crystal import NexusCrystal
from melder.crystallizer.crystals.spellbook_crystal import (
    SpellbookCrystal,
)
from melder.crystallizer.crystals.spell_index_crystal import SpellIndexCrystal
from melder.crystallizer.persistence.persistence_profile import PersistenceProfile
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState


class _StubSpellCrystal:
    """
    Light custody stand-in exposing exactly what the profile reads.

    Contract:
        - `id` is the spell SHA identity (SpellCrystal.id contract).
        - `custody_key` is the record key (SpellCrystal.custody_key contract): the spell id, or
          "<spell_id>@<frame>" for a crystal recorded under per-frame spell ids (0.2.8214).
        - `spellbook_id` is the parent edge the subtree sweeps match on.
        - `cleaned`/`cleanup()` mirror the Cleanable surface.
        - `describe()` returns detached plain data for a capture.
    """

    def __init__(self, spell_id, spellbook_id=None, frame_name=None):
        self.id = spell_id
        self.custody_key = spell_id if frame_name is None else f"{spell_id}@{frame_name}"
        self.spellbook_id = spellbook_id
        self.cleaned = False

    def cleanup(self):
        self.cleaned = True

    def describe(self):
        return {"spell_id": self.id, "spellbook_id": self.spellbook_id}


def _frame(name="frame-a"):
    """Build one real frame twin for dispatch tests."""
    return AethericFrameCrystal(
        frame_name=name,
        system_state_name="dynamic",
        rift_enabled=True,
        ai_native_enabled=True,
    )


def _book(book_id="book-1", frame_name="frame-a"):
    """Build one real spellbook twin for dispatch/subtree tests."""
    return SpellbookCrystal(spellbook_id=book_id, frame_name=frame_name)


def _conduit(conduit_id="conduit-1", book_id="book-1"):
    """Build one real conduit twin carrying the spellbook parent edge."""
    return ConduitCrystal(
        conduit_id=conduit_id,
        spellbook_id=book_id,
        conduit_name="root",
        policy_name="policy",
        dynamic=True,
    )


def test_record_dispatches_each_twin_kind_and_counts() -> None:
    """
    Purpose:
        Verify record() routes every twin kind to its level container.
    Contract:
        Singletons, frame-by-name, book/conduit-by-id all land, and a
        capture holds each of them; every emission counts once.
    Returns:
        None.
    Raises:
        AssertionError: If a twin kind fails to land or count.
    """
    profile = PersistenceProfile("p")
    profile.record(AetherCrystal())
    profile.record(NexusCrystal(configured=True, enabled=True))
    profile.record(MutationResearchCrystal(activated=True))
    profile.record(_frame())
    profile.record(_book())
    profile.record(_conduit())
    summary = profile.describe()
    assert summary["has_aether_crystal"] is True
    assert summary["has_nexus_crystal"] is True
    assert summary["has_mutation_research_crystal"] is True
    assert summary["frame_count"] == 1
    assert summary["spellbook_count"] == 1
    assert summary["conduit_count"] == 1
    assert summary["emission_sequence"] == 6
    world = profile.capture_whole()
    assert {kind: list(units) for kind, units in world.items()} == {
        "aether": ["root"], "nexus": ["root"], "mutation_research": ["root"],
        "frame": ["frame-a"], "spellbook": ["book-1"], "conduit": ["conduit-1"],
    }


def test_record_replaces_and_cleans_displaced_singleton():
    """
    Purpose:
        Verify replace-on-emit for a singleton twin.
    Contract:
        The displaced aether twin is cleaned; the new one is held.
    Returns:
        None.
    Raises:
        AssertionError: If the displaced twin survives uncleaned.
    """
    profile = PersistenceProfile("p")
    first = AetherCrystal()
    profile.record(first)
    profile.record(AetherCrystal())
    assert first.cleaned is True
    assert profile.describe()["has_aether_crystal"] is True


def test_record_replaces_mapped_twin_by_key_and_keeps_siblings():
    """
    Purpose:
        Verify keyed replace-on-emit within one level map.
    Contract:
        Same-name frame replaces (old cleaned); different name coexists.
    Returns:
        None.
    Raises:
        AssertionError: If replacement leaks or siblings are lost.
    """
    profile = PersistenceProfile("p")
    original = _frame("frame-a")
    profile.record(original)
    profile.record(_frame("frame-a"))
    profile.record(_frame("frame-b"))
    assert original.cleaned is True
    assert profile.describe()["frame_count"] == 2


def test_record_rejects_unsupported_twin_type():
    """
    Purpose:
        Verify the dispatch guard on unknown twin types.
    Contract:
        record() raises TypeError naming the offending type.
    Returns:
        None.
    Raises:
        AssertionError: If an unsupported type is accepted.
    """
    profile = PersistenceProfile("p")
    with pytest.raises(TypeError, match="unsupported twin"):
        profile.record(object())


def test_record_spell_crystal_routes_by_active_flag():
    """
    Purpose:
        Verify custody lands in the location the active flag selects.
    Contract:
        active=True fills the active map; active=False the inactive map;
        get_spell_crystal finds custody in either location.
    Returns:
        None.
    Raises:
        AssertionError: If custody lands in the wrong location.
    """
    profile = PersistenceProfile("p")
    profile.record_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    profile.record_spell_crystal(_StubSpellCrystal("sha-b"), active=False)
    summary = profile.describe()
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 1
    assert profile.get_spell_crystal("sha-a").id == "sha-a"
    assert profile.get_spell_crystal("sha-b").id == "sha-b"


def test_record_spell_crystal_displaces_across_both_locations():
    """
    Purpose:
        Verify replace-on-emit spans BOTH custody locations.
    Contract:
        Re-recording an id held inactive into the active location cleans
        the displaced crystal and leaves exactly one custody entry.
    Returns:
        None.
    Raises:
        AssertionError: If stale custody survives relocation.
    """
    profile = PersistenceProfile("p")
    parked = _StubSpellCrystal("sha-a")
    profile.record_spell_crystal(parked, active=False)
    profile.record_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    assert parked.cleaned is True
    summary = profile.describe()
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 0


def test_record_spell_activity_moves_custody_between_locations():
    """
    Purpose:
        Verify the park/promote mirror moves custody without cleaning it.
    Contract:
        active=False moves active->inactive; active=True moves back; the
        crystal object survives both moves.
    Returns:
        None.
    Raises:
        AssertionError: If custody is lost or cleaned during moves.
    """
    profile = PersistenceProfile("p")
    crystal = _StubSpellCrystal("sha-a")
    profile.record_spell_crystal(crystal, active=True)
    profile.record_spell_activity("sha-a", active=False)
    assert profile.describe()["inactive_spell_crystal_count"] == 1
    profile.record_spell_activity("sha-a", active=True)
    assert profile.describe()["spell_crystal_count"] == 1
    assert crystal.cleaned is False


def test_record_spell_activity_tolerates_missing_custody_and_counts() -> None:
    """
    Purpose:
        Verify activity of a spell that was never recorded is tolerated.
    Contract:
        No raise for unknown custody; the flip counts, and nothing is
        recorded by it.
    Returns:
        None.
    Raises:
        AssertionError: If the flip raises, or invents custody.
    """
    profile = PersistenceProfile("p")
    profile.record_spell_activity("ghost", active=False)
    assert profile.describe()["emission_sequence"] == 1
    assert profile.capture_whole() == {}


def test_remove_spell_crystal_evicts_both_locations_and_cleans():
    """
    Purpose:
        Verify true removal evicts custody entirely.
    Contract:
        The crystal is cleaned, and both locations are emptied.
    Returns:
        None.
    Raises:
        AssertionError: If custody survives removal.
    """
    profile = PersistenceProfile("p")
    crystal = _StubSpellCrystal("sha-a")
    profile.record_spell_crystal(crystal, active=True)
    profile.remove_spell_crystal("sha-a")
    assert crystal.cleaned is True
    summary = profile.describe()
    assert summary["spell_crystal_count"] == 0
    assert summary["inactive_spell_crystal_count"] == 0
    with pytest.raises(KeyError):
        profile.get_spell_crystal("sha-a")


def test_remove_spell_crystal_tolerates_absent_custody():
    """
    Purpose:
        Verify removal of unrecorded custody is a counted no-op.
    Contract:
        No raise; the removal counts either way.
    Returns:
        None.
    Raises:
        AssertionError: If absence raises, or isn't counted.
    """
    profile = PersistenceProfile("p")
    profile.remove_spell_crystal("ghost")
    assert profile.describe()["emission_sequence"] == 1
    assert profile.capture_whole() == {}


def test_remove_spellbook_subtree_sweeps_by_parent_edge():
    """
    Purpose:
        Verify book death takes its whole record subtree.
    Contract:
        Book twin, conduit twin(s) with the matching spellbook_id, and
        custody in BOTH locations with the matching parent edge are all
        evicted and cleaned; a capture holds nothing of them.
    Returns:
        None.
    Raises:
        AssertionError: If any subtree member survives.
    """
    profile = PersistenceProfile("p")
    book = _book("book-1")
    conduit = _conduit("conduit-1", "book-1")
    active = _StubSpellCrystal("sha-a", "book-1")
    parked = _StubSpellCrystal("sha-b", "book-1")
    profile.record(book)
    profile.record(conduit)
    profile.record_spell_crystal(active, active=True)
    profile.record_spell_crystal(parked, active=False)
    profile.remove_spellbook_subtree("book-1")
    assert book.cleaned and conduit.cleaned and active.cleaned and parked.cleaned
    summary = profile.describe()
    assert summary["spellbook_count"] == 0
    assert summary["conduit_count"] == 0
    assert summary["spell_crystal_count"] == 0
    assert summary["inactive_spell_crystal_count"] == 0
    assert profile.capture_whole() == {}


def test_remove_spellbook_subtree_retains_other_books_world():
    """
    Purpose:
        Verify the sweep is scoped to one parent edge.
    Contract:
        A sibling book's twin, conduit, and custody survive untouched.
    Returns:
        None.
    Raises:
        AssertionError: If the sweep over-reaches.
    """
    profile = PersistenceProfile("p")
    profile.record(_book("book-1"))
    profile.record(_book("book-2"))
    profile.record(_conduit("conduit-2", "book-2"))
    survivor = _StubSpellCrystal("sha-keep", "book-2")
    profile.record_spell_crystal(survivor, active=True)
    profile.remove_spellbook_subtree("book-1")
    summary = profile.describe()
    assert summary["spellbook_count"] == 1
    assert summary["conduit_count"] == 1
    assert summary["spell_crystal_count"] == 1
    assert survivor.cleaned is False


def test_remove_spellbook_subtree_tolerates_unrecorded_book():
    """
    Purpose:
        Verify subtree eviction of an unrecorded book is a counted no-op.
    Contract:
        No raise; the removal counts either way.
    Returns:
        None.
    Raises:
        AssertionError: If absence raises, or isn't counted.
    """
    profile = PersistenceProfile("p")
    profile.remove_spellbook_subtree("ghost-book")
    assert profile.describe()["emission_sequence"] == 1
    assert profile.capture_whole() == {}


def test_remove_frame_crystal_evicts_frame_and_leftover_books():
    """
    Purpose:
        Verify frame death evicts the frame twin plus the by-frame net.
    Contract:
        The frame twin and every remaining book subtree whose frame_name
        matches are evicted. A capture holds only what is left.
    Returns:
        None.
    Raises:
        AssertionError: If the net misses a matching book subtree.
    """
    profile = PersistenceProfile("p")
    profile.record(_frame("frame-a"))
    profile.record(_book("book-1", "frame-a"))
    profile.record(_conduit("conduit-1", "book-1"))
    orphan = _StubSpellCrystal("sha-a", "book-1")
    profile.record_spell_crystal(orphan, active=True)
    profile.record(_book("book-other", "frame-b"))
    profile.remove_frame_crystal("frame-a")
    summary = profile.describe()
    assert summary["frame_count"] == 0
    assert summary["spellbook_count"] == 1
    assert summary["conduit_count"] == 0
    assert orphan.cleaned is True
    world = profile.capture_whole()
    assert {kind: list(units) for kind, units in world.items()} == {"spellbook": ["book-other"]}


def test_state_switches_flip_markers_and_retain_twins():
    """
    Purpose:
        Verify the MR/Nexus state-switch model.
    Contract:
        Switch verbs flip the described marker without evicting or
        cleaning the singleton twins (disable keeps configuration).
    Returns:
        None.
    Raises:
        AssertionError: If a twin is evicted by a state flip.
    """
    profile = PersistenceProfile("p")
    nexus_twin = NexusCrystal(configured=True, enabled=True)
    mr_twin = MutationResearchCrystal(activated=True)
    profile.record(nexus_twin)
    profile.record(mr_twin)
    profile.record_nexus_state(RecordedUnitState.disabled)
    profile.record_mutation_research_state(RecordedUnitState.CLEANED)
    summary = profile.describe()
    assert summary["nexus_state"] == "disabled"
    assert summary["mutation_research_state"] == "CLEANED"
    assert summary["has_nexus_crystal"] is True
    assert summary["has_mutation_research_crystal"] is True
    assert nexus_twin.cleaned is False and mr_twin.cleaned is False


def test_every_capture_holds_the_whole_record() -> None:
    """
    Purpose:
        Verify a capture doesn't depend on the ones before it.
    Contract:
        What was captured already is in the next capture, too, beside what
        has come since (0.2.8356, GitHub #512).
    Returns:
        None.
    Raises:
        AssertionError: If a capture leaves out what an earlier one had.
    """
    profile = PersistenceProfile("p")
    profile.record(AetherCrystal())
    profile.record(_frame())
    assert list(profile.capture_whole()) == ["aether", "frame"]
    profile.record(_book())
    assert list(profile.capture_whole()) == ["aether", "frame", "spellbook"]
    assert list(profile.capture_whole()) == ["aether", "frame", "spellbook"]


def test_a_capture_names_the_states_and_nothing_that_was_removed() -> None:
    """
    Purpose:
        Verify what a capture says of removals and state switches.
    Contract:
        A removed unit isn't in it, and leaves no trace. A state switch
        stands under its last state, with the presence of its twin.
    Returns:
        None.
    Raises:
        AssertionError: If a removal leaves something, or a state is wrong.
    """
    profile = PersistenceProfile("p")
    profile.record_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    profile.record_spell_activity("sha-a", active=False)
    profile.remove_spell_crystal("sha-a")
    profile.remove_spellbook_subtree("book-x")
    profile.remove_frame_crystal("frame-x")
    profile.record(NexusCrystal(configured=True, enabled=True))
    profile.record_nexus_state(RecordedUnitState.enabled)
    profile.record_nexus_state(RecordedUnitState.disabled)
    profile.record_mutation_research_state(RecordedUnitState.CLEANED)
    world = profile.capture_whole()
    assert set(world) == {"nexus", "nexus_state", "mutation_research_state"}
    assert world["nexus_state"] == {"disabled": {"state": "disabled", "twin_present": True}}
    assert world["mutation_research_state"] == {"CLEANED": {"state": "CLEANED", "twin_present": False}}


def test_a_capture_holds_the_current_twin_of_a_replaced_identity() -> None:
    """
    Purpose:
        Verify full-object capture semantics under replacement.
    Contract:
        An identity that was recorded twice is captured once, with its
        CURRENT twin, not the displaced one.
    Returns:
        None.
    Raises:
        AssertionError: If a stale twin state is captured.
    """
    profile = PersistenceProfile("p")
    profile.record(NexusCrystal(configured=True, enabled=False))
    profile.record(NexusCrystal(configured=True, enabled=True))
    # Singleton twins stand under the fixed key "root".
    world = profile.capture_whole()
    assert list(world["nexus"]) == ["root"]
    assert world["nexus"]["root"]["enabled"] is True


def test_the_checkpoint_count_goes_up_and_begins_anew_after_clear() -> None:
    """
    Purpose:
        Verify the numbers that checkpoints get.
    Contract:
        Each sealed checkpoint counts once, and clear() begins again.
    Returns:
        None.
    Raises:
        AssertionError: If a number repeats, or survives clear().
    """
    profile = PersistenceProfile("p")
    assert profile.checkpoint_count == 0
    profile.count_checkpoint()
    profile.count_checkpoint()
    assert profile.checkpoint_count == 2
    profile.clear()
    assert profile.checkpoint_count == 0


def test_cleanup_is_idempotent_and_blocks_further_use():
    """
    Purpose:
        Verify terminal cleanup semantics.
    Contract:
        Held twins/custody are cleaned; repeat cleanup is a no-op; any
        further verb raises RuntimeError.
    Returns:
        None.
    Raises:
        AssertionError: If post-cleanup use is allowed.
    """
    profile = PersistenceProfile("p")
    twin = AetherCrystal()
    custody = _StubSpellCrystal("sha-a")
    profile.record(twin)
    profile.record_spell_crystal(custody, active=True)
    profile.cleanup()
    profile.cleanup()
    assert twin.cleaned is True and custody.cleaned is True
    with pytest.raises(RuntimeError):
        profile.record(AetherCrystal())


def _record_one_class_in_two_frames(profile):
    """Record one spell id bound in two frames (two Books) the way per-frame ids key it; return both copies."""
    first = _StubSpellCrystal("sha", "book-a", frame_name="tenant_a")
    second = _StubSpellCrystal("sha", "book-b", frame_name="tenant_b")
    profile.record_spell_crystal(first, active=True)
    profile.record_spell_crystal(second, active=True)
    return first, second


def test_one_spell_id_in_two_frames_keeps_both_custody_entries():
    """
    Purpose:
        Verify custody keyed per frame: one spell id bound in two frames records twice (0.2.8214).
    Contract:
        Neither copy displaces the other; describe_spell_crystals is keyed by custody key; a lookup naming a frame
        answers that frame's copy, a bare spell id answers the lowest key, and a full key answers exactly.
    Returns:
        None.
    Raises:
        AssertionError: If one frame's copy displaces the other or a lookup picks the wrong copy.
    """
    profile = PersistenceProfile("p")
    first, second = _record_one_class_in_two_frames(profile)
    assert first.cleaned is False and second.cleaned is False
    assert profile.describe()["spell_crystal_count"] == 2
    assert sorted(profile.describe_spell_crystals()) == ["sha@tenant_a", "sha@tenant_b"]
    assert profile.get_spell_crystal("sha", frame_name="tenant_b") is second
    assert profile.get_spell_crystal("sha") is first
    assert profile.get_spell_crystal("sha@tenant_b") is second


def test_frame_lookup_never_answers_another_frames_copy():
    """
    Purpose:
        Verify a lookup that names a frame is exact.
    Contract:
        A frame holding no copy raises KeyError although another frame holds one; a bare (process-wide) key still
        answers a lookup that names a frame, because the frame is not part of that key.
    Returns:
        None.
    Raises:
        AssertionError: If a frame-scoped lookup falls back to another frame's copy.
    """
    profile = PersistenceProfile("p")
    _record_one_class_in_two_frames(profile)
    with pytest.raises(KeyError):
        profile.get_spell_crystal("sha", frame_name="tenant_c")
    bare = _StubSpellCrystal("sha-bare", "book-a")
    profile.record_spell_crystal(bare, active=True)
    assert profile.get_spell_crystal("sha-bare", frame_name="tenant_a") is bare


def test_activity_and_removal_address_one_frames_copy():
    """
    Purpose:
        Verify park/promote and removal move or evict one frame's copy only.
    Contract:
        Parking "sha@tenant_a" leaves tenant_b's copy active; removing "sha@tenant_b" cleans only that copy.
    Returns:
        None.
    Raises:
        AssertionError: If a verb reaches the other frame's copy.
    """
    profile = PersistenceProfile("p")
    first, second = _record_one_class_in_two_frames(profile)
    profile.record_spell_activity("sha@tenant_a", active=False)
    summary = profile.describe()
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 1
    profile.remove_spell_crystal("sha@tenant_b")
    assert second.cleaned is True and first.cleaned is False
    assert profile.get_spell_crystal("sha", frame_name="tenant_a") is first


def test_a_capture_keeps_the_copies_of_two_frames_apart() -> None:
    """
    Purpose:
        Verify a capture goes by the custody key, and names each location.
    Contract:
        With one spell id recorded in two frames, each frame's copy stands under its own key. The parked one says
        "inactive", and the other one "active".
    Returns:
        None.
    Raises:
        AssertionError: If one copy hides the other, or a location is wrong.
    """
    profile = PersistenceProfile("p")
    _record_one_class_in_two_frames(profile)
    profile.record_spell_activity("sha@tenant_a", active=False)
    spells = profile.capture_whole()["spell_crystal"]
    assert {key: payload["custody_location"] for key, payload in spells.items()} == {
        "sha@tenant_b": "active", "sha@tenant_a": "inactive",
    }


def test_index_graft_takes_each_members_custody_from_the_index_book():
    """
    Purpose:
        Verify a graft reads its members' custody from the index's own Book.
    Contract:
        With one spell id recorded in two frames, the graft of tenant_a's index (the copy recorded first) carries
        tenant_a's copy; the members map stays keyed by spell id, because one index lives in one Book.
    Returns:
        None.
    Raises:
        AssertionError: If the graft picks up another Book's copy.
    """
    profile = PersistenceProfile("p")
    _record_one_class_in_two_frames(profile)
    profile.record(SpellIndexCrystal(
        index_id="index-a", spellbook_id="book-a", selected_spell_id="sha", member_spell_ids=["sha"],
    ))
    record = profile.capture_index_graft("index-a")
    assert list(record["members"]) == ["sha"]
    assert record["members"]["sha"]["payload"]["spellbook_id"] == "book-a"
    assert record["members_without_custody"] == []
