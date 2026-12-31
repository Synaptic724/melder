"""
Integration tests: the change records a real frame keeps (patch incidents_and_change_records_2026_12_15,
component_patch_transaction_admission_plane.md, Validation Expectations; architecture Scope 5 and Invariant 6; story
#372, melder 0.2.8335).

WHY THIS EXISTS. Every root change-control transaction that ends leaves one value record in its frame's
ChangeControlManager - its request id, type, initiator, targets, the caller's reason where the verb takes one, the
outcome and the time - written by the TransactionMediator on every exit path; `cleanup_spell`, which runs no
transaction, writes its own; a check (a meld, `validate_resolution()`, `Conduit._validate_pending` - the check behind
the `devops_validate_pending` room command since ticket #380) writes none. The queue keeps the last 256 records per
frame, oldest dropped. Until 0.2.8335 nothing recorded who changed what. These tests drive the verbs on real frames,
with creation caching off, and read the queue in order.
"""
from collections.abc import Iterator
from typing import List, Protocol, Sequence, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_record.change_record import ChangeRecord
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import SpellStateChangeReason
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook


class Greeter(Protocol):
    """The contract the index's versions are bound under."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The index's first version."""

    def greet(self) -> str:
        """
        Returns:
            str: "hello".
        """
        return "hello"


class Spanish:
    """A second version of the same index."""

    def greet(self) -> str:
        """
        Returns:
            str: "hola".
        """
        return "hola"


class Listener:
    """A consumer of the index's active version."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Args:
            greeter: The active version.
        """
        self.greeter = greeter


class Temporary:
    """A spell the dynamic test disposes with `cleanup_spell`."""


class Alpha:
    """A late bind of the dynamic test's bind window."""


class Beta:
    """A second late bind of the same window."""


