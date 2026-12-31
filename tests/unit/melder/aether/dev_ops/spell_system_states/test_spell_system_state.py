import pytest
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_state import SpellSystemState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import SpellStateChangeReason
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state import SpellState
from tests._cleanup_recheck_support import CleanupRecheckHandshake

# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------

@pytest.fixture
def state():
    return SpellSystemState("index-1", "spell-sha-1")

# ----------------------------------------------------------------------
# 1. Initialization
# ----------------------------------------------------------------------

def test_init_success(state):
    assert state.spell_index_id == "index-1"
    assert state.current_spell_id == "spell-sha-1"
    assert state.validity == SpellValidity.unknown
    assert SpellState.new_index in state.flags
    assert state.change_reason == SpellStateChangeReason.new_index
    assert state.direct_dependencies == set()
    assert state.direct_dependents == set()

def test_init_validation():
    with pytest.raises(ValueError):
        SpellSystemState("", "sha")
    with pytest.raises(ValueError):
        SpellSystemState("id", "")

# ----------------------------------------------------------------------
# 2. Properties (Isolation)
# ----------------------------------------------------------------------

def test_direct_dependencies_isolation(state):
    """
    Verify `direct_dependencies` returns a safe copy.

    Contract:
    - Modifying the returned set must NOT affect the internal state.
    """
    state.attach_dependencies(["d1"])
    deps = state.direct_dependencies
    deps.add("hacked")
    assert "hacked" not in state.direct_dependencies

def test_direct_dependents_isolation(state):
    """
    Verify `direct_dependents` returns a safe copy.

    Contract:
    - Modifying the returned set must NOT affect the internal state.
    """
    state.add_dependent("d1")
    deps = state.direct_dependents
    deps.add("hacked")
    assert "hacked" not in state.direct_dependents

def test_flags_isolation(state):
    """
    Verify `flags` returns a safe copy.

    Contract:
    - Modifying the returned set must NOT affect the internal state.
    """
    flags = state.flags
    flags.add(SpellState.has_open_incident)
    assert SpellState.has_open_incident not in state.flags


def test_snapshot_properties_return_empty_after_internal_collections_are_nulled(state):
    """
    Verify snapshot properties return empty collections when internals are already nulled.
    """
    state._direct_dependencies = None
    state._direct_dependents = None
    state._flags = None

    assert state.direct_dependencies == set()
    assert state.direct_dependents == set()
    assert state.flags == set()

# ----------------------------------------------------------------------
# 3. Mutation & Wiring
# ----------------------------------------------------------------------

def test_update_current_spell_id(state):
    state.update_current_spell_id("sha-2")
    assert state.current_spell_id == "sha-2"

def test_update_current_spell_id_validation(state):
    with pytest.raises(ValueError):
        state.update_current_spell_id("")

def test_attach_dependencies(state):
    state.attach_dependencies(["d1", "d2"])
    assert state.direct_dependencies == {"d1", "d2"}
    
    # Verify replacement
    state.attach_dependencies(["d3"])
    assert state.direct_dependencies == {"d3"}

def test_dependents_management(state):
    state.add_dependent("dep-1")
    assert "dep-1" in state.direct_dependents
    
    state.remove_dependent("dep-1")
    assert "dep-1" not in state.direct_dependents

# ----------------------------------------------------------------------
# 4. State Transitions
# ----------------------------------------------------------------------

def test_mark_structural_change(state):
    """
    Verify transition to structural change state.

    Contract:
    - Validity becomes GATED.
    - Change reason is structure_changed.
    - 'structure_changed' flag is added.
    - Transitively dirty flag is False (this is a root change).
    """
    state.mark_structural_change()
    assert state.validity == SpellValidity.gated
    assert SpellState.structure_changed in state.flags
    assert state.change_reason == SpellStateChangeReason.structure_changed
    assert not state.transitively_dirty

def test_mark_dependency_change(state):
    state.mark_dependency_change()
    assert state.validity == SpellValidity.gated
    assert SpellState.dependencies_changed in state.flags
    assert state.change_reason == SpellStateChangeReason.dependencies_changed

def test_mark_transitively_dirty(state):
    """
    Verify transition to transitively dirty state.

    Contract:
    - Validity becomes GATED.
    - Flag 'impacted_by_dependency' is added.
    - `transitively_dirty` property becomes True.
    """
    state.mark_transitively_dirty()
    assert state.validity == SpellValidity.gated
    assert SpellState.impacted_by_dependency in state.flags
    assert state.transitively_dirty

