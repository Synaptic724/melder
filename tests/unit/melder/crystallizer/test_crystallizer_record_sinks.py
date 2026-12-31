"""
Unit contract tests for the Crystallizer record sinks and the emit-driven
automatic-checkpoint cadence: NO-OP-when-inactive gating, facade activation
gating, retention installation, and the monotonic-clock ticker.

These construct the real Crystallizer singleton against a fresh hosting
Aether (reset around each test); no world is built, so the record starts
empty by construction.
"""
import pytest

import melder.crystallizer.crystallizer as crystallizer_module
from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.nexus.nexus import Nexus
from melder.crystallizer.configuration.crystallizer_configuration import (
    CrystallizerConfiguration,
)
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState


class _StubSpellCrystal:
    """Light custody stand-in (id = spell SHA; Cleanable-shaped)."""

    def __init__(self, spell_id, spellbook_id=None):
        self.id = spell_id
        self.custody_key = spell_id  # the record key (the bare spell id under process-wide ids)
        self.spellbook_id = spellbook_id
        # Real custody carries root_module_kind ("synthetic_module" /
        # "site_package" / "user_source"); emit_spell_activity reads it to
        # gate the module-world reaction. "user_source" = the non-synthetic
        # skip lane, matching a file-backed test class.
        self.root_module_kind = "user_source"
        self.cleaned = False

    def cleanup(self):
        self.cleaned = True

    def describe(self):
        return {"spell_id": self.id, "spellbook_id": self.spellbook_id}


@pytest.fixture(autouse=True)
def reset_crystallizer_singleton():
    """
    Reset the world singletons and boot a hosting Aether around each test.

    Contract:
        - First-time Crystallizer initialization REQUIRES the hosting
          Aether (crystallizer.py:101); Aether() constructs the hosted
          crystallizer, so the later Crystallizer() call returns it.

    Returns:
        None.
    """
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    Aether()
    yield
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()


def _activated_crystallizer(interval_minutes=60, max_crystals=100,
                            auto_flush=False):
    """
    Build one activated crystallizer with the given checkpoint knobs.

    Returns:
        Crystallizer: The activated singleton (hosted by the fixture Aether).
    """
    configuration = (
        CrystallizerConfiguration()
        .with_defaults()
        .with_checkpoint_interval_minutes(interval_minutes)
        .with_max_persistence_crystals(max_crystals)
        .with_auto_flush_checkpoints(auto_flush)
    )
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def test_emit_verbs_are_noops_while_not_activated():
    """
    Purpose:
        Verify the passive-sink gate on every emit verb.
    Contract:
        Emits before activation record NOTHING: after activating, the
        active profile describes an empty world and a sealed checkpoint
        holds nothing of them.
    Returns:
        None.
    Raises:
        AssertionError: If an inactive emit reaches the record.
    """
    crystallizer = Crystallizer()
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    crystallizer.emit_spell_activity("sha-a", active=False)
    crystallizer.emit_spell_removed("sha-a")
    crystallizer.emit_spellbook_removed("book-1")
    crystallizer.emit_frame_removed("frame-a")
    crystallizer.emit_nexus_state(RecordedUnitState.disabled)
    crystallizer.emit_mutation_research_state(RecordedUnitState.enabled)
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer.activate(configuration)
    summary = crystallizer.describe_profile()
    assert summary["spell_crystal_count"] == 0
    assert summary["nexus_state"] is None
    checkpoint_id = crystallizer.create_checkpoint()
    # Only the policy twin is there (every snapshot is self-describing);
    # none of the pre-activation emits landed.
    assert crystallizer.describe_checkpoint(checkpoint_id)["captured_counts"] == {"crystallizer": 1}


def test_profile_and_checkpoint_facades_require_activation():
    """
    Purpose:
        Verify the facade activation gate.
    Contract:
        describe_profile and create_checkpoint raise RuntimeError before
        the crystallizer is activated.
    Returns:
        None.
    Raises:
        AssertionError: If a facade works pre-activation.
    """
    crystallizer = Crystallizer()
    with pytest.raises(RuntimeError):
        crystallizer.describe_profile()
    with pytest.raises(RuntimeError):
        crystallizer.create_checkpoint()


