from dataclasses import dataclass
from typing import ClassVar, FrozenSet, Optional, Tuple


@dataclass(frozen=True, slots=True)
class ChangeRecord:
    """
    One small value record of one change that ended: what changed, who asked, why, and how it ended.

    Purpose:
        The frame's change history (#371 P3). The TransactionMediator writes one record at every root transaction end,
        whatever the exit, and `Conduit.cleanup_spell` - which stays outside the mediator - writes its own; the
        ChangeControlManager keeps them in a bounded queue (`record_change`, `list_change_records`). Checks (a meld,
        `validate_resolution()`, a room's `devops_validate_pending`) write none.

    Contract:
        - Frozen, slotted and value-only: every field is a str, a float, None or a tuple of str. Assigning a field
          raises `dataclasses.FrozenInstanceError`.
        - `__post_init__` refuses a field of the wrong type (TypeError), an empty `change_id` or `change_type`, and an
          `outcome` other than the three (ValueError), so a malformed record never reaches the queue.
        - The same record in automatic and dynamic frames: nothing in either writer reads the frame's mode.

    Fields:
        change_id: The root request id (`tx-` plus a uuid4 hex) or an operation id (`op-` plus a uuid4 hex).
        change_type: The transaction's lowercase name (`bind`, `notch`, `conjure`, ...) or `cleanup_spell`.
        initiator_kind: The twin identity's `owner_kind`; None when the change had no identity.
        initiator_id: The twin identity's `owner_id`; None when the change had no identity.
        spellbook_id: The Book the change targeted, or None.
        conduit_ids: The conduits the change named.
        spell_id: The spell id the change named, when it named one.
        spell_index_id: The index id the change named, when it named one.
        why: The caller's `change_reason` where the verb takes one (the notch); else None.
        outcome: `committed`, `aborted` or `failed` (the class constants).
        recorded_at: `time.time()` when the record was written - the clock of the request's `created_at`.

    Threading:
        Immutable after construction; safe to share and read from any thread without a lock.

    Lifecycle / Cleanup:
        Holds no resource and needs no cleanup. Lost with the frame: records live in memory only (persistence is
        the Crystallizer's, later).

    Registration:
        MELDER KERNEL - guarded. Written by the TransactionMediator and `Conduit.cleanup_spell`; never
        user-constructed.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. One value record of one change that ended (its id, type, initiator, targets,
        reason and outcome), kept in the ChangeControlManager's bounded queue. Melder kernel machinery:
        read it to understand the runtime, do not drive it directly.
    """

    OUTCOME_COMMITTED: ClassVar[str] = "committed"
    OUTCOME_ABORTED: ClassVar[str] = "aborted"
    OUTCOME_FAILED: ClassVar[str] = "failed"
    TYPE_CLEANUP_SPELL: ClassVar[str] = "cleanup_spell"
    _OUTCOMES: ClassVar[FrozenSet[str]] = frozenset({OUTCOME_COMMITTED, OUTCOME_ABORTED, OUTCOME_FAILED})

    change_id: str
    change_type: str
    initiator_kind: Optional[str]
    initiator_id: Optional[str]
    spellbook_id: Optional[str]
    conduit_ids: Tuple[str, ...]
    spell_id: Optional[str]
    spell_index_id: Optional[str]
    why: Optional[str]
    outcome: str
    recorded_at: float

    def __post_init__(self) -> None:
        """
        Refuse a malformed record.

        Contract:
            - Each field's type is checked; the record is never changed.

        Returns:
            None.

        Raises:
            TypeError: For a field of the wrong type: `change_id`, `change_type` and `outcome` not a str; an optional
                text field neither None nor a str; `conduit_ids` not a tuple of str; `recorded_at` not a number (a
                bool is not one).
            ValueError: For an empty `change_id` or `change_type`, or an `outcome` other than `committed`,
                `aborted` and `failed`.
        """
        # The checks read each field as `object`: the annotations state the contract, these enforce it at runtime.
        required: Tuple[Tuple[str, object], ...] = (
            ("change_id", self.change_id),
            ("change_type", self.change_type),
            ("outcome", self.outcome),
        )
        for name, value in required:
            if not isinstance(value, str):
                raise TypeError(f"ChangeRecord.{name} must be a str; got {type(value).__name__}.")
            if not value:
                raise ValueError(f"ChangeRecord.{name} cannot be empty.")
        optional: Tuple[Tuple[str, object], ...] = (
            ("initiator_kind", self.initiator_kind),
            ("initiator_id", self.initiator_id),
            ("spellbook_id", self.spellbook_id),
            ("spell_id", self.spell_id),
            ("spell_index_id", self.spell_index_id),
            ("why", self.why),
        )
        for name, value in optional:
            if value is not None and not isinstance(value, str):
                raise TypeError(f"ChangeRecord.{name} must be a str or None; got {type(value).__name__}.")
        conduit_ids: object = self.conduit_ids
        if not isinstance(conduit_ids, tuple) or not all(isinstance(item, str) for item in conduit_ids):
            raise TypeError(f"ChangeRecord.conduit_ids must be a tuple of str; got {conduit_ids!r}.")
        if self.outcome not in self._OUTCOMES:
            raise ValueError(
                f"ChangeRecord.outcome must be one of {sorted(self._OUTCOMES)}; got {self.outcome!r}."
            )
        recorded_at: object = self.recorded_at
        if isinstance(recorded_at, bool) or not isinstance(recorded_at, (int, float)):
            raise TypeError(f"ChangeRecord.recorded_at must be a number of seconds; got {recorded_at!r}.")
