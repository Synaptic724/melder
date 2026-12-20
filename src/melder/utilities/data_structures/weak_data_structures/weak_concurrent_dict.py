import functools
import threading
from collections.abc import Mapping as MappingABC
from copy import deepcopy
from types import TracebackType
from typing import (
    Any,
    Callable,
    Collection,
    Dict,
    Generic,
    Iterable,
    Iterator,
    List,
    Mapping,
    Optional,
    Tuple,
    TypeGuard,
    TypeVar,
    Union,
)

# Melder Imports
from melder.utilities.custom_exceptions.dead_reference_error import DeadReferenceError
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.ulid_factory import new_ulid
from melder.utilities.data_structures.weak_data_structures.weak_ref_node import WeakRefNode

_K = TypeVar("_K")
_V = TypeVar("_V")


def _is_string_key_dict(
        candidate: "WeakConcurrentDict[_K, _V]",
) -> TypeGuard["WeakConcurrentDict[str, _V]"]:
    """
    Return whether ``candidate`` currently supports string-keyed ``kwargs`` updates.

    Purpose:
        ``**kwargs`` always supplies ``str`` keys at runtime. This helper
        narrows the dictionary to its honest string-keyed surface before the
        keyword-update path mutates the internal mapping.

    Contract:
        - Empty dictionaries are treated as string-key-compatible so they can
          be seeded through ``**kwargs``.
        - Non-empty dictionaries return ``True`` only when every currently
          stored key is a ``str``.

    Args:
        candidate:
            The weak dictionary whose current key surface is being checked.

    Returns:
        TypeGuard[WeakConcurrentDict[str, _V]]:
            ``True`` when keyword updates can be applied without mixing a
            non-string key domain with Python's string-only ``**kwargs``
            channel.

    Raises:
        AttributeError:
            If ``candidate`` has been cleaned (its mapping is deleted). The
            only caller, ``update()`` through ``_update_keyword_pairs``, calls
            ``check_cleaned()`` first, so it raises RuntimeError before this.

    Threading:
        Reads ``candidate``'s mapping without taking its lock; the only caller
        holds that lock.
    """
    if not candidate._dict:
        return True
    for existing_key in candidate._dict.keys():
        if not isinstance(existing_key, str):
            return False
    return True


class _WeakDictKeysView(Collection[_K]):
    """
    Dynamic keys view over the live-key surface of a WeakConcurrentDict.

    This mirrors the role of `dict_keys`, but iteration snapshots keys through
    the parent weak dict so dead values can be excluded by the parent's current
    liveness rules.

    Registration:
        Exported for direct construction and use (owner ruling 2026-07-19).

    Subsystem Context:
        One of three private view classes in this module, mirroring
        `dict_keys` / `dict_values` / `dict_items`. All three resolve liveness
        through the parent on EVERY iteration rather than snapshotting once, so
        a view reflects collections that happen while it is being consumed.

    System Context:
        Substrate-level, outside the DGR entirely. Views exist so callers can
        iterate a weak container without materializing a strong list of its
        contents - which would defeat the weakness the container is for.
    """

    def __init__(self, parent: "WeakConcurrentDict[_K, _V]") -> None:
        """
        Bind this keys view to its parent weak dictionary.

        Returns:
            None.
        """
        self._parent = parent

    def __iter__(self) -> Iterator[_K]:
        """Iterate over the parent's currently visible keys."""
        self._parent.check_cleaned()
        for k, _ in self._parent._snapshot_items():
            yield k

    def __len__(self) -> int:
        """Return the number of keys currently visible through the parent dict."""
        return len(self._parent)

    def __contains__(self, key: object) -> bool:
        """Return whether `key` is present in the parent dict with a live value."""
        return key in self._parent

    # Set-like operations
    def _as_set(self) -> set[_K]:
        """Materialize this dynamic view into a plain Python set."""
        return set(iter(self))

    def __and__(self, other: Iterable[Any]) -> set[_K]:
        """Return the set intersection between this dynamic keys view and `other`."""
        return self._as_set().__and__(set(other))

    def __or__(self, other: Iterable[Any]) -> set[_K]:
        """Return the set union between this dynamic keys view and `other`."""
        return self._as_set().__or__(set(other))

    def __sub__(self, other: Iterable[Any]) -> set[_K]:
        """Return keys visible here that are not present in `other`."""
        return self._as_set().__sub__(set(other))

    def __xor__(self, other: Iterable[Any]) -> set[_K]:
        """Return the symmetric-difference between this dynamic keys view and `other`."""
        return self._as_set().__xor__(set(other))

    def __repr__(self) -> str:
        """Return a debug-oriented representation of the current keys view."""
        return f"{self.__class__.__name__}({list(self)!r})"


class _WeakDictItemsView(Collection[Tuple[_K, _V]]):
    """
    Dynamic items view over the live `(key, value)` pairs in a WeakConcurrentDict.

    Values are dereferenced lazily through the parent dict's snapshot logic, so
    dead entries are filtered or raised according to the parent container's
    current semantics.

    Registration:
        INTERNAL VIEW.
        Constructed only by `WeakConcurrentDict.items()`.

    Subsystem Context:
        The pairs view of the three private views in this module. It is the one
        that dereferences on iteration, so it is where a caller is most likely
        to meet a value that died mid-loop.

    System Context:
        Substrate-level, outside the DGR. Lazy dereference is deliberate:
        materializing pairs eagerly would hold every value strongly for the
        duration of the loop and defeat the container's purpose.
    """

    def __init__(self, parent: "WeakConcurrentDict[_K, _V]") -> None:
        """
        Bind this items view to its parent weak dictionary.

        Returns:
            None.
        """
        self._parent = parent

    def __iter__(self) -> Iterator[Tuple[_K, _V]]:
        """Iterate over the parent's currently visible live `(key, value)` pairs."""
        self._parent.check_cleaned()
        for k, node in self._parent._snapshot_items():
            yield (k, node.deref(strict=True))

    def __len__(self) -> int:
        """Return the number of currently visible live items."""
        return len(self._parent)

    def __contains__(self, item: object) -> bool:
        """Return whether `item` matches one currently visible live `(key, value)` pair."""
        if not isinstance(item, tuple) or len(item) != 2:
            return False
        key, val = item
        try:
            current = self._parent[key]  # may raise
        except Exception:
            return False
        return bool(current == val)

    # Set-like operations
    def _as_set(self) -> set[Tuple[_K, _V]]:
        """Materialize this dynamic items view into a plain Python set."""
        return set(iter(self))

    def __and__(self, other: Iterable[Any]) -> set[Tuple[_K, _V]]:
        """Return the set intersection between this dynamic items view and `other`."""
        return self._as_set().__and__(set(other))

    def __or__(self, other: Iterable[Any]) -> set[Tuple[_K, _V]]:
        """Return the set union between this dynamic items view and `other`."""
        return self._as_set().__or__(set(other))

    def __sub__(self, other: Iterable[Any]) -> set[Tuple[_K, _V]]:
        """Return visible live items present here but absent from `other`."""
        return self._as_set().__sub__(set(other))

    def __xor__(self, other: Iterable[Any]) -> set[Tuple[_K, _V]]:
        """Return the symmetric-difference between this dynamic items view and `other`."""
        return self._as_set().__xor__(set(other))

    def __repr__(self) -> str:
        """Return a debug-oriented representation of the current items view."""
        return f"{self.__class__.__name__}({list(self)!r})"


