"""
Unit contract tests for PersistenceSystem: profile registry semantics,
checkpoint sealing (incremental windows, per-profile numbering, FIFO
retention dropout), and active-profile routing of the record verbs.
"""
import pytest

from melder.crystallizer.crystals.aether_crystal import AetherCrystal
from melder.crystallizer.crystals.spellbook_crystal import (
    SpellbookCrystal,
)
from melder.crystallizer.persistence.persistence_system import PersistenceSystem
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState


class _StubSpellCrystal:
    """
    Light custody stand-in (see the profile suite for the read contract).
    """

    def __init__(self, spell_id, spellbook_id=None):
        self.id = spell_id
        self.custody_key = spell_id  # the record key (the bare spell id under process-wide ids)
        self.spellbook_id = spellbook_id
        self.cleaned = False

    def cleanup(self):
        self.cleaned = True

    def describe(self):
        return {"spell_id": self.id, "spellbook_id": self.spellbook_id}


def test_default_profile_is_guaranteed_and_initially_active():
    """
    Purpose:
        Verify the guaranteed default slot.
    Contract:
        "default" exists immediately, is the active profile, and record()
        works with zero setup.
    Returns:
        None.
    Raises:
        AssertionError: If the default slot is missing or inactive.
    """
    system = PersistenceSystem()
    assert system.active_profile_name == PersistenceSystem.DEFAULT_PROFILE_NAME
    assert "default" in system.list_profile_names()
    system.record(AetherCrystal())
    assert system.active_profile.describe()["has_aether_crystal"] is True


def test_create_profile_activates_by_default_and_optionally_not():
    """
    Purpose:
        Verify create_profile activation semantics.
    Contract:
        Default activates the new profile; activate=False keeps the
        current selection.
    Returns:
        None.
    Raises:
        AssertionError: If activation semantics drift.
    """
    system = PersistenceSystem()
    system.create_profile("kit-a")
    assert system.active_profile_name == "kit-a"
    system.create_profile("kit-b", activate=False)
    assert system.active_profile_name == "kit-a"
    assert sorted(system.list_profile_names()) == ["default", "kit-a", "kit-b"]


def test_create_profile_rejects_empty_and_duplicate_names():
    """
    Purpose:
        Verify profile-name uniqueness guards.
    Contract:
        Empty name raises ValueError; duplicate name raises ValueError.
    Returns:
        None.
    Raises:
        AssertionError: If invalid names are accepted.
    """
    system = PersistenceSystem()
    with pytest.raises(ValueError, match="non-empty"):
        system.create_profile("")
    system.create_profile("kit-a")
    with pytest.raises(ValueError, match="already exists"):
        system.create_profile("kit-a")


def test_record_routes_to_the_active_profile_only():
    """
    Purpose:
        Verify active-profile emission routing.
    Contract:
        Emissions land in the active profile; switching selection reroutes
        subsequent emissions without touching prior content.
    Returns:
        None.
    Raises:
        AssertionError: If routing leaks across profiles.
    """
    system = PersistenceSystem()
    system.create_profile("kit-a")
    system.record_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    system.set_active_profile("default")
    system.record_spell_crystal(_StubSpellCrystal("sha-b"), active=True)
    assert system.active_profile.describe()["spell_crystal_count"] == 1
    system.set_active_profile("kit-a")
    assert system.active_profile.get_spell_crystal("sha-a").id == "sha-a"
    with pytest.raises(KeyError):
        system.active_profile.get_spell_crystal("sha-b")


def test_delete_profile_guards_default_and_falls_back_selection():
    """
    Purpose:
        Verify deletion semantics for named profiles.
    Contract:
        Deleting "default" raises ValueError; deleting a missing name
        raises KeyError; deleting the ACTIVE named profile cleans it and
        falls the selection back to "default".
    Returns:
        None.
    Raises:
        AssertionError: If deletion semantics drift.
    """
    system = PersistenceSystem()
    with pytest.raises(ValueError, match="cannot be"):
        system.delete_profile("default")
    with pytest.raises(KeyError):
        system.delete_profile("ghost")
    profile = system.create_profile("kit-a")
    system.delete_profile("kit-a")
    assert system.active_profile_name == "default"
    assert profile.cleaned is True


