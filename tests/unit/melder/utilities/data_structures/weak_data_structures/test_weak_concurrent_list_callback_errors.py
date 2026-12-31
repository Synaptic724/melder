"""
WeakConcurrentList finishes its own work before a node callback's failure leaves it (0.2.8345, GitHub #209).

Since 0.2.8345 `WeakRefNode.fire_callbacks()` raises its callbacks' errors as one ExceptionGroup instead of swallowing
them. Every WeakConcurrentList method that fires node callbacks completes its removal and cleans each node it took out
before it raises: a method that fires one node raises that node's own group, and one that fires several raises one
ExceptionGroup holding each failing node's group. The hooks are attached through the public `append_with_callback`.

Every removal path also takes its node or nodes out of the list before firing them (0.2.8345, GitHub #209). With
auto_prune on, the list's own collect callback runs on an explicit firing too; while the node was still in the list it
removed and cleaned it there, so the method then removed a second element and every hook met a cleaned node.
"""
from typing import Callable, List, Optional, Tuple

import pytest

from melder.utilities.data_structures.weak_data_structures.weak_concurrent_list import WeakConcurrentList
from melder.utilities.data_structures.weak_data_structures.weak_ref_node import WeakRefNode


class _Element:
    """A weak-referenceable list element, named so a test can tell which hook failed; equality is identity."""

    def __init__(self, label: str) -> None:
        """
        Name the element.

        Args:
            label: The element's name; the hook attached with it reports this name.
        """
        self.label = label


class _HookError(Exception):
    """The error a failing test hook raises; `label` names the element whose hook it was."""

    def __init__(self, label: str) -> None:
        """
        Build the error for the element `label`.

        Args:
            label: The name of the element whose hook failed.
        """
        super().__init__(f"hook of element {label!r} failed")
        self.label = label


class _HookLog:
    """
    Records every hook firing - the element's label, the node the hook was fired with, and the referent the node
    still gave the hook (`try_get()`) - so a test can check that each hook ran once, in order, met its element alive,
    and that every fired node ended up cleaned.
    """

    def __init__(self) -> None:
        """Start with no firings recorded."""
        self.labels: List[str] = []
        self.nodes: List[WeakRefNode[_Element]] = []
        self.referents: List[Optional[_Element]] = []

    def hook(self, label: str, fails: bool) -> Callable[[WeakRefNode[_Element]], None]:
        """
        Build the hook for the element `label`.

        Args:
            label: The element's name, recorded on each firing.
            fails: When True, the hook raises `_HookError(label)` after recording its firing.

        Returns:
            Callable[[WeakRefNode[_Element]], None]: The hook, ready for `append_with_callback`.
        """
        def _hook(node: WeakRefNode[_Element]) -> None:
            """Record this firing, then raise when the hook is a failing one."""
            self.labels.append(label)
            self.nodes.append(node)
            self.referents.append(node.try_get())
            if fails:
                raise _HookError(label)

        return _hook


def _failed_labels(group: BaseExceptionGroup[BaseException]) -> List[str]:
    """
    Read the hook errors out of a raised group, nested groups included, in the order they were raised.

    Args:
        group: The ExceptionGroup a WeakConcurrentList method raised.

    Returns:
        List[str]: The label of each `_HookError` found; any other leaf error fails the calling test.
    """
    labels: List[str] = []
    for error in group.exceptions:
        if isinstance(error, BaseExceptionGroup):
            labels.extend(_failed_labels(error))
        else:
            assert isinstance(error, _HookError)
            labels.append(error.label)
    return labels


def _hooked_list(
        labels: str,
        failing: str,
        auto_prune: bool = False,
) -> Tuple[WeakConcurrentList[_Element], List[_Element], _HookLog]:
    """
    Build a WeakConcurrentList of one element per character of `labels`, each appended with its own hook through
    `append_with_callback`; the hooks of the elements named in `failing` raise `_HookError`.

    Args:
        labels: One character per element, in list order.
        failing: The labels whose hooks raise; empty for none.
        auto_prune: The list's auto_prune setting; off by default.

    Returns:
        Tuple[WeakConcurrentList[_Element], List[_Element], _HookLog]: The list; its elements, which the caller keeps
        alive because the list holds them weakly; and the log of hook firings.
    """
    log = _HookLog()
    elements = [_Element(label) for label in labels]
    weak_list: WeakConcurrentList[_Element] = WeakConcurrentList(auto_prune=auto_prune)
    for element in elements:
        weak_list.append_with_callback(element, log.hook(element.label, element.label in failing))
    return weak_list, elements, log


