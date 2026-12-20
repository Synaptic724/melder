"""
WeakConcurrentSet finishes its own work before a node callback's failure leaves it (0.2.8345, GitHub #209).

Since 0.2.8345 `WeakRefNode.fire_callbacks()` raises its callbacks' errors as one ExceptionGroup instead of swallowing
them. Every WeakConcurrentSet method that fires node callbacks completes its removal, rebuild or teardown and cleans
each node it took out before it raises: a method that fires one node raises that node's own group, and one that fires
several raises one ExceptionGroup holding each failing node's group.

WeakConcurrentSet has no public way to attach a per-node callback, so these tests reach the nodes through the set's
internal node collection (`_set`) and attach each hook with the public `WeakRefNode.add_callback`. A set's iteration
order is arbitrary, so the tests compare the hooks that ran, and the errors raised, as sorted lists.

Every removal path also takes its node or nodes out of the set before firing them (0.2.8345, GitHub #209). With
auto_prune on, the set's own collect callback runs on an explicit firing too; while the node was still in the set it
discarded and cleaned it there, so clear() and batch_update() raised "Set changed size during iteration" and every
hook met a cleaned node.
"""
import gc
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import pytest

from melder.utilities.custom_exceptions.dead_reference_error import DeadReferenceError
from melder.utilities.data_structures.weak_data_structures.weak_concurrent_set import WeakConcurrentSet
from melder.utilities.data_structures.weak_data_structures.weak_ref_node import WeakRefNode


class _Member:
    """A weak-referenceable, hashable set member, named so a test can tell which hook failed; equality is identity."""

    def __init__(self, label: str) -> None:
        """
        Name the member.

        Args:
            label: The member's name; the hook attached to its node reports this name.
        """
        self.label = label


class _HookError(Exception):
    """The error a failing test hook raises; `label` names the member whose hook it was."""

    def __init__(self, label: str) -> None:
        """
        Build the error for the member `label`.

        Args:
            label: The name of the member whose hook failed.
        """
        super().__init__(f"hook of member {label!r} failed")
        self.label = label


class _NotWeakReferenceable:
    """A value with no `__weakref__` slot: building a WeakRefNode for it raises TypeError."""

    __slots__ = ()


class _HookLog:
    """
    Records every hook firing - the member's label, the node the hook was fired with, and the referent the node still
    gave the hook (`try_get()`) - so a test can check that each hook ran once, met its member alive, and that every
    fired node ended up cleaned.
    """

    def __init__(self) -> None:
        """Start with no firings recorded."""
        self.labels: List[str] = []
        self.nodes: List[WeakRefNode[_Member]] = []
        self.referents: List[Optional[_Member]] = []

    def hook(self, label: str, fails: bool) -> Callable[[WeakRefNode[_Member]], None]:
        """
        Build the hook for the member `label`.

        Args:
            label: The member's name, recorded on each firing.
            fails: When True, the hook raises `_HookError(label)` after recording its firing.

        Returns:
            Callable[[WeakRefNode[_Member]], None]: The hook, ready for `WeakRefNode.add_callback`.
        """
        def _hook(node: WeakRefNode[_Member]) -> None:
            """Record this firing, then raise when the hook is a failing one."""
            self.labels.append(label)
            self.nodes.append(node)
            self.referents.append(node.try_get())
            if fails:
                raise _HookError(label)

        return _hook


def _failed_labels(group: BaseExceptionGroup[BaseException]) -> List[str]:
    """
    Read the hook errors out of a raised group, nested groups included, sorted by label.

    Args:
        group: The ExceptionGroup a WeakConcurrentSet method raised.

    Returns:
        List[str]: The sorted label of each `_HookError` found; any other leaf error fails the calling test.
    """
    labels: List[str] = []
    for error in group.exceptions:
        if isinstance(error, BaseExceptionGroup):
            labels.extend(_failed_labels(error))
        else:
            assert isinstance(error, _HookError)
            labels.append(error.label)
    return sorted(labels)


def _hooked_set(
        labels: str,
        failing: str,
        auto_prune: bool = False,
) -> Tuple[WeakConcurrentSet[_Member], Dict[str, _Member], _HookLog]:
    """
    Build a WeakConcurrentSet of one member per character of `labels` and attach one hook to each member's node; the
    hooks of the members named in `failing` raise `_HookError`.

    The set offers no public way to attach a node callback, so this walks the set's internal node collection (`_set`)
    and calls the public `WeakRefNode.add_callback` on each node.

    Args:
        labels: One character per member.
        failing: The labels whose hooks raise; empty for none.
        auto_prune: The set's auto_prune setting; off by default.

    Returns:
        Tuple[WeakConcurrentSet[_Member], Dict[str, _Member], _HookLog]: The set; its members by label, which the caller
        keeps alive because the set holds them weakly; and the log of hook firings.
    """
    log = _HookLog()
    members = {label: _Member(label) for label in labels}
    weak_set: WeakConcurrentSet[_Member] = WeakConcurrentSet(members.values(), auto_prune=auto_prune)
    for node in weak_set._set:
        label = node.get().label
        node.add_callback(log.hook(label, label in failing))
    return weak_set, members, log


