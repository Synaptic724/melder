import threading
from types import TracebackType
from typing import Any, Callable, Optional, List, TypeVar, Generic, cast, ClassVar, Union
from collections.abc import Iterable, Iterator
from functools import reduce as _reduce



# Melder Imports
from melder.utilities.custom_exceptions.dead_reference_error import DeadReferenceError
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.data_structures.weak_data_structures.weak_ref_node import WeakRefNode
from melder.utilities.helpers.ulid_factory import new_ulid


_T = TypeVar("_T")


class WeakConcurrentList(Generic[_T], Cleanable):
    """
    WeakConcurrentList
    ==================

    A thread-safe list-like container that stores **weak references** to objects
    instead of strong references. This allows items to be garbage-collected without
    the list's explicit involvement, making it suitable for object tracking and resource management.

    Key Properties:
    * **Weak References:** Internally stores `WeakRefNode[_T]` instances.
    * **Dereferencing:** Accessors (like `__getitem__` and iteration) dereference the node, returning the live object.
    * **Dead Entries:** Accessing a dead entry (where the referent was collected) raises `DeadReferenceError`.
    * **Pruning:** Supports optional automatic pruning of dead entries via GC callbacks (`auto_prune`).
    * **Concurrency:** Synchronized via `threading.RLock` or `AgenticRLock`.

    Weak Semantics and Callbacks:
    * **GC Path:** When a referenced object is collected, the weakref callback fires, marks the node dead, and invokes the list's `_on_node_collected` method.
    * **Per-Node Callbacks:** Can be attached (e.g., via `append_with_callback`) and are fired both on GC and during explicit removal/cleanup.

    INDICES ARE NOT STABLE - the property that makes this unlike a list:
        Entries disappear on collection, not on your call. With `auto_prune` on,
        a prune can shift every index after the removed one, and it can happen
        between two of your statements because collection is not scheduled by
        you. So `for i in range(len(lst))` then `lst[i]` is unsound, and an
        index held across any suspension point may address a different element
        or raise `DeadReferenceError`.

        Iterate directly rather than by index, and treat `len()` as advisory
        unless you just pruned.

    Responsibilities:
        - Hold elements weakly in insertion order.
        - Dereference on access, raising rather than yielding a dead entry.
        - Optionally prune collected entries automatically.
        - Fire per-node callbacks on GC and on explicit removal.

    Owned State:
        - The ordered `WeakRefNode` sequence, the lock, the auto-prune flag, and
          an id. The NODES are owned; their referents explicitly are not.

    Threading:
        - Synchronized by a per-instance `RLock`.
        - GC callbacks arrive on the collecting thread, so pruning from that
          path is best-effort rather than synchronous with any reader.

    Lifecycle / Cleanup:
        - Fires node callbacks before cleaning nodes, so registered handlers
          still run at teardown instead of being dropped.

    Callback Errors:
        - A method that fires node callbacks - `__delitem__`, `remove`, `pop`,
          `clear`, `cleanup` - finishes its own work first (the removal or
          teardown done, every node it took out cleaned), then raises the
          callbacks' failures as an `ExceptionGroup` (since 0.2.8345, GitHub
          #209; until then the node swallowed each error).
        - Every removal path - `__delitem__`, `remove`, `pop`, `clear` - takes
          its node or nodes out of the list before firing them (since
          0.2.8345), so a hook no longer finds its element in the list, and
          with `auto_prune` on the list's own collect callback, which also runs
          on an explicit firing, finds nothing to remove: no element is removed
          twice, and every hook meets its node uncleaned. `cleanup` instead
          marks the list cleaned before its walk.
        - On the GC path no caller exists, so Python reports a failure through
          `sys.unraisablehook`.

    Registration:
        Exported for direct construction and use (owner ruling 2026-07-19).

    Subsystem Context:
        The ordered member of the weak-container trio beside
        `WeakConcurrentDict` (mapping) and `WeakConcurrentSet` (membership), all
        three built on `WeakRefNode`. Order is the only thing it adds - and the
        only thing collection can disturb, which is why index stability is its
        distinguishing caveat rather than a shared one.

    System Context:
        Substrate-level, outside the DGR boot order. Fits the "track these
        without owning them" shape - observers, registries, and pools that must
        not be the reason their contents stay alive.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Ordered container holding elements WEAKLY - it never keeps its contents
        alive. Indices are NOT stable: entries vanish on collection, so iterate directly rather
        than by index, and expect DeadReferenceError from a stale one.
    """


    __slots__ = (
            Cleanable.__slots__
            + ["_lock", "_list", "_freeze", "_id", "_auto_prune"]
    )

    def __init__(
            self,
            initial: Optional[Iterable[_T]] = None,
            auto_prune: bool = False,
    ) -> None:
        """
        Initialize the WeakConcurrentList.

        Args:
            initial (Iterable[_T], optional):
                Initial iterable of objects to weak-reference and store. Defaults to None.
            auto_prune (bool, optional):
                If True, enables GC callbacks to attempt to prune dead nodes immediately. Defaults to False.

        Returns:
            None.
        """
        super().__init__()
        self._id: str = new_ulid()
        self._lock: threading.RLock = threading.RLock()

        self._list: List[WeakRefNode[_T]] = []
        self._freeze: bool = False
        self._auto_prune: bool = auto_prune

        if initial:
            for item in initial:
                self._list.append(self._make_node(item))

    # -------------------------------------------------------------------------
    # Internal helpers for node construction and GC callbacks
    # -------------------------------------------------------------------------

    def _make_node(self, item: _T) -> WeakRefNode[_T]:
        """
        Internal

        Creates a `WeakRefNode` instance wired to this list's GC callback (`_on_node_collected`).

        Args:
            item (_T): The object to store a weak reference to.

        Returns:
            WeakRefNode[_T]: The newly created node.
        """
        return WeakRefNode(item, on_collect=self._on_node_collected)

    def _on_node_collected(self, node: WeakRefNode[_T]) -> None:
        """
        Internal

        Parent/container callback invoked from the node's weakref GC path, and from an explicit `fire_callbacks()`.

        If `auto_prune` is enabled, this method acquires the lock and removes the node by identity. Cleaning the node
        here drops none of its callbacks: the firing took them all out before running this one, and the node's added
        hooks run after it returns.

        Contract:
            - A no-op when the list is cleaned or `auto_prune` is off.
            - Otherwise, under the lock, removes the node and cleans it when it is still in the list; a node no
              longer in the list is left alone. Every removal path takes its node out of the list before firing it
              (since 0.2.8345, GitHub #209), so on those paths this finds nothing to remove; only a collection on
              the GC path can still find its node here.

        Args:
            node (WeakRefNode[_T]): The node whose referent was collected, or that a removal path fires.

        Returns:
            None.

        Raises:
            Exception: Only on a defect. It reaches the calling `WeakRefNode`, which raises it once its other
                callbacks ran: to this list's method on a removal path, which finishes its work first; through
                `sys.unraisablehook` on the GC path. A collection racing cleanup is not an error: it returns.

        Threading:
            Takes the list's lock, which is reentrant, so a removal path already holding it re-enters on this
            thread. The lock object is read once and released through that same reference: cleanup deletes
            `self._lock` right after its locked block releases the lock, so a second read of the attribute could
            fail while this callback holds the lock, which would then never be released (until 0.2.8345 the release
            went through a second read whose failure was swallowed). In a collection racing cleanup - cleanup
            deleted the lock after the `_cleaned` check passed - the one read raises AttributeError, and the
            callback returns.
        """
        if self._cleaned or not self._auto_prune:
            return

        try:
            lock = self._lock
        except AttributeError:
            # A collection racing cleanup: cleanup deleted the lock after the `_cleaned` check above passed.
            return

        # Released through this reference, not `self._lock`, which cleanup may delete while the lock is held here.
        lock.acquire()
        try:
            if self._cleaned:
                return

            # Remove by identity if still present.
            for idx, n in enumerate(self._list):
                if n is node:
                    # The firing took the node's callbacks out before running this one, so cleaning the node drops
                    # none of them; its added hooks run after this returns.
                    try:
                        node.cleanup()
                    finally:
                        del self._list[idx]
                    break
        finally:
            lock.release()

    # -------------------------------------------------------------------------
    # Cleanup
    # -------------------------------------------------------------------------

    def cleanup(self) -> None:
        """
        Dispose (clear) this WeakConcurrentList, releasing its nodes and resources.

        Once cleaned:
        * The `_cleaned` flag is set to True.
        * All internal nodes are signaled, cleaned, and their references dropped.
        * The internal list and lock are cleared.

        Contract:
            - Idempotent: a second call returns at once.
            - Sets `_cleaned` before the walk, so the list's own collect callback, fired with each node, leaves the
              list alone while it is torn down.
            - Fires every node's callbacks (the list's collect callback, then the node's added hooks) in list
              order, cleans every node, then clears and deletes the node list and deletes the lock.
            - A callback's failure does not stop the teardown: every node is still fired and cleaned and the fields
              deleted, and only then are the failures raised (since 0.2.8345, GitHub #209; until then each was
              swallowed inside the node).

        Returns:
            None.

        Raises:
            ExceptionGroup: One or more nodes' callbacks raised. It holds one ExceptionGroup per failing node, in
                list order, and is raised after the list is fully cleaned.

        Threading:
            Takes the list's lock for the walk and deletes the lock after releasing it. Blocks while another thread
            holds the lock (it does not raise). Called on a thread that holds the lock through `with weak_list:`,
            it tears the list down, and that `with` block's exit then fails with AttributeError because the lock
            is gone.
        """
        if self._cleaned:
            return

        failures: List[Exception] = []
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True

            for node in self._list:
                # Explicit removal path: fire callbacks, then cleanup.
                try:
                    node.fire_callbacks()
                except ExceptionGroup as node_failures:
                    # Kept, not swallowed: raised below once the whole list is torn down.
                    failures.append(node_failures)
                finally:
                    node.cleanup()
            self._list.clear()

            del self._list
        del self._lock

        if failures:
            raise ExceptionGroup(
                f"WeakConcurrentList.cleanup(): callbacks of {len(failures)} node(s) failed", failures
            )

    # -------------------------------------------------------------------------
    # Configuration
    # -------------------------------------------------------------------------

    @property
    def id(self) -> str:
        """
        Returns the unique identifier for this WeakConcurrentList instance.

        Returns:
            str: The ULID identifier.
        """
        return self._id

    @property
    def auto_prune(self) -> bool:
        """
        Returns whether dead nodes are automatically pruned:
        * Via GC callbacks (`_on_node_collected`).
        * Before certain read operations (`len`, `__iter__`, `to_list`).

        Returns:
            bool: True if auto-pruning is enabled, False otherwise.
        """
        return self._auto_prune

    @auto_prune.setter
    def auto_prune(self, value: bool) -> None:
        """
        Sets whether automatic pruning of dead nodes is enabled.

        Args:
            value (bool): The new value for auto-pruning.

        Raises:
            RuntimeError: If the list has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._auto_prune = bool(value)

    def freeze(self) -> None:
        """
        Freezes the list, preventing structural modifications (`append`, `insert`, `remove`, `clear`, etc.).

        Raises:
            RuntimeError: If the list has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._freeze = True

    @property
    def is_frozen(self) -> bool:
        """
        Returns whether the list is frozen.

        Returns:
            bool: True if frozen, False otherwise.

        Raises:
            RuntimeError: If the list has been cleaned.
        """
        self.check_cleaned()
        return self._freeze

    def unfreeze(self) -> None:
        """
        Unfreezes the list, allowing structural modifications again.

        Raises:
            RuntimeError: If the list has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._freeze = False

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    def _ensure_not_frozen(self) -> None:
        """
        Internal

        Checks the freeze state and raises an error if modifications are attempted on a frozen list.

        Raises:
            TypeError: If the list is frozen.
        """
        if self._freeze:
            raise TypeError("Cannot modify a frozen WeakConcurrentList")

    def _prune_dead_locked(self) -> None:
        """
        Internal

        Removes all dead nodes from the underlying list and cleans up the node objects.

        Must be called with `self._lock` already held.
        """
        new_list: List[WeakRefNode[_T]] = []
        for node in self._list:
            if node.dead:
                node.cleanup()
            else:
                new_list.append(node)
        self._list = new_list

    def prune(self) -> None:
        """
        Explicitly removes all dead nodes from the list.

        This is safe to call at any time, regardless of the `auto_prune` setting.

        Raises:
            RuntimeError: If the list has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._prune_dead_locked()

    def _materialize_slice(self, nodes: List[WeakRefNode[_T]]) -> List[_T]:
        """
        Internal

        Helper to convert a list of nodes into concrete values.

        Args:
            nodes (List[WeakRefNode[_T]]): The list of nodes to dereference.

        Returns:
            List[_T]: The list of live objects.

        Raises:
            DeadReferenceError: If any node in the slice is dead.
        """
        result: List[_T] = []
        for node in nodes:
            # Strict=True ensures DeadReferenceError is raised
            result.append(node.deref(strict=True))
        return result

    # -------------------------------------------------------------------------
    # Core sequence interface
    # -------------------------------------------------------------------------

    def __getitem__(self, index: Union[int, slice]) -> Union[_T, List[_T]]:
        """
        Get an item or a slice from the list.

        Args:
            index (int | slice): The index or slice object.

        Returns:
            _T | List[_T]: A single live item or a list of live items.

        Raises:
            RuntimeError: If the list has been cleaned.
            IndexError: If the index is out of range.
            DeadReferenceError: If the accessed item(s) have been garbage collected.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()

            if isinstance(index, int):
                try:
                    node = self._list[index]
                except IndexError:
                    raise IndexError("WeakConcurrentList index out of range")
                return node.deref(strict=True)
            else:
                nodes = self._list[index]
                return self._materialize_slice(nodes)

    def __setitem__(self, index: Union[int, slice], value: Union[_T, Iterable[_T]]) -> None:
        """
        Set an item or slice in the list, wrapping new values in `WeakRefNode`.

        Args:
            index (int | slice): The index or slice object.
            value (_T | Iterable[_T]): The new item or iterable of items to set.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.
            IndexError: If the index is out of range.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            if isinstance(index, int):
                try:
                    node = self._make_node(cast(_T, value))
                    self._list[index] = node
                except IndexError:
                    raise IndexError("WeakConcurrentList index out of range")
            else:
                if isinstance(value, Iterable) and not isinstance(value, str):
                    nodes = [self._make_node(v) for v in value]
                else:
                    nodes = [self._make_node(value)]
                self._list[index] = nodes

    def __delitem__(self, index: Union[int, slice]) -> None:
        """
        Delete an item or slice from the list.

        The entry, or the slice's nodes, leave the list first; then callbacks are fired and nodes are cleaned.

        Contract:
            - Takes the entry, or the slice's nodes, out of the list first, then fires each node's callbacks (the
              list's collect callback, then the node's added hooks) and cleans it. A hook therefore no longer finds
              its element in the list, and with `auto_prune` on the list's own collect callback finds nothing to
              remove (until 0.2.8345, GitHub #209, the node fired while still in the list, that callback removed it,
              and the delete then removed a neighbour too).
            - A callback's failure does not stop the deletion: the entry or slice is already gone, every node of a
              slice is still fired and cleaned, and only then are the failures raised (since 0.2.8345, GitHub #209;
              until then each was swallowed inside the node).

        Args:
            index (Union[int, slice]): The index or slice object to delete.

        Returns:
            None.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.
            IndexError: If the index is out of range.
            ExceptionGroup: A deleted node's callbacks raised; raised after the deletion. A single index raises that
                node's own group; a slice raises one group holding one ExceptionGroup per failing node, in slice
                order.

        Threading:
            Runs under the list's lock; the callbacks run on this thread while the lock is held.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            try:
                if isinstance(index, int):
                    # Out of the list first: its collect callback (auto_prune) then finds nothing to remove.
                    node = self._list.pop(index)
                    callback_failures: Optional[ExceptionGroup[Exception]] = None
                    try:
                        node.fire_callbacks()
                    except ExceptionGroup as raised:
                        # Kept, not swallowed: raised below once the node is cleaned.
                        callback_failures = raised
                    finally:
                        node.cleanup()
                    if callback_failures is not None:
                        raise callback_failures
                else:
                    # Out of the list first, so their collect callback (auto_prune) finds nothing to remove.
                    nodes = self._list[index]
                    del self._list[index]
                    failures: List[Exception] = []
                    for node in nodes:
                        try:
                            node.fire_callbacks()
                        except ExceptionGroup as node_failures:
                            # Kept, not swallowed: raised below once every node of the slice is cleaned.
                            failures.append(node_failures)
                        finally:
                            node.cleanup()
                    if failures:
                        raise ExceptionGroup(
                            f"WeakConcurrentList.__delitem__(): callbacks of {len(failures)} node(s) failed",
                            failures,
                        )
            except IndexError:
                if isinstance(index, int):
                    raise IndexError("WeakConcurrentList index out of range")
                else:
                    raise

    def append(self, item: _T) -> None:
        """
        Append an item (weakly-referenced) to the end of the list.

        Args:
            item (_T): The item to append.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            self._list.append(self._make_node(item))

    def append_with_callback(
            self,
            item: _T,
            on_collect: Callable[[WeakRefNode[_T]], None],
    ) -> None:
        """
        Append an item with a per-node collection callback.

        The provided callback is invoked when the referent is collected (GC path) or when the node is explicitly removed/cleaned up.

        Args:
            item (_T): The item to append.
            on_collect (Callable[[WeakRefNode[_T]], None]): The callback function to execute on node collection/cleanup.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            node = self._make_node(item)
            node.add_callback(on_collect)
            self._list.append(node)

    def extend(self, items: Iterable[_T]) -> None:
        """
        Extend the list by appending weak references to elements from the iterable.

        Args:
            items (Iterable[_T]): The iterable containing items to append.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            for x in items:
                self._list.append(self._make_node(x))

    def insert(self, index: int, item: _T) -> None:
        """
        Insert an item (weakly-referenced) at the specified index.

        Args:
            index (int): The index at which to insert the item.
            item (_T): The item to insert.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            self._list.insert(index, self._make_node(item))

    def remove(self, item: _T) -> None:
        """
        Remove the first occurrence of an item from the list based on value equality (`==`).

        Note: Dead entries are skipped. If `auto_prune` is enabled, pruning occurs before search.

        Contract:
            - Takes the matching entry out of the list first, then fires its node's callbacks (the list's collect
              callback, then the node's added hooks) and cleans the node. At most one entry is removed. A hook
              therefore no longer finds its element in the list, and with `auto_prune` on the list's own collect
              callback finds nothing to remove (until 0.2.8345, GitHub #209, that callback removed the node and the
              method then deleted the next entry too).
            - A callback's failure does not stop the removal: the entry is already gone, and the failure is raised
              once the node is cleaned (since 0.2.8345, GitHub #209; until then it was swallowed inside the node).
            - Scans a copy of the list, holds the matched element until it returns, and removes the matched node
              by identity. With `auto_prune` on, a collection on this thread - an element freed inside a value's
              `__eq__`, or the matched element itself once its comparison drops its last reference - prunes
              during the scan; it can neither skip an element nor shift the removal onto a neighbour (until
              0.2.8345, GitHub #209, the scan walked the live list and deleted by the index it matched at).

        Args:
            item (_T): The item value to search for and remove.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.
            ValueError: If the item is not found in the live entries of the list.
            ExceptionGroup: The removed node's callbacks raised; it is that node's own group, raised after the
                entry is deleted.

        Returns:
            None.

        Threading:
            Runs under the list's lock; the callbacks run on this thread while the lock is held.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()

            # A copy: the list can change under the scan on this thread - the lock is reentrant, so with auto_prune
            # a collection's prune can run inside a value's `__eq__`.
            for node in list(self._list):
                try:
                    # Held until this method returns, so the element cannot be collected - and its node pruned -
                    # between its match and its removal.
                    live = node.deref(strict=True)
                except DeadReferenceError:
                    continue
                if live == item:
                    # Out of the list first, by identity (a node's equality is its id): its collect callback
                    # (auto_prune) then finds nothing to remove, and a prune earlier in the scan cannot shift the
                    # removal onto a neighbour.
                    self._list.remove(node)
                    callback_failures: Optional[ExceptionGroup[Exception]] = None
                    try:
                        node.fire_callbacks()
                    except ExceptionGroup as raised:
                        # Kept, not swallowed: raised below once the node is cleaned.
                        callback_failures = raised
                    finally:
                        node.cleanup()
                    if callback_failures is not None:
                        raise callback_failures
                    return
            raise ValueError(f"'{item}' not in WeakConcurrentList")

    def pop(self, index: int = -1) -> _T:
        """
        Remove and return the item at the given index (default is last).

        Contract:
            - Takes the node out of the list first, then reads its referent and, whether or not that read
              succeeds, fires the node's callbacks (the list's collect callback, then the node's added hooks) and
              cleans it. The entry is gone whatever happens after it is taken out.
            - A callback's failure is raised instead of returning the item; the entry is gone either way (since
              0.2.8345, GitHub #209; until then the failure was swallowed inside the node and the item returned).

        Args:
            index (int): The index of the item to pop (defaults to -1).

        Returns:
            _T: The item that was popped.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.
            IndexError: If the list is empty or the index is out of range.
            DeadReferenceError: If the item at the index was garbage collected.
            ExceptionGroup: The popped node's callbacks raised; it is that node's own group, raised in place of
                the return after the node is cleaned.

        Threading:
            Runs under the list's lock; the callbacks run on this thread while the lock is held.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            if not self._list:
                raise IndexError("pop from empty WeakConcurrentList")

            try:
                node = self._list.pop(index)
            except IndexError:
                raise IndexError("WeakConcurrentList index out of range for pop")

            # The node is already out of the list, so a callback failure leaving the finally below - after the
            # node is cleaned - leaves a finished pop, and is raised in place of the return.
            try:
                value = node.deref(strict=True)
            finally:
                try:
                    node.fire_callbacks()
                finally:
                    node.cleanup()
            return value

    def clear(self) -> None:
        """
        Remove all items from the list, cleaning up all internal nodes.

        Contract:
            - Takes every node out of the list first (a copy of the nodes, then the list emptied), then fires every
              node's callbacks (the list's collect callback, then the node's added hooks) in list order and cleans
              every node. The list stays usable. A hook therefore finds the list already empty, and with
              `auto_prune` on the list's own collect callback finds nothing to remove (until 0.2.8345, GitHub #209,
              the walk ran over the live list while that callback removed each fired node, so every other node was
              skipped and dropped uncleaned).
            - A callback's failure does not stop the clear: every node is still fired and cleaned, and only then
              are the failures raised (since 0.2.8345, GitHub #209; until then each was swallowed inside the node).

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.
            ExceptionGroup: One or more nodes' callbacks raised. It holds one ExceptionGroup per failing node, in
                list order, and is raised after the list is emptied.

        Returns:
            None.

        Threading:
            Runs under the list's lock; the callbacks run on this thread while the lock is held.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            # Out of the list first - a copy of the nodes, then the list emptied - so their collect callback
            # (auto_prune) finds nothing to remove and no walk runs over a list that is changing.
            nodes = list(self._list)
            self._list.clear()
            failures: List[Exception] = []
            for node in nodes:
                try:
                    node.fire_callbacks()
                except ExceptionGroup as node_failures:
                    # Kept, not swallowed: raised below once every node is cleaned.
                    failures.append(node_failures)
                finally:
                    node.cleanup()
            if failures:
                raise ExceptionGroup(
                    f"WeakConcurrentList.clear(): callbacks of {len(failures)} node(s) failed", failures
                )

    # -------------------------------------------------------------------------
    # Pickling / deepcopy support
    # -------------------------------------------------------------------------
    def __getstate__(self) -> dict:
        """
        Build a serialization-friendly snapshot of the list state.

        Returns:
            dict: Snapshot payload containing live values and configuration
            flags, but excluding the live lock and node objects.
        """
        return {
            "_id": self._id,
            "_freeze": self._freeze,
            "_auto_prune": self._auto_prune,
            "_values": self.to_list(),
            "_cleaned": self._cleaned,
        }

    def __setstate__(self, state: dict) -> None:
        """
        Restore this list from a pickled or deep-copied state payload.

        Contract:
            - Rebuilds a FRESH lock and re-wraps each restored value in a new
              `WeakRefNode`, so weak semantics survive the round trip
              (referents are held weakly again). A payload marked cleaned
              restores an empty, cleaned list.

        Args:
            state:
                Snapshot mapping produced by `__getstate__` (id, flags, and the
                live `_values`).

        Returns:
            None.
        """
        self._id = state.get("_id", new_ulid())
        self._freeze = state.get("_freeze", False)
        self._auto_prune = state.get("_auto_prune", False)
        self._cleaned = state.get("_cleaned", False)
        self._lock = threading.RLock()
        self._list = []
        if self._cleaned:
            return
        for v in state.get("_values", []):
            self._list.append(self._make_node(v))

    def reverse(self) -> None:
        """
        Reverse the list in place (order of nodes), preserving weak semantics.

        Contract:
            - Prunes dead nodes first when `auto_prune` is on, then reverses the
              node order under the lock. Weak semantics survive: nodes move,
              referents are untouched.

        Raises:
            RuntimeError: If the list has been cleaned.
            TypeError: If the list is frozen.

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_not_frozen()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            self._list.reverse()

    def __len__(self) -> int:
        """
        Returns the number of nodes (dead or alive) in the list.

        If `auto_prune` is enabled, dead nodes are pruned before counting.

        Returns:
            int: The number of nodes in the list.

        Raises:
            RuntimeError: If the list has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            return len(self._list)

    def count(self, item: Any) -> int:
        """
        Count occurrences of ``item`` among live entries.

        Contract:
            - Compares LIVE elements only; with `auto_prune` on, dead entries
              are skipped, otherwise a dead entry raises.

        Args:
            item:
                Value to count. Only LIVE elements are compared.

        Returns:
            int: Number of live entries equal to `item`.

        Raises:
            RuntimeError: If the list has been cleaned.
            DeadReferenceError: If a dead entry is met and `auto_prune` is off.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            total = 0
            for node in self._list:
                try:
                    if node.deref(strict=True) == item:
                        total += 1
                except DeadReferenceError:
                    if self._auto_prune:
                        continue
                    raise
            return total

    def index(self, item: Any, start: int = 0, stop: Optional[int] = None) -> int:
        """
        Return the first index of ``item`` among live entries.

        Contract:
            - Searches [start, stop) over LIVE elements; with `auto_prune` on,
              dead entries are skipped, otherwise a dead entry raises.

        Args:
            item:
                Value to locate among the live elements.
            start:
                Inclusive start index.
            stop:
                Exclusive stop index, or None for the end.

        Returns:
            int: Index of the first matching live value.

        Raises:
            RuntimeError: If the list has been cleaned.
            ValueError: If no live element equals `item`.
            DeadReferenceError: If a dead entry is met and `auto_prune` is off.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            end = len(self._list) if stop is None else min(stop, len(self._list))
            for idx in range(start, end):
                node = self._list[idx]
                try:
                    if node.deref(strict=True) == item:
                        return idx
                except DeadReferenceError:
                    if self._auto_prune:
                        continue
                    raise
            raise ValueError(f"{item!r} is not in list")

    def copy(self) -> "WeakConcurrentList[_T]":
        """
        Return a shallow copy containing only current live values.

        Returns:
            WeakConcurrentList[_T]: A new weak list over the currently live elements.
                The copy holds them weakly too, so it does not extend their lifetime.
        """
        return WeakConcurrentList(self.to_list(), auto_prune=self._auto_prune)

    def __iter__(self) -> Iterator[_T]:
        """
        Iterates over the live values in the list.

        A snapshot is taken under the lock. Dead nodes encountered during iteration will raise `DeadReferenceError`.

        Yields:
            _T: The next live item.

        Raises:
            RuntimeError: If the list has been cleaned.
            DeadReferenceError: If a node in the snapshot has been garbage collected.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            snapshot = list(self._list)

        def _iter_values() -> Iterator[_T]:
            for node in snapshot:
                yield node.deref(strict=True)

        return _iter_values()

    def __reversed__(self) -> Iterator[_T]:
        """
        Iterate over live elements in reverse order.

        Contract:
            - Snapshots the nodes (reversed) under the lock, then dereferences
              lazily; a node collected after the snapshot raises
              `DeadReferenceError` when reached. Prunes first when `auto_prune`
              is on.

        Yields:
            _T: The next live item, last to first.

        Raises:
            RuntimeError: If the list has been cleaned.
            DeadReferenceError: If a snapshotted node has since been collected.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            snapshot = list(reversed(self._list))
        def _rev() -> Iterator[_T]:
            for node in snapshot:
                yield node.deref(strict=True)
        return _rev()

    def __contains__(self, item: Any) -> bool:
        """
        Check if an item is present in the live entries of the list.

        If `auto_prune` is enabled, dead nodes are pruned before search.

        Args:
            item (Any): The value to check for presence.

        Returns:
            bool: True if the item is found, False otherwise.

        Raises:
            RuntimeError: If the list has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            for node in self._list:
                try:
                    if node.deref(strict=True) == item:
                        return True
                except DeadReferenceError:
                    continue
            return False

    def __repr__(self) -> str:
        """
        Returns the official string representation of the WeakConcurrentList, showing live values and `<dead>` markers.

        Returns:
            str: The official string representation.

        Raises:
            RuntimeError: If the list has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            values: List[Any] = []
            for node in self._list:
                val = node.deref(strict=False)
                values.append(val if val is not None else "<dead>")
            return f"WeakConcurrentList({values!r})"

    def __str__(self) -> str:
        """
        Returns the informal string representation of the WeakConcurrentList (list of values).

        Returns:
            str: The informal string representation.

        Raises:
            RuntimeError: If the list has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            values: List[Any] = []
            for node in self._list:
                val = node.deref(strict=False)
                values.append(val if val is not None else "<dead>")
            return str(values)

    def __bool__(self) -> bool:
        """
        Returns True if the list contains at least one node (dead or alive).

        If `auto_prune` is enabled, dead nodes are pruned first.

        Returns:
            bool: True if the list is non-empty, False otherwise.
        """
        return len(self) != 0

    def __eq__(self, other: object) -> bool:
        """
        Equality comparison against another list/tuple/WeakConcurrentList using live values.

        Contract:
            - Compares LIVE values only, via `to_list()`; a `DeadReferenceError`
              during materialization yields False rather than raising. Only
              `WeakConcurrentList`, `list`, and `tuple` are comparable - anything
              else is False.

        Args:
            other:
                Object to compare against.

        Returns:
            bool: True when the live values compare equal.
        """
        if isinstance(other, WeakConcurrentList):
            try:
                return self.to_list() == other.to_list()
            except DeadReferenceError:
                return False
        if isinstance(other, (list, tuple)):
            try:
                return self.to_list() == list(other)
            except DeadReferenceError:
                return False
        return False

    def __ne__(self, other: object) -> bool:
        """
        Return the logical negation of `__eq__(other)` for convenience.

        Returns:
            bool: True when the other object is not equal to this list.
        """
        return not self.__eq__(other)

    def to_list(self) -> List[_T]:
        """
        Returns a **strong** standard Python list containing only the currently **live** values.

        Returns:
            List[_T]: A new list containing strong references to the live items.

        Raises:
            RuntimeError: If the list has been cleaned.
            DeadReferenceError: If a node is found to be dead during conversion.
        """
        self.check_cleaned()
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            # Strict=True ensures DeadReferenceError is raised
            return [node.deref(strict=True) for node in self._list]

    # -------------------------------------------------------------------------
    # Higher-order helpers
    # -------------------------------------------------------------------------
    def map(self, func: Callable[[_T], _T]) -> "WeakConcurrentList[_T]":
        """
        Apply ``func`` to each live element and return a new weak list of results.

        Returns:
            WeakConcurrentList[_T]: A new weak list of the mapped results. Results that
                nothing else references may be collected immediately.

        Args:
            func:
                Callable applied to each live element.
        """
        mapped_values = [func(value) for value in self.to_list()]
        return WeakConcurrentList(mapped_values, auto_prune=self._auto_prune)

    def filter(self, func: Callable[[_T], bool]) -> "WeakConcurrentList[_T]":
        """
        Keep only live elements where ``func(value)`` returns True.

        Returns:
            WeakConcurrentList[_T]: A new weak list of the live elements that satisfied
                the predicate.

        Args:
            func:
                Predicate applied to each live element.
        """
        filtered_values = [
            value
            for value in self.to_list()
            if func(value)
        ]
        return WeakConcurrentList(filtered_values, auto_prune=self._auto_prune)

    def reduce(self, func: Callable[[Any, _T], Any], initial: Any) -> Any:
        """
        Reduce the live elements using ``func`` starting from ``initial``.

        Returns:
            Any: Reduced accumulator value.

        Args:
            func:
                Two-argument reducer applied across live elements.
            initial:
                Seed value for the reduction.
        """
        return _reduce(func, self.to_list(), initial)

    # -------------------------------------------------------------------------
    # Context managers (same pattern as ConcurrentList)
    # -------------------------------------------------------------------------

    def __enter__(self) -> "WeakConcurrentList[_T]":
        """
        Enter the synchronization context and acquire the internal lock.

        Returns:
            WeakConcurrentList[_T]: The list instance.

        Raises:
            RuntimeError: If the list has been cleaned.
        """
        self.check_cleaned()
        self._lock.acquire()
        return self

    def __exit__(
            self,
            exc_type: Optional[type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """
        Exit the synchronization context and release the internal lock.

        Contract:
            - Always releases the lock; a spurious release `RuntimeError` is
              swallowed. Never suppresses exceptions from the with-body.

        Args:
            exc_type:
                Exception type raised in the with-body, or None.
            exc_value:
                Exception instance raised in the with-body, or None.
            traceback:
                Traceback for the with-body exception, or None.

        Returns:
            None.
        """
        try:
            self._lock.release()
        except RuntimeError:
            pass
