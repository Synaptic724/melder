"""
WeakRefNode reports its callbacks' errors instead of swallowing them (0.2.8345, GitHub #209).

Both firing paths run every callback - the container's `on_collect`, then each added callback - and then raise the
failures as one ExceptionGroup: `fire_callbacks()` raises it to its caller, and on the GC path, where no caller
exists, Python hands it to `sys.unraisablehook`. Until 0.2.8345 each callback's error was swallowed.
"""
import sys
from typing import Any, List

import pytest

from melder.utilities.data_structures.weak_data_structures.weak_ref_node import WeakRefNode


class _Referent:
    """A weak-referenceable stand-in for a container's value."""


def _raise_value_error(node: WeakRefNode[_Referent]) -> None:
    """A callback that always fails with ValueError."""
    raise ValueError("parent callback failed")


def _raise_key_error(node: WeakRefNode[_Referent]) -> None:
    """A callback that always fails with KeyError."""
    raise KeyError("added callback failed")


def test_fire_callbacks_runs_every_callback_then_raises_their_errors() -> None:
    """
    A failing `on_collect` and a failing added callback do not stop a later added callback, and fire_callbacks()
    raises one ExceptionGroup holding both errors, in the order the callbacks ran.
    """
    ran: List[str] = []
    referent = _Referent()
    node: WeakRefNode[_Referent] = WeakRefNode(referent, on_collect=_raise_value_error)
    node.add_callback(_raise_key_error)
    node.add_callback(lambda fired: ran.append("last"))

    with pytest.raises(ExceptionGroup) as raised:
        node.fire_callbacks()

    assert [type(error) for error in raised.value.exceptions] == [ValueError, KeyError]
    assert ran == ["last"]
    # The callbacks were taken out before they ran: a second firing runs and raises nothing.
    node.fire_callbacks()
    assert ran == ["last"]


def test_fire_callbacks_raises_nothing_when_every_callback_succeeds() -> None:
    """Callbacks that succeed all run once, and fire_callbacks() returns normally."""
    ran: List[str] = []
    referent = _Referent()
    node: WeakRefNode[_Referent] = WeakRefNode(referent, on_collect=lambda fired: ran.append("parent"))
    node.add_callback(lambda fired: ran.append("added"))

    node.fire_callbacks()

    assert ran == ["parent", "added"]


def test_gc_path_reports_callback_errors_through_unraisablehook(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    When the referent is collected, every callback runs although the first fails, the node is dead and fired, and
    the failures reach sys.unraisablehook as one ExceptionGroup - the only place an error on the GC path can go.
    """
    reported: List[Any] = []
    monkeypatch.setattr(sys, "unraisablehook", lambda unraisable: reported.append(unraisable.exc_value))
    ran: List[str] = []
    referent = _Referent()
    node: WeakRefNode[_Referent] = WeakRefNode(referent, on_collect=_raise_value_error)
    node.add_callback(lambda fired: ran.append("added"))

    # The last strong reference goes, so the referent is freed and the weakref callback runs at once.
    del referent

    assert node.dead is True
    assert node.has_fired is True
    assert ran == ["added"]
    assert len(reported) == 1
    assert isinstance(reported[0], ExceptionGroup)
    assert [type(error) for error in reported[0].exceptions] == [ValueError]