def test_set_clear_with_failing_hooks_still_empties_the_set_then_raises_them() -> None:
    """
    Two of three hooks raise during clear(): every hook still runs, every node is cleaned and the set is empty and
    still usable - and only then does clear() raise one ExceptionGroup holding one group per failing node.
    """
    weak_set, members, log = _hooked_set("abc", failing="ab")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentSet\.clear\(\)") as raised:
        weak_set.clear()

    assert _failed_labels(raised.value) == ["a", "b"]
    assert len(raised.value.exceptions) == 2
    assert sorted(log.labels) == ["a", "b", "c"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_set) == 0
    weak_set.add(members["c"])
    assert weak_set.to_set() == {members["c"]}


def test_set_remove_with_failing_hook_still_removes_the_member() -> None:
    """
    The removed member's hook raises during remove(): the member is still removed and its node cleaned, and remove()
    then raises that node's own ExceptionGroup - one node fired, so no outer group.
    """
    weak_set, members, log = _hooked_set("ab", failing="a")

    with pytest.raises(ExceptionGroup) as raised:
        weak_set.remove(members["a"])

    assert [type(error) for error in raised.value.exceptions] == [_HookError]
    assert _failed_labels(raised.value) == ["a"]
    assert log.labels == ["a"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_set) == 1
    assert weak_set.to_set() == {members["b"]}


def test_set_discard_with_failing_hook_still_removes_the_member() -> None:
    """
    The discarded member's hook raises during discard(): the member is still removed and its node cleaned, and
    discard() then raises that node's own ExceptionGroup.
    """
    weak_set, members, log = _hooked_set("ab", failing="b")

    with pytest.raises(ExceptionGroup) as raised:
        weak_set.discard(members["b"])

    assert [type(error) for error in raised.value.exceptions] == [_HookError]
    assert _failed_labels(raised.value) == ["b"]
    assert log.labels == ["b"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_set) == 1
    assert weak_set.to_set() == {members["a"]}


def test_set_pop_with_failing_hook_raises_instead_of_returning_and_the_member_is_gone() -> None:
    """
    The popped member's hook raises during pop(): pop() raises that node's own ExceptionGroup instead of returning
    the member, and the member is gone from the set either way, its node cleaned. The set holds one member, so pop()
    has exactly one node to take.
    """
    weak_set, members, log = _hooked_set("a", failing="a")

    with pytest.raises(ExceptionGroup) as raised:
        weak_set.pop()

    assert [type(error) for error in raised.value.exceptions] == [_HookError]
    assert _failed_labels(raised.value) == ["a"]
    assert log.labels == ["a"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_set) == 0


def test_set_pop_of_a_collected_member_cleans_the_node_it_took_out() -> None:
    """
    pop() takes a node whose referent was already collected: it raises DeadReferenceError as before, and the node it
    took out of the set is cleaned rather than left to the garbage collector. The node is reached through the set's
    internal node collection (`_set`); no public surface exposes it.
    """
    member = _Member("a")
    weak_set: WeakConcurrentSet[_Member] = WeakConcurrentSet([member])
    node = next(iter(weak_set._set))

    # The last strong reference goes, so the member is freed; collect in case anything still holds it.
    del member
    gc.collect()
    assert node.dead is True

    with pytest.raises(DeadReferenceError):
        weak_set.pop()

    assert node.cleaned is True
    assert len(weak_set) == 0


def test_set_batch_update_with_failing_hooks_still_rebuilds_the_set_then_raises_them() -> None:
    """
    Two of three old nodes' hooks raise while batch_update() tears the old nodes down: every hook still runs, every
    old node is cleaned and the set is rebuilt from the mutated values - and only then does batch_update() raise one
    ExceptionGroup holding one group per failing node.
    """
    weak_set, members, log = _hooked_set("abc", failing="ab")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentSet\.batch_update\(\)") as raised:
        weak_set.batch_update(lambda values: values.discard(members["b"]))

    assert _failed_labels(raised.value) == ["a", "b"]
    assert len(raised.value.exceptions) == 2
    assert sorted(log.labels) == ["a", "b", "c"]
    assert all(node.cleaned for node in log.nodes)
    assert weak_set.to_set() == {members["a"], members["c"]}


