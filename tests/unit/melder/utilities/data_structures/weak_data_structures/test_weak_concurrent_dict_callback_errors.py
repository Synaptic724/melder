"""
WeakConcurrentDict and its node callbacks (0.2.8345, GitHub #209).

- A node callback's failure no longer disappears: `WeakRefNode` runs every callback and raises their errors as one
  ExceptionGroup, and each dict method that fires nodes finishes its own work - entries removed or stored, nodes
  cleaned, its teardown done - before it raises. One node fired raises that node's group; several raise one group
  holding each failing node's group.
- A prune finds its entry with one lookup: a node's collect callback carries its key, so neither `clear()` nor the
  GC path reads the whole map to find the entry, as `_on_node_collected` did by scanning a copy of it.

The dict has no public way to add a callback to a node, so these tests reach a node through `_dict`, as the RiftSpace
workstation does to attach its own hook.
"""
from typing import Callable, Dict, ItemsView, List

import pytest

from melder.utilities.data_structures.weak_data_structures.weak_concurrent_dict import WeakConcurrentDict
from melder.utilities.data_structures.weak_data_structures.weak_ref_node import WeakRefNode


class _Value:
    """A weak-referenceable value."""

    def __init__(self, name: str) -> None:
        """Name the value, for the assertions."""
        self.name = name


def _failing_hook(node: WeakRefNode[_Value]) -> None:
    """A node callback that always fails."""
    raise ValueError("hook failed")


def _attach(weak_dict: WeakConcurrentDict[str, _Value], key: str, hook: Callable[[WeakRefNode[_Value]], None]) -> None:
    """Add `hook` to the node stored under `key`, through the dict's internals."""
    weak_dict._dict[key].add_callback(hook)


class _CountingMap(Dict[str, WeakRefNode[_Value]]):
    """A node map that counts the whole-map `items()` reads made of it."""

    def __init__(self, source: Dict[str, WeakRefNode[_Value]]) -> None:
        """Copy `source`'s entries and start the count at zero."""
        super().__init__(source)
        self.items_reads = 0

    def items(self) -> ItemsView[str, WeakRefNode[_Value]]:
        """Count the read, then return the entries."""
        self.items_reads += 1
        return super().items()


def _nested_errors(raised: BaseExceptionGroup[BaseException]) -> List[type]:
    """The leaf error types of a group whose members are the failing nodes' groups."""
    leaves: List[type] = []
    for member in raised.exceptions:
        assert isinstance(member, ExceptionGroup)
        leaves.extend(type(error) for error in member.exceptions)
    return leaves


def test_setitem_stores_the_new_value_then_raises_the_replaced_nodes_callback_failure() -> None:
    """Replacing a value whose node has a failing hook stores the new value, then raises that node's group."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    old, new = _Value("old"), _Value("new")
    weak_dict["key"] = old
    _attach(weak_dict, "key", _failing_hook)

    with pytest.raises(ExceptionGroup) as raised:
        weak_dict["key"] = new

    assert [type(error) for error in raised.value.exceptions] == [ValueError]
    assert weak_dict["key"] is new


def test_delitem_removes_the_entry_then_raises_its_callback_failure() -> None:
    """Deleting a key whose node has a failing hook removes the key, then raises the node's group."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    value = _Value("value")
    weak_dict["key"] = value
    _attach(weak_dict, "key", _failing_hook)

    with pytest.raises(ExceptionGroup):
        del weak_dict["key"]

    assert "key" not in weak_dict


def test_pop_removes_the_entry_then_raises_instead_of_returning() -> None:
    """pop() of a key whose node has a failing hook removes the key and raises instead of returning the value."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    value = _Value("value")
    weak_dict["key"] = value
    _attach(weak_dict, "key", _failing_hook)

    with pytest.raises(ExceptionGroup):
        weak_dict.pop("key")

    assert "key" not in weak_dict


def test_popitem_removes_its_entry_then_raises() -> None:
    """popitem() whose node has a failing hook removes the entry and raises instead of returning the pair."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    value = _Value("value")
    weak_dict["key"] = value
    _attach(weak_dict, "key", _failing_hook)

    with pytest.raises(ExceptionGroup):
        weak_dict.popitem()

    assert len(weak_dict) == 0