def test_activated_sinks_route_to_the_active_profile():
    """
    Purpose:
        Verify the full sink surface against the real record.
    Contract:
        Custody emission, activity move, removal, and a state switch
        land in the active profile, and a sealed checkpoint holds what is
        left of them.
    Returns:
        None.
    Raises:
        AssertionError: If any sink fails to reach the record.
    """
    crystallizer = _activated_crystallizer()
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    crystallizer.emit_spell_activity("sha-a", active=False)
    crystallizer.emit_nexus_state(RecordedUnitState.disabled)
    summary = crystallizer.describe_profile()
    assert summary["inactive_spell_crystal_count"] == 1
    assert summary["nexus_state"] == "disabled"
    assert crystallizer.get_spell_crystal("sha-a").id == "sha-a"
    crystallizer.emit_spell_removed("sha-a")
    with pytest.raises(KeyError):
        crystallizer.get_spell_crystal("sha-a")
    checkpoint_id = crystallizer.create_checkpoint()
    # 6 = the 4 sink emits above + the policy twin's activation emission
    # + its per-seal re-emission (every snapshot is self-describing).
    assert crystallizer.describe_profile()["emission_sequence"] == 6
    assert crystallizer.describe_checkpoint(checkpoint_id)["captured_counts"] == {
        "crystallizer": 1, "nexus_state": 1,
    }


def test_activate_installs_retention_from_configuration():
    """
    Purpose:
        Verify the configuration-to-ledger retention hand-off.
    Contract:
        With max_persistence_crystals=2, sealing three checkpoints keeps
        only the two newest ledger ids.
    Returns:
        None.
    Raises:
        AssertionError: If the configured cap is not enforced.
    """
    crystallizer = _activated_crystallizer(max_crystals=2)
    first = crystallizer.create_checkpoint()
    second = crystallizer.create_checkpoint()
    third = crystallizer.create_checkpoint()
    assert crystallizer.list_checkpoint_ids() == [second, third]
    with pytest.raises(KeyError):
        crystallizer.describe_checkpoint(first)


def test_cadence_seals_exactly_once_per_elapsed_interval(monkeypatch):
    """
    Purpose:
        Verify the emit-driven automatic-checkpoint ticker.
    Contract:
        With a 1-minute interval: an emit before 60s seals nothing; the
        first emit at/after 60s seals exactly one automatic checkpoint;
        an immediate follow-up emit seals nothing more.
    Returns:
        None.
    Raises:
        AssertionError: If the cadence over- or under-fires.
    """
    clock = {"now": 1000.0}
    monkeypatch.setattr(
        crystallizer_module.time, "monotonic", lambda: clock["now"]
    )
    crystallizer = _activated_crystallizer(interval_minutes=1)
    clock["now"] += 59.0
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    assert crystallizer.list_checkpoint_ids() == []
    clock["now"] += 2.0
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-b"), active=True)
    ledger = crystallizer.list_checkpoint_ids()
    assert len(ledger) == 1
    description = crystallizer.describe_checkpoint(ledger[0])["description"]
    assert description == "automatic cadence checkpoint"
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-c"), active=True)
    assert len(crystallizer.list_checkpoint_ids()) == 1


def test_auto_flush_ships_cadence_seals_to_the_cache(monkeypatch, tmp_path):
    """
    Purpose:
        Verify the crash-safe lane: cadence seals hit the local cache.
    Contract:
        With auto_flush_checkpoints=True, the automatic seal's id appears
        in the cache immediately; with the default False, the cache stays
        empty after a cadence seal.
    Returns:
        None.
    Raises:
        AssertionError: If the auto-flush knob leaks or under-ships.
    """
    from melder.crystallizer.asset_management.crystallizer_cache import (
        CrystallizerCache,
    )
    cache_root = tmp_path / "__crystallizer_cache__"
    monkeypatch.setattr(
        CrystallizerCache,
        "resolve_cache_root_path",
        staticmethod(lambda: cache_root),
    )
    clock = {"now": 1000.0}
    monkeypatch.setattr(
        crystallizer_module.time, "monotonic", lambda: clock["now"]
    )
    crystallizer = _activated_crystallizer(interval_minutes=1, auto_flush=True)
    clock["now"] += 61.0
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    ledger = crystallizer.list_checkpoint_ids()
    assert len(ledger) == 1
    assert crystallizer.list_cached_checkpoint_ids() == ledger


def test_cadence_stamp_starts_at_activation(monkeypatch):
    """
    Purpose:
        Verify activation stamps the cadence origin.
    Contract:
        Emits immediately after activation never instant-seal, no matter
        how long the process ran before activate().
    Returns:
        None.
    Raises:
        AssertionError: If activation inherits a stale cadence origin.
    """
    clock = {"now": 50000.0}
    monkeypatch.setattr(
        crystallizer_module.time, "monotonic", lambda: clock["now"]
    )
    crystallizer = _activated_crystallizer(interval_minutes=1)
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    assert crystallizer.list_checkpoint_ids() == []


