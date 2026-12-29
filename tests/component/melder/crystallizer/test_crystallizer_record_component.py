"""
Component tests for the full record loop through the Crystallizer facades:
real twin objects, real persistence wiring (system + profile + ledger), no
mocks. The live Aether world is integration scope; here the emissions are
driven directly so the record semantics compose end to end.
"""
import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.nexus.nexus import Nexus
from melder.crystallizer.configuration.crystallizer_configuration import (
    CrystallizerConfiguration,
)
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.crystals.aether_crystal import AetherCrystal
from melder.crystallizer.crystals.aetheric_frame_crystal import (
    AethericFrameCrystal,
)
from melder.crystallizer.crystals.conduit_crystal import ConduitCrystal
from melder.crystallizer.crystals.contract_crystal import ContractCrystal
from melder.crystallizer.crystals.cluster_crystal import ClusterCrystal
from melder.crystallizer.crystals.nexus_crystal import NexusCrystal
from melder.crystallizer.crystals.spellbook_crystal import (
    SpellbookCrystal,
)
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


def _activated_crystallizer():
    """
    Build one activated crystallizer with default knobs.

    Returns:
        Crystallizer: The activated singleton.
    """
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _emit_world(crystallizer, frame="frame-a", book="book-1", conduit="conduit-1"):
    """
    Emit one small recorded world: frame + book + conduit + two spells.

    Returns:
        tuple: (active custody stub, parked custody stub).
    """
    crystallizer.emit(AetherCrystal())
    crystallizer.emit(
        AethericFrameCrystal(
            frame_name=frame,
            system_state_name="dynamic",
            rift_enabled=True,
            ai_native_enabled=True,
        )
    )
    crystallizer.emit(SpellbookCrystal(spellbook_id=book, frame_name=frame))
    crystallizer.emit(
        ConduitCrystal(
            conduit_id=conduit,
            spellbook_id=book,
            conduit_name="root",
            policy_name="policy",
            dynamic=True,
        )
    )
    active = _StubSpellCrystal("sha-active", book)
    parked = _StubSpellCrystal("sha-parked", book)
    crystallizer.emit_spell_crystal(active, active=True)
    crystallizer.emit_spell_crystal(parked, active=False)
    return active, parked


def test_recorded_world_composes_and_checkpoints_capture_it():
    """
    Purpose:
        Verify the loop config-twins -> custody -> checkpoint end to end.
    Contract:
        The described profile mirrors the emitted world; the sealed
        checkpoint holds one payload for each recorded identity with the
        documented kinds.
    Returns:
        None.
    Raises:
        AssertionError: If the composed record or capture drifts.
    """
    crystallizer = _activated_crystallizer()
    _emit_world(crystallizer)
    summary = crystallizer.describe_profile()
    assert summary["has_aether_crystal"] is True
    assert summary["frame_count"] == 1
    assert summary["spellbook_count"] == 1
    assert summary["conduit_count"] == 1
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 1
    checkpoint_id = crystallizer.create_checkpoint(description="world")
    described = crystallizer.describe_checkpoint(checkpoint_id)
    # The emitted world, and the policy twin (every snapshot is
    # self-describing).
    assert described["captured_counts"] == {
        "aether": 1, "crystallizer": 1, "frame": 1, "spellbook": 1, "conduit": 1, "spell_crystal": 2,
    }