def test_clear_empties_the_dict_and_runs_every_hook_before_raising() -> None:
    """
    clear() of an auto-pruning dict with two failing hooks and one that records still runs the recording hook,
    empties the dict, and raises one group holding each failing node's group.
    """
    ran: List[str] = []
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict(auto_prune=True)
    first, second, third = _Value("first"), _Value("second"), _Value("third")
    weak_dict["first"], weak_dict["second"], weak_dict["third"] = first, second, third
    _attach(weak_dict, "first", _failing_hook)
    _attach(weak_dict, "second", lambda node: ran.append("second"))
    _attach(weak_dict, "third", _failing_hook)

    with pytest.raises(ExceptionGroup) as raised:
        weak_dict.clear()

    assert _nested_errors(raised.value) == [ValueError, ValueError]
    assert ran == ["second"]
    assert len(weak_dict) == 0


def test_update_stores_every_value_then_raises() -> None:
    """
    update() with a mapping and keyword pairs, replacing two keys whose nodes have failing hooks, stores every new
    value and then raises one group holding both nodes' groups.
    """
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    old_a, old_b, new_a, new_b = _Value("old_a"), _Value("old_b"), _Value("new_a"), _Value("new_b")
    weak_dict["a"], weak_dict["b"] = old_a, old_b
    _attach(weak_dict, "a", _failing_hook)
    _attach(weak_dict, "b", _failing_hook)

    with pytest.raises(ExceptionGroup) as raised:
        weak_dict.update({"a": new_a}, b=new_b)

    assert _nested_errors(raised.value) == [ValueError, ValueError]
    assert weak_dict["a"] is new_a
    assert weak_dict["b"] is new_b


def test_batch_update_rebuilds_every_entry_then_raises() -> None:
    """batch_update() whose old node has a failing hook rebuilds every entry from the snapshot, then raises."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    kept, added = _Value("kept"), _Value("added")
    weak_dict["kept"] = kept
    _attach(weak_dict, "kept", _failing_hook)

    with pytest.raises(ExceptionGroup) as raised:
        weak_dict.batch_update(lambda snapshot: snapshot.update(added=added))

    assert _nested_errors(raised.value) == [ValueError]
    assert weak_dict["kept"] is kept
    assert weak_dict["added"] is added


def test_cleanup_finishes_the_teardown_then_raises() -> None:
    """cleanup() whose node has a failing hook cleans the dict completely, then raises."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict()
    value = _Value("value")
    weak_dict["key"] = value
    _attach(weak_dict, "key", _failing_hook)

    with pytest.raises(ExceptionGroup) as raised:
        weak_dict.cleanup()

    assert _nested_errors(raised.value) == [ValueError]
    assert weak_dict.cleaned is True
    with pytest.raises(RuntimeError):
        weak_dict.check_cleaned()


def test_clear_prunes_each_entry_without_reading_the_whole_map() -> None:
    """clear() of an auto-pruning dict of twenty live values makes no whole-map read to find each node's entry."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict(auto_prune=True)
    values = [_Value(str(index)) for index in range(20)]
    for value in values:
        weak_dict[value.name] = value
    counting = _CountingMap(weak_dict._dict)
    weak_dict._dict = counting

    weak_dict.clear()

    assert counting.items_reads == 0
    assert dict.__len__(counting) == 0


def test_a_collected_value_is_pruned_without_reading_the_whole_map() -> None:
    """A value collected on the GC path leaves an auto-pruning dict with no whole-map read."""
    weak_dict: WeakConcurrentDict[str, _Value] = WeakConcurrentDict(auto_prune=True)
    values = [_Value(str(index)) for index in range(20)]
    for value in values:
        weak_dict[value.name] = value
    counting = _CountingMap(weak_dict._dict)
    weak_dict._dict = counting

    # The list held the only strong reference, so the value is freed and its node's callback runs at once.
    del values[5]

    assert counting.items_reads == 0
    assert "5" not in counting
    assert dict.__len__(counting) == 19
