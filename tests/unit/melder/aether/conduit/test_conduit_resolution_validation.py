from types import SimpleNamespace
from typing import Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError


def test_get_resolution_state_returns_state_for_normal(
    conduit_normal: Conduit,
) -> None:
    """
    Purpose:
        Validate resolution state lookup for a normal conduit.
    Contract:
        - Returns the state registered under the conduit id.
        - Does not mutate state or run validation.
    Args:
        conduit_normal: Normal conduit fixture.
    Returns:
        None.
    Raises:
        AssertionError: If lookup does not return the expected state.
    """
    resolution_state = object()
    spell_system_states = MagicMock()
    spell_system_states.get_conduit_resolution_state.return_value = resolution_state
    conduit_normal._spellbook._spell_system_states = spell_system_states

    result = conduit_normal.get_resolution_state()

    assert result is resolution_state
    spell_system_states.get_conduit_resolution_state.assert_called_once_with(conduit_normal._id)


def test_get_resolution_state_returns_none_when_spell_system_states_missing(
    conduit_normal: Conduit,
) -> None:
    """get_resolution_state should return None when no resolution state registry exists."""
    conduit_normal._spellbook._spell_system_states = None

    assert conduit_normal.get_resolution_state() is None


def test_get_resolution_state_uses_root_for_lesser(
    conduit_dynamic_lesser: Conduit,
    conduit_dynamic_normal: Conduit,
) -> None:
    """
    Purpose:
        Validate lesser conduits resolve state via the root conduit id.
    Contract:
        - Uses the root conduit id for lookup.
    Args:
        conduit_dynamic_lesser: Lesser conduit fixture.
        conduit_dynamic_normal: Root conduit fixture.
    Returns:
        None.
    Raises:
        AssertionError: If lookup does not use the root conduit id.
    """
    conduit_dynamic_lesser._conduit_ward._root_conduit = conduit_dynamic_normal
    resolution_state = object()
    spell_system_states = MagicMock()
    spell_system_states.get_conduit_resolution_state.return_value = resolution_state
    conduit_dynamic_lesser._spellbook._spell_system_states = spell_system_states

    result = conduit_dynamic_lesser.get_resolution_state()

    assert result is resolution_state
    spell_system_states.get_conduit_resolution_state.assert_called_once_with(
        conduit_dynamic_normal._id
    )


def _owed_spell(spell_id: str) -> SimpleNamespace:
    """
    Return a class double that `validate_resolution` owes a check: its structure isn't known to be valid.

    Args:
        spell_id: Its spell_id.

    Returns:
        SimpleNamespace: The double.
    """
    return SimpleNamespace(spell_id=spell_id, spell_name=spell_id, cleaned=False, resolvable=True, dependencies=[],
                           spell_index=SimpleNamespace(id=f"lin-{spell_id}", selected_spell_id=spell_id),
                           system_state=None)


def _wire_check(conduit: Conduit, spell: SimpleNamespace) -> Tuple[MagicMock, MagicMock, MagicMock]:
    """
    Give the conduit's Book one owed class, and its meld and registry doubles.

    Args:
        conduit: The conduit under test.
        spell: The class the Book holds.

    Returns:
        Tuple[MagicMock, MagicMock, MagicMock]: The meld, the registry, and the conduit's resolution state.
    """
    state = MagicMock()
    state.copy_diagnostics.return_value = []
    state.get_spell_validity.return_value = None
    state.get_root_validity.return_value = None
    registry = MagicMock()
    registry.get_conduit_resolution_state.return_value = state
    registry.late_bind_thread_ids = {}
    spellbook = conduit._spellbook
    spellbook._spell_system_states = registry
    spellbook._spell_id_pool = {spell.spell_id: spell}
    spellbook._invalid_index_ids = MagicMock(return_value=[])
    meld = MagicMock()
    meld._get_resolution_validity.return_value = SpellValidity.unknown
    meld._recorded_diagnostics.return_value = []
    conduit._meld = meld
    return meld, registry, state


def test_validate_resolution_checks_an_owed_class_and_returns_the_state(conduit_normal: Conduit) -> None:
    """An owed class is checked through the meld, with its structure rerun, and the conduit's state comes back."""
    spell = _owed_spell("a-1")
    meld, registry, state = _wire_check(conduit_normal, spell)

    result = conduit_normal.validate_resolution()

    assert result is state
    meld._check_for_validation.assert_called_once_with(spell, conduit_normal._spellbook, refresh_structural=True)
    registry.get_conduit_resolution_state.assert_called_with(conduit_normal._id)


