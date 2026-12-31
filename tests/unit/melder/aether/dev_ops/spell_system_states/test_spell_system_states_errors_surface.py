"""
SpellSystemStates swallows no error (GitHub #209, the side findings of note 7751959227; 0.2.8343).

Until 0.2.8343 `cleanup`, `set_risk_manager` and `drop_conduit_resolution_state` wrapped their children in
`try`/`except Exception: pass`, so a child's failing cleanup or a failed RiskManager attach vanished and the caller
never learned of it. Each test plants a child that raises and expects the registry to raise that error.
"""

from collections.abc import Iterator
from typing import Callable
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry
from melder.aether.aetheric_frame.dev_ops.spell_system_states.conduit_resolution_state import (
    ConduitResolutionState,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates


@pytest.fixture
def information_registry() -> Iterator[DevopsInformationRegistry]:
    """A live DevOps information registry, cleaned after the test."""
    registry = DevopsInformationRegistry("errors-surface-frame")
    yield registry
    registry.cleanup()


@pytest.fixture
def states(information_registry: DevopsInformationRegistry) -> Iterator[SpellSystemStates]:
    """A SpellSystemStates registry over a mocked frame, cleaned after the test unless the test already did."""
    frame = MagicMock()
    frame.name = "errors-surface-frame"
    registry = SpellSystemStates(frame, information_registry)
    yield registry
    if not registry.cleaned:
        registry.cleanup()


def _fail_for(target: object, message: str, original: Callable[..., None]) -> Callable[..., None]:
    """
    Return a replacement method that raises for one planted child and defers to `original` for every other.

    Args:
        target: The child that should fail.
        message: The RuntimeError message it raises.
        original: The real method, called for every other instance.

    Returns:
        Callable[..., None]: The replacement, to set on the class with monkeypatch.
    """

    def replacement(self: object, *arguments: object) -> None:
        """Raise for the planted child only, as a child with a teardown or attach defect would."""
        if self is target:
            raise RuntimeError(message)
        original(self, *arguments)

    return replacement


def test_cleanup_raises_a_conduit_resolution_states_failing_cleanup(
        states: SpellSystemStates, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A conduit resolution state whose cleanup raises makes the registry's cleanup raise it."""
    target = states.get_or_create_conduit_resolution_state("conduit-a")
    monkeypatch.setattr(
        ConduitResolutionState, "cleanup",
        _fail_for(target, "resolution state cleanup failed", ConduitResolutionState.cleanup),
    )

    with pytest.raises(RuntimeError, match="resolution state cleanup failed"):
        states.cleanup()

    monkeypatch.undo()
    target.cleanup()


def test_set_risk_manager_raises_a_childs_failed_attach(
        states: SpellSystemStates, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A conduit resolution state that fails to take the RiskManager makes `set_risk_manager` raise."""
    target = states.get_or_create_conduit_resolution_state("conduit-a")
    monkeypatch.setattr(
        ConduitResolutionState, "_set_risk_manager",
        _fail_for(target, "attach failed", ConduitResolutionState._set_risk_manager),
    )

    with pytest.raises(RuntimeError, match="attach failed"):
        states.set_risk_manager(None)


def test_drop_conduit_resolution_state_raises_its_failing_cleanup_after_removing_it(
        states: SpellSystemStates, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A dropped conduit state whose cleanup raises makes the drop raise it, and the state is gone from the registry
    first: the next lookup for the conduit builds a new one.
    """
    target = states.get_or_create_conduit_resolution_state("conduit-a")
    monkeypatch.setattr(
        ConduitResolutionState, "cleanup",
        _fail_for(target, "dropped state cleanup failed", ConduitResolutionState.cleanup),
    )

    with pytest.raises(RuntimeError, match="dropped state cleanup failed"):
        states.drop_conduit_resolution_state("conduit-a")

    monkeypatch.undo()
    assert states.get_or_create_conduit_resolution_state("conduit-a") is not target
    target.cleanup()
