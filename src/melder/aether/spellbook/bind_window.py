from typing import TYPE_CHECKING, List, Tuple

from melder.utilities.general_base.cleanable import Cleanable
if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell


class BindWindow(Cleanable):
    """
    The record of one bind window of a Spellbook: what one root bind session of the Book staged and late-bound.

    Purpose:
        A Spellbook holds one record per open bind window, keyed by the window's request id (`window_id`, the root
        bind session's `request.request_id`), in `Spellbook._bind_windows` (0.2.8335, patch
        incidents_and_change_records_2026_12_15; closes C16 of GitHub #209). Until then the window's state lived in
        three Book-level lists that every window's start reset and every window's end read. Two windows on one Book
        never overlap, but they meet in the gap between the first window's session end and its last step, and there
        a second thread's window emptied the first one's lists: the first window's late bind was never compiled by
        its own call and its late-bind mark was never cleared. A record per window lets each window read, compile,
        clear and close only its own.

    Contract:
        - `window_id` is write-once: the root bind session's request id, the key the Book files the record under and
          the change id the window's incidents carry.
        - `record_late_bind` appends the spell id of each version the window bound after its Book was conjured, in
          bind order; the window's end clears exactly those late-bind marks (`SpellSystemStates.clear_late_bind_marks`)
          and compiles exactly those spells.
        - `stage` appends each spell the window bound, in bind order; their keys feed the commit's dirty marker, and
          the window's end compiles the late-bound ones among them.
        - `note_unrecorded` keeps each bind of the window that MutationResearch refused to record, with the reason; the
          window's end raises them as one error, once everything else is done (0.2.8367, GitHub #402).
        - The staged spells are borrowed: the Book owns them, and this record never cleans them.
        - The reads return detached tuples, so a caller never mutates the record through them.
        - Every method but `cleanup` raises RuntimeError once the record is cleaned.

    Owned State:
        - `_window_id`: the window's request id.
        - `_late_bind_spell_ids`: the late-bound spell ids, in bind order.
        - `_staged_spells`: the staged spells, in bind order (borrowed references).
        - `_unrecorded_binds`: the name, the spell id and the refusal of each bind that research has no record of, in
          bind order.

    Threading:
        Holds no lock. Only the window's owner thread touches a record: only that thread can end the session, and a
        nested bind joins the session on the same thread. The Book's map of records is read and written under the
        Book lock, one short section each.

    Lifecycle / Cleanup:
        Created by `Spellbook.begin_transaction` at the root start of a bind window on a thread; popped from the
        Book's map at the window's outermost end (`Spellbook._finish_bind_window`) and cleaned by
        `Spellbook._end_bind_window` once the window's marks are cleared and its reason closed. The Book's cleanup
        cleans every record still in its map. `cleanup()` is idempotent: it marks the record cleaned, clears its
        lists and deletes its fields.

    Registration:
        MELDER KERNEL - guarded. Spellbook-internal bookkeeping; never constructed by users.

    Subsystem Context:
        The per-window state of the Spellbook's late-bind window. The window's flag reason is the RiskManager's
        (`open_window_reason` / `close_window_reason`, keyed by the same request id); this record holds only what
        the Book itself must remember until the window ends.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The record of one Spellbook bind window: the spells it staged and the spell ids it
        late-bound. Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_window_id",
        "_late_bind_spell_ids",
        "_staged_spells",
        "_unrecorded_binds",
    ]

    def __init__(self, window_id: str) -> None:
        """
        Open the record of one bind window.

        Contract:
            - Starts with no late-bound spell id, no staged spell and no refused record.
            - Stores `window_id` as given; the Book passes the root bind session's request id.

        Args:
            window_id: The window's request id (the root bind session's `request.request_id`).

        Returns:
            None.
        """
        super().__init__()
        self._window_id: str = window_id
        self._late_bind_spell_ids: List[str] = []
        self._staged_spells: List[Spell] = []
        self._unrecorded_binds: List[Tuple[str, str, Exception]] = []

    def cleanup(self) -> None:
        """
        Release the record's state and retire it.

        Contract:
            - Idempotent: returns at once when already cleaned.
            - Marks the record cleaned first, so a read that comes after meets `check_cleaned()`'s RuntimeError, then
              clears its lists and deletes its fields. The staged spells are borrowed: they are dropped, never
              cleaned here.

        Threading:
            Called by the window's owner thread (`Spellbook._end_bind_window`) or by the Book's cleanup; takes no
            lock (see the class docstring).

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self._late_bind_spell_ids.clear()
        self._staged_spells.clear()
        self._unrecorded_binds.clear()
        del self._late_bind_spell_ids
        del self._staged_spells
        del self._unrecorded_binds
        del self._window_id

    @property
    def window_id(self) -> str:
        """
        Return the window's request id.

        Returns:
            str: The root bind session's request id.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        return self._window_id

    @property
    def late_bind_spell_ids(self) -> Tuple[str, ...]:
        """
        Return the spell ids the window late-bound, in bind order.

        Returns:
            Tuple[str, ...]: A detached tuple; empty for a window before conjure.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        return tuple(self._late_bind_spell_ids)

    @property
    def staged_spells(self) -> Tuple[Spell, ...]:
        """
        Return the spells the window staged, in bind order.

        Returns:
            Tuple[Spell, ...]: A detached tuple of the borrowed spells.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        return tuple(self._staged_spells)

    @property
    def unrecorded_binds(self) -> Tuple[Tuple[str, str, Exception], ...]:
        """
        Return the binds of the window that MutationResearch refused to record, in bind order.

        Returns:
            Tuple[Tuple[str, str, Exception], ...]: A detached tuple of the spell's name, its spell id and the refusal;
                empty when research recorded every bind, or isn't active.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        return tuple(self._unrecorded_binds)

    def note_unrecorded(self, spell_name: str, spell_id: str, refusal: Exception) -> None:
        """
        Keep that MutationResearch refused to record one bind of the window.

        Contract:
            - The bind itself goes on (0.2.8367, GitHub #402); the window's end tells the caller. Until then the refusal
              stopped the bind halfway: its Book had the spell, and the frame and Nexus never heard of it.

        Args:
            spell_name: The bound spell's name, for the message.
            spell_id: The bound spell's id, with which it can be declared later.
            refusal: What research raised.

        Returns:
            None.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        self._unrecorded_binds.append((spell_name, spell_id, refusal))

    def record_late_bind(self, spell_id: str) -> None:
        """
        Record that the window late-bound the version `spell_id`.

        Contract:
            - Appends `spell_id` after the ones already recorded; the window's end clears the late-bind mark of
              every recorded id and compiles the recorded spells that are still the Book's active versions.

        Args:
            spell_id: The late-bound version's spell id.

        Returns:
            None.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        self._late_bind_spell_ids.append(spell_id)

    def stage(self, spell: Spell) -> None:
        """
        Stage a spell the window bound.

        Contract:
            - Appends `spell` (borrowed) after the ones already staged; the Book pushes the staged spells' binding
              keys onto the window's session and compiles the late-bound ones at the window's end.

        Args:
            spell: The spell the window bound.

        Returns:
            None.

        Raises:
            RuntimeError: If the record has been cleaned.
        """
        self.check_cleaned()
        self._staged_spells.append(spell)
