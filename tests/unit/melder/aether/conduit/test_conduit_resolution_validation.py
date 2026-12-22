from unittest.mock import MagicMock

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.synchronization.creation_gate import CreationGate


class _Index:
    """A spell index double: an id."""

    def __init__(self, index_id: str) -> None:
        """
        Args:
            index_id: The index's id.
        """
        self.id = index_id


class _GatedSpell:
    """A spell double with its index's creation gate and a context the check's runs do not reset."""

    def __init__(self, index_id: str) -> None:
        """
        Args:
            index_id: The id of the spell's index.
        """
        self.spell_index = _Index(index_id)
        self._creation_gate = CreationGate()
        self._creation_context = object()
        self._creation_context_factory = None
        self._creation_context_failure = None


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


def test_validate_resolution_runs_phases_for_normal(
    conduit_dynamic_normal: Conduit,
) -> None:
    """
    Purpose:
        Ensure validate_resolution runs structural and resolution phases in a dynamic frame.
    Contract:
        - Calls structural phases when refresh_structural is True.
        - Runs resolution phases for the conduit id.
        - Returns the resulting resolution state.
    Args:
        conduit_dynamic_normal: Dynamic normal conduit fixture.
    Returns:
        None.
    Raises:
        AssertionError: If phase calls or return values are incorrect.
    """
    resolution_state = object()
    spell_system_states = MagicMock()
    spell_system_states.get_conduit_resolution_state.return_value = resolution_state
    spellbook = conduit_dynamic_normal._spellbook
    spellbook._spell_system_states = spell_system_states
    spellbook._run_structural_phases = MagicMock()
    spellbook._run_resolution_phases_for_conduit = MagicMock()

    result = conduit_dynamic_normal.validate_resolution()

    assert result is resolution_state
    spellbook._run_structural_phases.assert_called_once_with()
    spellbook._run_resolution_phases_for_conduit.assert_called_once_with(conduit_dynamic_normal._id)
    spell_system_states.get_conduit_resolution_state.assert_called_once_with(conduit_dynamic_normal._id)


def test_validate_resolution_runs_its_phases_with_the_books_gates_closed(
    conduit_dynamic_normal: Conduit,
) -> None:
    """
    Purpose:
        Ensure both runs of a check happen behind the gates of the Book's spells (GitHub #392, 0.2.8347).
    Contract:
        - Every spell's gate is closed during the structural and the resolution run.
        - The gates are open again when the call returns, and when a run raises.
    Args:
        conduit_dynamic_normal: Dynamic normal conduit fixture.
    Returns:
        None.
    Raises:
        AssertionError: If a run starts with a gate open, or a gate stays closed.
    """
    spells = [_GatedSpell("index-1"), _GatedSpell("index-2")]
    gates = [spell._creation_gate for spell in spells]
    spellbook = conduit_dynamic_normal._spellbook
    spellbook._spells = {spell.spell_index: spell for spell in spells}
    seen: list[tuple[str, list[bool]]] = []
    spellbook._run_structural_phases = MagicMock(
        side_effect=lambda: seen.append(("structural", [gate.enabled for gate in gates])),
    )
    spellbook._run_resolution_phases_for_conduit = MagicMock(
        side_effect=lambda conduit_id: seen.append(("resolution", [gate.enabled for gate in gates])),
    )

    conduit_dynamic_normal.validate_resolution()

    assert seen == [("structural", [False, False]), ("resolution", [False, False])]
    assert [gate.enabled for gate in gates] == [True, True]

    spellbook._run_structural_phases = MagicMock(side_effect=RuntimeError("phase failed"))
    with pytest.raises(RuntimeError, match="phase failed"):
        conduit_dynamic_normal.validate_resolution()
    assert [gate.enabled for gate in gates] == [True, True]


@pytest.mark.parametrize("refresh_structural", [True, False])
def test_validate_resolution_in_an_automatic_frame_returns_what_conjure_recorded(
    conduit_normal: Conduit,
    refresh_structural: bool,
) -> None:
    """
    Purpose:
        Ensure a check changes nothing where nothing can have changed since conjure (GitHub #392, 0.2.8347).
    Contract:
        - Runs no phase, whatever refresh_structural says.
        - Returns the state recorded for the conduit id.
    Args:
        conduit_normal: Automatic normal conduit fixture.
        refresh_structural: The argument under test.
    Returns:
        None.
    Raises:
        AssertionError: If a phase runs or another state is returned.
    """
    resolution_state = object()
    spell_system_states = MagicMock()
    spell_system_states.get_conduit_resolution_state.return_value = resolution_state
    spellbook = conduit_normal._spellbook
    spellbook._spell_system_states = spell_system_states
    spellbook._run_structural_phases = MagicMock()
    spellbook._run_resolution_phases_for_conduit = MagicMock()

    result = conduit_normal.validate_resolution(refresh_structural=refresh_structural)

    assert result is resolution_state
    spellbook._run_structural_phases.assert_not_called()
    spellbook._run_resolution_phases_for_conduit.assert_not_called()
    spell_system_states.get_conduit_resolution_state.assert_called_once_with(conduit_normal._id)


def test_validate_resolution_skips_structural_when_disabled(
    conduit_dynamic_normal: Conduit,
) -> None:
    """
    Purpose:
        Confirm validate_resolution can skip structural phases.
    Contract:
        - Does not call structural phases when refresh_structural is False.
    Args:
        conduit_dynamic_normal: Dynamic normal conduit fixture.
    Returns:
        None.
    Raises:
        AssertionError: If structural phases are executed.
    """
    resolution_state = object()
    spell_system_states = MagicMock()
    spell_system_states.get_conduit_resolution_state.return_value = resolution_state
    spellbook = conduit_dynamic_normal._spellbook
    spellbook._spell_system_states = spell_system_states
    spellbook._run_structural_phases = MagicMock()
    spellbook._run_resolution_phases_for_conduit = MagicMock()

    result = conduit_dynamic_normal.validate_resolution(refresh_structural=False)

    assert result is resolution_state
    spellbook._run_structural_phases.assert_not_called()
    spellbook._run_resolution_phases_for_conduit.assert_called_once_with(conduit_dynamic_normal._id)


def test_validate_resolution_uses_root_for_lesser(
    conduit_dynamic_lesser: Conduit,
    conduit_dynamic_normal: Conduit,
) -> None:
    """
    Purpose:
        Ensure validate_resolution uses the root conduit id for lesser conduits.
    Contract:
        - Runs resolution phases against the root conduit id.
    Args:
        conduit_dynamic_lesser: Lesser conduit fixture.
        conduit_dynamic_normal: Root conduit fixture.
    Returns:
        None.
    Raises:
        AssertionError: If root conduit id is not used.
    """
    conduit_dynamic_lesser._conduit_ward._root_conduit = conduit_dynamic_normal
    resolution_state = object()
    spell_system_states = MagicMock()
    spell_system_states.get_conduit_resolution_state.return_value = resolution_state
    spellbook = conduit_dynamic_lesser._spellbook
    spellbook._spell_system_states = spell_system_states
    spellbook._run_structural_phases = MagicMock()
    spellbook._run_resolution_phases_for_conduit = MagicMock()

    result = conduit_dynamic_lesser.validate_resolution(refresh_structural=False)

    assert result is resolution_state
    spellbook._run_structural_phases.assert_not_called()
    spellbook._run_resolution_phases_for_conduit.assert_called_once_with(
        conduit_dynamic_normal._id
    )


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