class _WeakDictValuesView(Collection[_V]):
    """
    Dynamic values view over the live values stored in a WeakConcurrentDict.

    This mirrors the role of `dict_values`, but iteration dereferences weak
    nodes through the parent container's liveness rules.

    Registration:
        INTERNAL VIEW.
        Constructed only by `WeakConcurrentDict.values()`.

    Subsystem Context:
        The values view of the three private views in this module. Unlike the
        keys view it must dereference every node, so it shares the items view's
        exposure to entries dying mid-iteration.

    System Context:
        Substrate-level, outside the DGR. Iterating values is the operation most
        at odds with weakness - it touches every referent - which is why it goes
        through the parent's liveness rules rather than reading nodes directly.
    """

    def __init__(self, parent: "WeakConcurrentDict[_K, _V]") -> None:
        """
        Bind this values view to its parent weak dictionary.

        Returns:
            None.
        """
        self._parent = parent

    def __iter__(self) -> Iterator[_V]:
        """Iterate over the parent's currently visible live values."""
        self._parent.check_cleaned()
        for _, node in self._parent._snapshot_items():
            yield node.deref(strict=True)

    def __len__(self) -> int:
        """Return the number of currently visible live values."""
        return len(self._parent)

    def __contains__(self, value: object) -> bool:
        """Return whether one currently visible live value compares equal to `value`."""
        for v in self:
            if v == value:
                return True
        return False

    def __repr__(self) -> str:
        """Return a debug-oriented representation of the current values view."""
        return f"{self.__class__.__name__}({list(self)!r})"