def test_subtree_eviction_through_the_facade_updates_checkpoint_truth():
    """
    Purpose:
        Verify book death recorded through the crystallizer facade.
    Contract:
        emit_spellbook_removed sweeps the book twin, its conduit twin,
        and BOTH custody entries; the next checkpoint holds none of them, and
        the one before still does.
    Returns:
        None.
    Raises:
        AssertionError: If eviction or capture drifts.
    """
    crystallizer = _activated_crystallizer()
    active, parked = _emit_world(crystallizer)
    before = crystallizer.create_checkpoint()
    crystallizer.emit_spellbook_removed("book-1")
    assert active.cleaned is True and parked.cleaned is True
    summary = crystallizer.describe_profile()
    assert summary["spellbook_count"] == 0
    assert summary["conduit_count"] == 0
    assert summary["spell_crystal_count"] == 0
    assert summary["inactive_spell_crystal_count"] == 0
    assert summary["frame_count"] == 1
    checkpoint_id = crystallizer.create_checkpoint()
    assert crystallizer.describe_checkpoint(checkpoint_id)["captured_counts"] == {
        "aether": 1, "crystallizer": 1, "frame": 1,
    }
    held_before = crystallizer.checkpoint_replay_data(before)["payloads"]
    assert set(held_before["spell_crystal"]) == {"sha-active", "sha-parked"}


def test_frame_eviction_completes_the_removal_cascade():
    """
    Purpose:
        Verify frame death recorded after its subtree already left.
    Contract:
        emit_frame_removed after a book sweep leaves an empty structural
        record while the aether twin (root config) is retained.
    Returns:
        None.
    Raises:
        AssertionError: If the frame or its net leaves residue.
    """
    crystallizer = _activated_crystallizer()
    _emit_world(crystallizer)
    crystallizer.emit_spellbook_removed("book-1")
    crystallizer.emit_frame_removed("frame-a")
    summary = crystallizer.describe_profile()
    assert summary["frame_count"] == 0
    assert summary["spellbook_count"] == 0
    assert summary["has_aether_crystal"] is True


def test_named_profiles_isolate_recorded_worlds():
    """
    Purpose:
        Verify the profiles-as-kits model through the facades.
    Contract:
        A world emitted into a named profile does not appear in default;
        switching the active profile switches what emissions see.
    Returns:
        None.
    Raises:
        AssertionError: If worlds bleed across profiles.
    """
    crystallizer = _activated_crystallizer()
    crystallizer.create_profile("kit-a")
    _emit_world(crystallizer)
    assert crystallizer.describe_profile()["spellbook_count"] == 1
    crystallizer.set_active_profile("default")
    summary = crystallizer.describe_profile()
    assert summary["spellbook_count"] == 0
    assert summary["spell_crystal_count"] == 0
    assert crystallizer.describe_profile("kit-a")["spellbook_count"] == 1


def test_state_switches_ride_checkpoints_with_twins_retained():
    """
    Purpose:
        Verify the MR/Nexus switch model through facades + capture.
    Contract:
        A nexus disable flip is in the next checkpoint while the
        nexus twin stays described as present.
    Returns:
        None.
    Raises:
        AssertionError: If the switch evicts or skips capture.
    """
    crystallizer = _activated_crystallizer()
    crystallizer.emit(NexusCrystal(configured=True, enabled=True))
    crystallizer.create_checkpoint()
    crystallizer.emit_nexus_state(RecordedUnitState.disabled)
    summary = crystallizer.describe_profile()
    assert summary["has_nexus_crystal"] is True
    assert summary["nexus_state"] == "disabled"
    held = crystallizer.checkpoint_replay_data(crystallizer.create_checkpoint())["payloads"]
    assert held["nexus_state"] == {"disabled": {"state": "disabled", "twin_present": True}}
    assert "nexus" in held


def test_replayed_activity_keeps_single_custody_after_moves():
    """
    Purpose:
        Verify a park/promote cycle through the facade keeps one custody.
    Contract:
        active -> parked -> active leaves exactly one custody entry in
        the active location and the crystal object uncleaned.
    Returns:
        None.
    Raises:
        AssertionError: If moves duplicate or clean custody.
    """
    crystallizer = _activated_crystallizer()
    custody = _StubSpellCrystal("sha-a", "book-1")
    crystallizer.emit_spell_crystal(custody, active=True)
    crystallizer.emit_spell_activity("sha-a", active=False)
    crystallizer.emit_spell_activity("sha-a", active=True)
    summary = crystallizer.describe_profile()
    assert summary["spell_crystal_count"] == 1
    assert summary["inactive_spell_crystal_count"] == 0
    assert custody.cleaned is False


