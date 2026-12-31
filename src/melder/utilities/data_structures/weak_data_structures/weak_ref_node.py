import weakref
from typing import Generic, TypeVar, Optional, Callable, List, Any, Literal, overload



# Melder Imports
from melder.utilities.custom_exceptions.dead_reference_error import DeadReferenceError
from melder.utilities.helpers.ulid_factory import new_ulid
from melder.utilities.general_base.cleanable import Cleanable

_T = TypeVar("_T")
_OnCollect = Callable[["WeakRefNode[_T]"], None]


class WeakRefNode(Cleanable, Generic[_T]):
    """
    WeakRefNode
    ===========

    A reusable weak-reference node for weak data structures, with
    phantom-style Garbage Collection (GC) notification.

    This node wraps a single object, allowing it to be garbage collected while still
    notifying the container about its death.

    **Responsibilities:**
    * **Reference:** Holds a weak reference to a target object.
    * **Liveness Tracking:** Tracks when the target is collected (`dead` / `is_alive()`).
    * **Access:** Provides safe accessors like `try_get()` and `get()`.
    * **Mutation:** Supports updating the reference target (`set()`, `swap()`, `cas()`).
    * **Callbacks:** Fires a single `on_collect` callback (for the parent container) and additional callbacks when the referent is GC'd.

    **Concurrency & GC Notes:**
    * **No Internal Lock:** External synchronization is the responsibility of the owning container (e.g., `WeakConcurrentList`).
    * **GC Path:** The weakref callback runs on the GC path. Callbacks should be small, and should only grab
      locks if the risks are understood and accepted by the container's design. An error a callback raises is
      reported, never swallowed (see TWO CALLBACK KINDS, ONE FIRING).

    **Cleanable Contract:**
    * **`cleanup()`:** Clears the weakref and all callbacks, marking the node as dead and cleaned. This operation is idempotent.

    IT OWNS NO LOCK, AND THAT IS DELIBERATE:
        This node is the shared building block of every weak container, and each
        container already holds its own lock around structural work. Giving the
        node a second lock would put a nested acquisition on every element
        operation and create a lock-ordering surface between container and node
        for no gain. Synchronization is therefore the OWNING CONTAINER's job -
        a node used outside a container is unsynchronized by design.

    THE GC PATH IS NOT YOUR THREAD:
        The weakref callback fires on whatever thread ran the collection, at an
        arbitrary point in that thread's execution. Anything reached from
        `on_collect` must be small and reentrancy-tolerant. No caller exists
        there to receive an error, so Python reports one through
        `sys.unraisablehook`, as it does for any weakref callback.
        Grabbing a lock there is possible but is a decision the CONTAINER makes
        knowingly - a callback that blocks on a lock held by the collecting
        thread deadlocks the interpreter's cleanup, not just this container.

    TWO CALLBACK KINDS, ONE FIRING:
        - `on_collect` is the single parent-container notification.
        - Additional registered callbacks are the caller's own hooks.
        Both fire exactly once per referent lifetime. `has_fired` records that
        it happened, so a container can distinguish "never had a referent" from
        "had one and lost it". Every callback runs even when an earlier one
        raises; once all ran, their errors are raised together as one
        ExceptionGroup - to the caller of `fire_callbacks()`, or, on the GC path,
        to `sys.unraisablehook` (since 0.2.8345, GitHub #209; until then each
        error was swallowed).

    Owned State:
        - The `weakref.ref` to the target, the dead/fired flags, an id, and the
          callback set. The REFERENT is explicitly not owned - not extending its
          lifetime is the entire purpose.

    Registration:
        Exported for direct construction and use (owner ruling 2026-07-19).

    Subsystem Context:
        The element type underneath all three weak containers in
        `utilities/data_structures/weak_data_structures/` -
        `WeakConcurrentDict` (as its values), `WeakConcurrentList`, and
        `WeakConcurrentSet`. Every liveness rule those containers expose is
        really this node's behaviour surfaced through their APIs, which is why
        their `auto_prune` and dead-entry semantics all read the same.

    System Context:
        Substrate-level, outside the DGR boot order. It is the mechanism behind
        `DeadReferenceError`: a container asks a node for a live referent, the
        node has none, and the caller learns their object is gone rather than
        silently receiving None.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Weak-reference cell with GC notification - the element type inside every
        weak container. Holds no lock: the owning container synchronizes it. Its on_collect
        callback runs on whichever thread frees the referent, so anything it touches must be small;
        a callback's error is raised after every callback ran, never swallowed.
    """


    __slots__ = (
            Cleanable.__slots__
            + [
                "_ref",
                "_id",
                "_dead",
                "_on_collect",
                "_callbacks",
                "_phantom_fired",
            ]
    )

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def __init__(
            self,
            target: _T,
            on_collect: Optional[_OnCollect] = None,
    ) -> None:
        """
        Initialize a WeakRefNode.

        Args:
            target (_T):
                The object to weakly reference. Must be weak-referenceable.
            on_collect (Optional[_OnCollect], optional):
                Optional parent/container callback invoked when the referent is collected.
                Defaults to None. This is fired from the GC weakref callback.

        Raises:
            TypeError: If the `target` object does not support weak references.

        Returns:
            None.
        """
        super().__init__()
        self._id: str = new_ulid()
        self._dead: bool = False
        self._on_collect: Optional[_OnCollect] = on_collect
        self._callbacks: List[_OnCollect] = []
        self._phantom_fired: bool = False

        try:
            # Attach our GC callback
            self._ref: Optional[weakref.ref[_T]] = weakref.ref(
                target, self._weakref_callback
            )
        except TypeError as e:
            raise TypeError(
                f"WeakRefNode can only wrap objects that support weak references; "
                f"got {type(target).__name__!r}"
            ) from e

    # ------------------------------------------------------------------
    # Weakref callback (phantom signal)
    # ------------------------------------------------------------------
    def _weakref_callback(self, _wr: weakref.ref[_T]) -> None:
        """
        Internal weakref callback invoked by Python's GC when the referent is about to be finalized.

        This method:
        * Returns at once on a cleaned node.
        * Marks `_dead = True` and `_phantom_fired = True`.
        * Takes every registered callback out, then runs them all (`_run_callbacks`): `on_collect`, then
          the added callbacks.

        NOTE: This runs on the GC cleanup path, on whichever thread freed the referent, where no caller can
        receive an error. A callback's error is not swallowed (since 0.2.8345, GitHub #209): every callback
        still runs, and their errors are raised together, which Python reports through `sys.unraisablehook`.

        Args:
            _wr: The dead weak reference Python passes in; unused.

        Returns:
            None.

        Raises:
            ExceptionGroup: One or more callbacks raised; it holds each of their errors. Python reports it
                through `sys.unraisablehook`, and it reaches no caller.
        """
        if self._cleaned:
            return

        self._dead = True
        self._phantom_fired = True

        # Snapshot and clear callbacks before invoking
        parent_cb = self._on_collect
        extra_cbs = list(self._callbacks)
        self._on_collect = None
        self._callbacks.clear()

        self._run_callbacks(parent_cb, extra_cbs)

    def _run_callbacks(
            self,
            parent_cb: Optional[Callable[[WeakRefNode[_T]], None]],
            extra_cbs: List[Callable[[WeakRefNode[_T]], None]],
    ) -> None:
        """
        Run the callbacks a firing took out, every one of them, then raise their errors together.

        Contract:
            - Runs `parent_cb`, when set, then each of `extra_cbs` in registration order. A callback that
              raises does not stop the ones after it.
            - No error is dropped. The broad catch below exists only to keep running the rest: once every
              callback ran, the kept errors are raised as one ExceptionGroup, in the order the callbacks ran
              (since 0.2.8345, GitHub #209; until then each was swallowed).

        Args:
            parent_cb: The container's collect callback, or None when it has none.
            extra_cbs: The added callbacks, already taken out of this node.

        Returns:
            None.

        Raises:
            ExceptionGroup: One or more callbacks raised; it holds each `Exception` they raised.

        Threading:
            Runs on the calling thread - on the GC path, the thread that freed the referent - and takes no
            lock; the callbacks take what they need.
        """
        errors: List[Exception] = []

        # Parent/container callback
        if parent_cb is not None:
            try:
                parent_cb(self)
            except Exception as error:
                # Kept, not swallowed: raised below with the others once every callback ran.
                errors.append(error)

        # Extra per-node callbacks
        for cb in extra_cbs:
            try:
                cb(self)
            except Exception as error:
                # Kept, not swallowed: raised below with the others once every callback ran.
                errors.append(error)

        if errors:
            raise ExceptionGroup(f"{len(errors)} WeakRefNode callback(s) failed", errors)

    # ------------------------------------------------------------------
    # Core lifecycle
    # ------------------------------------------------------------------
    def cleanup(self) -> None:
        """
        Deterministically tears down this node, clearing all references and resources.

        This method is idempotent.

        Contract:
            - Clears the weak reference and callback storage.
            - Marks the node dead and cleaned.
            - Does not fire callbacks implicitly; explicit removal paths remain
              responsible for `fire_callbacks()` when that behavior is needed.

        Returns:
            None.
        """
        if self._cleaned:
            return

        self._cleaned = True
        self._ref = None
        self._on_collect = None
        self._callbacks.clear()
        self._dead = True

    @property
    def id(self) -> str:
        """
        Returns the unique identifier for this node, useful for debugging or telemetry.

        Contract:
            - Stable ULID assigned at construction, independent of referent
              liveness and never reassigned. It is the SOLE basis of `__eq__`
              and `__hash__`, so a node stays hashable and comparable even
              after its referent is collected.

        Returns:
            str: The ULID identifier.
        """
        return self._id

    # ------------------------------------------------------------------
    # Liveness & access (SyncWeakRef-style)
    # ------------------------------------------------------------------
    @property
    def dead(self) -> bool:
        """
        Returns True if the underlying object has been collected, the weakref is cleared, or the node has been explicitly cleaned.

        Contract:
            - LATCHING side effect: this is a property read, but the first
              time it observes the referent gone (weakref cleared or
              returning None) it sets `_dead=True` permanently. Deadness is
              therefore one-way and memoized - a node never reports alive
              again once it has reported dead.

        Returns:
            bool: True if the referent is dead, False otherwise.
        """
        if self._dead:
            return True
        if self._ref is None:
            self._dead = True
            return True
        if self._ref() is None:
            self._dead = True
            return True
        return False

    @property
    def has_fired(self) -> bool:
        """
        Returns True if the GC/phantom callback has fired at least once (i.e., the referent was collected).

        Contract:
            - Records that the GC path fired: the referent was collected. An
              explicit `fire_callbacks()` does not set it, so a callback can tell
              a collection from a removal (the RiftSpace workstation's hook
              publishes only on a collection), and a container can distinguish
              "never had a referent" from "had one and lost it". Set once;
              only `set()` re-seeding a fresh referent clears it back to False.

        Returns:
            bool: True if the GC callback fired.
        """
        return self._phantom_fired

    def is_alive(self) -> bool:
        """
        Returns whether the underlying object is still alive.

        Contract:
            - Exact negation of `dead`, so it inherits the same LATCHING side
              effect: calling it can permanently mark the node dead the first
              time it observes a collected referent.

        Returns:
            bool: True if the referent exists and the node has not been marked
            dead.
        """
        return not self.dead

    def try_get(self) -> Optional[_T]:
        """
        Returns the underlying object if it is still alive.

        Contract:
            - Non-raising counterpart to `get()`: returns None when the node
              is dead instead of raising `DeadReferenceError`.
            - Reads `dead`, so it shares that read's latching side effect.

        Returns:
            Optional[_T]: The live object, or None when the node has already
            gone dead.
        """
        if self._ref is None or self.dead:
            return None
        return self._ref()

    def get(self) -> _T:
        """
        Returns the underlying object.

        Returns:
            _T: The live object.

        Raises:
            DeadReferenceError: If the target has already been collected.
        """
        if self._ref is None or self.dead:
            raise DeadReferenceError("WeakRefNode target has already been collected.")

        obj = self._ref()
        if obj is None:
            self._dead = True
            raise DeadReferenceError("WeakRefNode target has already been collected.")
        return obj

    @property
    def snapshot(self) -> _T:
        """
        Return the current live referent using the strict `get()` contract.

        Returns:
            _T:
                The current live referent.

        Raises:
            DeadReferenceError:
                If the target has already been collected.
        """
        return self.get()

    # ------------------------------------------------------------------
    # Mutating the reference (container must serialize externally)
    # ------------------------------------------------------------------
    def set(self, obj: _T) -> None:
        """
        Forcefully updates the weak reference target, replacing the underlying weakref with a new one pointing at `obj`.

        The same GC callback remains attached.

        Args:
            obj (_T): The new object to weakly reference.

        Raises:
            RuntimeError: If attempting to set the target on a cleaned node.
            TypeError: If the new object does not support weak references.

        Returns:
            None.
        """
        if self._cleaned:
            raise RuntimeError("Cannot set target on a cleaned WeakRefNode.")

        try:
            self._ref = weakref.ref(obj, self._weakref_callback)
        except TypeError as e:
            raise TypeError(
                f"WeakRefNode can only wrap objects that support weak references; "
                f"got {type(obj).__name__!r}"
            ) from e
        self._dead = False
        self._phantom_fired = False

    def swap(self, new: _T) -> Optional[_T]:
        """
        Replaces the target and returns the previous live value (if any).

        Contract:
            - Reads the old live value via `try_get()` (None if already dead),
              then installs `new` via `set()`, which clears the dead/fired
              flags. Not atomic against concurrent access - the owning
              container must serialize.

        Args:
            new (_T): The new object to weakly reference.

        Returns:
            Optional[_T]: The previous live object, or None if it was already
            dead.

        Raises:
            RuntimeError: If the node has been cleaned (propagated from `set()`).
            TypeError: If `new` does not support weak references (from `set()`).
        """
        old = self.try_get()
        self.set(new)
        return old

    def cas(self, expected: _T, new: _T) -> bool:
        """
        Compare-and-set operation on the underlying live object identity.

        If the current live object is the `expected` object (by identity `is`), it is replaced with `new`.

        Args:
            expected (_T): The expected object identity.
            new (_T): The new object to set if the comparison succeeds.

        Returns:
            bool: True if the object was replaced, False otherwise.

        Raises:
            RuntimeError: If attempting to perform `cas()` on a cleaned node.
        """
        if self._cleaned:
            raise RuntimeError("Cannot perform cas() on a cleaned WeakRefNode.")

        current = self.try_get()
        if current is expected and current is not None:
            self.set(new)
            return True
        return False

    # ------------------------------------------------------------------
    # Functional helpers
    # ------------------------------------------------------------------
    def transform(self, fn: Callable[[_T], Any]) -> Any:
        """
        Applies a read-only transform to the referenced live object.

        Args:
            fn (Callable[[_T], Any]): The function to apply to the live object.

        Returns:
            Any: The result of the function call.

        Raises:
            DeadReferenceError: If the object is dead.
        """
        obj = self.get()
        return fn(obj)

    def map(self, fn: Callable[[_T], Any]) -> Any:
        """
        Apply `fn` to the current live referent.

        Contract:
            - Preserves the historical alias semantics of `map = transform`.
            - Uses the same strict live-reference contract as `transform()`.

        Args:
            fn:
                Callable applied to the live referent.

        Returns:
            Any:
                Value returned by `fn`.

        Raises:
            DeadReferenceError:
                If the referent has already been collected.
        """
        return self.transform(fn)

    @overload
    def deref(self, *, strict: Literal[True] = True) -> _T:
        ...

    @overload
    def deref(self, *, strict: Literal[False]) -> Optional[_T]:
        ...

    def deref(self, *, strict: bool = True) -> Optional[_T]:
        """
        Convenience helper to retrieve the target via `try_get()` / `get()`.

        Args:
            strict (bool):
                - If True (default), raises `DeadReferenceError` if the object is gone.
                - If False, returns None if the object is gone.

        Returns:
            Optional[_T]: The target object, or None if not found and `strict=False`.

        Raises:
            DeadReferenceError: If `strict=True` and the object is dead.
        """
        if strict:
            return self.get()
        return self.try_get()

    # ------------------------------------------------------------------
    # Callback management
    # ------------------------------------------------------------------
    def add_callback(self, cb: _OnCollect) -> None:
        """
        Register an additional callback for GC-path or explicit callback firing.

        Args:
            cb (_OnCollect): The callback function.

        Raises:
            RuntimeError: If attempting to add a callback to a cleaned node.

        Returns:
            None.
        """
        if self._cleaned:
            raise RuntimeError("Cannot add callback to a cleaned WeakRefNode.")
        if cb is not None:
            self._callbacks.append(cb)

    def fire_callbacks(self) -> None:
        """
        Manually invoke all registered callbacks once, then clear them.

        This allows a container to force firing callbacks in a controlled
        context instead of waiting for GC.

        Contract:
            - ONCE-ONLY: snapshots and clears `on_collect` plus the extra
              callbacks BEFORE invoking, so a later GC firing cannot run them
              a second time. A no-op when nothing is registered.
            - EVERY CALLBACK RUNS: a callback that raises does not stop the
              rest; once all ran, their errors are raised together as one
              ExceptionGroup, as on the GC path (since 0.2.8345, GitHub #209;
              until then each was swallowed).
            - Does NOT mark the node dead; this is the explicit-removal firing
              path, distinct from the GC `_weakref_callback`.

        Returns:
            None.

        Raises:
            ExceptionGroup: One or more callbacks raised; it holds each of their errors, and the callbacks
                are gone from this node either way.
        """
        if not self._callbacks and self._on_collect is None:
            return

        parent_cb = self._on_collect
        extra_cbs = list(self._callbacks)

        # Clear them so they can only fire once in the explicit path
        self._on_collect = None
        self._callbacks.clear()

        # Parent callback, then the extra per-node callbacks: all run, then their errors are raised together.
        self._run_callbacks(parent_cb, extra_cbs)

    # ------------------------------------------------------------------
    # Dunder & identity
    # ------------------------------------------------------------------
    def __repr__(self) -> str:
        """
        Return a debug-oriented representation of this node.

        Contract:
            - Reads `self.dead` to show state, so calling `repr()` can LATCH
              the node dead as a side effect (see `dead`). Intended for
              debugging and telemetry only.

        Returns:
            str: Representation showing node id, liveness state, and phantom
            status.
        """
        state = "dead" if self.dead else "alive"
        phantom = ", phantom_fired=True" if self._phantom_fired else ""
        return f"WeakRefNode(id={self._id!r}, state={state}{phantom})"

    def __eq__(self, other: Any) -> bool:
        """
        Equality comparison (``==``) based on **node identity**, not referent value.

        Two WeakRefNode instances are considered equal if and only if they
        represent the same logical node (i.e., they share the same ULID-based
        identifier). The liveness or identity of the underlying referent is
        not taken into account for equality.

        This design keeps the equality contract consistent with ``__hash__``,
        which is also derived solely from the node's ID.

        Args:
            other (Any): The object to compare against.

        Returns:
            bool: True if ``other`` is a WeakRefNode with the same internal ID,
                  False otherwise.
        """
        if isinstance(other, WeakRefNode):
            return self._id == other._id
        return False

    def __hash__(self) -> int:
        """
        Return a stable, node-identity-based hash.

        The hash is derived solely from this node's ULID identifier and does
        not depend on the underlying referent's liveness or value. This means:

        * The hash never changes over the lifetime of the node.
        * The hash remains valid even after the referent is garbage-collected.
        * The ``__eq__`` / ``__hash__`` contract is honored because equality
          also uses the node ID.

        Returns:
            int: Stable hash value for this node's identifier.
        """
        return hash(self._id)