class WeakConcurrentDict(Generic[_K, _V], Cleanable):
    """
    WeakConcurrentDict
    ==================

    A thread-safe, *weakly referenced* dictionary of values.

    This container stores **WeakRefNode[_V]** internally and exposes the
    underlying values as if it were a normal dict:

    * Keys are stored **strongly**.
    * Values are wrapped in `WeakRefNode` and held weakly.
    * When a value is garbage-collected:
      - Its `WeakRefNode` marks itself dead.
      - The node's GC callback may inform this dict (via `_on_node_collected`).
      - If `auto_prune` is enabled, the entry is removed automatically.
    * Accessors that dereference nodes (`__getitem__`, `values()`, etc.) may
      raise `DeadReferenceError` if a dead entry is still present and not
      yet pruned.

    Concurrency
    -----------
    * A per-instance lock (`threading.RLock`) protects
      structural mutations and, in non-frozen mode, read paths that snapshot
      internal state.
    * `freeze()` / `unfreeze()`:
      - When frozen, **mutations are forbidden** and raise `TypeError`.
      - Read operations avoid acquiring the lock in the hot path, but may
        still use it internally for best-effort pruning when `auto_prune` is
        enabled.

    Auto-pruning
    ------------
    * If `auto_prune=True`, dead nodes are removed:
        - From the GC callback path (best-effort; it runs on the thread that frees the value).
        - From certain read paths that call `_prune_dead_locked()`:
            - `__len__()`
            - `keys()`, `values()`, `items()`
            - `__iter__()`, `to_dict()`, `map()`, `filter()`, `reduce()`
    * If `auto_prune=False`, the container will keep dead nodes until
      `prune()` is called explicitly; the GC callback removes nothing then
      (`_on_node_collected` returns at once).

    Cleanable Contract
    ------------------
    * `cleanup()`:
      - Idempotent.
      - Calls `node.fire_callbacks()` and then `node.cleanup()` for all nodes.
      - Clears the internal dict and releases the lock.
      - A node callback that fails does not stop it: the failures are raised as
        one ExceptionGroup once the teardown is complete (since 0.2.8345).

    Node callback failures (since 0.2.8345, GitHub #209)
    ---------------------------------------------------
    * `WeakRefNode` runs every callback and then raises their errors as one
      ExceptionGroup. Each method here that fires nodes - `__setitem__`,
      `__delitem__`, `pop`, `popitem`, `setdefault`, `update`, `clear`,
      `batch_update`, `cleanup` - finishes its own work first, then raises: one
      node's group, or one group holding each failing node's group. On the GC
      path Python reports a failure through `sys.unraisablehook`.

    Responsibilities:
        - Hold values weakly while holding keys strongly.
        - Detect collection through per-value `WeakRefNode` callbacks.
        - Optionally prune dead entries automatically.
        - Offer a frozen mode that trades mutability for lock-free reads.

    THE ASYMMETRY IS THE POINT - keys strong, values weak:
        A key is an identity you look things up BY, so it must stay addressable.
        A value is the thing whose lifetime you do not want to extend. That is
        what makes this a cache rather than a store: putting an object in here
        never keeps it alive, so entries evaporate when the rest of the system
        stops caring about them.

        Consequence a caller must plan for: an entry can die between two
        statements. `key in d` followed by `d[key]` is NOT safe - the value can
        be collected in between and the read raises `DeadReferenceError`.

    DEAD ENTRIES ARE VISIBLE UNTIL PRUNED:
        Collection marks a node dead; it does not immediately remove the entry.
        With `auto_prune=True` removal happens on the GC callback and on the
        read paths that call `_prune_dead_locked()` - `__len__`, `keys`,
        `values`, `items`, `__iter__`, `to_dict`, `map`, `filter`, `reduce`.
        With `auto_prune=False`, dead entries persist until `prune()` is called
        explicitly.

        So `len(d)` can differ before and after a prune, and a dereferencing
        accessor may raise on an entry that still appears present. Treat length
        as advisory unless you just pruned.

    FROZEN MODE IS A READ OPTIMIZATION, NOT A SNAPSHOT:
        `freeze()` forbids mutation (raising `TypeError`) and lets reads skip
        the lock on the hot path. It does NOT stop values from being collected -
        the contents can still change underneath a frozen dict, because GC does
        not respect the freeze. Freeze buys read speed, not stability.

    Owned State:
        - The internal key -> `WeakRefNode` mapping.
        - The instance `RLock`, the frozen flag, and the auto-prune flag.
        - The NODES are owned; the referents behind them explicitly are not.

    Threading:
        - A per-instance `RLock` protects structural mutation and, in non-frozen
          mode, the read paths that snapshot internal state.
        - GC callbacks arrive on whatever thread ran the collection, so pruning
          is best-effort from that path rather than synchronous with any reader.
        - Frozen reads skip the lock, but may still take it internally for
          best-effort pruning when auto-prune is on.

    Lifecycle / Cleanup:
        - Idempotent. Fires each node's callbacks BEFORE cleaning it, so any
          registered on-collect handler still runs during teardown rather than
          being silently dropped; a handler's failure is raised after the
          teardown (0.2.8345).
        - Clears the mapping and releases the lock.

    Registration:
        GUARDED, and exported. Owner ruling 2026-07-19 made the weak containers
        fair to EXPOSE, and they are on the public root surface. Exposure is not
        bindability: this type is present in `INTERNAL_MANIFEST`, so
        `Spellbook.bind(...)` refuses it. Construct and use one as your own
        cache directly; do not bind it.

    Subsystem Context:
        The mapping member of `utilities/data_structures/weak_data_structures/`
        beside `WeakConcurrentList` and `WeakConcurrentSet`, all three built on
        `WeakRefNode`. Its three private view classes mirror `dict_keys` /
        `dict_values` / `dict_items` but resolve liveness through the parent on
        every iteration rather than snapshotting once.

    System Context:
        A substrate container outside the DGR boot order. It exists for the
        registry-and-cache shape that recurs throughout the runtime: something
        needs to remember objects it does not own, and must not be the reason
        those objects stay alive. `DeadReferenceError` is the failure it raises
        when a caller asks for a referent that is already gone.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Dict with STRONG keys and WEAK values - putting an object in never keeps
        it alive, so use it as a cache, not a store. An entry can die between two statements, so
        `k in d` then `d[k]` may raise DeadReferenceError. Dead entries stay visible until
        pruned; freeze() speeds reads but does not stop collection.
    """


    __slots__ = (
            Cleanable.__slots__
            + ["_dict", "_lock", "_freeze", "_id", "_auto_prune"]
    )

    # -------------------------------------------------------------------------
    # Construction
    # -------------------------------------------------------------------------
    def __init__(
            self,
            initial: Optional[Union[Mapping[_K, _V], Iterable[Tuple[_K, _V]]]] = None,
            auto_prune: bool = False,
    ) -> None:
        """
        Initialize a new WeakConcurrentDict.

        Args:
            initial:
                Optional mapping or iterable of ``(key, value)`` pairs to seed
                the dictionary. Values will be wrapped in `WeakRefNode` and
                held weakly.
            auto_prune:
                If True, the dict will try to automatically remove dead nodes:
                    * From GC callbacks via `_on_node_collected`.
                    * From certain read paths that call `_prune_dead_locked()`.

        Raises:
            TypeError:
                If any value in `initial` cannot be weak-referenced (raised
                by `WeakRefNode`).

        Returns:
            None.
        """
        super().__init__()

        self._id: str = new_ulid()
        self._freeze: bool = False
        self._auto_prune: bool = bool(auto_prune)
        self._lock: threading.RLock = threading.RLock()

        # Materialize initial as a simple dict of strong values.
        raw: Dict[_K, _V] = {}
        if initial is not None:
            for k, v in self._iter_initial_pairs(initial):
                raw[k] = v

        # Wrap all values in WeakRefNode
        self._dict: Dict[_K, WeakRefNode[_V]] = {
            k: self._make_node(k, v) for k, v in raw.items()
        }

    @staticmethod
    def _iter_initial_pairs(
            initial: Union[Mapping[_K, _V], Iterable[Tuple[_K, _V]]],
    ) -> Iterator[Tuple[_K, _V]]:
        """
        Normalize mapping-like and pair-iterable inputs into one `(key, value)` iterator.

        Args:
            initial:
                Mapping-like or pair-iterable input payload.

        Returns:
            Iterator[Tuple[_K, _V]]: Normalized `(key, value)` pairs.
        """
        if isinstance(initial, MappingABC):
            for k, v in initial.items():
                yield k, v
            return
        for k, v in initial:
            yield k, v

    @staticmethod
    def _has_mapping_key(
            key: object,
            mapping: Mapping[_K, WeakRefNode[_V]],
    ) -> TypeGuard[_K]:
        """
        Return whether ``mapping`` currently accepts ``key`` as one of its keys.

        Purpose:
            Provide a typed lookup boundary for ``object``-shaped key probes,
            such as ``__contains__``, without lying about the key type.

        Contract:
            A ``True`` result means ``key`` is currently a valid lookup object
            for ``mapping`` under Python's hash/equality rules, so a follow-up
            ``mapping.get(key)`` is behaviorally valid.

        Args:
            key:
                Arbitrary object being tested for membership.
            mapping:
                Mapping whose live key set is being queried.

        Returns:
            TypeGuard[_K]:
                ``True`` when ``key`` can be used as a typed lookup key for
                ``mapping``.
        """
        return key in mapping

    def _update_keyword_pairs(
            self,
            kwargs: Mapping[str, _V],
            failures: List[ExceptionGroup[Exception]],
    ) -> None:
        """
        Apply Python ``**kwargs`` updates through the dict's real string-key seam.

        Purpose:
            Keep the generic ``update(...)`` method honest about Python's
            keyword-argument behavior without pretending arbitrary ``_K`` keys
            can arrive through ``**kwargs``.

        Contract:
            - Keyword updates are only valid when this weak dict is currently
              string-keyed.
            - Existing keys are overwritten with the same callback and cleanup
              behavior used by the main update path.

        Args:
            kwargs:
                String-keyed pairs supplied through Python's keyword-argument
                channel.
            failures:
                The caller's list of node callback failures: the group each replaced
                node's callbacks raise is appended, not raised, so `update()` raises
                them once every pair is stored (since 0.2.8345, GitHub #209).

        Returns:
            None.

        Raises:
            TypeError:
                If this weak dict is not currently string-keyed.
            TypeError:
                If a value cannot be weak-referenced (raised by `WeakRefNode`). The
                pairs before it stay applied, and the key's old node, if any, has
                already been fired and cleaned.

        Threading:
            The caller, ``update()``, holds the instance lock. With `auto_prune`
            on, an old node's collect callback re-enters that lock on this thread
            and removes the key's entry before the new node is stored.
        """
        if not kwargs:
            return
        if not _is_string_key_dict(self):
            raise TypeError(
                "WeakConcurrentDict.update() keyword arguments require a string-keyed dictionary."
            )
        for kw_key, value in kwargs.items():
            old = self._dict.get(kw_key)
            if old is not None:
                failure = self._fire_and_clean(old)
                if failure is not None:
                    failures.append(failure)
            self._dict[kw_key] = self._make_node(kw_key, value)

    # -------------------------------------------------------------------------
    # Alt constructors
    # -------------------------------------------------------------------------
    @classmethod
    def fromkeys(
            cls,
            keys: Iterable[_K],
            value: Optional[_V] = None,
            *,
            auto_prune: bool = False,
    ) -> "WeakConcurrentDict[_K, _V]":
        """
        Create a WeakConcurrentDict from an iterable of keys, assigning each to the same value.

        Mirrors ``dict.fromkeys`` semantics (including any TypeError raised if the value cannot
        be weak-referenced).

        Args:
            keys: Iterable of keys.
            value: Value to associate with every key.
            auto_prune: Whether the resulting dict should auto-prune dead entries.

        Raises:
            TypeError:
                If `value` is None or cannot be weak-referenced.

        Returns:
            WeakConcurrentDict[_K, _V]: A new weak dict with the given keys. Values are
                held WEAKLY, so entries vanish as their values are collected.
        """
        if value is None:
            raise TypeError(
                "WeakConcurrentDict.fromkeys() requires a non-None weak-referenceable value."
            )
        items = [(k, value) for k in keys]
        return cls(initial=items, auto_prune=auto_prune)

    # -------------------------------------------------------------------------
    # Internal node helpers
    # -------------------------------------------------------------------------
    def _make_node(self, key: _K, value: _V) -> WeakRefNode[_V]:
        """
        Create a WeakRefNode for this dict, wiring the GC callback with the key it is stored under.

        Contract:
            - Every caller stores the node under `key` at once, and no node ever moves to another key, so
              the key its collect callback carries stays right for the node's life. The callback finds
              its entry with one lookup instead of scanning the map (since 0.2.8345, GitHub #209).

        Args:
            key:
                The key the caller stores the node under.
            value:
                The value to weak-reference. Must support weak references.

        Returns:
            WeakRefNode[_V]: The created node.

        Raises:
            TypeError:
                If the object cannot be weak-referenced.
        """
        return WeakRefNode(value, on_collect=functools.partial(self._on_node_collected, key))

    def _on_node_collected(self, key: _K, node: WeakRefNode[_V]) -> None:
        """
        GC-path callback invoked when a value referent is collected.

        This is called from `WeakRefNode._weakref_callback` when:
            - The referent is about to be finalized.
            - The node has marked itself dead and fired its own callbacks.

        Behavior:
            * If this dict is already cleaned or `auto_prune` is False -> no-op.
            * Otherwise:
              - Acquire the dict lock.
              - Look the node's entry up by the key `_make_node` bound in: one lookup, where until
                0.2.8345 it scanned a copy of the map, so a `clear()` of n auto-pruned nodes cost O(n^2).
              - If `key` still maps to `node`, remove the entry and `cleanup()` the node; a newer node
                under the key, or none, is left alone.

        IMPORTANT:
            This runs on the **GC/finalizer path**, not on a normal app thread.
            If you enable `auto_prune`, you accept that this method may acquire
            the lock in that context. It also runs synchronously on the calling
            thread, under this dict's lock, whenever one of this dict's
            methods calls `node.fire_callbacks()` on a node it removes.
            One error is handled here: a collection racing cleanup, where
            cleanup on another thread deleted the lock after the `_cleaned`
            check passed, makes the lock read raise AttributeError, and the
            callback returns. Any other error propagates to the calling
            `WeakRefNode`, which raises it once its other callbacks ran: on a
            removal path to this dict's method, which finishes its work and
            raises it; on the GC path through `sys.unraisablehook` (since
            0.2.8345, GitHub #209; until then the node swallowed it).

        Args:
            key:
                The key `_make_node` bound in: the key the node was stored under.
            node:
                The node whose referent was collected, or that a removal path fires.

        Returns:
            None.

        Raises:
            Exception: Any error other than the race above, raised to the calling `WeakRefNode`, which
                raises it on, as said above; only a defect raises here.

        Threading:
            Takes the instance lock (reentrant, so a removal path already holding it re-enters). The lock
            object is read once and released through that same reference: cleanup deletes `self._lock`
            right after its own locked block releases the lock, so a second read of the attribute could
            fail while this callback holds the lock, and the lock would never be released.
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

            # One lookup by the bound key; no snapshot or scan of the map ("dict changed size" cannot arise).
            if self._dict.get(key) is node:
                try:
                    node.cleanup()
                finally:
                    self._dict.pop(key, None)
        finally:
            lock.release()

    def _fire_and_clean(self, node: WeakRefNode[_V]) -> Optional[ExceptionGroup[Exception]]:
        """
        Fire the callbacks of a node this dict is removing or replacing, then clean the node.

        Contract:
            - The node is cleaned whatever its callbacks raise.
            - The group its callbacks raised is returned, not raised, so the calling method finishes its
              own work before it raises it (since 0.2.8345, GitHub #209); None when every callback
              succeeded.

        Args:
            node:
                The node taken out of, or about to be replaced in, this dict.

        Returns:
            Optional[ExceptionGroup[Exception]]: The node's callback failures, or None.

        Threading:
            The caller holds the instance lock. With `auto_prune` on, the node's collect callback re-enters
            it on this thread.
        """
        try:
            node.fire_callbacks()
        except ExceptionGroup as failure:
            return failure
        finally:
            node.cleanup()
        return None

    @staticmethod
    def _raise_callback_failures(
            method: str,
            failures: List[ExceptionGroup[Exception]],
            error: Optional[Exception] = None,
    ) -> None:
        """
        Raise what a method that fired several nodes kept, once its work is done.

        Contract:
            - No failures and no error: returns.
            - Failures only: raises one ExceptionGroup holding each failing node's group.
            - An error the method raised itself: re-raised alone when nothing failed before it, else raised
              in one ExceptionGroup with the failures kept before it, so neither is dropped (as a lesser
              conduit's pool return does).

        Args:
            method:
                The method's name, for the group's message.
            failures:
                The groups the fired nodes' callbacks raised, in firing order.
            error:
                The method's own error, when it failed after firing some nodes; None otherwise.

        Returns:
            None, when there is nothing to raise.

        Raises:
            ExceptionGroup: Callbacks of one or more nodes failed, with the method's own error last if it
                failed too.
            Exception: The method's own error, when no callback failed before it.
        """
        if error is not None:
            if not failures:
                raise error
            raise ExceptionGroup(
                f"WeakConcurrentDict.{method}() failed after callbacks of {len(failures)} node(s) failed",
                [*failures, error],
            ) from None
        if failures:
            raise ExceptionGroup(
                f"WeakConcurrentDict.{method}(): callbacks of {len(failures)} node(s) failed", failures
            )

    # -------------------------------------------------------------------------
    # Cleanup
    # -------------------------------------------------------------------------
    def cleanup(self) -> None:
        """
        Deterministically dispose this WeakConcurrentDict.

        Once cleaned:

          * `_cleaned` is set to True.
          * All remaining nodes:
              - Have their callbacks fired via `node.fire_callbacks()`.
              - Are then `cleanup()`-ed.
          * The internal dict is cleared and deleted.
          * The lock is released when the locked teardown ends, then deleted last.
          * The lock is a plain `threading.RLock`, so no lock `cleanup()` runs.

        This method is **idempotent** and thread-safe.

        Its teardown loop walks the live map, unlike `clear()` and `batch_update()`, and that is safe: the
        collect callback each `fire_callbacks()` runs is this dict's `_on_node_collected`, which returns at
        once because `_cleaned` is set before the loop, so no entry is removed while the loop walks.

        A node callback that fails does not stop the teardown: every node is fired and cleaned, the map
        and the lock are deleted, and only then are the failures raised (since 0.2.8345, GitHub #209).

        Raises:
            AttributeError:
                If this call overlaps another cleanup() on another thread and reads the lock after that
                call deleted it; cleaning one dict from two threads at once is the caller's mistake, as
                `Cleanable` documents. A call that starts after cleanup finished returns at once, and one
                already waiting on the lock returns once it gets it.
            ExceptionGroup:
                Callbacks of one or more nodes failed: one group holding each failing node's group, raised
                with the dict fully cleaned.

        Threading:
            Checks `_cleaned`, takes the instance lock and checks again; the whole teardown runs under the
            lock, which is deleted after it is released.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return

            self._cleaned = True

            failures: List[ExceptionGroup[Exception]] = []
            for node in self._dict.values():
                failure = self._fire_and_clean(node)
                if failure is not None:
                    failures.append(failure)
            self._dict.clear()

            del self._dict
        del self._lock
        self._raise_callback_failures("cleanup", failures)

    # -------------------------------------------------------------------------
    # Configuration / state
    # -------------------------------------------------------------------------
    @property
    def id(self) -> str:
        """
        Get the unique identifier for this WeakConcurrentDict instance.

        Returns:
            str: The unique ULID-based identifier.
        """
        return self._id

    @property
    def auto_prune(self) -> bool:
        """
        Whether this dict automatically prunes dead entries.

        Returns:
            bool:
                True if auto-pruning is enabled, False otherwise.
        """
        return self._auto_prune

    @auto_prune.setter
    def auto_prune(self, value: bool) -> None:
        """
        Enable or disable automatic pruning of dead entries.

        Args:
            value:
                If True, dead entries may be removed automatically from GC path
                and from certain read paths. If False, pruning must be done
                manually via :meth:`prune`.

        Raises:
            RuntimeError:
                If this dict has already been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._auto_prune = bool(value)

    def freeze(self) -> None:
        """
        Freeze the dict, forbidding further mutations.

        Once frozen:

          * Mutating methods (`__setitem__`, `pop`, `clear`, `update`, etc.)
            will raise `TypeError`.
          * Some read operations may avoid acquiring the lock, assuming no
            concurrent structural changes from user code.

        NOTE:
            GC may still mark nodes dead in the background. This does not
            violate the "frozen" contract; it only affects liveness of values,
            not explicit user-driven structural changes.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._freeze = True

    def unfreeze(self) -> None:
        """
        Unfreeze the dict, allowing mutations again.

        After calling this, mutating methods behave normally.

        Raises:
            RuntimeError:
                If the dict has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._freeze = False

    @property
    def is_frozen(self) -> bool:
        """
        Check whether the dict is currently frozen.

        Returns:
            bool: True if frozen, False otherwise.
        """
        return self._freeze

    def _ensure_mutable(self) -> None:
        """
        Internal guard ensuring the dict is not frozen.

        Raises:
            TypeError:
                If the dict is currently frozen and a mutation is attempted.
        """
        if self._freeze:
            raise TypeError("Cannot modify a frozen WeakConcurrentDict")

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------
    def _prune_dead_locked(self) -> None:
        """
        Prune all dead nodes from the internal dict.

        This method must be called with `self._lock` already held. It walks a copy of the entries, as
        `_on_node_collected` does, so an entry removed while it walks - by a node's cleanup, or a weakref callback
        re-entering the lock on this thread - cannot break it (GitHub #209, note 7810393574).
        """
        dead_keys: List[_K] = []
        for k, node in list(self._dict.items()):
            if node.dead:
                node.cleanup()
                dead_keys.append(k)

        for k in dead_keys:
            self._dict.pop(k, None)

    def prune(self) -> None:
        """
        Public entry point to prune all dead entries.

        This can be used even if `auto_prune` is False to clean the dict of
        keys whose values have already been collected.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._prune_dead_locked()

    def _snapshot_items(self) -> List[Tuple[_K, WeakRefNode[_V]]]:
        """
        Take a snapshot of the internal dict as a list of (key, node) pairs.

        If `auto_prune` is enabled, dead nodes are pruned during this snapshot.

        Returns:
            list[tuple[_K, WeakRefNode[_V]]]: Snapshot of (key, node) pairs.

        Raises:
            AttributeError:
                If the dict has been cleaned (its mapping and lock are deleted). Every caller calls
                `check_cleaned()` first, so it raises RuntimeError before this.

        Threading:
            Frozen without `auto_prune`: copies the map without the lock; nothing resizes it meanwhile, since
            frozen forbids mutation and the collect callback prunes nothing without `auto_prune`. Otherwise
            prunes (with `auto_prune`) and copies under the instance lock.
        """
        if self._freeze:
            if self._auto_prune:
                with self._lock:
                    self._prune_dead_locked()
                    return list(self._dict.items())
            return list(self._dict.items())

        # Non-frozen path: use the lock.
        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            return list(self._dict.items())

    # -------------------------------------------------------------------------
    # Core CRUD operations
    # -------------------------------------------------------------------------
    def __getitem__(self, key: _K) -> _V:
        """
        Get a value by key, dereferencing the weak node.

        Args:
            key:
                The key to retrieve.

        Returns:
            _V: The live value associated with the key.

        Raises:
            KeyError:
                If the key is not present.
            DeadReferenceError:
                If the underlying value has been collected and not yet pruned.
        """
        self.check_cleaned()

        if self._freeze:
            node = self._dict[key]
            return node.deref(strict=True)

        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            if key not in self._dict:
                raise KeyError(key)
            node = self._dict[key]
            return node.deref(strict=True)

    def __setitem__(self, key: _K, value: _V) -> None:
        """
        Associate a key with a weakly-referenced value.

        Args:
            key:
                The key to set.
            value:
                The new value to store (wrapped in a `WeakRefNode`).

        Contract:
            - A replaced value's node is fired and cleaned first, then the new node is stored. A failure of
              the replaced node's callbacks is raised once the new value is stored (since 0.2.8345, GitHub
              #209).

        Returns:
            None.

        Raises:
            TypeError:
                If the dict is frozen, or if the value is not compatible with
                `WeakRefNode` (e.g., cannot be weak-referenced). In that case a
                replaced node has already been fired and cleaned, and if its
                callbacks failed, both errors are raised in one ExceptionGroup.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                The replaced node's callbacks failed; the new value is stored.

        Threading:
            Runs under the instance lock; with `auto_prune` on, the replaced node's collect callback
            re-enters it on this thread and removes the old entry before the new one is stored.
        """
        self.check_cleaned()
        self._ensure_mutable()

        with self._lock:
            old = self._dict.get(key)
            failures: List[ExceptionGroup[Exception]] = []
            if old is not None:
                failure = self._fire_and_clean(old)
                if failure is not None:
                    failures.append(failure)
            try:
                self._dict[key] = self._make_node(key, value)
            except TypeError as error:
                self._raise_callback_failures("__setitem__", failures, error)
            if failures:
                # One node fired: its own group is raised, as a single-node removal raises it.
                raise failures[0]

    def __delitem__(self, key: _K) -> None:
        """
        Delete an item by key.

        Args:
            key:
                The key to delete.

        Contract:
            - The entry is removed, then its node is fired and cleaned. A failure of the node's callbacks
              is raised after that, the key gone (since 0.2.8345, GitHub #209).

        Returns:
            None.

        Raises:
            TypeError:
                If the dict is frozen.
            KeyError:
                If the key is not present.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                The removed node's callbacks failed; the key is gone.

        Threading:
            Runs under the instance lock.
        """
        self.check_cleaned()
        self._ensure_mutable()

        with self._lock:
            if key not in self._dict:
                raise KeyError(key)
            node = self._dict.pop(key)
            failure = self._fire_and_clean(node)
            if failure is not None:
                raise failure

    def __contains__(self, key: object) -> bool:
        """
        Check if a key is present and its value is still alive.

        Args:
            key:
                The key to check.

        Returns:
            bool:
                True if the key exists and its value is live, False otherwise.

        Raises:
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).

        Threading:
            Frozen: reads without the lock. A collection on another thread can prune the key between the
            membership test and the lookup when `auto_prune` is on, so a missing node reads as False.
            Otherwise: under the instance lock, after a prune when `auto_prune` is on.
        """
        self.check_cleaned()

        if self._freeze:
            if not self._has_mapping_key(key, self._dict):
                return False
            node = self._dict.get(key)
            if node is None:
                return False
            return not node.dead

        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            if not self._has_mapping_key(key, self._dict):
                return False
            node = self._dict.get(key)
            return node is not None and not node.dead

    def clear(self) -> None:
        """
        Remove all entries from the dict.

        All nodes:
          * Have their callbacks fired.
          * Are then cleaned and discarded.

        Contract:
            - Walks a copy of the nodes. With `auto_prune` on, each node's `fire_callbacks()` runs this
              dict's own collect callback (`_on_node_collected`), which removes the node's entry while the
              walk is under way; a walk over the live map raised "dictionary changed size during
              iteration" (GitHub #209).
            - The dict is empty when it returns or raises.
            - A node callback that fails does not stop the walk: every node is fired and cleaned and the
              dict emptied, then the failures are raised (since 0.2.8345, GitHub #209).

        Raises:
            TypeError:
                If the dict is frozen.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                Callbacks of one or more nodes failed: one group holding each failing node's group, raised
                with the dict empty.

        Threading:
            Runs under the instance lock. The collect callback a node fires re-enters that lock on this
            thread (it is reentrant) before it removes the entry.

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_mutable()
        with self._lock:
            failures: List[ExceptionGroup[Exception]] = []
            # A copy: a node's collect callback removes its entry from this dict, on this thread, mid-walk.
            for node in list(self._dict.values()):
                failure = self._fire_and_clean(node)
                if failure is not None:
                    failures.append(failure)
            self._dict.clear()
        self._raise_callback_failures("clear", failures)

    def get(self, key: _K, default: Optional[_V] = None) -> Optional[_V]:
        """
        Return the value for key if it exists and is live, else default.

        Args:
            key:
                The key to look up.
            default:
                The default value to return if the key is not found or the
                value has been collected.

        Returns:
            Optional[_V]: The live value, or `default`.
        """
        self.check_cleaned()

        if self._freeze:
            node = self._dict.get(key)
            if node is None or node.dead:
                return default
            try:
                return node.deref(strict=True)
            except DeadReferenceError:
                return default

        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            node = self._dict.get(key)
            if node is None or node.dead:
                return default
            try:
                return node.deref(strict=True)
            except DeadReferenceError:
                return default

    def pop(self, key: _K, default: Optional[_V] = None) -> _V:
        """
        Remove the specified key and return its value.

        If the key is not found, return `default` if given, otherwise raise
        `KeyError`.

        Args:
            key:
                The key to remove.
            default:
                The default to return if the key is not found.

        Returns:
            _V: The live value associated with the key, or `default` if
            provided and the key is absent.

        Contract:
            - A present key's entry is removed and its node fired and cleaned before this returns or
              raises. A failure of the node's callbacks is raised instead of returning the value (since
              0.2.8345, GitHub #209).

        Raises:
            TypeError:
                If the dict is frozen.
            KeyError:
                If the key is not found and `default` is not provided.
            DeadReferenceError:
                If the key is present but its value has been collected (not yet
                pruned); `default` is returned only for an absent key. The entry
                is removed either way.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                The removed node's callbacks failed: their group, or, when the value
                had also been collected, one group holding both errors.

        Threading:
            Runs under the instance lock.
        """
        self.check_cleaned()
        self._ensure_mutable()

        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            if key not in self._dict:
                if default is not None:
                    return default
                raise KeyError(key)

            node = self._dict.pop(key)
            # Read before the node is fired and cleaned: a cleaned node no longer holds its value.
            value = node.try_get()
            failure = self._fire_and_clean(node)
            return self._value_or_raise("pop", value, failure)

    def _value_or_raise(
            self,
            method: str,
            value: Optional[_V],
            failure: Optional[ExceptionGroup[Exception]],
    ) -> _V:
        """
        Return the value a single-entry removal read, or raise what the removal met.

        Contract:
            - Called after the entry is removed and its node fired and cleaned.
            - A live value and no failure: returned.
            - A collected value (None; this dict stores no None values): DeadReferenceError, or, when the
              node's callbacks failed too, one ExceptionGroup holding both, so neither is dropped.
            - A live value and a failure: the node's group is raised instead of returning the value.

        Args:
            method:
                The removing method's name, for the combined group's message.
            value:
                The value read before the node was cleaned, or None when it had been collected.
            failure:
                The group the node's callbacks raised, or None.

        Returns:
            _V: The live value.

        Raises:
            DeadReferenceError: The value had been collected.
            ExceptionGroup: The node's callbacks failed, alone or with the collected value's error.
        """
        if value is None:
            dead = DeadReferenceError("WeakRefNode target has already been collected.")
            if failure is None:
                raise dead
            raise ExceptionGroup(
                f"WeakConcurrentDict.{method}(): the value was collected and the node's callbacks failed",
                [dead, failure],
            )
        if failure is not None:
            raise failure
        return value

    def popitem(self) -> Tuple[_K, _V]:
        """
        Remove and return an arbitrary ``(key, value)`` pair.

        Returns:
            tuple[_K, _V]: The key and live value removed.

        Contract:
            - The chosen entry is removed and its node fired and cleaned before this returns or raises. A
              failure of the node's callbacks is raised instead of returning the pair (since 0.2.8345,
              GitHub #209).

        Raises:
            TypeError:
                If the dict is frozen.
            KeyError:
                If the dict is empty.
            DeadReferenceError:
                If the chosen entry's value has been collected and not yet
                pruned; the entry is removed.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                The removed node's callbacks failed: their group, or, when the value
                had also been collected, one group holding both errors.

        Threading:
            Runs under the instance lock.
        """
        self.check_cleaned()
        self._ensure_mutable()

        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            if not self._dict:
                raise KeyError("popitem(): dictionary is empty")

            key, node = self._dict.popitem()
            # Read before the node is fired and cleaned: a cleaned node no longer holds its value.
            value = node.try_get()
            failure = self._fire_and_clean(node)
            return key, self._value_or_raise("popitem", value, failure)

    def setdefault(self, key: _K, default: Optional[_V] = None) -> Optional[_V]:
        """
        If key is in the dict and its value is live, return it.

        Otherwise, insert key with a weakly-referenced `default` and return
        `default`.

        Args:
            key:
                The key to look up or insert.
            default:
                The value to use if key is missing.

        Returns:
            Optional[_V]: The existing or newly set live value.

        Contract:
            - A dead entry is overwritten the way `__setitem__` replaces one: its node is fired and
              cleaned, then the default is stored; a failure of that node's callbacks is raised once the
              default is stored (since 0.2.8345, GitHub #209; until then the dead node was dropped
              uncleaned).

        Raises:
            TypeError:
                If the dict is frozen, or if `default` is None.
            TypeError:
                If the `default` cannot be weak-referenced (raised by
                `WeakRefNode`). A dead node it would replace has been fired and
                cleaned by then; if its callbacks failed, both errors are raised in
                one ExceptionGroup.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                The dead node's callbacks failed; the default is stored.

        Threading:
            Runs under the instance lock.
        """
        self.check_cleaned()
        self._ensure_mutable()
        if default is None:
            raise TypeError(
                "WeakConcurrentDict.setdefault() requires a non-None weak-referenceable default."
            )

        with self._lock:
            node = self._dict.get(key)
            failures: List[ExceptionGroup[Exception]] = []
            if node is not None:
                # A non-raising read: a value collected since the lookup reads as None and falls through.
                live = node.try_get()
                if live is not None:
                    return live
                failure = self._fire_and_clean(node)
                if failure is not None:
                    failures.append(failure)

            # Either missing, or dead; overwrite with default
            try:
                self._dict[key] = self._make_node(key, default)
            except TypeError as error:
                self._raise_callback_failures("setdefault", failures, error)
            if failures:
                # One node fired: its own group is raised, as a single-node removal raises it.
                raise failures[0]
            return default

    def update(
            self,
            other: Optional[Union[Mapping[_K, _V], Iterable[Tuple[_K, _V]]]] = None,
            **kwargs: _V,
    ) -> None:
        """
        Update the dict with key/value pairs from another mapping, iterable
        of pairs, or keyword arguments.

        Existing keys are overwritten with new weakly-referenced values.

        Args:
            other:
                Another mapping or iterable of ``(key, value)`` pairs.
            **kwargs:
                Additional key/value pairs supplied as keyword arguments.
                This side channel is only supported for string-keyed weak
                dictionaries because Python always materializes ``**kwargs``
                with ``str`` keys.

        Raises:
            TypeError:
                If the dict is frozen.
            TypeError:
                If any incoming value cannot be weak-referenced.
            TypeError:
                If keyword arguments are supplied to a weak dict whose current
                key surface is not string-keyed.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            ExceptionGroup:
                Callbacks of one or more replaced nodes failed: one group holding
                each failing node's group, raised once every pair is stored (since
                0.2.8345, GitHub #209). When the update itself fails after such a
                failure - a value that cannot be weak-referenced, a malformed pair -
                its error is raised in that group too, with the pairs before it
                stored.

        Returns:
            None.

        Threading:
            Runs under the instance lock; with `auto_prune` on, a replaced node's collect callback re-enters
            it on this thread.
        """
        self.check_cleaned()
        self._ensure_mutable()

        if other is None:
            other = {}

        with self._lock:
            failures: List[ExceptionGroup[Exception]] = []
            try:
                for k, v in self._iter_initial_pairs(other):
                    old = self._dict.get(k)
                    if old is not None:
                        failure = self._fire_and_clean(old)
                        if failure is not None:
                            failures.append(failure)
                    self._dict[k] = self._make_node(k, v)
                self._update_keyword_pairs(kwargs, failures)
            except Exception as error:
                # Re-raised, with any callback failures kept before it: nothing is dropped.
                self._raise_callback_failures("update", failures, error)
        self._raise_callback_failures("update", failures)

    # -------------------------------------------------------------------------
    # Introspection / views
    # -------------------------------------------------------------------------
    def __len__(self) -> int:
        """
        Return the number of entries currently stored.

        If `auto_prune` is enabled, dead entries are removed before counting.

        Returns:
            int: The number of entries (live + any remaining dead if not
            pruned).

        Raises:
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).

        Threading:
            Frozen without `auto_prune`: one read of the map's size, without the lock. Frozen with
            `auto_prune`: counts `_snapshot_items()`, which prunes and copies under the instance lock.
            Otherwise: under the instance lock, after a prune when `auto_prune` is on.
        """
        self.check_cleaned()

        if self._freeze:
            if self._auto_prune:
                # Delegate to snapshot helper for deterministic pruning.
                return len(self._snapshot_items())
            return len(self._dict)

        with self._lock:
            if self._auto_prune:
                self._prune_dead_locked()
            return len(self._dict)

    def __bool__(self) -> bool:
        """
        Truthiness for the dict.

        Returns:
            bool:
                False if the dict is logically empty (or only dead entries
                remain and have been pruned), True otherwise.
        """
        return len(self) != 0

    def __iter__(self) -> Iterator[_K]:
        """
        Iterate over the keys in the dict.

        This uses a snapshot to avoid mutation-during-iteration issues.

        Returns:
            Iterator[_K]: An iterator over the keys.
        """
        self.check_cleaned()
        items = self._snapshot_items()
        keys = [key for key, _ in items]
        return iter(keys)

    def __reversed__(self) -> Iterator[_K]:
        """
        Iterate over keys in reverse insertion order (snapshot).

        Mirrors ``dict.__reversed__`` semantics on a snapshot of keys.

        Contract:
            - Snapshots live (key, node) pairs first (pruning when `auto_prune`
              is on), then yields keys last-to-first. The snapshot is detached,
              so collection during iteration does not resize it.

        Returns:
            Iterator[_K]: Keys in reverse insertion order.

        Raises:
            RuntimeError: If the dict has been cleaned.
        """
        self.check_cleaned()
        items = self._snapshot_items()
        keys = [key for key, _ in reversed(items)]
        return iter(keys)

    def keys(self) -> Collection[_K]:
        """
        Return a dynamic keys view (similar to ``dict.keys()``).

        Returns:
            Collection[_K]: A detached snapshot of keys whose values are still live.
        """
        return _WeakDictKeysView(self)

    def values(self) -> Collection[_V]:
        """
        Return a dynamic values view (similar to ``dict.values()``).

        Returns:
            Collection[_V]: A detached snapshot of live values. Holding the result keeps
                those values alive for as long as you keep it.
        """
        return _WeakDictValuesView(self)

    def items(self) -> Collection[Tuple[_K, _V]]:
        """
        Return a dynamic items view (similar to ``dict.items()``).

        Returns:
            Collection[Tuple[_K, _V]]: A detached snapshot of live key/value pairs.
        """
        return _WeakDictItemsView(self)

    def to_dict(self) -> Dict[_K, _V]:
        """
        Return a shallow snapshot of the dict as a plain Python dict.

        Returns:
            dict[_K, _V]: A new dict mapping keys to live values.

        Raises:
            DeadReferenceError:
                If any node is dead and has not yet been pruned.
        """
        self.check_cleaned()
        return dict(self.items())

    # -------------------------------------------------------------------------
    # Higher-order helpers (map / filter / reduce)
    # -------------------------------------------------------------------------
    def map(
            self, func: Callable[[_K, _V], Tuple[_K, _V]]
    ) -> "WeakConcurrentDict[_K, _V]":
        """
        Apply a function to each (key, value) pair and return a new
        WeakConcurrentDict with the transformed results.

        Args:
            func:
                A function that takes ``(key, value)`` and returns a new
                ``(key, value)`` pair.

        Returns:
            WeakConcurrentDict[_K, _V]:
                A new dictionary with transformed pairs.

        Raises:
            DeadReferenceError:
                If any node is dead while materializing current items.
        """
        self.check_cleaned()
        items = self.items()  # may raise DeadReferenceError

        new_items: List[Tuple[_K, _V]] = []
        for k, v in items:
            new_items.append(func(k, v))
        return WeakConcurrentDict(initial=new_items)

    def filter(
            self, func: Callable[[_K, _V], bool]
    ) -> "WeakConcurrentDict[_K, _V]":
        """
        Filter items based on a predicate and return a new WeakConcurrentDict.

        Args:
            func:
                Predicate of the form ``func(key, value) -> bool``. Items for
                which this returns True are retained.

        Returns:
            WeakConcurrentDict[_K, _V]:
                A new dictionary containing only items where the predicate
                returned True.

        Raises:
            DeadReferenceError:
                If any node is dead while materializing current items.
        """
        self.check_cleaned()

        new_items: List[Tuple[_K, _V]] = []
        for k, v in self.items():
            if func(k, v):
                new_items.append((k, v))
        return WeakConcurrentDict(initial=new_items)

    def reduce(
            self,
            func: Callable[[Any, Tuple[_K, _V]], Any],
            initial: Optional[Any] = None,
    ) -> Any:
        """
        Reduce the (key, value) pairs to a single result.

        Args:
            func:
                Callable of the form ``func(accumulator, (key, value)) -> Any``.
            initial:
                Optional initial accumulator value. If omitted, the reduction
                starts from the first item.

        Returns:
            Any: The final accumulated value.

        Raises:
            TypeError:
                If the dict is empty and `initial` is None.
            DeadReferenceError:
                If any node is dead while materializing current items.
        """
        self.check_cleaned()
        items = self.items()  # may raise DeadReferenceError

        if not items and initial is None:
            raise TypeError("reduce() of empty WeakConcurrentDict with no initial value")

        def pairwise_reduce(acc: Any, kv: Tuple[_K, _V]) -> Any:
            return func(acc, kv)

        if initial is None:
            return functools.reduce(pairwise_reduce, items)
        return functools.reduce(pairwise_reduce, items, initial)

    def batch_update(self, func: Callable[[Dict[_K, _V]], None]) -> None:
        """
        Perform a batch mutation under a single lock acquisition.

        This method materializes a strong `dict[key, value]` snapshot, lets
        the caller mutate that snapshot, then replaces all entries in this
        WeakConcurrentDict with new nodes wrapping the mutated values.

        Args:
            func:
                A callable that receives a **strongly-referenced** plain dict
                of the current live contents. It may mutate this dict
                arbitrarily.

                Signature:
                    ``func(values: dict[_K, _V]) -> None``

        Contract:
            - Until `func` returns, the only change is the prune of dead entries that materializing the
              snapshot runs when `auto_prune` is on; an error from materializing or from `func` leaves the
              live entries as they were.
            - Then tears the old nodes down, walking a copy of them. With `auto_prune` on, each node's
              `fire_callbacks()` runs this dict's own collect callback (`_on_node_collected`), which removes
              the node's entry while the walk is under way; a walk over the live map raised "dictionary
              changed size during iteration" (GitHub #209).
            - Then rebuilds every entry from the mutated snapshot, each value in a new node.

        Raises:
            TypeError:
                If the dict is frozen.
            DeadReferenceError:
                If a dead node is encountered while materializing current
                items before the batch update.
            RuntimeError:
                If the dict has been cleaned (`check_cleaned`).
            TypeError:
                If a value `func` leaves in the snapshot cannot be weak-referenced (raised by `WeakRefNode`).
                The old entries are torn down by then, so the dict keeps only the entries rebuilt before it;
                if old nodes' callbacks failed, it is raised in one ExceptionGroup with their groups.
            Exception:
                Whatever `func` raises, with the live entries unchanged.
            ExceptionGroup:
                Callbacks of one or more old nodes failed: one group holding each failing node's group,
                raised once every entry is rebuilt (since 0.2.8345, GitHub #209).

        Threading:
            One acquisition of the instance lock covers the whole call: `func` runs under it, and the collect
            callbacks the teardown fires re-enter it on this thread (it is reentrant).

        Returns:
            None.
        """
        self.check_cleaned()
        self._ensure_mutable()

        with self._lock:
            # Materialize current live values (may raise DeadReferenceError).
            live_items = self.items()
            strong: Dict[_K, _V] = {k: v for k, v in live_items}

            # Let caller mutate this strong snapshot.
            func(strong)

            # Tear down old nodes. A copy: a node's collect callback removes its entry from this dict, on this
            # thread, mid-walk.
            failures: List[ExceptionGroup[Exception]] = []
            for node in list(self._dict.values()):
                failure = self._fire_and_clean(node)
                if failure is not None:
                    failures.append(failure)
            self._dict.clear()

            # Rebuild from mutated values.
            try:
                for k, v in strong.items():
                    self._dict[k] = self._make_node(k, v)
            except TypeError as error:
                self._raise_callback_failures("batch_update", failures, error)
        self._raise_callback_failures("batch_update", failures)

    # -------------------------------------------------------------------------
    # Copying
    # -------------------------------------------------------------------------
    def copy(self) -> "WeakConcurrentDict[_K, _V]":
        """
        Return a shallow copy of this WeakConcurrentDict.

        The new dict contains the same live values, each wrapped in a new
        `WeakRefNode`.

        Returns:
            WeakConcurrentDict[_K, _V]: A new WeakConcurrentDict instance.
        """
        self.check_cleaned()
        return WeakConcurrentDict(
            initial=self.items(),  # re-wrap values
            auto_prune=self._auto_prune,
        )

    def __copy__(self) -> "WeakConcurrentDict[_K, _V]":
        """
        Shallow copy support for :mod:`copy`.

        Returns:
            WeakConcurrentDict[_K, _V]: A shallow copy of this dict.
        """
        return self.copy()

    def __deepcopy__(self, memo: dict) -> "WeakConcurrentDict[_K, _V]":
        """
        Return a deep copy of this WeakConcurrentDict.

        Args:
            memo:
                Memoization dictionary used by :mod:`copy` to avoid duplicating
                shared objects and handle cycles.

        Returns:
            WeakConcurrentDict[_K, _V]:
                A new WeakConcurrentDict containing deep-copied values.
        """
        self.check_cleaned()
        deep_items: List[Tuple[_K, _V]] = []
        for k, v in self.items():
            deep_items.append((deepcopy(k, memo), deepcopy(v, memo)))
        return WeakConcurrentDict(
            initial=deep_items,
            auto_prune=self._auto_prune,
        )

    # -------------------------------------------------------------------------
    # Dunder & identity
    # -------------------------------------------------------------------------
    def __repr__(self) -> str:
        """
        Return a debug representation of the WeakConcurrentDict.

        Dead entries are represented as ``'<dead>'`` to avoid raising during
        repr generation.
        """
        self.check_cleaned()
        parts: List[str] = []
        for k, node in self._snapshot_items():
            val = node.deref(strict=False)
            display = val if val is not None else "<dead>"
            parts.append(f"{k!r}: {display!r}")
        inner = ", ".join(parts)
        return f"{self.__class__.__name__}({{{inner}}})"

    def __str__(self) -> str:
        """
        Return a user-facing string representation of the current live snapshot.

        Contract:
            - Renders `to_dict()`, so a dead-but-unpruned entry raises
              `DeadReferenceError` (unlike `__repr__`, which shows `<dead>`).

        Returns:
            str: `str()` of the live-value snapshot dict.

        Raises:
            RuntimeError: If the dict has been cleaned.
            DeadReferenceError: If a dead entry is met before pruning.
        """
        self.check_cleaned()
        return str(self.to_dict())

    def __eq__(self, other: object) -> bool:
        """
        Equality comparison with another WeakConcurrentDict or a plain dict.

        Two WeakConcurrentDict instances are considered equal if their
        `to_dict()` snapshots (live values only) are equal.

        Args:
            other:
                The object to compare against.

        Returns:
            bool: True if equal, False otherwise.
        """
        if isinstance(other, WeakConcurrentDict):
            # Compare snapshots of live values.
            return self.to_dict() == other.to_dict()
        if isinstance(other, dict):
            return self.to_dict() == other
        return False

    def __or__(
            self,
            other: Union[WeakConcurrentDict[_K, _V], Mapping[_K, _V], Iterable[Tuple[_K, _V]]],
    ) -> "WeakConcurrentDict[_K, _V]":
        """
        Merge this dict with another mapping or iterable into a new weak dict.

        Contract:
            - Builds a NEW weak dict from this dict's live items followed by
              `other`'s, so `other` wins on key conflicts (last-write). Values
              are re-wrapped and held weakly.

        Args:
            other:
                Mapping, pair-iterable, or `WeakConcurrentDict` to merge in.

        Returns:
            WeakConcurrentDict[_K, _V]: The merged new weak dict.

        Raises:
            RuntimeError: If the dict has been cleaned.
        """
        self.check_cleaned()
        if other is None:
            other = {}
        merged: List[Tuple[_K, _V]] = list(self.items())
        if isinstance(other, WeakConcurrentDict):
            merged.extend(list(other.items()))
        else:
            merged.extend(
                list(
                    self._iter_initial_pairs(other)
                )
            )
        return WeakConcurrentDict(initial=merged, auto_prune=self._auto_prune)

    def __ior__(
            self,
            other: Union[WeakConcurrentDict[_K, _V], Mapping[_K, _V], Iterable[Tuple[_K, _V]]],
    ) -> "WeakConcurrentDict[_K, _V]":
        """
        In-place merge (`|=`) with another mapping or iterable.

        Contract:
            - Delegates to `update(...)`, so `other` overwrites existing keys in
              place and the incoming values are held weakly. Returns self.

        Args:
            other:
                Mapping, pair-iterable, or `WeakConcurrentDict` to merge in.

        Returns:
            WeakConcurrentDict[_K, _V]: This dict, mutated in place.

        Raises:
            TypeError: If the dict is frozen.
            RuntimeError: If the dict has been cleaned.
        """
        if isinstance(other, WeakConcurrentDict):
            self.update(other.to_dict())
        else:
            self.update(other)
        return self

    def __ror__(
            self,
            other: Union[WeakConcurrentDict[_K, _V], Mapping[_K, _V], Iterable[Tuple[_K, _V]]],
    ) -> "WeakConcurrentDict[_K, _V]":
        """
        Right-hand merge to support ``mapping | WeakConcurrentDict`` (PEP 584 style).

        The right-hand operand (``self``) wins on key conflicts, mirroring built-in dict behavior.

        Contract:
            - Builds the left operand first, then merges self over it, so self's
              keys win. The result is a NEW weak dict.

        Args:
            other:
                Left-hand mapping/iterable in `other | self`.

        Returns:
            WeakConcurrentDict[_K, _V]: The merged new weak dict.

        Raises:
            RuntimeError: If the dict has been cleaned.
        """
        # Build from the left operand first, then merge self so our keys win.
        if isinstance(other, WeakConcurrentDict):
            left = other.copy()
        else:
            left = WeakConcurrentDict(initial=other, auto_prune=self._auto_prune)
        return left.__or__(self)

    def __ne__(self, other: object) -> bool:
        """
        Inequality comparison.

        Args:
            other:
                The object to compare against.

        Returns:
            bool: True if not equal, False otherwise.
        """
        return not self.__eq__(other)

    # -------------------------------------------------------------------------
    # Context managers
    # -------------------------------------------------------------------------
    def __enter__(self) -> "WeakConcurrentDict[_K, _V]":
        """
        Enter the runtime context for this dict.

        This acquires the internal lock and returns the dict itself, allowing:

            with weak_dict:
                # direct, locked usage

        **Warning**:
            Within the context, you are responsible for avoiding long/blocking
            operations while holding the lock.

        Returns:
            WeakConcurrentDict[_K, _V]: This instance.

        Raises:
            RuntimeError:
                If the dict has already been cleaned.
        """
        self.check_cleaned()
        self._lock.acquire()
        return self

    def __exit__(
            self,
            exc_type: Optional[type[BaseException]],
            exc_val: Optional[BaseException],
            exc_tb: Optional[TracebackType],
    ) -> None:
        """
        Exit the runtime context for this dict.

        This releases the internal lock acquired in `__enter__`.

        Contract:
            - Always releases the lock; a spurious release `RuntimeError` is
              swallowed. Never suppresses exceptions from the with-body.

        Args:
            exc_type:
                Exception type, if any.
            exc_val:
                Exception instance, if any.
            exc_tb:
                Traceback object, if any.

        Returns:
            None.
        """
        try:
            self._lock.release()
        except RuntimeError:
            # In case it's already released or cleaned.
            pass