def test_create_checkpoint_seals_and_describes_metadata():
    """
    Purpose:
        Verify the checkpoint seal path end to end.
    Contract:
        create_checkpoint returns a string id present in the ledger;
        describe_checkpoint carries the documented metadata keys.
    Returns:
        None.
    Raises:
        AssertionError: If sealing or metadata drifts.
    """
    system = PersistenceSystem()
    system.record(AetherCrystal())
    checkpoint_id = system.create_checkpoint(description="first")
    assert isinstance(checkpoint_id, str) and checkpoint_id
    assert checkpoint_id in system.list_checkpoint_ids()
    summary = system.describe_checkpoint(checkpoint_id)
    assert summary["profile_name"] == "default"
    assert summary["checkpoint_number"] == 1
    assert summary["description"] == "first"
    assert summary["whole"] is True
    assert summary["captured_counts"] == {"aether": 1}
    # There is no journal window any more, and no line of saves (0.2.8356, GitHub #512).
    assert not {"journal_entry_count", "sequence_range", "line_id"} & set(summary)


def test_each_checkpoint_holds_the_whole_record_of_its_profile() -> None:
    """
    Purpose:
        Verify whole sealing and per-profile numbering.
    Contract:
        The second checkpoint also holds what the first one had; when
        nothing has changed, the next one holds the same again;
        checkpoint_number increments per profile.
    Returns:
        None.
    Raises:
        AssertionError: If a checkpoint leaves something out, or numbering
            drifts.
    """
    system = PersistenceSystem()
    system.record(AetherCrystal())
    first = system.create_checkpoint()
    system.record(SpellbookCrystal(spellbook_id="book-1", frame_name="f"))
    second = system.create_checkpoint()
    unchanged = system.create_checkpoint()
    assert system.describe_checkpoint(first)["captured_counts"] == {"aether": 1}
    assert system.describe_checkpoint(second)["captured_counts"] == {"aether": 1, "spellbook": 1}
    assert system.describe_checkpoint(second)["checkpoint_number"] == 2
    assert system.checkpoint_replay_data(unchanged) == system.checkpoint_replay_data(second)
    assert system.describe_checkpoint(unchanged)["checkpoint_number"] == 3


def test_checkpoint_ids_list_in_creation_order():
    """
    Purpose:
        Verify the ledger's creation-order contract.
    Contract:
        list_checkpoint_ids returns insertion (= creation) order, which is
        exact even when crystals mint within one millisecond, where ULID
        randomness is NOT lexicographically ordered.
    Returns:
        None.
    Raises:
        AssertionError: If id ordering drifts from creation order.
    """
    system = PersistenceSystem()
    minted = [system.create_checkpoint() for _ in range(3)]
    assert system.list_checkpoint_ids() == minted


def test_retention_cap_drops_oldest_checkpoints_first():
    """
    Purpose:
        Verify FIFO dropout at the retention cap.
    Contract:
        With retention 2, sealing 3 checkpoints evicts the OLDEST id
        (describe raises KeyError) and keeps the 2 newest.
    Returns:
        None.
    Raises:
        AssertionError: If dropout order or size drifts.
    """
    system = PersistenceSystem()
    system.set_checkpoint_retention(2)
    first = system.create_checkpoint()
    second = system.create_checkpoint()
    third = system.create_checkpoint()
    assert system.list_checkpoint_ids() == [second, third]
    with pytest.raises(KeyError):
        system.describe_checkpoint(first)


def test_set_checkpoint_retention_rejects_non_positive_and_bool():
    """
    Purpose:
        Verify retention knob validation.
    Contract:
        bool, zero, and negative values raise ValueError.
    Returns:
        None.
    Raises:
        AssertionError: If invalid retention values are accepted.
    """
    system = PersistenceSystem()
    for bad in (True, 0, -1):
        with pytest.raises(ValueError, match="positive int"):
            system.set_checkpoint_retention(bad)


def test_load_checkpoint_validates_id_then_restores_empty_world():
    """
    Purpose:
        Verify the boot verb's error ordering and its live contract.
    Contract:
        RE-HOMED (S-test): the boot verb lives on CrystalLoaderSystem
        over a borrowed record since S4. Unknown ids raise KeyError FIRST
        (via the record's chain detachment); a known id folds its chain
        through the gated engine - an empty-window checkpoint restores to
        a completed report with nothing built, and the mediated payload
        carries the additive world-scope admission view.
    Returns:
        None.
    Raises:
        AssertionError: If error ordering or the report contract drifts.
    """
    from melder.crystallizer.crystal_loader_system.crystal_loader_system import (
        CrystalLoaderSystem,
    )

    system = PersistenceSystem()
    loader = CrystalLoaderSystem(system)
    checkpoint_id = system.create_checkpoint()
    with pytest.raises(KeyError):
        loader.load_checkpoint("ghost")
    report = loader.load_checkpoint(checkpoint_id)
    assert report["status"] == "complete"
    assert report["built_counts"] == {}
    assert report["checkpoint_ids"] == [checkpoint_id]
    assert report["admission"]["scope"] == "world"
    # Durable load state: the loader remembers this exact payload.
    remembered = loader.describe_last_load()
    assert remembered["loaded"] is True
    assert remembered["payload"]["checkpoint_ids"] == [checkpoint_id]
    loader.cleanup()


