"""
Unit tests - an index remembers the classes its versions answer for (#408).

The index reads two things from a version: the bound object and the Protocols it is bound under. A stand-in with those
two is all a case needs.
"""
import gc
import threading
import weakref
from types import SimpleNamespace
from typing import Any, Protocol

import pytest

from melder.aether.spellbook.bind.spell_index import SpellIndex


class Greets(Protocol):
    """A contract for the cases that bind under one."""

    def greet(self) -> str:
        """Say something."""


def _class(module: str, qualified: str) -> type:
    """Make a class that says it is `qualified` in `module`."""
    return type(qualified.rpartition(".")[2], (), {"__module__": module, "__qualname__": qualified})


def _version(bound: Any, *protocols: type) -> SimpleNamespace:
    """The two things an index reads from a version."""
    return SimpleNamespace(spell=bound, implemented_protocols=protocols)


def _index(*versions: SimpleNamespace) -> SpellIndex:
    """An index that these versions joined."""
    index = SpellIndex("first")
    for version in versions:
        index.remember_classes_of(version.spell, version.implemented_protocols)
    return index


def test_a_class_is_answered_and_another_of_its_name_is_not() -> None:
    """The module tells two classes of one name apart."""
    work, garden = _class("work", "Pool"), _class("garden", "Pool")
    index = _index(_version(work))

    assert index._has_served_unless_cleaned(work) is True
    assert index._has_served_unless_cleaned(garden) is False
    assert index._namesakes_unless_cleaned("Pool") == ("work.Pool",)


def test_the_outer_class_tells_two_nested_classes_apart() -> None:
    """`Work.Pool` and `Garden.Pool` of one module are two classes."""
    index = _index(_version(_class("yard", "Work.Pool")))

    assert index._has_served_unless_cleaned(_class("yard", "Garden.Pool")) is False
    assert index._namesakes_unless_cleaned("pool") == ("yard.Work.Pool",)


def test_an_edited_class_of_the_same_module_and_name_is_the_same_class() -> None:
    """A class that is defined again is still met."""
    index = _index(_version(_class("shop", "Till")))

    assert index._has_served_unless_cleaned(_class("shop", "Till")) is True


def test_every_version_that_joined_is_remembered() -> None:
    """A later version doesn't replace what the index answered for before."""
    first, second = _class("work", "Pool"), _class("work_two", "Pool")
    index = _index(_version(first), _version(second))

    assert index._has_served_unless_cleaned(first) and index._has_served_unless_cleaned(second)
    assert index._namesakes_unless_cleaned("Pool") == ("work.Pool", "work_two.Pool")


def test_a_supplied_object_counts_as_its_class() -> None:
    """An object bound as it is answers for the class it was made from."""
    settings = _class("app", "Settings")
    index = _index(_version(settings()))

    assert index._has_served_unless_cleaned(settings) is True


def test_the_protocol_a_version_is_bound_under_is_remembered_beside_its_class() -> None:
    """A lookup by the Protocol and one by the class both find the version."""
    speaker = _class("speakers", "Speaker")
    index = _index(_version(speaker, Greets))

    assert index._has_served_unless_cleaned(Greets) and index._has_served_unless_cleaned(speaker)


@pytest.mark.parametrize("bound", [len, lambda: None, _class("work", "Pool").__init__],
                         ids=["a builtin", "a lambda", "a method"])
def test_a_function_answers_for_no_class(bound: Any) -> None:
    """A function called like a class is not that class."""
    index = _index(_version(bound))

    assert index._has_served_unless_cleaned(type(bound)) is False


def test_a_class_made_in_a_function_is_only_itself_and_is_not_kept_alive() -> None:
    """Two classes of one function stay apart, and the index holds them weakly."""

    def make() -> type:
        class Pool:
            """A made pool."""

        return Pool

    first, second = make(), make()
    index = _index(_version(first))
    assert index._has_served_unless_cleaned(first) is True
    assert index._has_served_unless_cleaned(second) is False

    held = weakref.ref(first)
    del first
    gc.collect()

    assert held() is None
    assert index._namesakes_unless_cleaned("Pool") == ()


class _SignallingLock:
    """The index's lock, which says when somebody is about to take it."""

    def __init__(self, inner: Any) -> None:
        """Wrap `inner`."""
        self.inner = inner
        self.arrived = threading.Event()

    def __enter__(self) -> "_SignallingLock":
        """Say so, then take the lock."""
        self.arrived.set()
        self.inner.acquire()
        return self

    def __exit__(self, *_exc: object) -> None:
        """Release the lock."""
        self.inner.release()


@pytest.mark.parametrize("probe, answer", [("_has_served_unless_cleaned", False), ("_namesakes_unless_cleaned", ())])
def test_a_probe_that_races_a_cleanup_answers_as_for_a_cleaned_index(probe: str, answer: object) -> None:
    """The probe passed its first check, and the index was cleaned before it got the lock."""
    work = _class("work", "Pool")
    index = _index(_version(work))
    inner = index._lock
    signalling = _SignallingLock(inner)
    index._lock = signalling
    got: list = []
    asked = work if probe == "_has_served_unless_cleaned" else "Pool"
    caller = threading.Thread(target=lambda: got.append(getattr(index, probe)(asked)))

    with inner:
        caller.start()
        assert signalling.arrived.wait(timeout=30), "the probe never reached the lock"
        index.cleanup()
    caller.join(timeout=30)

    assert got == [answer]


def test_a_cleaned_index_answers_no_and_refuses_new_versions() -> None:
    """After cleanup a walk over the index finds nothing, and nothing joins it."""
    work = _class("work", "Pool")
    index = _index(_version(work))

    index.cleanup()

    assert index._has_served_unless_cleaned(work) is False
    assert index._namesakes_unless_cleaned("Pool") == ()
    assert index._served_classes_for_record() == []
    with pytest.raises(RuntimeError):
        index.remember_classes_of(work, ())
    with pytest.raises(RuntimeError):
        index._remember_recorded_classes([["work", "Pool", "pool"]])


def test_recorded_classes_are_answered_like_classes_that_joined() -> None:
    """What a record holds is remembered beside what the versions bring, and written back in order."""
    index = _index(_version(_class("work_two", "Pool")))

    index._remember_recorded_classes([["work", "Pool", "pool"], ["work", "Outer.Pool", "pool"]])

    assert index._has_served_unless_cleaned(_class("work", "Pool")) is True
    assert index._served_classes_for_record() == [
        ["work", "Outer.Pool", "pool"], ["work", "Pool", "pool"], ["work_two", "Pool", "pool"]]