def test_list_clear_with_failing_hooks_still_empties_the_list_then_raises_them() -> None:
    """
    Two of three hooks raise during clear(): every hook still runs, in list order, every node is cleaned and the list
    is empty and still usable - and only then does clear() raise one ExceptionGroup holding one group per failing node.
    """
    weak_list, elements, log = _hooked_list("abc", failing="ac")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentList\.clear\(\)") as raised:
        weak_list.clear()

    assert _failed_labels(raised.value) == ["a", "c"]
    assert len(raised.value.exceptions) == 2
    assert log.labels == ["a", "b", "c"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_list) == 0
    weak_list.append(elements[1])
    assert weak_list.to_list() == [elements[1]]


def test_list_del_single_index_with_failing_hook_still_removes_the_element() -> None:
    """
    The hook of the element at index 1 raises during `del weak_list[1]`: the element is still removed and its node
    cleaned, and the statement then raises that node's own ExceptionGroup - one node fired, so no outer group.
    """
    weak_list, elements, log = _hooked_list("abc", failing="b")

    with pytest.raises(ExceptionGroup) as raised:
        del weak_list[1]

    assert [type(error) for error in raised.value.exceptions] == [_HookError]
    assert _failed_labels(raised.value) == ["b"]
    assert log.labels == ["b"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_list) == 2
    assert weak_list.to_list() == [elements[0], elements[2]]


def test_list_del_slice_with_failing_hooks_still_removes_every_element_of_the_slice() -> None:
    """
    Two hooks raise during `del weak_list[0:3]`: every hook of the slice still runs, every node in it is cleaned and
    the whole slice is removed - and only then does the statement raise one ExceptionGroup holding one group per
    failing node.
    """
    weak_list, elements, log = _hooked_list("abcd", failing="ab")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentList\.__delitem__\(\)") as raised:
        del weak_list[0:3]

    assert _failed_labels(raised.value) == ["a", "b"]
    assert len(raised.value.exceptions) == 2
    assert log.labels == ["a", "b", "c"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_list) == 1
    assert weak_list.to_list() == [elements[3]]


def test_list_remove_with_failing_hook_still_removes_the_element() -> None:
    """
    The removed element's hook raises during remove(): the element is still removed and its node cleaned, and
    remove() then raises that node's own ExceptionGroup.
    """
    weak_list, elements, log = _hooked_list("abc", failing="b")

    with pytest.raises(ExceptionGroup) as raised:
        weak_list.remove(elements[1])

    assert [type(error) for error in raised.value.exceptions] == [_HookError]
    assert _failed_labels(raised.value) == ["b"]
    assert log.labels == ["b"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_list) == 2
    assert weak_list.to_list() == [elements[0], elements[2]]


def test_list_pop_with_failing_hook_raises_instead_of_returning_and_the_element_is_gone() -> None:
    """
    The popped element's hook raises during pop(1): pop() raises that node's own ExceptionGroup instead of returning
    the element, and the element is gone from the list either way, its node cleaned.
    """
    weak_list, elements, log = _hooked_list("abc", failing="b")

    with pytest.raises(ExceptionGroup) as raised:
        weak_list.pop(1)

    assert [type(error) for error in raised.value.exceptions] == [_HookError]
    assert _failed_labels(raised.value) == ["b"]
    assert log.labels == ["b"]
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_list) == 2
    assert weak_list.to_list() == [elements[0], elements[2]]


def test_list_cleanup_with_failing_hooks_still_tears_the_whole_list_down() -> None:
    """
    Two of three hooks raise during cleanup(): every hook still runs, in list order, every node is cleaned, and the
    list is cleaned with its node list and lock deleted - only then does cleanup() raise one ExceptionGroup holding
    one group per failing node. A second cleanup() is a no-op. The deleted fields are the post-cleanup contract and
    no public surface shows them (every public method refuses a cleaned list), so the test reads them directly.
    """
    weak_list, elements, log = _hooked_list("abc", failing="ab")

    with pytest.raises(ExceptionGroup, match=r"WeakConcurrentList\.cleanup\(\)") as raised:
        weak_list.cleanup()

    assert _failed_labels(raised.value) == ["a", "b"]
    assert len(raised.value.exceptions) == 2
    assert log.labels == ["a", "b", "c"]
    assert all(node.cleaned for node in log.nodes)
    assert weak_list.cleaned is True
    with pytest.raises(AttributeError):
        _ = weak_list._list
    with pytest.raises(AttributeError):
        _ = weak_list._lock
    weak_list.cleanup()