def test_clear_dirty(state):
    """
    Verify clearing dirty state after successful validation.

    Contract:
    - Validity becomes VALID.
    - Topology/dirty flags are removed.
    - `last_validated_at` is updated.
    - `transitively_dirty` becomes False.
    """
    # Setup dirty state
    state.mark_structural_change()
    
    state.clear_dirty(last_validated_at=100.0)
    
    assert state.validity == SpellValidity.valid
    assert not state.dirty
    assert state.last_validated_at == 100.0
    
    # Flags cleared?
    assert SpellState.structure_changed not in state.flags
    # new_index should also be cleared
    assert SpellState.new_index not in state.flags

def test_set_validity_generic(state):
    """
    Verify low-level validity setter handles complex updates.

    Contract:
    - Updates validity, reason, and flags (add/remove) in one atomic-like operation.
    """
    state.set_validity(
        SpellValidity.invalid,
        change_reason=SpellStateChangeReason.validation_failed,
        flags_to_add=[SpellState.has_open_incident],
        flags_to_remove=[SpellState.new_index]
    )
    
    assert state.validity == SpellValidity.invalid
    assert state.change_reason == SpellStateChangeReason.validation_failed
    assert SpellState.has_open_incident in state.flags
    assert SpellState.new_index not in state.flags


def test_set_validity_propagates_risk_callback_errors_and_skips_a_state_without_flags(state: SpellSystemState) -> None:
    """
    Verify set_validity stores the transition, then lets a failing risk-manager callback propagate (0.2.8335), and
    returns before it publishes when its flags are already gone.
    """

    class _RiskManager:
        def on_structural_validity_change(self, lineage_id, validity):
            raise RuntimeError("risk boom")

    state._set_risk_manager(_RiskManager())
    with pytest.raises(RuntimeError, match="risk boom"):
        state.set_validity(SpellValidity.valid)
    assert state.validity is SpellValidity.valid

    state._flags = None
    state.set_validity(SpellValidity.invalid)
    assert state.validity is SpellValidity.valid

# ----------------------------------------------------------------------
# 5. Cleanup
# ----------------------------------------------------------------------

def test_cleanup_clears_state(state):
    """
    Verify cleanup resets internal state.

    Contract:
    - All collections are nulled.
    - Flags and IDs are cleared.
    """
    state.attach_dependencies(["d1"])
    state.cleanup()
    
    assert state._cleaned
    assert not hasattr(state, '_direct_dependencies')
    assert not hasattr(state, '_flags')
    assert not hasattr(state, '_spell_index_id')

def test_cleanup_idempotent(state):
    state.cleanup()
    state.cleanup()


def test_cleanup_rechecks_cleaned_inside_lock(state: SpellSystemState) -> None:
    """
    Verify the inner cleanup re-check under concurrent teardown.

    The handshake holds the first caller inside the lock until the second has passed the outer `_cleaned` check
    and is about to block; the first caller then runs the real cleanup. The second caller must return at the
    inner recheck - without it the teardown would run twice and a caller would raise on an attribute the other
    had already deleted - so both callers finish without raising and the state reads cleaned with its `_lock`
    dropped. The callers are ordered by the handshake, not by timing: the earlier hand-made lock could lose its
    signal and failed on CI (GitHub #206; TASK-2026-11-08-deterministic_cleanup_recheck_handshake).

    Args:
        state: A live spell system state from the `state` fixture.

    Returns:
        None.
    """
    handshake = CleanupRecheckHandshake()
    state._lock = handshake.lock

    handshake.run(state.cleanup)

    assert state._cleaned is True
    assert not hasattr(state, '_lock')


def test_add_and_remove_dependent_ignore_empty_ids(state):
    """
    Verify dependent-edge helpers no-op on empty identifiers.
    """
    state.add_dependent("")
    state.remove_dependent("")

    assert state.direct_dependents == set()


def test_clear_dirty_propagates_risk_callback_errors_after_storing(state: SpellSystemState) -> None:
    """
    Verify clear_dirty stores the clean state, then lets a failing risk-manager callback propagate (0.2.8335).
    """

    class _RiskManager:
        def on_structural_validity_change(self, lineage_id, validity):
            if validity is SpellValidity.valid:
                raise RuntimeError("risk boom")

    state._set_risk_manager(_RiskManager())
    state.mark_structural_change()

    with pytest.raises(RuntimeError, match="risk boom"):
        state.clear_dirty(last_validated_at=123.0)

    assert state.validity is SpellValidity.valid
    assert state.last_validated_at == 123.0

def test_access_after_cleanup_raises(state):
    """
    Verify public accessors raise RuntimeError after cleanup.
    """
    state.cleanup()
    
    with pytest.raises((RuntimeError, AttributeError)):
        _ = state.spell_index_id
        
    with pytest.raises((RuntimeError, AttributeError)):
        state.mark_structural_change()
