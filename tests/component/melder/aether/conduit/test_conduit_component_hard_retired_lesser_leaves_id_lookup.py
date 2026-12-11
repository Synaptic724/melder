"""
Component tests: a lesser torn down for good leaves its parent's registry (0.2.8319; GitHub #354, patch
elastic_retention_and_small_fixes_2026_12_06).

A lesser ends two ways. A pool return (`cleanup()`) detaches it from its parent's lesser registry
(`ConduitWard._detach_for_pool`). A hard teardown (`permanent_cleanup()`) cleans its own ward, which now takes the
conduit out of the parent's registry too (`ConduitWard.cleanup()`). Through 0.2.8318 the hard teardown deleted only
its own parent pointer: the live parent kept the cleaned lesser, and `Aether.get_conduit_by_id` - whose contract
says a cleaned scope leaves its registry - handed it back (`_cleaned` True), in automatic and dynamic frames alike.

`Conduit.cleanup_lesser_conduits()` walks the parent's registry while each child is cleaned; since a cleaned child
now removes itself, that walk takes a snapshot first.

The parent ward's `_lesser_conduits` read below is the registry under test: a dead child left in it has no other
observable effect than the id lookup.
"""

from typing import Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook

from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    apply_dynamic_defaults_for_spellbook_configuration,
)


@pytest.fixture(autouse=True)
def reset_aether_singleton_for_hard_retired_lesser() -> Iterator[None]:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.
    Returns:
        Iterator[None]: Control returns to the test between the two resets.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _conjured_root(frame: str, dynamic: bool) -> Conduit:
    """
    Purpose:
        Conjure an empty Book of `frame` in the dynamic or the automatic posture, with one phase worker.
    Args:
        frame (str): The aetheric frame the Book belongs to.
        dynamic (bool): True for the dynamic posture, False for the automatic one.
    Returns:
        Conduit: The Book's root conduit.
    """
    configuration = SpellbookConfiguration(frame)
    if dynamic:
        apply_dynamic_defaults_for_spellbook_configuration(configuration)
    else:
        apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    book = Spellbook(aetheric_frame=frame, configuration=configuration)
    return book.conjure(name=f"{frame}_root", dynamic=dynamic)


def _not_found(conduit_id: str, frame: str) -> bool:
    """
    Purpose:
        Whether `Aether.get_conduit_by_id` refuses `conduit_id` in `frame` with its not-found ValueError.
    Args:
        conduit_id (str): The id to look up.
        frame (str): The frame to search.
    Returns:
        bool: True when the lookup raised the not-found error naming the id; False when it returned a conduit.
    """
    try:
        Aether().get_conduit_by_id(conduit_id, frame)
    except ValueError as error:
        return conduit_id in str(error)
    return False


@pytest.mark.parametrize("dynamic", [False, True], ids=["automatic", "dynamic"])
def test_hard_retired_lesser_is_no_longer_found_by_id_while_its_sibling_is(dynamic: bool) -> None:
    """
    Purpose:
        Regression for #354: after `permanent_cleanup()` the lesser is gone from its root's registry and from the id
        lookup, while a sibling stays attached and found and the root is untouched.
    """
    frame = "hard_retire_dyn" if dynamic else "hard_retire_auto"
    root = _conjured_root(frame, dynamic)
    try:
        sibling = root.create_lesser_conduit()
        retired = root.create_lesser_conduit()
        retired_id = retired.id
        assert Aether().get_conduit_by_id(retired_id, frame) is retired

        retired.permanent_cleanup()

        assert retired.cleaned
        assert _not_found(retired_id, frame)
        assert retired_id not in root._conduit_ward._lesser_conduits
        assert Aether().get_conduit_by_id(sibling.id, frame) is sibling
        assert Aether().get_conduit_by_id(root.id, frame) is root
    finally:
        root.cleanup()


@pytest.mark.parametrize("dynamic", [False, True], ids=["automatic", "dynamic"])
def test_pool_returned_lesser_is_not_found_by_id(dynamic: bool) -> None:
    """
    Purpose:
        The control the hard teardown now matches: a lesser returned to its pool with `cleanup()` was always detached
        from its root and not found by id.
    """
    frame = "pool_return_dyn" if dynamic else "pool_return_auto"
    root = _conjured_root(frame, dynamic)
    try:
        returned = root.create_lesser_conduit()
        returned_id = returned.id
        returned.cleanup()
        assert _not_found(returned_id, frame)
        assert returned_id not in root._conduit_ward._lesser_conduits
    finally:
        root.cleanup()


def test_hard_retired_grandchild_leaves_its_lesser_parent() -> None:
    """
    Purpose:
        The detach is the parent's registry whatever the parent is: a lesser created by a lesser and torn down for
        good leaves that lesser's registry, and the lesser itself stays attached and found.
    """
    frame = "hard_retire_nested"
    root = _conjured_root(frame, dynamic=True)
    try:
        parent = root.create_lesser_conduit()
        grandchild = parent.create_lesser_conduit()
        grandchild_id = grandchild.id
        assert Aether().get_conduit_by_id(grandchild_id, frame) is grandchild

        grandchild.permanent_cleanup()

        assert _not_found(grandchild_id, frame)
        assert grandchild_id not in parent._conduit_ward._lesser_conduits
        assert Aether().get_conduit_by_id(parent.id, frame) is parent
        assert parent.id in root._conduit_ward._lesser_conduits
    finally:
        root.cleanup()


def test_hard_retiring_every_lesser_leaves_the_root_registry_empty() -> None:
    """
    Purpose:
        Retiring lessers one after another keeps no dead shell in the live root (through 0.2.8318 each one stayed
        until the root's own teardown).
    """
    frame = "hard_retire_many"
    root = _conjured_root(frame, dynamic=True)
    try:
        ids: List[str] = []
        for _ in range(5):
            lesser = root.create_lesser_conduit()
            ids.append(lesser.id)
            lesser.permanent_cleanup()
        assert root._conduit_ward._lesser_conduits == {}
        assert all(_not_found(conduit_id, frame) for conduit_id in ids)
    finally:
        root.cleanup()


def test_cleanup_lesser_conduits_cleans_every_child_while_each_detaches_itself() -> None:
    """
    Purpose:
        `Conduit.cleanup_lesser_conduits()` tears every attached child down for good. Each child now removes itself
        from the registry the call walks, so the walk runs over a snapshot and finishes every child.
    """
    frame = "cleanup_lesser_conduits"
    root = _conjured_root(frame, dynamic=True)
    try:
        children = [root.create_lesser_conduit() for _ in range(4)]
        # A cleaned conduit refuses its `id` property, so the ids are read while the children live.
        child_ids = [child.id for child in children]

        root.cleanup_lesser_conduits()

        assert all(child.cleaned for child in children)
        assert root._conduit_ward._lesser_conduits == {}
        assert all(_not_found(conduit_id, frame) for conduit_id in child_ids)
    finally:
        root.cleanup()


def test_root_teardown_still_cleans_every_attached_lesser() -> None:
    """
    Purpose:
        A root's teardown cleans its attached lessers through its ward while each child, cleaned, detaches itself
        from that ward: every child ends cleaned and the teardown raises nothing.
    """
    frame = "root_teardown_children"
    root = _conjured_root(frame, dynamic=True)
    first = root.create_lesser_conduit()
    second = root.create_lesser_conduit()
    nested = second.create_lesser_conduit()

    root.cleanup()

    assert root.cleaned
    assert first.cleaned and second.cleaned and nested.cleaned
