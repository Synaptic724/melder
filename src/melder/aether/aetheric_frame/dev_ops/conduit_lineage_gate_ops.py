from threading import RLock
from typing import TYPE_CHECKING, ClassVar, Iterable

from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from melder.utilities.synchronization.creation_gate_controller import (
        CreationGateController,
    )


class ConduitLineageGateOps(Cleanable):
    """
    Narrow conduit-lineage creation-gate facade for coordinated strategies.

    Purpose:
        Expose only the conduit-lineage creation-gate operations a coordinated
        mediator transaction strategy needs -- drain, reopen, close, and a
        quiescence count -- over the frame's SINGLE `CreationGateController`
        (one per frame, owned by `DevOpsManager`). The controller already keys
        gates by `root_conduit_id`, so this one facade covers EVERY root in the
        frame; a call is simply scoped by the root id it is given.

    Contract:
        - Wraps the frame's single `CreationGateController` BY REFERENCE; it does
          not own the controller. `cleanup()` drops the borrowed reference only;
          it never cleans the controller (DevOpsManager owns that lifecycle).
        - Every operation is conduit-lineage scoped, keyed by `root_conduit_id`,
          and works for any root registered in the shared controller.
        - Missing/unknown lineage roots are no-ops (controller contract).
        - Public operations fail through `check_cleaned()` after teardown.

    Threading:
        - Owns an `RLock` guarding its own `_cleaned` / controller-reference
          state. Each operation captures the controller under the lock, then
          delegates OUTSIDE the lock, so a long blocking drain never holds this
          facade's lock.

    Lifecycle:
        - `cleanup()` is idempotent and lock-guarded; it drops the borrowed
          controller reference and retires the facade.

    Registration:
        MELDER KERNEL - guarded. A narrow facade constructed by the dev-ops
        layer over the frame's `CreationGateController`; driven by coordinated
        transaction strategies, never user-bound.

    Subsystem Context:
        The runtime-gate seam the change-control transaction strategies reach
        through. Strategies whose `on_start` must freeze runtime work (notch, the
        index moves) carry this facade in metadata and call
        `quiesce_conduit_lineages` / `enable_conduit_lineage` on it, keyed by
        `root_conduit_id`. It wraps the frame's single `CreationGateController`
        (owned by `DevOpsManager`) BY REFERENCE and covers every root in the
        frame.

    System Context:
        The "runtime" half of the two-part serialization the DGR uses for member
        moves: transaction CLAIMS serialize STRUCTURE (who may mutate the graph),
        gate freezes serialize RUNTIME (no in-flight meld/validator straddles the
        change). Draining OUTSIDE this facade's own lock is what lets a long
        blocking quiesce proceed without pinning the facade, and the
        borrow-not-own contract keeps gate lifecycle with the DevOpsManager while
        strategies get a minimal, teardown-safe handle.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Narrow conduit-lineage creation-gate facade for coordinated
        strategies. Melder kernel machinery: read it to understand the runtime, do not drive it
        directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_creation_gate_controller",
    ]

    def __init__(self, creation_gate_controller: "CreationGateController") -> None:
        """
        Bind the facade to one frame-owned creation-gate controller.

        Args:
            creation_gate_controller:
                The frame's single `CreationGateController`, owned by
                `DevOpsManager`.

        Returns:
            None.

        Raises:
            ValueError:
                If `creation_gate_controller` is None.
        """
        super().__init__()
        if creation_gate_controller is None:
            raise ValueError("creation_gate_controller cannot be None.")
        self._lock: RLock = RLock()
        self._creation_gate_controller: "CreationGateController" = (
            creation_gate_controller
        )

    def cleanup(self) -> None:
        """
        Idempotently retire the facade and drop the borrowed controller reference.

        Contract:
            - Idempotent and lock-guarded; repeat calls become no-ops after
              `_cleaned` flips.
            - Drops ONLY the borrowed controller reference; never cleans the
              controller (its lifecycle is owned by `DevOpsManager`).
            - Drops the lock reference after the guarded section.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            del self._creation_gate_controller
        del self._lock

    def _controller(self) -> "CreationGateController":
        """
        Return the borrowed controller after a guarded cleaned-state check.

        Purpose:
            Centralize the `check_cleaned()` + lock-protected reference capture so
            each public operation can delegate to the controller OUTSIDE the lock.

        Returns:
            CreationGateController:
                The borrowed frame controller.

        Raises:
            RuntimeError:
                If the facade has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            return self._creation_gate_controller

    def close_and_wait_conduit_lineage(
            self,
            root_conduit_id: str,
            *,
            timeout: float = 30.0,
            interval: float = 0.1,
    ) -> None:
        """
        Quiesce one root lineage: close every conduit gate under
        `root_conduit_id` and block until all in-flight creation tickets exit.

        Purpose:
            The drain primitive a coordinated strategy runs while its scopes are
            held, so no meld is mid-create against a store about to be unbound or
            disposed (a meld holds its gate ticket across the whole executor).

        Args:
            root_conduit_id:
                Lineage root whose conduit gates are drained.
            timeout:
                Maximum seconds to wait per gate for its tickets to drain.
            interval:
                Poll interval in seconds while draining each gate.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the facade or controller is cleaned, or a gate drain times out.
        """
        self._controller().close_and_wait_until_conduit_lineage_free(
            root_conduit_id,
            timeout=timeout,
            interval=interval,
        )

    def quiesce_conduit_lineages(
            self,
            root_conduit_ids: Iterable[str],
            *,
            timeout: float = 30.0,
            interval: float = 0.001,
    ) -> None:
        """
        Temporarily freeze the root lineages of one change: park new melds and
        drain in-flight creation tickets, WITHOUT terminal closure.

        Purpose:
            The exclusivity primitive a coordinating transaction strategy
            (e.g. the SpellIndex notch freeze) runs while its scope claims
            are held: every in-flight guarded call on the lineages finishes
            (a meld holds its gate ticket across its whole executor,
            meld-time validators included), new callers park at their
            gate, and the strategy's reopen path
            (`enable_conduit_lineage`) resumes them after the domain
            effect commits or aborts.

        Contract:
            - PARK mode: gates stay non-terminal (`is_closed()` False), so
              `enable_conduit_lineage` fully restores admission - unlike
              `close_and_wait_conduit_lineage`, whose terminal closure is
              reserved for shutdown paths.
            - A change hands in all its lineages at once, so that a thread that
              is inside one of them is not kept waiting at another (0.2.8357,
              GitHub #473; until then each lineage had a call of its own).
            - A caller that is itself inside one of the gates is refused at
              once, with nothing closed.
            - A drain timeout raises with the lineages left frozen-parked;
              the caller's reopen path (on_end, every exit path) owns
              recovery.

        Args:
            root_conduit_ids:
                Lineage roots whose conduit gates are frozen and drained. Empty
                and unknown ones are skipped.
            timeout:
                Maximum seconds to wait, in all, for the tickets to drain.
            interval:
                Seconds between two looks.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the facade or controller is cleaned, the calling thread is
                inside one of the gates, or the drain times out.
        """
        self._controller().close_and_drain_conduit_lineages(
            root_conduit_ids,
            timeout=timeout,
            interval=interval,
        )

    def refuse_calling_thread_inside(self, root_conduit_ids: Iterable[str]) -> None:
        """
        Refuse a change of these lineages when it is made from inside one of their melds.

        Purpose:
            A change that quiesces lineages waits for every running meld in them. Made from a constructor, a factory or
            a hook, it would wait for its own (0.2.8357, GitHub #473). The caller asks before it starts the transaction,
            because the claims of another change could keep it waiting there already.

        Contract:
            - Changes nothing. `quiesce_conduit_lineages` looks again.

        Args:
            root_conduit_ids: Lineage roots that the change is going to quiesce. Empty and unknown ones are skipped.

        Raises:
            RuntimeError: If the facade or controller is cleaned, or the calling thread is inside one of the gates; the
                message says why the change can't run and what to do.

        Returns:
            None.
        """
        self._controller().refuse_calling_thread_inside(root_conduit_ids)

    def enable_conduit_lineage(self, root_conduit_id: str) -> None:
        """
        Reopen every conduit gate under one root lineage.

        Purpose:
            Restore admission after a coordinated window, on every exit path
            (commit, abort, or error), so a lineage is never left permanently
            gated.

        Contract:
            - A gate that ends meanwhile is passed over, and the others open
              all the same (0.2.8357, GitHub #479).

        Args:
            root_conduit_id:
                Lineage root whose conduit gates are reopened.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the facade or controller is cleaned.
        """
        self._controller().open_conduit_lineage(root_conduit_id)

    def disable_conduit_lineage(self, root_conduit_id: str) -> None:
        """
        Close every conduit gate under one root lineage without draining.

        Purpose:
            Seal admission on a lineage when the caller does not need to wait for
            in-flight tickets (e.g. a fast inert transition).

        Args:
            root_conduit_id:
                Lineage root whose conduit gates are closed.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the facade or controller is cleaned.
        """
        controller = self._controller()
        for gate in controller.get_conduit_lineage_gates(root_conduit_id).values():
            gate.close()

    def count_active_tickets_for_conduit_lineage(self, root_conduit_id: str) -> int:
        """
        Return the summed in-flight creation tickets across one root lineage.

        Purpose:
            Cheap quiescence inspection (e.g. a debug assertion that an inert
            lineage truly has zero in-flight creates before an `elect`).

        Args:
            root_conduit_id:
                Lineage root to inspect.

        Returns:
            int:
                Sum of active creation tickets across the lineage's gates, or 0
                when the root is unknown.

        Raises:
            RuntimeError:
                If the facade or controller is cleaned.
        """
        return self._controller().count_active_threads_for_conduit_lineage(
            root_conduit_id,
        )