@pytest.fixture(autouse=True)
def reset_aether_for_change_records() -> Iterator[None]:
    """
    Give each test a clean Aether singleton and frame registry, before and after.

    Returns:
        Iterator[None]: The generator pytest drives.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _book(frame_name: str, system_state: str) -> Spellbook:
    """
    Return a Book on its own frame, settled with creation caching off, not yet conjured.

    Args:
        frame_name: The frame.
        system_state: "dynamic" or "automatic".

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults())
    book.configure_aether_frame(
        system_state=system_state, disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    return book


def _records(book: Spellbook) -> Tuple[ChangeRecord, ...]:
    """
    Return the frame's change records, oldest first.

    Args:
        book: A Book of the frame.

    Returns:
        Tuple[ChangeRecord, ...]: `ChangeControlManager.list_change_records()`.
    """
    return book._aetheric_frame.dev_ops_manager.change_control_manager.list_change_records()


def _shape(records: Sequence[ChangeRecord]) -> List[Tuple[str, str]]:
    """
    Return each record's (change type, outcome), in order.

    Args:
        records: The records.

    Returns:
        List[Tuple[str, str]]: The pairs.
    """
    return [(record.change_type, record.outcome) for record in records]


def test_a_dynamic_frames_changes_leave_their_records_in_order_and_its_checks_none(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    The verbs of a dynamic frame, each leaving one record in order: three binds, the conjure, one bind window with two
    late binds, a parked version's bind, a notch with a reason, a notch whose switch fails and is rolled back, and a
    `cleanup_spell`; then a meld, `validate_resolution()` and `_validate_pending(None)` leave none.

    Contract:
        - The records, oldest first: bind x3, conjure, bind (the window), bind (the parked version), notch committed,
          notch aborted, cleanup_spell committed.
        - The committed notch carries the reason's value as `why`, the conduit's identity as its initiator, the Book
          and the notched version; `cleanup_spell`'s id is "op-" plus a uuid4 hex and it names the disposed version.
        - Every transaction's change id is its own request id: no two records share one.
        - Fails at 0.2.8334: nothing kept change records.
    """
    book = _book("change-records-dynamic", "dynamic")
    start = len(_records(book))
    english_id = book.bind(spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many)
    listener_id = book.bind(spell=Listener, existence=Existence.many)
    temporary_id = book.bind(spell=Temporary, existence=Existence.many)
    root = book.conjure(dynamic=True, name="change-records-dynamic-root")
    try:
        with book.transaction("bind"):
            book.bind(spell=Alpha, existence=Existence.many)
            book.bind(spell=Beta, existence=Existence.many)
        index = book.find_spell_by_spell_id(english_id).spell_index
        spanish_id = root.bind_inactive(
            spell=Spanish, spell_index=index, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
        )
        root.notch_spell(
            spell_index=index, spell_id=spanish_id, change_reason=SpellStateChangeReason.mutation_contract_set,
        )

        def _refuse(*args: object, **kwargs: object) -> None:
            """The notch's seam failing inside its window: the Conduit rolls the window back."""
            raise RuntimeError("seam refused")

        with monkeypatch.context() as patched:
            patched.setattr(Spellbook, "_apply_notch", _refuse)
            with pytest.raises(RuntimeError, match="seam refused"):
                root.notch_spell(spell_index=index, spell_id=english_id)
        root.cleanup_spell(spell_id=temporary_id)

        records = _records(book)[start:]
        assert _shape(records) == [
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("conjure", ChangeRecord.OUTCOME_COMMITTED),
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("notch", ChangeRecord.OUTCOME_COMMITTED),
            ("notch", ChangeRecord.OUTCOME_ABORTED),
            (ChangeRecord.TYPE_CLEANUP_SPELL, ChangeRecord.OUTCOME_COMMITTED),
        ], _shape(records)
        notch = records[6]
        assert notch.why == SpellStateChangeReason.mutation_contract_set.value
        assert (notch.initiator_kind, notch.initiator_id) == ("conduit", root._id)
        assert (notch.spellbook_id, notch.spell_id) == (book._id, spanish_id)
        cleanup = records[8]
        assert cleanup.change_id.startswith("op-") and len(cleanup.change_id) == len("op-") + 32
        assert (cleanup.spell_id, cleanup.conduit_ids) == (temporary_id, (root._id,))
        assert len({record.change_id for record in records}) == len(records)

        checked = len(_records(book))
        root.meld(spell_id=listener_id)
        root.validate_resolution()
        root._validate_pending(None)
        assert len(_records(book)) == checked, "a check wrote a change record"
    finally:
        root.cleanup()


def test_an_automatic_frame_records_only_its_binds_and_its_conjure() -> None:
    """
    An automatic frame has no structural verb after conjure: its records are its binds and its conjure, all
    committed, and its melds add none.
    """
    book = _book("change-records-automatic", "automatic")
    start = len(_records(book))
    english_id = book.bind(spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many)
    listener_id = book.bind(spell=Listener, existence=Existence.many)
    root = book.conjure(name="change-records-automatic-root")
    try:
        root.meld(spell_id=listener_id)
        root.meld(spell_id=english_id)

        assert _shape(_records(book)[start:]) == [
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("bind", ChangeRecord.OUTCOME_COMMITTED),
            ("conjure", ChangeRecord.OUTCOME_COMMITTED),
        ]
    finally:
        root.cleanup()


def test_three_hundred_changes_keep_the_last_256() -> None:
    """
    The queue keeps the last 256 records of its frame, oldest dropped: after 300 notches (unchecked, so the run stays
    short) on top of the binds and the conjure, the 256 records kept are all notches, in the order they were made.
    """
    book = _book("change-records-bound", "dynamic")
    english_id = book.bind(spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many)
    root = book.conjure(dynamic=True, name="change-records-bound-root")
    try:
        index = book.find_spell_by_spell_id(english_id).spell_index
        spanish_id = root.bind_inactive(
            spell=Spanish, spell_index=index, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
        )
        for turn in range(300):
            root.notch_spell(spell_index=index, spell_id=spanish_id if turn % 2 == 0 else english_id, validate=False)

        records = _records(book)
        assert len(records) == 256
        assert {record.change_type for record in records} == {"notch"}
        assert [record.spell_id for record in records[-2:]] == [spanish_id, english_id]
        assert [record.recorded_at for record in records] == sorted(record.recorded_at for record in records)
    finally:
        root.cleanup()
