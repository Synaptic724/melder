"""Rare-path ownership of shared context input replacement and publication."""

import time
from collections.abc import Iterable
from typing import TYPE_CHECKING, Optional, Self

from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from threading import RLock
    from types import TracebackType
    from melder.aether.spellbook.spell import Spell
    from melder.utilities.synchronization.creation_gate import CreationGate


class CreationContextRebuild(Cleanable):
    """Hold an affected set of index gates through rebuild or explicit abort.

    Purpose:
        A conduit-local rebuild (structural, resolution or deferred phases)
        replaces a spell's phase-11 plan and resets its shared CreationContext
        while other conduits may be melding the same spell. This window makes
        that safe: no admitted meld is using the old context or plan when the
        phases replace them, and no meld reads the gap between Phase 5 clearing
        the plan and Phase 11 republishing it (2026-09-26 flake: "Cannot build
        CreationContext before spell_codegen_creation exists" and use of a
        cleaned context).

        A check of a whole Book (`Conduit.validate_resolution`) does the same to
        every spell the Book owns, so since 0.2.8347 it holds one window over all
        of them. Until then it ran beside the melds: a check that landed while a
        meld was building a spell left every later meld of it waiting
        (GitHub #392).

    Contract:
        Gate transition locks serialize only overlapping producers. They are
        acquired by stable index id before any gate is frozen, then admission
        is frozen and existing readers/builders drain before input mutation.
        Ordinary admission remains lock-free. Phase workers borrow this
        enclosing authority and must not acquire the held gate locks again.

        Entering has one deadline (`timeout_seconds`) for all it waits for at the
        gates: another window that holds one of them, then the melds already
        inside. It is 30 seconds for a meld's own rebuild and one for a
        whole-Book check. When it runs out, entering raises RuntimeError naming
        the spell whose gate is held or the spells still being built; nothing was
        replaced and the gates are open again. No gate is closed while this
        window waits for another one.

        The retained Spell tuple and gate/posture ledger are required to release
        exactly the resources acquired by this operation, even when publication
        changes live fields. They are not copies of runtime graph or policy data.

        Successful exit publishes contexts from completed inputs before the
        gates reopen. A spell without a present plan is left unpublished for
        its next meld's normal validation path. Failure preserves its cause for
        unpublished contexts and wakes pending selectors. The original
        exception is never suppressed.

    Lock order:
        Enter this window BEFORE taking `spell._lock`. A dynamic meld holds its
        index ticket while an `Existence.unique` build takes the spell lock
        (2026-09-25 slot guards), so draining tickets while holding the spell
        lock would wait for a reader that waits for the producer. Callers must
        not hold a ticket on an affected gate (they would drain themselves);
        Meld runs every producer before it admits. The runs inside a window take
        no Book, conduit, ward or frame lock, so a teardown or a disposal that
        waits here for a gate's lock cannot lock up with them.

    Ownership:
        Borrows Spells and gates; owns only its one-operation resource ledger.
        Cleanup reopens only gates this operation found enabled, releases locks
        in reverse order, and drops borrowed references. It never cleans a gate.
    """

    __slots__ = ("_spells", "_held_gates", "_finalize_contexts", "_timeout_seconds")

    def __init__(
            self,
            spells: Iterable[Spell],
            *,
            finalize_contexts: bool = True,
            timeout_seconds: float = 30.0,
    ) -> None:
        """
        Capture one deduplicated affected set and an initially empty lease ledger.

        Args:
            spells: The spells whose plans and contexts this operation replaces.
            finalize_contexts: Whether a successful exit publishes the contexts whose plan is present.
            timeout_seconds: The longest entering waits, over all the gates together, for another window to let them
                go and for the melds already inside.
        """
        super().__init__()
        self._spells: tuple[Spell, ...] = tuple(dict.fromkeys(spells))
        self._held_gates: list[tuple[CreationGate, bool]] = []
        self._finalize_contexts = finalize_contexts
        self._timeout_seconds = timeout_seconds

    def cleanup(self) -> None:
        """Restore prior admission posture and release every borrowed lock once."""
        if self._cleaned:
            return
        self._cleaned = True
        while self._held_gates:
            gate, was_enabled = self._held_gates.pop()
            try:
                if was_enabled and not gate.is_closed():
                    gate.open()
            finally:
                gate._lock.release()
        del self._held_gates
        del self._spells
        del self._finalize_contexts
        del self._timeout_seconds

    def __enter__(self) -> Self:
        """Reserve ordered producer ownership, freeze entrances and drain readers.

        An acquisition/drain exception unwinds the already-acquired resources
        before propagating. No phase state has been changed at this point.

        Returns:
            Self: This window, holding every gate it needs closed and empty.

        Raises:
            RuntimeError: If the window was already used, or if after
                `timeout_seconds` another window still holds one of the gates
                (`_hold_gates`) or a meld is still inside one (`_drain_readers`).
        """
        self.check_cleaned()
        deadline = time.monotonic() + self._timeout_seconds
        try:
            self._hold_gates(deadline)
            for gate, _ in self._held_gates:
                gate.close()
            self._drain_readers(deadline)
            for spell in self._spells:
                spell._creation_context_failure = None
            return self
        except BaseException:
            # Resource unwinding, not error recovery: cancellation and ordinary
            # failures must both release the producer locks before propagating.
            self.cleanup()
            raise

    def _hold_gates(self, deadline: float) -> None:
        """
        Take the lock of each spell's index gate, in index-id order, and leave out what ended meanwhile.

        Contract:
            - Records each gate with whether it was open. Closes none.
            - A spell with no gate stays in the window and holds nothing.
            - A disposal takes no transaction, so it can end a spell while a whole-Book window opens. It ends the gate
              before the spell, and needs the gate's lock for it: a spell whose gate this holds stays whole until the
              window closes. One whose gate ended first has left its Book, and leaves the window too.
            - Reads every gate, its lock and its index id once, before it waits for any of them: a disposal that ends
              during a wait deletes those fields.

        Args:
            deadline: The `time.monotonic()` value at which it stops waiting for another window's gate.

        Returns:
            None.

        Raises:
            RuntimeError: If another window still holds one of the gates at the deadline. It names that gate's spell.
        """
        kept: list[Spell] = []
        gated: list[tuple[str, Spell, CreationGate, RLock]] = []
        for spell in self._spells:
            try:
                gate = spell._creation_gate
                if gate is None:
                    kept.append(spell)
                else:
                    gated.append((spell.spell_index.id, spell, gate, gate._lock))
            except AttributeError:
                # A disposal deleted this spell's fields, or its gate's lock, after the Book was read.
                continue
        for _, spell, gate, lock in sorted(gated, key=lambda entry: entry[0]):
            if not lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
                raise RuntimeError(
                    f"Another check or rebuild still holds the creation gate of '{spell.spell_name}' after "
                    f"{self._timeout_seconds:g} s, so nothing was checked or rebuilt. Try again once it has finished."
                )
            if gate.cleaned:
                # It ended while this waited for its lock, which nothing else would release.
                lock.release()
                continue
            self._held_gates.append((gate, gate.enabled))
            kept.append(spell)
        self._spells = tuple(kept)

    def _drain_readers(self, deadline: float) -> None:
        """
        Wait until no meld is inside any of the closed gates, all of them against one deadline.

        Args:
            deadline: The `time.monotonic()` value at which it stops waiting for the melds inside.

        Returns:
            None.

        Raises:
            RuntimeError: If a meld is still inside at the deadline. It names the spells still being built and is
                chained from the gate's own timeout.
        """
        try:
            for gate, _ in self._held_gates:
                # 1 ms poll: this is the rare rebuild path, and the default
                # 100 ms step made every contended rebuild wait a whole step
                # (measured 2026-09-26: concurrency file 1.05 s -> 1.98 s).
                gate.close_and_drain(timeout=max(0.0, deadline - time.monotonic()), interval=0.001)
        except RuntimeError as error:
            building = ", ".join(
                f"'{spell.spell_name}'"
                for spell in self._spells
                if spell._creation_gate is not None and spell._creation_gate.has_active_tickets()
            )
            raise RuntimeError(
                f"Melds are still building {building} after {self._timeout_seconds:g} s, so nothing was checked "
                "or rebuilt and the gates are open again. Try again once they have finished. A constructor that melds "
                "another spell, or runs validate_resolution() itself, cannot finish while a check or a rebuild waits "
                "for it."
            ) from error

    def __exit__(
            self,
            exc_type: Optional[type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """Publish completed inputs or record failure, then release producer ownership."""
        try:
            if exc_value is not None:
                self._abort(exc_value)
            elif self._finalize_contexts:
                try:
                    self._publish_completed_contexts()
                except BaseException as error:
                    self._abort(error)
                    raise
        finally:
            self.cleanup()

    def _publish_completed_contexts(self) -> None:
        """
        Publish a context for each affected spell whose phase-11 plan is present.

        Contract:
            - Runs before the gates reopen, so the first meld admitted after the
              window finds a ready context instead of electing a builder.
            - Skips spells without a factory and spells that still hold a
              context (the window did not reset them).
            - A constructed spell without a phase-11 plan (only structural
              phases ran, or resolution stopped on a validation error) is left
              unpublished; its next meld runs the normal validation path. It is
              NOT marked resolution_required here (before 0.2.8215 that flag
              routed a deferred 8-11 pass, which could not compile a spell
              without a Phase-5 blueprint; the deferred lane now runs the full
              target pass for such a spell).
            - Resolution flags stay with the producers that ran the phases; a
              target-local pass flags the dependencies it compiled without a
              plan of their own (0.2.8215).

        Raises:
            RuntimeError:
                Propagated from the factory when a present plan cannot build.
        """
        for spell in self._spells:
            factory = spell._creation_context_factory
            if factory is None or spell._creation_context is not None:
                continue
            if (
                    not spell.is_existing_creation
                    and spell._compiler_artifact._spell_codegen_creation is None
            ):
                continue
            factory.get_or_build_for_spell(spell)

    def _abort(self, error: BaseException) -> None:
        """Expose failure without leaving an unpublished Spell permanently pending."""
        for spell in self._spells:
            if spell._creation_context is not None:
                continue
            spell._creation_context_failure = error
            switch = spell._creation_context_switch
            state = switch.state
            if state:
                switch.advance(-state)