def test_validate_resolution_skips_structural_when_disabled(conduit_normal: Conduit) -> None:
    """With `refresh_structural=False` no class reruns its structure and nothing is marked for it."""
    spell = _owed_spell("a-1")
    meld, _registry, _state = _wire_check(conduit_normal, spell)

    conduit_normal.validate_resolution(refresh_structural=False)

    meld._check_for_validation.assert_called_once_with(spell, conduit_normal._spellbook, refresh_structural=False)
    conduit_normal._spellbook._invalid_index_ids.assert_not_called()


def test_validate_resolution_uses_root_for_lesser(
    conduit_dynamic_lesser: Conduit,
    conduit_dynamic_normal: Conduit,
) -> None:
    """A lesser conduit's check reads and writes its root conduit's verdicts."""
    conduit_dynamic_lesser._conduit_ward._root_conduit = conduit_dynamic_normal
    spell = _owed_spell("a-1")
    meld, registry, state = _wire_check(conduit_dynamic_lesser, spell)

    result = conduit_dynamic_lesser.validate_resolution(refresh_structural=False)

    assert result is state
    meld._check_for_validation.assert_called_once()
    assert {call.args for call in registry.get_conduit_resolution_state.call_args_list} == {
        (conduit_dynamic_normal._id,)}


def test_validate_resolution_passes_over_a_class_that_reaches_an_open_late_bind(conduit_normal: Conduit) -> None:
    """A refusal over another thread's open late bind isn't a failure of the check; any other refusal is."""
    spell = _owed_spell("a-1")
    meld, _registry, state = _wire_check(conduit_normal, spell)
    meld._check_for_validation.side_effect = MeldExecutionError(
        spell_id="a-1", spell_name="a-1", message="being late-bound", late_bind_open=True)

    assert conduit_normal.validate_resolution() is state

    meld._check_for_validation.side_effect = MeldExecutionError(spell_id="a-1", spell_name="a-1", message="broken")
    with pytest.raises(MeldExecutionError, match="broken"):
        conduit_normal.validate_resolution()


def test_get_resolution_state_raises_when_lesser_has_no_ward(
    conduit_dynamic_lesser: Conduit,
) -> None:
    """get_resolution_state should fail when a lesser conduit has no ward lineage."""
    conduit_dynamic_lesser._logger = MagicMock()
    conduit_dynamic_lesser._conduit_ward = None

    with pytest.raises(RuntimeError, match="Root conduit is not set"):
        conduit_dynamic_lesser.get_resolution_state()

    conduit_dynamic_lesser._logger.error.assert_called_once()


def test_get_resolution_state_raises_when_spellbook_missing(
    conduit_normal: Conduit,
) -> None:
    """get_resolution_state should fail when the spellbook is unavailable."""
    conduit_normal._logger = MagicMock()
    conduit_normal._spellbook = None

    with pytest.raises(RuntimeError, match="Spellbook is not available"):
        conduit_normal.get_resolution_state()

    conduit_normal._logger.error.assert_called_once()


def test_validate_resolution_raises_when_lesser_has_no_ward(
    conduit_dynamic_lesser: Conduit,
) -> None:
    """validate_resolution should fail when a lesser conduit has no ward lineage."""
    conduit_dynamic_lesser._logger = MagicMock()
    conduit_dynamic_lesser._conduit_ward = None

    with pytest.raises(RuntimeError, match="Root conduit is not set"):
        conduit_dynamic_lesser.validate_resolution(refresh_structural=False)

    conduit_dynamic_lesser._logger.error.assert_called_once()


def test_validate_resolution_raises_when_spellbook_missing(
    conduit_normal: Conduit,
) -> None:
    """validate_resolution should fail when the spellbook is unavailable."""
    conduit_normal._logger = MagicMock()
    conduit_normal._spellbook = None

    with pytest.raises(RuntimeError, match="Spellbook is not available"):
        conduit_normal.validate_resolution(refresh_structural=False)

    conduit_normal._logger.error.assert_called_once()


def test_validate_resolution_raises_when_spell_system_states_missing(
    conduit_normal: Conduit,
) -> None:
    """validate_resolution should fail when SpellSystemStates is unavailable."""
    conduit_normal._logger = MagicMock()
    conduit_normal._spellbook._spell_system_states = None

    with pytest.raises(RuntimeError, match="SpellSystemStates is not available"):
        conduit_normal.validate_resolution(refresh_structural=False)

    conduit_normal._logger.error.assert_called_once()