def test_removal_and_state_verbs_route_to_active_profile():
    """
    Purpose:
        Verify the record verbs added for the removal ladder route to the
        ACTIVE profile.
    Contract:
        remove_spell_crystal / remove_spellbook_subtree /
        remove_frame_crystal / record_nexus_state /
        record_mutation_research_state all act on the active profile.
    Returns:
        None.
    Raises:
        AssertionError: If any verb routes elsewhere.
    """
    system = PersistenceSystem()
    custody = _StubSpellCrystal("sha-a", "book-1")
    system.record_spell_crystal(custody, active=True)
    system.remove_spell_crystal("sha-a")
    assert custody.cleaned is True
    book = SpellbookCrystal(spellbook_id="book-1", frame_name="frame-a")
    system.record(book)
    system.remove_spellbook_subtree("book-1")
    assert book.cleaned is True
    system.remove_frame_crystal("frame-a")
    system.record_nexus_state(RecordedUnitState.disabled)
    system.record_mutation_research_state(RecordedUnitState.enabled)
    summary = system.active_profile.describe()
    assert summary["nexus_state"] == "disabled"
    assert summary["mutation_research_state"] == "enabled"


def test_describe_summarizes_the_whole_record():
    """
    Purpose:
        Verify the one-shot operational summary.
    Contract:
        describe() reports the active selection, all profiles with their
        twin counts, and the ledger size. RE-HOMED (S-test): disk truth
        (the cached checkpoint count) moved custody to the asset system
        in S3 - the LEDGER's describe must NOT carry it (the Crystallizer
        facade re-enriches its record description instead).
    Returns:
        None.
    Raises:
        AssertionError: If the summary drifts from record truth.
    """
    system = PersistenceSystem()
    system.create_profile("kit-a")
    system.record(AetherCrystal())
    system.create_checkpoint()
    summary = system.describe()
    assert summary["active_profile_name"] == "kit-a"
    assert summary["profile_names"] == ["default", "kit-a"]
    assert summary["profiles"]["kit-a"]["has_aether_crystal"] is True
    assert summary["profiles"]["default"]["has_aether_crystal"] is False
    assert summary["ledger_checkpoint_count"] == 1
    # Boundary law: the record owns no disk truth.
    assert "cached_checkpoint_count" not in summary


def test_cleanup_is_idempotent_and_blocks_further_use():
    """
    Purpose:
        Verify terminal subsystem cleanup.
    Contract:
        Cleanup is idempotent; any verb afterwards raises RuntimeError.
    Returns:
        None.
    Raises:
        AssertionError: If post-cleanup use is allowed.
    """
    system = PersistenceSystem()
    system.create_checkpoint()
    system.cleanup()
    system.cleanup()
    with pytest.raises(RuntimeError):
        system.create_checkpoint()


def test_spell_custody_verbs_route_frame_scoped_keys_to_the_active_profile():
    """
    Purpose:
        Verify the system passes custody keys and the lookup frame through to the active profile (0.2.8214).
    Contract:
        Two copies of one spell id recorded under per-frame keys coexist; activity and removal address one key;
        get_spell_crystal with a frame answers that frame's copy.
    Returns:
        None.
    Raises:
        AssertionError: If a verb loses the key or the frame on the way down.
    """
    system = PersistenceSystem()
    first = _StubSpellCrystal("sha", "book-a")
    first.custody_key = "sha@tenant_a"
    second = _StubSpellCrystal("sha", "book-b")
    second.custody_key = "sha@tenant_b"
    system.record_spell_crystal(first, active=True)
    system.record_spell_crystal(second, active=True)
    system.record_spell_activity("sha@tenant_a", active=False)
    assert system.get_spell_crystal("sha", frame_name="tenant_a") is first
    system.remove_spell_crystal("sha@tenant_b")
    assert second.cleaned is True and first.cleaned is False
    assert sorted(system.describe_spell_crystals()) == ["sha@tenant_a"]
    system.cleanup()
