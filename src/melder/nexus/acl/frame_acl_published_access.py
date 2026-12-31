import weakref
from typing import TYPE_CHECKING, Callable, Dict, NamedTuple, Tuple

from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from melder.nexus.frame_descriptor.frame_descriptor import FrameDescriptor
    from melder.nexus.frame_descriptor.spell_record import SpellRecord


class FrameACLRuleView(NamedTuple):
    """
    One spell rule as the judge reads it: its operation, its effect and its conditions, as plain values.

    Attributes:
        operation: What the rule is about, such as "visible" or "enable".
        effect: "allow" or "deny".
        conditions: Which spells it names; empty names them all. Nobody changes it after it was taken.
    """

    operation: str
    effect: str
    conditions: Dict[str, object]


class FrameACLRecordAnswer(NamedTuple):
    """
    What one room's rules say about one published spell.

    Attributes:
        visible: Whether the room's viewer shows it.
        sections: The payload sections it shows, sorted; empty when it isn't visible.
        enabled: Whether commands may use it.
    """

    visible: bool
    sections: Tuple[str, ...]
    enabled: bool


class FrameACLAccessLists(NamedTuple):
    """
    The per-record lists of one frame as published at one moment, all from one copy of the records.

    Attributes:
        visible_conduit_ids: Sorted ids of the conduits the viewer shows.
        conduit_payload_sections_by_id: Their visible payload sections.
        visible_spell_keys: Sorted keys of the spells the viewer shows.
        visible_spell_index_ids: Sorted ids of their spell indexes.
        spell_payload_sections_by_key: Their visible payload sections.
        enabled_conduit_ids: Sorted ids of the conduits commands may use.
        enabled_spell_index_ids: Sorted ids of the spell indexes commands may use.
    """

    visible_conduit_ids: Tuple[str, ...]
    conduit_payload_sections_by_id: Dict[str, Tuple[str, ...]]
    visible_spell_keys: Tuple[Tuple[str, str], ...]
    visible_spell_index_ids: Tuple[str, ...]
    spell_payload_sections_by_key: Dict[Tuple[str, str], Tuple[str, ...]]
    enabled_conduit_ids: Tuple[str, ...]
    enabled_spell_index_ids: Tuple[str, ...]


