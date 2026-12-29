import threading
import time
from typing import Callable, Dict, Iterable, List, Optional, ClassVar

from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.synchronization.creation_gate import CreationGate

class CreationGateController(Cleanable):
    """
    Central registry and control plane for CreationGate instances.

    Purpose:
        Provide one orchestration surface for creation gates across two scopes:

        - Conduit-scope gates indexed by
          root_conduit_id -> conduit_id -> CreationGate and a reverse
          conduit_id -> root_conduit_id map.
        - Spell-index gates keyed by index_id.

        This split allows the same gate primitive to be reused for both
        conduit-level meld entry control and spell-level creation-context
        lifecycle control while keeping independent registries.

    Contract:
        - Each registry key must be non-empty and unique within its registry.
        - Missing-key lookups return None.
        - Missing-key count/drain operations are no-ops returning zero/None.
        - enable_all / disable_all fan out to both registries.
        - Every public method except `cleanup()` enforces check_cleaned();
          `cleanup()` guards on its own `_cleaned` flag for idempotence instead.

    Responsibilities:
        - Own two independent gate registries: conduit-scope and spell-index.
        - Resolve a conduit to its root so lineage-wide operations can fan out.
        - Aggregate active-ticket counts across a conduit, a lineage, or all.
        - Drive bulk enable/disable and close-and-drain over whole lineages.
        - Close a root's lineage and its Book's index gates for its teardown, and
          wait for the work inside under one deadline (`close_for_teardown`,
          0.2.8331, C10 of GitHub #209).

    TWO REGISTRIES, ONE PRIMITIVE:
        The same `CreationGate` is reused for two unrelated scopes, kept in
        separate maps so neither can shadow the other:

        - CONDUIT scope, two-level: `root_conduit_id -> conduit_id -> gate`,
          plus a reverse `conduit_id -> root_conduit_id` index. The two-level
          shape is what makes "drain this whole lineage" a single fan-out rather
          than a search, and the reverse map is what lets a caller holding only
          a conduit id find its lineage without walking every root.
        - SPELL-INDEX scope, flat: `index_id -> gate`, guarding
          creation-context lifecycle rather than meld entry.

    Contract:
        - Each registry key must be non-empty and unique within its registry.
        - Missing-key lookups return None.
        - Missing-key count/drain operations are no-ops returning zero/None.
        - enable_all / disable_all fan out to both registries.
        - Every public method except `cleanup()` enforces check_cleaned();
          `cleanup()` guards on its own `_cleaned` flag for idempotence instead.

    MISSING KEYS ARE NOT ERRORS:
        Lookups return None and count/drain verbs no-op rather than raising.
        That is deliberate for a control plane: gates come and go with conduits,
        so a drain issued against a lineage that has already torn itself down
        should be a quiet success, not an exception the caller must catch. The
        strictness lives at REGISTRATION instead - duplicate or empty keys
        refuse loudly, because those are authoring bugs rather than lifecycle
        races.

    Owned State:
        - Conduit gate map, its reverse conduit->root index, and the
          spell-index gate map. The controller owns the REGISTRIES; the gates
          themselves are owned by whoever created them.

    Threading:
        - The controller uses an internal RLock to make teardown
          deterministic under concurrent access.
        - Callers should still serialize concurrent registry mutations.
        - Note what that caveat means in practice: the lock makes each
          individual registry operation safe, NOT a multi-step sequence. A
          read-then-mutate across two calls can interleave, so callers doing
          compound work own that serialization themselves.
        - Drains delegate to the gates, so a lineage drain inherits
          `CreationGate`'s poll-with-deadline behaviour per gate rather than
          holding this controller's lock for the duration.

    Lifecycle / Cleanup:
        - Teardown is deterministic under the controller lock.
        - The controller releases its registries; it does not own the lifetime
          of the gates it indexed, which belong to their creating conduits.

    Registration:
        MELDER KERNEL - guarded. This is frame-owned control-plane machinery.

    Subsystem Context:
        The collection tier above `CreationGate` in
        `utilities/synchronization/`. One gate answers "may this caller enter";
        this answers the same question for a whole lineage at once. Compare
        `LoadGate`, which needs no controller because there is exactly one per
        process.

    System Context:
        Frame-owned. Each `Conduit` registers its gate here at construction, so
        the frame can freeze an entire conduit lineage - drain in-flight melds,
        land a structural change, reopen - which is precisely the sequence
        change-control needs when topology mutates under live resolution. The
        spell-index registry serves the same purpose one level down, guarding
        creation-context rebuilds per index.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Frame-owned registry of CreationGates across two scopes: conduit gates
        (indexed root->conduit, with a reverse lookup so a whole lineage can be drained in one
        fan-out) and spell-index gates. Use it to freeze a lineage, drain in-flight melds, land
        a structural change, then reopen. Missing keys are quiet no-ops, not errors.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_conduit_creation_gates",
        "_conduit_creation_gates_by_root",
        "_conduit_root_by_conduit",
        "_spell_index_creation_gates",
    ]

    def __init__(self) -> None:
        """
        Public API

        Initialize empty conduit and spell-index gate registries.

        Purpose:
            Construct a frame-level gate registry that can govern both
            conduit lineage entry control and spell-index creation control.

        Contract:
            - All registries start empty.
            - _lock is initialized for deterministic cleanup sequencing.

        Registry layout:
            - _lock:
                Internal synchronization lock used by cleanup paths.
            - _conduit_creation_gates:
                Flat index for O(1) lookup by conduit_id.
            - _conduit_creation_gates_by_root:
                Hierarchical index for lineage operations:
                root_conduit_id -> conduit_id -> gate.
            - _conduit_root_by_conduit:
                Reverse index for O(1) root lookup by conduit_id.

        Returns:
            None.
        """
        super().__init__()
        self._lock: threading.RLock = threading.RLock()
        self._conduit_creation_gates: Dict[str, CreationGate] = {}
        self._conduit_creation_gates_by_root: Dict[str, Dict[str, CreationGate]] = {}
        self._conduit_root_by_conduit: Dict[str, str] = {}
        self._spell_index_creation_gates: Dict[str, CreationGate] = {}

    def cleanup(self) -> None:
        """
        Public API

        Idempotently tear down all registered gates and clear controller state.

        Purpose:
            Deterministically dispose every owned gate reference and invalidate
            the controller instance for further use.

        Contract:
            - Calls cleanup() on all unique registered gates.
            - Deduplicates gates that appear in both conduit flat/root indexes
              before cleanup so shared gate instances are only cleaned once.
            - Clears and nulls all registries/indexes.
            - Marks the controller cleaned.
            - Leaves the object unusable for all guarded API calls.

        Threading:
            - Cleanup is lock-guarded and re-checks cleaned state inside lock.

        Returns:
            None.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return
            gates = set(self._conduit_creation_gates.values())
            gates.update(self._spell_index_creation_gates.values())
            for gate in gates:
                gate.cleanup()
            self._conduit_creation_gates.clear()
            self._conduit_creation_gates_by_root.clear()
            self._conduit_root_by_conduit.clear()
            self._spell_index_creation_gates.clear()
            self._cleaned = True

            del self._conduit_creation_gates
            del self._conduit_creation_gates_by_root
            del self._conduit_root_by_conduit
            del self._spell_index_creation_gates

        del self._lock

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _require_key(key: str, key_name: str) -> None:
        """
        Internal

        Validate a registry key is non-empty.

        Args:
            key:
                Candidate registry key.
            key_name:
                Human-readable key label used in error messaging.

        Raises:
            ValueError:
                If key is empty.

        Returns:
            None.
        """
        if not key:
            raise ValueError(f"{key_name} cannot be empty.")

    @staticmethod
    def _ensure_absent(
        registry: Dict[str, CreationGate],
        key: str,
        key_name: str,
    ) -> None:
        """
        Internal

        Ensure a registry key is not already bound.

        Args:
            registry:
                Target registry map for uniqueness enforcement.
            key:
                Candidate key to reserve.
            key_name:
                Human-readable key label used in error messaging.

        Raises:
            ValueError:
                If key already exists in registry.

        Returns:
            None.
        """
        if key in registry:
            raise ValueError(f"CreationGate already registered for {key_name}={key}.")

    @staticmethod
    def _count_active(registry: Dict[str, CreationGate], key: str) -> int:
        """
        Internal

        Return active tickets for one gate key or zero when missing.

        Args:
            registry:
                Registry map to query.
            key:
                Gate lookup key.

        Returns:
            int:
                Active ticket count for key, or 0 when key is missing.
        """
        gate = registry.get(key)
        if gate is None:
            return 0
        return gate.active_ticket_count()

    @staticmethod
    def _close_and_wait(
        registry: Dict[str, CreationGate],
        key: str,
        timeout: float,
        interval: float,
    ) -> None:
        """
        Internal

        Close and drain one keyed gate; no-op when key is missing.

        Args:
            registry:
                Registry map to query.
            key:
                Gate lookup key.
            timeout:
                Maximum seconds to wait for drain.
            interval:
                Poll interval in seconds while draining.

        Raises:
            RuntimeError:
                Propagated from gate drain timeout.

        Returns:
            None.
        """
        gate = registry.get(key)
        if gate is None:
            return
        gate.close_and_wait_until_free(timeout=timeout, interval=interval)

    # ------------------------------------------------------------------
    # Conduit-scope registry
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_root_conduit_id(
        *,
        conduit_id: str,
        root_conduit_id: Optional[str],
    ) -> str:
        """
        Internal

        Normalize root id for conduit registration.

        Purpose:
            Provide one canonical root id used by both flat and nested
            conduit registries.

        Contract:
            - When no explicit root is provided, root defaults to conduit_id.

        Args:
            conduit_id:
                Conduit identifier being registered.
            root_conduit_id:
                Optional explicit lineage root id.

        Returns:
            str:
                Normalized lineage root id.
        """
        if root_conduit_id is None:
            return conduit_id
        return root_conduit_id

    def create_conduit_gate(
        self,
        conduit_id: str,
        *,
        root_conduit_id: Optional[str] = None,
    ) -> CreationGate:
        """
        Public API

        Create and register a conduit-scope CreationGate.

        Purpose:
            Allocate a new gate for one conduit and index it in both the
            conduit flat map and root-lineage map.

        Contract:
            - conduit_id must be unique in conduit registry.
            - Root map and reverse root index are updated atomically within
              this call.
            - Returns the same gate instance stored in controller registries.

        Args:
            conduit_id:
                Unique conduit key for the flat conduit index.
            root_conduit_id:
                Optional lineage root key. When omitted, defaults to
                conduit_id (single-node lineage).

        Returns:
            CreationGate:
                Newly created and registered gate instance.

        Raises:
            RuntimeError:
                If called after cleanup().
            ValueError:
                If conduit_id or normalized root id is empty, or if
                conduit_id is already registered.
        """
        self.check_cleaned()
        self._require_key(conduit_id, "conduit_id")
        self._ensure_absent(self._conduit_creation_gates, conduit_id, "conduit_id")
        normalized_root = self._normalize_root_conduit_id(
            conduit_id=conduit_id,
            root_conduit_id=root_conduit_id,
        )
        self._require_key(normalized_root, "root_conduit_id")
        gate = CreationGate()
        self._conduit_creation_gates[conduit_id] = gate
        root_map = self._conduit_creation_gates_by_root.setdefault(normalized_root, {})
        root_map[conduit_id] = gate
        self._conduit_root_by_conduit[conduit_id] = normalized_root
        return gate

    def register_conduit_gate(
        self,
        conduit_id: str,
        gate: CreationGate,
        *,
        root_conduit_id: Optional[str] = None,
    ) -> None:
        """
        Public API

        Register an existing conduit-scope CreationGate.

        Purpose:
            Attach an externally created gate instance to conduit/root indices.

        Contract:
            - conduit_id must be unique in conduit registry.
            - Provided gate is stored by reference.
            - Root map and reverse root index are updated atomically within
              this call.

        Args:
            conduit_id:
                Unique conduit key for the flat conduit index.
            gate:
                Existing gate instance to attach.
            root_conduit_id:
                Optional lineage root key. When omitted, defaults to
                conduit_id (single-node lineage).

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
            ValueError:
                If conduit_id or normalized root id is empty, or if
                conduit_id is already registered.
        """
        self.check_cleaned()
        self._require_key(conduit_id, "conduit_id")
        self._ensure_absent(self._conduit_creation_gates, conduit_id, "conduit_id")
        normalized_root = self._normalize_root_conduit_id(
            conduit_id=conduit_id,
            root_conduit_id=root_conduit_id,
        )
        self._require_key(normalized_root, "root_conduit_id")
        self._conduit_creation_gates[conduit_id] = gate
        root_map = self._conduit_creation_gates_by_root.setdefault(normalized_root, {})
        root_map[conduit_id] = gate
        self._conduit_root_by_conduit[conduit_id] = normalized_root

    def unregister_conduit_gate(self, conduit_id: str) -> None:
        """
        Public API

        Remove conduit-scope registration by key.

        Purpose:
            Remove one conduit gate from flat, nested, and reverse indices.

        Contract:
            - Missing conduit id is a no-op.
            - Empty root buckets are pruned.
            - Does not cleanup the gate instance; it only detaches registry
              ownership.

        Args:
            conduit_id:
                Conduit key to unregister.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        gate = self._conduit_creation_gates.pop(conduit_id, None)
        root_conduit_id = self._conduit_root_by_conduit.pop(conduit_id, None)
        if gate is None or root_conduit_id is None:
            return
        root_map = self._conduit_creation_gates_by_root.get(root_conduit_id)
        if root_map is None:
            return
        root_map.pop(conduit_id, None)
        if not root_map:
            self._conduit_creation_gates_by_root.pop(root_conduit_id, None)

    def get_conduit_gate(self, conduit_id: str) -> Optional[CreationGate]:
        """
        Public API

        Return conduit-scope gate by key, or None when missing.

        Args:
            conduit_id:
                Conduit key to resolve.

        Returns:
            Optional[CreationGate]:
                Registered gate instance when present; otherwise None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return self._conduit_creation_gates.get(conduit_id)

    def get_root_conduit_id_for_conduit(self, conduit_id: str) -> Optional[str]:
        """
        Public API

        Return lineage root id for a conduit id, or None when missing.

        Args:
            conduit_id:
                Conduit key to resolve.

        Returns:
            Optional[str]:
                Root lineage id when present; otherwise None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return self._conduit_root_by_conduit.get(conduit_id)

    def get_conduit_lineage_gates(self, root_conduit_id: str) -> Dict[str, CreationGate]:
        """
        Public API

        Return a detached conduit->gate map for one root lineage.

        Purpose:
            Provide a snapshot view for lineage-scoped orchestration without
            exposing mutable registry internals.

        Args:
            root_conduit_id:
                Root lineage key.

        Returns:
            Dict[str, CreationGate]:
                Detached snapshot map for the lineage. Empty if root missing.
                The returned dict is detached, but the gate objects inside it
                are the live registered instances.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        if not root_conduit_id:
            return {}
        root_map = self._conduit_creation_gates_by_root.get(root_conduit_id)
        if not root_map:
            return {}
        return dict(root_map)

    def count_active_threads_for_conduit(self, conduit_id: str) -> int:
        """
        Public API

        Return active ticket count for one conduit gate.

        Args:
            conduit_id:
                Conduit key to resolve.

        Returns:
            int:
                Active ticket count for the conduit gate, or 0 when missing.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return self._count_active(self._conduit_creation_gates, conduit_id)

    def count_active_threads_conduits(self) -> int:
        """
        Public API

        Return active ticket count summed across all conduit gates.

        Returns:
            int:
                Sum of active tickets across conduit registry.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return sum(gate.active_ticket_count() for gate in self._conduit_creation_gates.values())

    def count_active_threads_for_conduit_lineage(self, root_conduit_id: str) -> int:
        """
        Public API

        Return active ticket count summed across one root lineage.

        Args:
            root_conduit_id:
                Root lineage key.

        Returns:
            int:
                Sum of active tickets for gates under root_conduit_id;
                returns 0 when root is missing.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        if not root_conduit_id:
            return 0
        root_map = self._conduit_creation_gates_by_root.get(root_conduit_id)
        if not root_map:
            return 0
        return sum(gate.active_ticket_count() for gate in root_map.values())

    def close_and_wait_until_conduit_free(
        self,
        conduit_id: str,
        timeout: float = 30.0,
        interval: float = 0.1,
    ) -> None:
        """
        Public API

        Terminally close and drain one conduit-scope gate.

        Purpose:
            Seal one conduit gate and wait for in-flight ticket drain.

        Args:
            conduit_id:
                Conduit key to resolve.
            timeout:
                Maximum seconds to wait for ticket drain.
            interval:
                Poll interval in seconds while draining.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup() or if the underlying gate drain
                times out.
        """
        self.check_cleaned()
        self._close_and_wait(
            self._conduit_creation_gates,
            conduit_id,
            timeout,
            interval,
        )

    def close_and_wait_until_conduit_lineage_free(
        self,
        root_conduit_id: str,
        timeout: float = 30.0,
        interval: float = 0.1,
    ) -> None:
        """
        Public API

        Terminally close and drain all conduit gates under one lineage root.

        Purpose:
            Seal entry across an entire conduit lineage and wait for all
            in-flight lineage tickets to exit before returning.

        Contract:
            - Uses a detached lineage snapshot from the root index.
            - Missing or empty root_conduit_id is a no-op.
            - Calls close_and_wait_until_free(...) on each lineage gate.
            - Does not unregister or cleanup gates; it only performs close+drain.

        Args:
            root_conduit_id:
                Root lineage key used to select conduit gates.
            timeout:
                Maximum seconds to wait per gate for ticket drain.
            interval:
                Poll interval in seconds while draining each gate.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup() or if any lineage gate drain
                times out.
        """
        self.check_cleaned()
        if not root_conduit_id:
            return
        lineage_map = self.get_conduit_lineage_gates(root_conduit_id)
        for gate in lineage_map.values():
            gate.close_and_wait_until_free(timeout=timeout, interval=interval)

    def close_and_drain_conduit_lineages(
        self,
        root_conduit_ids: Iterable[str],
        timeout: float = 30.0,
        interval: float = 0.001,
    ) -> None:
        """
        Public API

        Temporarily freeze and drain all conduit gates of one or more lineages, for one change.

        Purpose:
            Give a coordination window (e.g. a SpellIndex notch transaction)
            exclusive runtime rights over the conduit lineages it touches: new
            melds park at their gate while every in-flight guarded call drains,
            and the window's reopen path (`open_conduit_lineage`) restores
            admission afterwards.

        Contract:
            - PARK mode: no gate is terminally closed, and a later open fully
              resumes parked callers.
            - Refuses a caller that is itself inside one of these gates, before
              anything is closed: the change would wait for its own thread
              (0.2.8357, GitHub #473).
            - Takes all lineages of a change together. It marks every gate as
              this change's, then closes them all, and only then waits. So a
              thread that is inside one of them gets into the others
              (`CreationGate.calling_thread_is_inside`), and the change can't
              wait for a thread that waits for the change. Until 0.2.8356 it
              closed and drained one gate after the other.
            - Passes over a gate that has ended since it was read, because
              nobody is inside it any more (0.2.8357, GitHub #479).
            - Uses detached lineage snapshots from the root index.
            - Empty and unknown root ids are skipped.
            - Does not unregister or cleanup gates.

        Args:
            root_conduit_ids:
                Root lineage keys used to select conduit gates.
            timeout:
                Maximum seconds to wait, in all, until the gates are empty.
            interval:
                Seconds between two looks. One millisecond since 0.2.8357, as
                in a rebuild window: at 100, a notch beside running melds took
                102 ms and held them up as long; at 1, it takes about 2.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup(), if the calling thread is inside one
                of the gates, or if they are not empty in time (gates already
                frozen stay frozen-parked; the caller's reopen path owns
                recovery).

        Threading:
            Holds no controller lock while it waits. Each gate's own lock guards
            its mark and its close.
        """
        self.check_cleaned()
        gates = self._gates_of_lineages(root_conduit_ids)
        CreationGate.refuse_calling_thread_inside(gates)
        change = object()
        # All the marks come before the first close: see `CreationGate.join_change`.
        tickets = [gate.join_change(change) for gate in gates]
        for gate in gates:
            self._unless_ended(gate, gate.close)
        deadline = time.monotonic() + timeout
        while any(tickets):
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    "Timeout waiting for creation tickets to drain during "
                    "a temporary gate freeze (close_and_drain_conduit_lineages)."
                )
            time.sleep(interval)

    def open_conduit_lineage(self, root_conduit_id: str) -> None:
        """
        Public API

        Reopen every conduit gate under one lineage root.

        Purpose:
            The other half of `close_and_drain_conduit_lineages`: a change opens
            each lineage again when it ends, however it ends.

        Contract:
            - Opens every gate that is registered under the root now.
            - Passes over a gate that ends meanwhile. Until 0.2.8356 that raised,
              and the gates after it, of this lineage and of the others, stayed
              closed for good (GitHub #479).
            - An empty or unknown root id is a no-op.

        Args:
            root_conduit_id:
                Root lineage key used to select conduit gates.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        for gate in self.get_conduit_lineage_gates(root_conduit_id).values():
            self._unless_ended(gate, gate.open)

    def refuse_calling_thread_inside(self, root_conduit_ids: Iterable[str]) -> None:
        """
        Public API

        Refuse a change of these lineages when the calling thread is inside one of their gates.

        Purpose:
            For a change that has to claim something first. Without this look before it, the change could wait for a
            claim of another change, which in turn waits for this thread's meld (0.2.8357, GitHub #473).

        Contract:
            - Changes nothing. `close_and_drain_conduit_lineages` looks again, at every gate that it's going to close.
            - Empty and unknown root ids are skipped.

        Args:
            root_conduit_ids: Root lineage keys of the lineages that the change is going to close.

        Raises:
            RuntimeError: If called after cleanup(), or if the calling thread is inside one of the gates.

        Returns:
            None.
        """
        self.check_cleaned()
        CreationGate.refuse_calling_thread_inside(self._gates_of_lineages(root_conduit_ids))

    def _gates_of_lineages(self, root_conduit_ids: Iterable[str]) -> List[CreationGate]:
        """
        Internal

        Return every conduit gate of some lineages, each of them once.

        Args:
            root_conduit_ids: Root lineage keys. One can come twice, and empty and unknown ones are skipped.

        Returns:
            List[CreationGate]: A copy: the gates that are registered now.
        """
        return list(dict.fromkeys(
            gate
            for root_conduit_id in root_conduit_ids
            for gate in self.get_conduit_lineage_gates(root_conduit_id).values()
        ))

    @staticmethod
    def _unless_ended(gate: CreationGate, step: Callable[[], None]) -> None:
        """
        Internal

        Take one step on a gate, and pass over a gate that has ended.

        Contract:
            - A conduit can end at any moment, and its gate with it. Whoever read the gate before that finds it cleaned;
              there is nothing left to close or to open (0.2.8357, GitHub #479).
            - Any other RuntimeError goes on unchanged.

        Args:
            gate: The gate.
            step: One of its bound methods, which raises RuntimeError once the gate is cleaned.

        Returns:
            None.
        """
        try:
            step()
        except RuntimeError:
            if not gate.cleaned:
                raise

    def close_for_teardown(
        self,
        root_conduit_id: str,
        spell_index_ids: Iterable[str],
        timeout: float = 1.0,
        interval: float = 0.005,
    ) -> Dict[str, int]:
        """
        Public API

        Terminally close one root's lineage gates and the spell-index gates named, then wait - once, under one
        deadline - for the work already inside them.

        Purpose:
            A root's teardown runs this before it tears anything down (`Conduit._close_gates_for_teardown`; C10 of
            GitHub #209, the owner's decisions of 2026-12-12, 0.2.8331): from then on a caller arriving at the
            root, its lessers or its Book's indexes is refused, and the melds already inside get up to `timeout`
            to finish before the teardown goes on. Unlike `close_and_wait_until_conduit_lineage_free`, it closes
            every gate before waiting for any, waits under one shared deadline instead of one per gate, and never
            raises for work that outstays the deadline: it reports that work, and its caller goes on.

        Contract:
            - Gathers the lineage's conduit gates (`get_conduit_lineage_gates(root_conduit_id)`) and the
              registered gate of each id in `spell_index_ids`; an id with no registered gate is skipped. Other
              roots' gates and index gates not named are not touched.
            - Closes every gathered gate terminally (`CreationGate.close_terminally`) before waiting on any.
            - Returns as soon as no gathered gate holds a ticket, or once `timeout` seconds have passed.
            - Unregisters and cleans nothing: the teardown steps after it still find every gate registered.

        Args:
            root_conduit_id:
                The lineage root whose conduit gates - its own and its lessers' - are closed.
            spell_index_ids:
                The ids of the index gates to close: the root's own Book's indexes, never a lender's.
            timeout:
                Seconds to wait, in total, for tickets already held; a root's teardown passes one second.
            interval:
                Seconds between polls of the gathered gates' ticket counts.

        Returns:
            Dict[str, int]:
                The gates still holding tickets when the deadline passed, keyed "conduit:<id>" or
                "spell_index:<id>", with their ticket counts; empty when everything drained.

        Raises:
            RuntimeError:
                If called after cleanup(), or when a gathered gate was already cleaned.

        Threading:
            - Holds no controller lock across the wait, as the other drains do: each gate's own lock guards its
              close, and the poll reads ticket counts without a lock (`CreationGate.has_active_tickets`).
        """
        self.check_cleaned()
        gates: Dict[str, CreationGate] = {
            f"conduit:{conduit_id}": gate
            for conduit_id, gate in self.get_conduit_lineage_gates(root_conduit_id).items()
        }
        for index_id in spell_index_ids:
            index_gate = self._spell_index_creation_gates.get(index_id)
            if index_gate is not None:
                gates[f"spell_index:{index_id}"] = index_gate
        for gate in gates.values():
            gate.close_terminally()
        deadline = time.monotonic() + timeout
        while True:
            held = {label: gate.active_ticket_count() for label, gate in gates.items() if gate.has_active_tickets()}
            if not held or time.monotonic() >= deadline:
                return held
            time.sleep(interval)

    def enable_all_conduit_gates(self) -> None:
        """
        Public API

        Open every conduit-scope gate.

        Contract:
            - Invokes open() on each registered conduit gate.
            - No-op when registry is empty.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        for gate in self._conduit_creation_gates.values():
            gate.open()

    def disable_all_conduit_gates(self) -> None:
        """
        Public API

        Close every conduit-scope gate.

        Contract:
            - Invokes close() on each registered conduit gate.
            - No-op when registry is empty.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        for gate in self._conduit_creation_gates.values():
            gate.close()

    # ------------------------------------------------------------------
    # Spell-index registry
    # ------------------------------------------------------------------
    def create_spell_index_gate(self, index_id: str) -> CreationGate:
        """
        Public API

        Create and register a spell-index CreationGate.

        Purpose:
            Allocate a new gate for one spell index id.

        Contract:
            - index_id must be unique in spell-index registry.
            - Returns the same gate instance stored in registry.

        Args:
            index_id:
                Spell index key.

        Returns:
            CreationGate:
                Newly created and registered gate instance.

        Raises:
            RuntimeError:
                If called after cleanup().
            ValueError:
                If index_id is empty or already registered.
        """
        self.check_cleaned()
        self._require_key(index_id, "index_id")
        self._ensure_absent(self._spell_index_creation_gates, index_id, "index_id")
        gate = CreationGate()
        self._spell_index_creation_gates[index_id] = gate
        return gate

    def register_spell_index_gate(self, index_id: str, gate: CreationGate) -> None:
        """
        Public API

        Register an existing spell-index CreationGate.

        Purpose:
            Attach an externally created gate instance to spell-index registry.

        Contract:
            - index_id must be unique in spell-index registry.
            - Provided gate is stored by reference.

        Args:
            index_id:
                Spell index key.
            gate:
                Existing gate instance to register.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
            ValueError:
                If index_id is empty or already registered.
        """
        self.check_cleaned()
        self._require_key(index_id, "index_id")
        self._ensure_absent(self._spell_index_creation_gates, index_id, "index_id")
        self._spell_index_creation_gates[index_id] = gate

    def unregister_spell_index_gate(self, index_id: str) -> None:
        """
        Public API

        Remove spell-index registration by key.

        Contract:
            - Missing index id is a no-op.
            - Does not cleanup the gate instance; it only detaches registry
              ownership.

        Args:
            index_id:
                Spell index key to unregister.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        self._spell_index_creation_gates.pop(index_id, None)

    def get_spell_index_gate(self, index_id: str) -> Optional[CreationGate]:
        """
        Public API

        Return spell-index gate by key, or None when missing.

        Args:
            index_id:
                Spell index key.

        Returns:
            Optional[CreationGate]:
                Registered gate instance when present; otherwise None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return self._spell_index_creation_gates.get(index_id)

    def count_active_threads_for_spell_index(self, index_id: str) -> int:
        """
        Public API

        Return active ticket count for one spell-index gate.

        Args:
            index_id:
                Spell index key.

        Returns:
            int:
                Active ticket count for the spell-index gate, or 0 when missing.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return self._count_active(self._spell_index_creation_gates, index_id)

    def count_active_threads_spell_indexes(self) -> int:
        """
        Public API

        Return active ticket count summed across all spell-index gates.

        Returns:
            int:
                Sum of active tickets across spell-index registry.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        return sum(
            gate.active_ticket_count() for gate in self._spell_index_creation_gates.values()
        )

    def close_and_wait_until_spell_index_free(
        self,
        index_id: str,
        timeout: float = 30.0,
        interval: float = 0.1,
    ) -> None:
        """
        Public API

        Terminally close and drain one spell-index gate.

        Purpose:
            Seal one spell-index gate and wait for in-flight ticket drain.

        Args:
            index_id:
                Spell index key.
            timeout:
                Maximum seconds to wait for ticket drain.
            interval:
                Poll interval in seconds while draining.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup() or if the underlying gate drain
                times out.
        """
        self.check_cleaned()
        self._close_and_wait(
            self._spell_index_creation_gates,
            index_id,
            timeout,
            interval,
        )

    def enable_all_spell_index_gates(self) -> None:
        """
        Public API

        Open every spell-index gate.

        Contract:
            - Invokes open() on each registered spell-index gate.
            - No-op when registry is empty.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        for gate in self._spell_index_creation_gates.values():
            gate.open()

    def disable_all_spell_index_gates(self) -> None:
        """
        Public API

        Close every spell-index gate.

        Contract:
            - Invokes close() on each registered spell-index gate.
            - No-op when registry is empty.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        for gate in self._spell_index_creation_gates.values():
            gate.close()

    # ------------------------------------------------------------------
    # Aggregate control
    # ------------------------------------------------------------------
    def count_active_threads_total(self) -> int:
        """
        Public API

        Return active tickets summed across both registries.

        Returns:
            int:
                Sum of active conduit and spell-index tickets.

        Raises:
            RuntimeError:
                If called after cleanup().

        Notes:
            This is an aggregate sum across the current conduit and spell-index
            registries, not a lock-held global snapshot of all gate activity.
        """
        self.check_cleaned()
        return (
            self.count_active_threads_conduits()
            + self.count_active_threads_spell_indexes()
        )

    def enable_all(self) -> None:
        """
        Public API

        Open every registered gate (conduit + spell index).

        Contract:
            - Delegates to conduit and lineage enable-all operations.
            - No-op when both registries are empty.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        self.enable_all_conduit_gates()
        self.enable_all_spell_index_gates()

    def disable_all(self) -> None:
        """
        Public API

        Close every registered gate (conduit + spell index).

        Contract:
            - Delegates to conduit and lineage disable-all operations.
            - No-op when both registries are empty.

        Returns:
            None.

        Raises:
            RuntimeError:
                If called after cleanup().
        """
        self.check_cleaned()
        self.disable_all_conduit_gates()
        self.disable_all_spell_index_gates()