def test_manual_and_automatic_checkpoints_share_the_retention_window(
        monkeypatch,
):
    """
    Purpose:
        Verify manual and cadence-sealed crystals share one rolling ledger.
    Contract:
        With retention 2, a manual seal followed by an automatic seal and
        another manual seal keeps only the newest two.
    Returns:
        None.
    Raises:
        AssertionError: If the ledger tiers diverge.
    """
    clock = {"now": 1000.0}
    monkeypatch.setattr(
        crystallizer_module.time, "monotonic", lambda: clock["now"]
    )
    crystallizer = _activated_crystallizer(interval_minutes=1, max_crystals=2)
    crystallizer.create_checkpoint(description="manual-1")
    clock["now"] += 61.0
    crystallizer.emit_spell_crystal(_StubSpellCrystal("sha-a"), active=True)
    crystallizer.create_checkpoint(description="manual-2")
    ledger = crystallizer.list_checkpoint_ids()
    assert len(ledger) == 2
    descriptions = [
        crystallizer.describe_checkpoint(checkpoint_id)["description"]
        for checkpoint_id in ledger
    ]
    assert descriptions == ["automatic cadence checkpoint", "manual-2"]


def _per_frame_ids():
    """Install per-frame spell ids on the fixture Aether before any frame exists."""
    policy = AetherConfiguration().with_defaults().with_process_wide_unique_spell_ids(False)
    policy.activate()
    Aether().activate(policy)


def _frame_scoped_stub(spell_id, spellbook_id, frame_name):
    """Build one custody stub keyed the way per-frame ids key it ("<spell_id>@<frame>")."""
    crystal = _StubSpellCrystal(spell_id, spellbook_id)
    crystal.custody_key = f"{spell_id}@{frame_name}"
    return crystal


def test_per_frame_spell_verbs_require_the_frame():
    """
    Purpose:
        Verify the key-aware verbs refuse an ambiguous address under per-frame ids (0.2.8214).
    Contract:
        emit_spell_activity and emit_spell_removed raise ValueError naming frame_name when none is given, because a
        spell id alone does not say which frame's copy is meant; the record is untouched.
    Returns:
        None.
    Raises:
        AssertionError: If a frameless per-frame emit is accepted.
    """
    _per_frame_ids()
    crystallizer = _activated_crystallizer()
    crystallizer.emit_spell_crystal(_frame_scoped_stub("sha", "book-a", "tenant_a"), active=True)
    with pytest.raises(ValueError, match="frame_name"):
        crystallizer.emit_spell_activity("sha", active=False)
    with pytest.raises(ValueError, match="frame_name"):
        crystallizer.emit_spell_removed("sha")
    summary = crystallizer.describe_profile()
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 0


def test_per_frame_spell_verbs_address_one_frames_copy():
    """
    Purpose:
        Verify park and removal under per-frame ids touch only the named frame's copy.
    Contract:
        Parking in tenant_a moves tenant_a's copy to the inactive location; removing in tenant_b cleans tenant_b's
        copy; get_spell_crystal with a frame answers that frame's copy.
    Returns:
        None.
    Raises:
        AssertionError: If a verb reaches the other frame's copy.
    """
    _per_frame_ids()
    crystallizer = _activated_crystallizer()
    first = _frame_scoped_stub("sha", "book-a", "tenant_a")
    second = _frame_scoped_stub("sha", "book-b", "tenant_b")
    crystallizer.emit_spell_crystal(first, active=True)
    crystallizer.emit_spell_crystal(second, active=True)
    crystallizer.emit_spell_activity("sha", active=False, frame_name="tenant_a")
    summary = crystallizer.describe_profile()
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 1
    crystallizer.emit_spell_removed("sha", frame_name="tenant_b")
    assert second.cleaned is True and first.cleaned is False
    assert crystallizer.get_spell_crystal("sha", frame_name="tenant_a") is first


def test_process_wide_spell_verbs_ignore_the_frame():
    """
    Purpose:
        Verify the frame is optional, and ignored, under process-wide ids.
    Contract:
        The key is the bare spell id, so a park and a removal that name a frame address the one recorded copy.
    Returns:
        None.
    Raises:
        AssertionError: If the frame changes the address under process-wide ids.
    """
    crystallizer = _activated_crystallizer()
    crystal = _StubSpellCrystal("sha-a", "book-1")
    crystallizer.emit_spell_crystal(crystal, active=True)
    crystallizer.emit_spell_activity("sha-a", active=False, frame_name="tenant_a")
    assert crystallizer.describe_profile()["inactive_spell_crystal_count"] == 1
    crystallizer.emit_spell_removed("sha-a", frame_name="tenant_a")
    assert crystal.cleaned is True
    assert crystallizer.describe_profile()["inactive_spell_crystal_count"] == 0
