"""Unit coverage: a bind's commit compiles nothing and undoes nothing (late_bind_compile_after_commit, #362).

Since story #362 (the owner's decisions of 2026-12-09) a late bind's Phases 1-4 run right after its window commits, in
the bind call itself, and a failed compile leaves the spell bound and broken. So ChangeControlManager's structural
validator compiles no bind request's spells, the dispatcher remembers no refused bind, and no default abort hook acts
on a refused bind; since 0.2.8334 (C15 of #209) a notch's commit compiles nothing either. These tests drive a manager
over a mocked SpellSystemStates with a
Spellbook double that records the structural-phase runs it is asked for. On 0.2.8327 the bind tests fail: the
validator compiled the staged bind spells, refused one compiled broken, and the abort hook asked the Book to unwind.
"""

import traceback
from types import SimpleNamespace
from typing import List, Optional
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_control_manager import ChangeControlManager
from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.staged_mutation import (
    ChangeControlStagedMutation,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class _BookDouble:
    """
    Spellbook double for the structural validator and the abort path.

    Purpose:
        Record each structural-phase run with the spells it was handed. It has no unwind of its own, so an abort hook
        that tried to unwind a refused bind would raise AttributeError.
    """

    def __init__(self) -> None:
        """Start conjured, with nothing recorded."""
        self._conjured: bool = True
        self.phase_runs: List[List[object]] = []

    def _run_post_conjure_structural_phases(self, spells: List[object]) -> None:
        """Record one structural-phase run."""
        self.phase_runs.append(list(spells))


@pytest.fixture
def manager() -> ChangeControlManager:
    """A manager over a mocked SpellSystemStates."""
    return ChangeControlManager(MagicMock())


def _resolve_to(monkeypatch: pytest.MonkeyPatch, book: Optional[_BookDouble]) -> None:
    """Make every staged mutation resolve to `book` (or to no Spellbook)."""
    monkeypatch.setattr(ChangeControlManager, "_resolve_spellbook_for_staged", lambda self, staged: book)


def _staged(request_type: ChangeTransactionType) -> ChangeControlStagedMutation:
    """A staged mutation of `request_type` with one binding key, as a late bind of one spell stages it."""
    return ChangeControlStagedMutation.from_request(
        request_id=f"req-{request_type.value}",
        request_type=request_type,
        initiator_conduit_id="conduit-1",
        spellbook_id="spellbook-1",
        conduit_ids=("conduit-1",),
        scope_keys=(),
        binding_keys=(("frame", "binding"),),
        contract_keys=(),
        metadata=None,
    )


def _spell(name: str, *, compiled: bool, broken: bool) -> SimpleNamespace:
    """A staged spell stand-in: a Phase 4 result when compiled, and whether that result is broken."""
    return SimpleNamespace(
        name=name,
        validation_result_phase4=object() if compiled else None,
        is_broken=broken,
        _compiler_artifact=SimpleNamespace(_root_blueprint_phase5=object() if compiled else None),
    )


def _stage_spells(monkeypatch: pytest.MonkeyPatch, book: _BookDouble, spells: List[SimpleNamespace]) -> None:
    """Make the staged binding keys resolve to `spells` in `book`."""
    _resolve_to(monkeypatch, book)
    monkeypatch.setattr(
        ChangeControlManager,
        "_resolve_spells_for_binding_keys",
        lambda self, spellbook, binding_keys: list(spells) if spellbook is book else [],
    )


def _admit(manager: ChangeControlManager, request_type: ChangeTransactionType) -> str:
    """Admit one request of `request_type` on a Spellbook scope and return its id."""
    request = manager.transaction_manager().build_request(
        request_type=request_type,
        initiator_conduit_id="conduit-1",
        scope_keys=["scope:spellbook:spellbook-1"],
    )
    admission = manager.admit_request(request)
    assert admission.admitted is True
    return request.request_id


def test_a_bind_commit_compiles_none_of_its_staged_spells(
        manager: ChangeControlManager,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The structural validator runs no phases for a bind, whatever its staged spells' state."""
    book = _BookDouble()
    _stage_spells(monkeypatch, book, [_spell("pending", compiled=False, broken=False)])

    manager._default_structural_validator(_staged(ChangeTransactionType.BIND))

    assert book.phase_runs == []


def test_a_bind_commit_does_not_refuse_a_spell_already_compiled_broken(
        manager: ChangeControlManager,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The window's end reports a spell its binding thread compiled broken; the commit itself refuses nothing."""
    book = _BookDouble()
    _stage_spells(monkeypatch, book, [_spell("broken", compiled=True, broken=True)])

    manager._default_structural_validator(_staged(ChangeTransactionType.BIND))

    assert book.phase_runs == []


def test_a_notch_commit_compiles_none_of_its_staged_members_either(
        manager: ChangeControlManager,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Since 0.2.8334 (C15 of GitHub #209; the owner's `validate` parameter of 2026-12-14) a notch's commit compiles
    nothing: the notch entry's own check is the only one, and `notch_spell(validate=False)` runs none. Until then a
    member with no Phase-4 result and no root blueprint ran its phases here.
    """
    book = _BookDouble()
    pending = _spell("pending", compiled=False, broken=False)
    compiled = _spell("compiled", compiled=True, broken=False)
    _stage_spells(monkeypatch, book, [pending, compiled])

    manager._default_structural_validator(_staged(ChangeTransactionType.NOTCH))

    assert book.phase_runs == []


def test_a_bind_refused_by_a_structural_validator_propagates_unchanged_and_nothing_unwinds_it(
        manager: ChangeControlManager,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A refusal a caller-installed structural validator raises reaches the caller as it is, with no note added."""
    book = _BookDouble()
    _resolve_to(monkeypatch, book)
    refusal = SpellbookValidationError([])

    def _structural(staged: ChangeControlStagedMutation) -> None:
        raise refusal

    manager.set_structural_validator(_structural)
    request_id = _admit(manager, ChangeTransactionType.BIND)

    with pytest.raises(SpellbookValidationError) as raised:
        manager.commit_request(request_id)

    assert raised.value is refusal
    assert len(traceback.format_exception_only(raised.value)) == 1, "the refusal gained a note"
    assert manager.transaction_manager().get_in_flight(request_id) is None


def test_a_refused_bind_whose_book_cannot_be_resolved_gains_no_note(
        manager: ChangeControlManager,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With no undo there is nothing to report as not undone: the refusal propagates without a note."""
    _resolve_to(monkeypatch, None)
    refusal = RuntimeError("refused")

    def _structural(staged: ChangeControlStagedMutation) -> None:
        raise refusal

    manager.set_structural_validator(_structural)
    request_id = _admit(manager, ChangeTransactionType.BIND)

    with pytest.raises(RuntimeError) as raised:
        manager.commit_request(request_id)

    assert raised.value is refusal
    assert len(traceback.format_exception_only(raised.value)) == 1, "the refusal gained a note"


def test_an_aborted_bind_request_ends_cleanly(manager: ChangeControlManager, monkeypatch: pytest.MonkeyPatch) -> None:
    """Guard: an in-window abort releases the request and raises nothing."""
    _resolve_to(monkeypatch, _BookDouble())
    request_id = _admit(manager, ChangeTransactionType.BIND)

    manager.abort_request(request_id)

    assert manager.transaction_manager().get_in_flight(request_id) is None