def test_set_cleanup_with_failing_hooks_still_tears_the_whole_set_down() -> None:
    """
    Two of three hooks raise during cleanup(): every hook still runs, every node is cleaned, and the set is cleaned
    with its node collection and lock deleted - only then does cleanup() raise one ExceptionGroup holding one group
    per failing node. A second cleanup() is a no-op. The deleted fields are the post-cleanup contract and no public
    surface shows them (every public method refuses a cleaned set), so the test reads them directly.
    """
    weak_set, members, log = _hooked_set("abc", failing="bc")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentSet\.cleanup\(\)") as raised:
        weak_set.cleanup()

    assert _failed_labels(raised.value) == ["b", "c"]
    assert len(raised.value.exceptions) == 2
    assert sorted(log.labels) == ["a", "b", "c"]
    assert all(node.cleaned for node in log.nodes)
    assert weak_set.cleaned is True
    with pytest.raises(AttributeError):
        _ = weak_set._set
    with pytest.raises(AttributeError):
        _ = weak_set._lock
    weak_set.cleanup()


def _add_a_value_that_cannot_be_weakly_referenced(values: Set[Any]) -> None:
    """
    batch_update()'s mutator for the double fault: leaves in the snapshot a value the rebuild cannot weakly reference.

    Args:
        values: The strong snapshot batch_update() hands over; mutated in place.
    """
    values.add(_NotWeakReferenceable())


def test_auto_pruning_set_clear_completes_and_every_hook_meets_its_live_member() -> None:
    """
    With auto_prune on, clear() used to walk the live set while the set's own collect callback discarded each fired
    node, and raised "Set changed size during iteration". Now the nodes leave the set first: clear() completes, each
    hook runs once and meets its member alive, and every node is cleaned.
    """
    weak_set, members, log = _hooked_set("abc", failing="", auto_prune=True)

    weak_set.clear()

    assert sorted(log.labels) == ["a", "b", "c"]
    assert all(referent is members[label] for label, referent in zip(log.labels, log.referents))
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_set) == 0


def test_auto_pruning_set_batch_update_completes_and_every_old_hook_meets_its_live_member() -> None:
    """
    With auto_prune on, batch_update() used to raise "Set changed size during iteration" while tearing the old nodes
    down. Now the old nodes leave the set first: batch_update() completes, each old node's hook runs once and meets
    its member alive, every old node is cleaned, and the set is rebuilt from the mutated values.
    """
    weak_set, members, log = _hooked_set("abc", failing="", auto_prune=True)

    weak_set.batch_update(lambda values: values.discard(members["b"]))

    assert sorted(log.labels) == ["a", "b", "c"]
    assert all(referent is members[label] for label, referent in zip(log.labels, log.referents))
    assert all(node.cleaned for node in log.nodes)
    assert weak_set.to_set() == {members["a"], members["c"]}


def test_auto_pruning_set_remove_takes_out_exactly_one_member_and_its_hook_meets_it_alive() -> None:
    """
    With auto_prune on, remove() fired the node while it was still in the set, so the set's own collect callback
    cleaned it before the hook ran and the hook met a cleaned node. Now the node leaves the set first: exactly that
    member is removed, its hook runs once and meets it alive, and its node is cleaned.
    """
    weak_set, members, log = _hooked_set("abc", failing="", auto_prune=True)

    weak_set.remove(members["a"])

    assert weak_set.to_set() == {members["b"], members["c"]}
    assert log.labels == ["a"]
    assert log.referents == [members["a"]]
    assert all(node.cleaned for node in log.nodes)


def test_auto_pruning_set_discard_takes_out_exactly_one_member_and_its_hook_meets_it_alive() -> None:
    """
    As for remove(): with auto_prune on, discard() takes the node out of the set before firing it, so exactly that
    member is removed, its hook runs once and meets it alive, and its node is cleaned.
    """
    weak_set, members, log = _hooked_set("abc", failing="", auto_prune=True)

    weak_set.discard(members["b"])

    assert weak_set.to_set() == {members["a"], members["c"]}
    assert log.labels == ["b"]
    assert log.referents == [members["b"]]
    assert all(node.cleaned for node in log.nodes)


def test_set_batch_update_double_fault_raises_one_group_holding_the_hook_failure_and_the_rebuild_error() -> None:
    """
    An old node's hook raises during batch_update(), and the rebuild then fails on a value that cannot be weakly
    referenced. Neither error is dropped: batch_update() raises one ExceptionGroup holding the node's group and then
    the rebuild's TypeError. The hook still ran and the old node is cleaned.
    """
    weak_set, members, log = _hooked_set("a", failing="a")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentSet\.batch_update\(\) failed after callbacks") as raised:
        weak_set.batch_update(_add_a_value_that_cannot_be_weakly_referenced)

    assert len(raised.value.exceptions) == 2
    node_group, rebuild_error = raised.value.exceptions
    assert isinstance(node_group, ExceptionGroup)
    assert _failed_labels(node_group) == ["a"]
    assert isinstance(rebuild_error, TypeError)
    assert log.labels == ["a"]
    assert all(node.cleaned for node in log.nodes)