def test_contract_twin_rides_the_sealed_checkpoint() -> None:
    """
    Purpose:
        Pin the S1 record half: an emitted relationship twin seals into
        the checkpoint with both endpoints intact - the
        exact payload the restore planner reads as a link graph edge.
    Contract:
        payloads["contract"][id] carries conduit_a_id/conduit_b_id; the
        replay order names the contract.
    Returns:
        None.
    Raises:
        AssertionError: If the relationship record loses an endpoint.
    """
    crystallizer = _activated_crystallizer()
    _emit_world(crystallizer)
    crystallizer.emit(
        ContractCrystal(
            contract_id="ct-1",
            conduit_a_id="conduit-1",
            conduit_b_id="conduit-2",
            details_a=[],
            details_b=[],
            index_details_a=[],
            index_details_b=[],
        )
    )
    checkpoint_id = crystallizer.create_checkpoint()
    window = crystallizer.checkpoint_replay_data(checkpoint_id)
    payload = window["payloads"]["contract"]["ct-1"]
    assert payload["conduit_a_id"] == "conduit-1"
    assert payload["conduit_b_id"] == "conduit-2"
    assert ["contract", "ct-1"] in [
        [str(entry[1]), str(entry[2])] for entry in window["journal"]
    ]


def test_a_severed_contract_is_not_in_the_next_checkpoint() -> None:
    """
    Purpose:
        Pin sever recording: after emit_contract_removed, the NEXT
        checkpoint knows nothing of the contract, so a load of it alone
        doesn't bring it back.
    Contract:
        No payload and no replay entry names the contract.
    Returns:
        None.
    Raises:
        AssertionError: If a severed contract is still in the checkpoint.
    """
    crystallizer = _activated_crystallizer()
    _emit_world(crystallizer)
    crystallizer.emit(
        ContractCrystal(
            contract_id="ct-doomed",
            conduit_a_id="conduit-1",
            conduit_b_id="conduit-2",
            details_a=[],
            details_b=[],
            index_details_a=[],
            index_details_b=[],
        )
    )
    crystallizer.create_checkpoint()
    crystallizer.emit_contract_removed("ct-doomed")
    checkpoint_id = crystallizer.create_checkpoint()
    held = crystallizer.checkpoint_replay_data(checkpoint_id)
    assert "ct-doomed" not in {key for units in held["payloads"].values() for key in units}
    assert "ct-doomed" not in {str(entry[2]) for entry in held["journal"]}


def test_cluster_twin_records_and_evicts_through_the_facade():
    """
    Purpose:
        Pin cluster topology recording: the cluster twin seals with its
        membership roster, and live cluster deletion takes it out of the
        following checkpoint.
    Contract:
        Checkpoint 1 holds the cluster payload with member ids; checkpoint 2
        holds nothing of the id.
    Returns:
        None.
    Raises:
        AssertionError: If cluster membership or eviction drops.
    """
    crystallizer = _activated_crystallizer()
    _emit_world(crystallizer)
    crystallizer.emit(
        ClusterCrystal(
            cluster_id="cl-1",
            cluster_name="workers",
            frame_name="frame-a",
            member_conduit_ids=["conduit-1", "conduit-2"],
            leader_conduit_id="conduit-1",
            shared_spells=[],
        )
    )
    first_id = crystallizer.create_checkpoint()
    first = crystallizer.checkpoint_replay_data(first_id)
    payload = first["payloads"]["cluster"]["cl-1"]
    assert payload["member_conduit_ids"] == ["conduit-1", "conduit-2"]
    assert payload["cluster_name"] == "workers"

    crystallizer.emit_cluster_removed("cl-1")
    second_id = crystallizer.create_checkpoint()
    second = crystallizer.checkpoint_replay_data(second_id)
    assert "cl-1" not in {key for units in second["payloads"].values() for key in units}
    assert "cl-1" not in {str(entry[2]) for entry in second["journal"]}
