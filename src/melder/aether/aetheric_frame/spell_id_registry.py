import threading
from typing import TYPE_CHECKING, Dict, Optional, Tuple

from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from melder.aether.spellbook.spellbook import Spellbook


class SpellIdRegistry(Cleanable):
    """
    Which Spellbook owns each spell_id in one uniqueness scope.

    Purpose:
        Give spell-id ownership one owner and one answer. A spell_id is the SHA256 of a registered object's code, so
        two Books binding one object mint one id, and one object is one spell: within its uniqueness scope a spell_id
        belongs to at most one Book. This registry records that Book, decides between racing Books in one atomic
        step, and answers "is it taken, and by whom" in one dict lookup (0.2.8327, GitHub #361 under epic #359).

    Contract:
        - Maps a spell_id to the Book that owns it. The entry is written when a Book takes ownership of the id - its
          `bind` or `bind_inactive`, before conjure or after - and removed when the Book gives it up: a retirement
          (`cleanup_spell`, the unwind of a refused bind window) or the Book's own teardown. An ownership transfer
          moves it to the target Book. The Books keep it equal to their owned-id sets (`Spellbook._spell_ids`): an id
          is in this registry under a Book exactly while it is in that Book's set.
        - `claim` decides between Books: of any number of Books claiming one free id at once, exactly one is recorded,
          and every other call is told which Book holds it.
        - Only the holder removes or moves its entry: `release` and `move` check the holder first.
        - The registry stores and compares owners by identity and calls nothing on them, so it holds no reference
          that outlives an entry and never runs Book code.

    Uniqueness scope:
        One registry per scope, chosen by the spell-id regime the Aether seals when its first frame is born:
        process-wide unique spell ids (the default) - one registry the Aether owns, which every frame uses; per-frame
        spell ids - one registry per frame, owned by that frame (`AethericFrame.spell_id_registry`).

    Threading / Concurrency:
        - `claim` and `owner_of` take no lock. A claim is one `dict.setdefault` call with an entry object of its
          own, which the dict applies atomically on free-threaded CPython: the call whose entry was stored registered
          the id, and every other call reads the entry that was. `owner_of` is one `dict.get`.
        - `release`, `move` and `cleanup` serialize on one leaf `threading.Lock`: each reads the entry and then
          deletes or replaces it, and nothing else writes an existing key - a claim only inserts a missing one - so
          the entry they read is the entry they change. Nothing runs under the lock but those dict operations, so
          no lock-order edge leaves it: a Book calls in holding its own lock (Book -> registry), never the reverse.

    Lifecycle / Cleanup:
        `cleanup()` is idempotent: it empties the map under the lock and marks the registry cleaned. The emptied map
        and the lock are kept as documented post-cleanup fields, because Books outlive the registry of a frame or
        Aether torn down before them: their lock-free reads (`owner_of`) answer None, and their releases at their own
        teardown are no-ops, instead of raising AttributeError. A claim on a cleaned registry raises the cleaned
        RuntimeError.

    Registration:
        MELDER KERNEL. Constructed by `Aether` (the process-wide registry) or `AethericFrame` (a per-frame one); never
        a bind target.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Which Spellbook owns each spell_id in one uniqueness scope: claimed at bind, released when
        the Book gives the id up. Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + ["_owners", "_lock"]

    def __init__(self) -> None:
        """
        Initialize an empty registry with its own leaf lock.

        Contract:
            - Starts live and empty; owns its map and its `threading.Lock`.
            - Each value of the map is a one-item tuple holding the owning Book. The tuple is the entry a claim
              created, so a claim can tell its own entry from one an earlier claim stored, the holder's included.

        Returns:
            None.
        """
        super().__init__()
        self._owners: Dict[str, Tuple[Spellbook]] = {}
        self._lock: threading.Lock = threading.Lock()

    def cleanup(self) -> None:
        """
        Empty the registry and mark it cleaned.

        Contract:
            - Idempotent: a second call returns at once.
            - Empties the map under the lock, so a `release` or `move` in flight either finishes before it or finds
              the registry cleaned.
            - Keeps the emptied map and the lock (see the class Lifecycle): a Book of a torn-down frame or Aether
              reads None from `owner_of` and releases as a no-op afterwards.

        Threading:
            Checks `_cleaned`, takes the lock and checks again under it.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._owners.clear()

    def claim(self, spell_id: str, owner: Spellbook) -> Optional[Spellbook]:
        """
        Record `owner` as the owner of `spell_id` unless another Book already holds it, in one atomic step.

        Contract:
            - Returns None when this call registered the id: `owner` holds it from now on.
            - Otherwise returns the Book that holds it, `owner` included, and changes nothing. The duplicate spell-ID
              guard of `Spellbook.bind` and `bind_inactive` refuses the bind then (`SpellIdCollisionError`).
            - Of several Books claiming one free id at once, exactly one call returns None.

        Args:
            spell_id: The spell_id the Book is binding.
            owner: The Book taking ownership of it.

        Returns:
            Optional[Spellbook]: None when this call registered the id; otherwise the Book that holds it.

        Raises:
            RuntimeError: If the registry has been cleaned.

        Threading:
            No lock: one `dict.setdefault` call with an entry object created by this call. The dict stores the
            entry or returns the one already there, atomically, so the call whose entry was stored is the one that
            registered the id.
        """
        self.check_cleaned()
        entry = (owner,)
        held = self._owners.setdefault(spell_id, entry)
        if held is entry:
            return None
        return held[0]

    def release(self, spell_id: str, owner: Spellbook) -> None:
        """
        Remove `owner`'s entry for `spell_id`, when `owner` holds it.

        Contract:
            - Removes the entry only when its holder is `owner`; an entry another Book holds, or no entry, is left
              as it is. So a release is idempotent, and a Book that gave the id up through a transfer (`move`)
              releases nothing.
            - A no-op on a cleaned registry: a Book outliving its frame's or Aether's registry releases its ids at
              its own teardown.

        Args:
            spell_id: The spell_id the Book gives up.
            owner: The Book giving it up.

        Returns:
            None.

        Threading:
            Under the registry's leaf lock: the read and the delete see no other release, move or cleanup between
            them, and a racing claim cannot change an existing entry.
        """
        with self._lock:
            if self._cleaned:
                return
            held = self._owners.get(spell_id)
            if held is not None and held[0] is owner:
                del self._owners[spell_id]

    def move(self, spell_id: str, source: Spellbook, target: Spellbook) -> None:
        """
        Hand `source`'s entry for `spell_id` to `target`, for an ownership transfer and its rollback.

        Contract:
            - The id stays registered the whole time: no other Book can claim it between the two owners.
            - Refuses, changing nothing, when `source` does not hold the id.

        Args:
            spell_id: The spell_id changing owners.
            source: The Book that holds it now.
            target: The Book that holds it after the call.

        Returns:
            None.

        Raises:
            RuntimeError: If the registry has been cleaned, or `source` does not hold `spell_id` (no entry, or
                another Book's).

        Threading:
            Under the registry's leaf lock, like `release`.
        """
        with self._lock:
            self.check_cleaned()
            held = self._owners.get(spell_id)
            if held is None or held[0] is not source:
                raise RuntimeError(
                    f"SpellIdRegistry cannot move spell_id {spell_id}: the Spellbook moving it does not hold it "
                    f"({'no Spellbook holds it' if held is None else 'another Spellbook holds it'}). A spell_id "
                    "changes owners only from the Spellbook that registered it. This is a Melder bug; please report "
                    "it with this message."
                )
            self._owners[spell_id] = (target,)

    def owner_of(self, spell_id: str) -> Optional[Spellbook]:
        """
        Return the Book that owns `spell_id`, or None when no Book of this scope does.

        Contract:
            - The duplicate spell-ID guard's test (`Spellbook._spell_id_registered`), and through it
              `registered_spell_id`, `check_if_bound`, `ensure_bound`'s first check and `Aether._check_for_spell`.
            - None on a cleaned registry.

        Args:
            spell_id: The spell_id to ask about.

        Returns:
            Optional[Spellbook]: The owning Book, or None.

        Threading:
            No lock: one `dict.get`, a point-in-time answer a claim or release on another thread can change right
            after it is read.
        """
        held = self._owners.get(spell_id)
        if held is None:
            return None
        return held[0]