def test_auto_pruning_list_del_single_index_removes_only_that_element() -> None:
    """
    With auto_prune on, `del weak_list[0]` on [a, b, c] used to leave [c]: a's node fired while still in the list,
    the list's own collect callback removed it, and the method then deleted index 0 again, taking b. Now the node
    leaves the list first: [b, c] remain, a's hook ran once and met a alive, and a's node is cleaned.
    """
    weak_list, elements, log = _hooked_list("abc", failing="", auto_prune=True)

    del weak_list[0]

    assert weak_list.to_list() == [elements[1], elements[2]]
    assert log.labels == ["a"]
    assert log.referents == [elements[0]]
    assert all(node.cleaned for node in log.nodes)


def test_auto_pruning_list_remove_removes_only_that_element() -> None:
    """
    With auto_prune on, `remove(a)` on [a, b, c] used to leave [c] (a removed by the collect callback, then b by the
    method). Now a's node leaves the list first: [b, c] remain, a's hook ran once and met a alive, and a's node is
    cleaned.
    """
    weak_list, elements, log = _hooked_list("abc", failing="", auto_prune=True)

    weak_list.remove(elements[0])

    assert weak_list.to_list() == [elements[1], elements[2]]
    assert log.labels == ["a"]
    assert log.referents == [elements[0]]
    assert all(node.cleaned for node in log.nodes)


def test_auto_pruning_list_del_slice_removes_only_the_slice() -> None:
    """
    With auto_prune on, `del weak_list[0:2]` on [a .. f] used to leave [e, f] (a and b removed by the collect callback,
    then c and d by the slice delete). Now the slice's nodes leave the list first: [c, d, e, f] remain, a's and b's
    hooks ran once each and met their elements alive, and both nodes are cleaned.
    """
    weak_list, elements, log = _hooked_list("abcdef", failing="", auto_prune=True)

    del weak_list[0:2]

    assert weak_list.to_list() == elements[2:]
    assert log.labels == ["a", "b"]
    assert log.referents == elements[:2]
    assert all(node.cleaned for node in log.nodes)


def test_auto_pruning_list_clear_fires_every_hook_on_a_live_node_and_cleans_every_node() -> None:
    """
    With auto_prune on, clear() used to walk the live list while the collect callback removed each fired node, so it
    fired only every other node's hook, each on a node already cleaned, and dropped the rest uncleaned. Now the nodes
    leave the list first: all four hooks run, in list order, each meets its element alive, and all four nodes are
    cleaned.
    """
    weak_list, elements, log = _hooked_list("abcd", failing="", auto_prune=True)

    weak_list.clear()

    assert log.labels == ["a", "b", "c", "d"]
    assert log.referents == elements
    assert len(log.nodes) == 4
    assert all(node.cleaned for node in log.nodes)
    assert len(weak_list) == 0


class _Key:
    """The value a test removes by equality: it carries only the key the element matches on."""

    def __init__(self, key: str) -> None:
        """
        Hold the key.

        Args:
            key: The key the element to remove carries.
        """
        self.key = key


class _FreedByItsMatch:
    """
    A list element whose equality test drops the last strong reference anyone else holds to it, so the moment a
    match against it ends, nothing but the matcher's temporary reference keeps it alive.
    """

    def __init__(self, key: str, holder: List["_FreedByItsMatch"]) -> None:
        """
        Name the element and remember the one list that holds it strongly.

        Args:
            key: The key a `_Key` must carry to equal this element.
            holder: The list holding this element's only strong reference; the equality test empties it.
        """
        self.key = key
        self._holder = holder

    def __eq__(self, other: object) -> bool:
        """
        Drop the holder's reference, then compare by key.

        Args:
            other: The value being looked for.

        Returns:
            bool: True when `other` is a `_Key` carrying this element's key.
        """
        self._holder.clear()
        return isinstance(other, _Key) and other.key == self.key

    __hash__ = object.__hash__


def test_auto_pruning_list_remove_of_an_element_freed_by_its_match_keeps_its_neighbour() -> None:
    """
    remove() matches an element whose comparison drops its last strong reference, so it is freed as soon as the match
    ends and an auto-pruning list's collect callback prunes it on this thread, mid-remove. remove() still takes out
    exactly that element and leaves its neighbour: until 0.2.8345 it deleted by the index it matched at, which the
    prune had shifted onto the neighbour, so the neighbour was removed as well.
    """
    holder: List[_FreedByItsMatch] = []
    holder.append(_FreedByItsMatch("x", holder))
    neighbour = _Element("y")
    weak_list: WeakConcurrentList[object] = WeakConcurrentList(auto_prune=True)
    weak_list.append(holder[0])
    weak_list.append(neighbour)

    weak_list.remove(_Key("x"))

    assert weak_list.to_list() == [neighbour]