class FrameACLPublishedAccess(Cleanable):
    """

    Purpose:
        Answer, for one frame and one set of rules, about whatever is published in the frame now: a room is live
        (GitHub #594), so its lists are worked out when they're read and not once when it linked the world.

    Contract:
        - The rules are fixed values taken at compile; a rule change makes a new compile and a new object of this kind.
        - Conduit rules name no conduit, so one answer holds for every conduit of the frame.
        - A spell's answer is judged once for its record and kept until the record is replaced (records are
          replaced, never edited) or this object goes. A record that was removed or replaced meanwhile is treated as
          gone, and no read fails for it.

    Lifecycle / Cleanup:
        Owns the rule values and the kept answers; borrows the descriptor and the judge. Cleanup is idempotent.

    Threading:
        Read by many threads without a lock. Each read copies the record map in one step; two threads may judge the
        same record at once and keep the same answer.

    Registration:
        MELDER KERNEL - guarded. Made by `FrameACLCompiler`; never user-constructed.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. FrameACLPublishedAccess runtime object. Melder kernel machinery: read it to understand the
        runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_frame_descriptor",
        "_judge",
        "_view_rules",
        "_command_rules",
        "_conduits_visible",
        "_conduit_sections",
        "_conduits_enabled",
        "_answers",
    ]

    def __init__(
            self,
            *,
            frame_descriptor: FrameDescriptor,
            judge: Callable[
                [SpellRecord, Tuple[FrameACLRuleView, ...], Tuple[FrameACLRuleView, ...]], FrameACLRecordAnswer,
            ],
            view_rules: Tuple[FrameACLRuleView, ...],
            command_rules: Tuple[FrameACLRuleView, ...],
            conduits_visible: bool,
            conduit_sections: Tuple[str, ...],
            conduits_enabled: bool,
    ) -> None:
        """
        Keep one frame's rules, to be judged against what the frame publishes.

        Args:
            frame_descriptor: The frame's published records; borrowed.
            judge: Judges one record: `judge(record, view_rules, command_rules)`. The one the link uses.
            view_rules: The spell rules of the view family.
            command_rules: The spell rules of the command family.
            conduits_visible: Whether the frame's conduits are shown.
            conduit_sections: Their visible payload sections.
            conduits_enabled: Whether commands may use them.

        Returns:
            None.
        """
        super().__init__()
        self._frame_descriptor: FrameDescriptor = frame_descriptor
        self._judge: Callable[
            [SpellRecord, Tuple[FrameACLRuleView, ...], Tuple[FrameACLRuleView, ...]], FrameACLRecordAnswer,
        ] = judge
        self._view_rules: Tuple[FrameACLRuleView, ...] = view_rules
        self._command_rules: Tuple[FrameACLRuleView, ...] = command_rules
        self._conduits_visible: bool = conduits_visible
        self._conduit_sections: Tuple[str, ...] = conduit_sections
        self._conduits_enabled: bool = conduits_enabled
        # Kept per record object: an entry goes with its record, so ended spells leave nothing behind.
        self._answers: weakref.WeakKeyDictionary[SpellRecord, FrameACLRecordAnswer] = weakref.WeakKeyDictionary()

    def cleanup(self) -> None:
        """
        Let the borrowed descriptor and judge go, and drop the rules and kept answers. Safe to call twice.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self._answers.clear()
        del self._answers
        del self._view_rules
        del self._command_rules
        del self._conduit_sections
        del self._conduits_visible
        del self._conduits_enabled
        del self._judge
        del self._frame_descriptor

    def clone(self) -> FrameACLPublishedAccess:
        """
        Return access with the same rules over the same frame, with answers of its own.

        Returns:
            FrameACLPublishedAccess: The copy; the caller cleans it up.
        """
        self.check_cleaned()
        return FrameACLPublishedAccess(
            frame_descriptor=self._frame_descriptor,
            judge=self._judge,
            view_rules=self._view_rules,
            command_rules=self._command_rules,
            conduits_visible=self._conduits_visible,
            conduit_sections=self._conduit_sections,
            conduits_enabled=self._conduits_enabled,
        )

    def read(self) -> FrameACLAccessLists:
        """
        Work out the lists from what is published now.

        Returns:
            FrameACLAccessLists: All lists, from one copy of the conduit and spell maps.

        Raises:
            RuntimeError: If this object or the descriptor has been cleaned.
        """
        self.check_cleaned()
        visible_conduit_ids, conduit_sections = self.read_visible_conduits()
        visible_keys: Dict[Tuple[str, str], Tuple[str, ...]] = {}
        visible_index_ids = set()
        enabled_index_ids = set()
        for record_key, record in self._frame_descriptor.spell_records_by_key.items():
            if record.cleaned:
                continue
            answer = self._answer(record)
            if answer.visible:
                visible_keys[record_key] = answer.sections
                visible_index_ids.add(record.spell_index_id)
            if answer.enabled:
                enabled_index_ids.add(record.spell_index_id)
        return FrameACLAccessLists(
            visible_conduit_ids=visible_conduit_ids,
            conduit_payload_sections_by_id=conduit_sections,
            visible_spell_keys=tuple(sorted(visible_keys)),
            visible_spell_index_ids=tuple(sorted(visible_index_ids)),
            spell_payload_sections_by_key=visible_keys,
            enabled_conduit_ids=self.read_enabled_conduit_ids(),
            enabled_spell_index_ids=tuple(sorted(enabled_index_ids)),
        )

    def read_visible_conduits(self) -> Tuple[Tuple[str, ...], Dict[str, Tuple[str, ...]]]:
        """
        List the conduits the viewer shows now, without judging a spell.

        Returns:
            Tuple[Tuple[str, ...], Dict[str, Tuple[str, ...]]]: Sorted conduit ids, and their payload sections.

        Raises:
            RuntimeError: If this object or the descriptor has been cleaned.
        """
        self.check_cleaned()
        if not self._conduits_visible:
            return tuple(), {}
        conduit_ids = tuple(sorted(self._frame_descriptor.conduit_records_by_id))
        return conduit_ids, {conduit_id: self._conduit_sections for conduit_id in conduit_ids}

    def read_enabled_conduit_ids(self) -> Tuple[str, ...]:
        """
        List the conduits commands may use now, without judging a spell.

        Returns:
            Tuple[str, ...]: Sorted conduit ids.

        Raises:
            RuntimeError: If this object or the descriptor has been cleaned.
        """
        self.check_cleaned()
        if not self._conduits_enabled:
            return tuple()
        return tuple(sorted(self._frame_descriptor.conduit_records_by_id))

    def allows_command_conduit(self, conduit_id: str) -> bool:
        """
        Say whether commands may use one published conduit, without reading the others.

        Args:
            conduit_id: The conduit id.

        Returns:
            bool: False when conduits are closed, or no such conduit is published.
        """
        self.check_cleaned()
        return self._conduits_enabled and self._frame_descriptor.find_conduit_record(conduit_id) is not None

    def allows_command_spell_index(self, spell_index_id: str) -> bool:
        """
        Say whether commands may use one published spell index, judging its records only.

        Args:
            spell_index_id: The stable spell index id.

        Returns:
            bool: True when a published version of the index is enabled.
        """
        self.check_cleaned()
        return any(
            self._answer(record).enabled
            for record in self._frame_descriptor.spell_records_with_index_id(spell_index_id)
            if not record.cleaned
        )

    def _answer(self, record: SpellRecord) -> FrameACLRecordAnswer:
        """
        Return the kept answer for one record, judging it the first time.

        Args:
            record: A published spell record.

        Returns:
            FrameACLRecordAnswer: The rules' answer.
        """
        answer = self._answers.get(record)
        if answer is None:
            answer = self._judge(record, self._view_rules, self._command_rules)
            self._answers[record] = answer
        return answer
