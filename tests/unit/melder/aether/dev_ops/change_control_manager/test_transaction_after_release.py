"""
Unit tests for what runs after a root transaction has committed and released its claims (GitHub #592).

Contract under test:
- `TransactionSession.register_after_release` keeps one callback per key, in the order first registered;
  `take_after_release` hands them over once.
- `TransactionMediator` runs them after a root session commits, with the session gone and its claims released: not at a
  nested leave, not after an abort.
- A `VALIDATE` request claims each lender's Book shared, beside its own Book and check scope exclusive.
"""
from typing import Callable, Dict, List, Optional, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.conflict_manager.conflict_manager import (
    ChangeControlConflictManager,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.embargo_manager.embargo_manager import (
    ChangeControlEmbargoManager,
    ClaimMode,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.orchestrator import (
    ChangeControlOrchestrator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.strategies.validate_transaction_strategy import (
    ValidateTransactionStrategy,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_manager import (
    ChangeControlTransactionManager,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_mediator import (
    TransactionMediator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_session import (
    TransactionSession,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.aetheric_frame.dev_ops.devops_identity import DevopsIdentity
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry


def _session() -> TransactionSession:
    """
    Build one root session over an admitted-shape bind request.

    Returns:
        TransactionSession: The session.
    """
    manager = ChangeControlTransactionManager()
    request = manager.build_request(
        request_type=ChangeTransactionType.BIND,
        initiator_conduit_id="conduit-1",
        spellbook_id="book-1",
        scope_keys=["scope:spellbook:book-1"],
    )
    orchestrator = ChangeControlOrchestrator()
    admission = orchestrator.admit_request(
        request,
        transaction_manager=manager,
        conflict_manager=ChangeControlConflictManager(),
        embargo_manager=ChangeControlEmbargoManager(),
    )
    assert admission.admitted is True
    staged = orchestrator.get_staged(request.request_id)
    assert staged is not None
    return TransactionSession(request=request, staged=staged, owner_thread_id=1, capabilities=("bind",))


def _world() -> Tuple[TransactionMediator, DevopsIdentity]:
    """
    Build a mediator and a Book identity that may bind.

    Returns:
        Tuple[TransactionMediator, DevopsIdentity]: The mediator and the identity.
    """
    registry = DevopsInformationRegistry("frame-1")
    identity = DevopsIdentity(
        owner_kind="spellbook",
        owner_id="book-1",
        aetheric_frame_name="frame-1",
        metadata={"conjured": False},
        available_transactions=("bind",),
    )
    registry.register_identity(identity)
    mediator = TransactionMediator(
        transaction_manager=ChangeControlTransactionManager(),
        conflict_manager=ChangeControlConflictManager(),
        embargo_manager=ChangeControlEmbargoManager(),
        orchestrator=ChangeControlOrchestrator(),
        devops_information_registry=registry,
    )
    return mediator, identity


def _bind_root(mediator: TransactionMediator, identity: DevopsIdentity) -> TransactionSession:
    """
    Begin a bind of the Book as a root.

    Args:
        mediator: The mediator.
        identity: The Book's identity.

    Returns:
        TransactionSession: The session.
    """
    return mediator.begin_transaction(
        identity=identity,
        transaction_type="bind",
        spellbook_id="book-1",
        conduit_ids=("conduit-1",),
        scope_keys=["scope:spellbook:book-1"],
        metadata={},
    )


def test_one_callback_per_key_in_the_order_first_registered() -> None:
    """A second callback under a key is dropped; other keys keep their order; taking empties the session."""
    session = _session()
    ran: List[str] = []

    session.register_after_release("first", lambda: ran.append("first"))
    session.register_after_release("second", lambda: ran.append("second"))
    session.register_after_release("first", lambda: ran.append("first again"))
    for callback in session.take_after_release():
        callback()

    assert ran == ["first", "second"]
    assert session.take_after_release() == []


@pytest.mark.parametrize("call", ["register", "take"])
def test_a_cleaned_session_refuses_callbacks(call: str) -> None:
    """A session that has ended takes no callback and hands none over."""
    session = _session()
    session.cleanup()

    with pytest.raises(RuntimeError):
        if call == "register":
            session.register_after_release("key", lambda: None)
        else:
            session.take_after_release()


@pytest.mark.parametrize("ending", ["by frame", "by request id"])
def test_a_callback_runs_once_after_the_root_commits_with_its_claims_released(ending: str) -> None:
    """Inside the callback the session is gone and a change of the same Book gets in."""
    mediator, identity = _world()
    ran: List[bool] = []

    def after() -> None:
        """Note whether the session is gone, and whether a change of the Book gets in."""
        gone = mediator.get_active_session() is None
        again = _bind_root(mediator, identity)
        mediator.end_transaction_by_request_id(again.request.request_id)
        ran.append(gone)

    session = _bind_root(mediator, identity)
    session.register_after_release("loans", after)
    mediator.begin_frame()
    mediator.end_frame()
    assert ran == []

    if ending == "by frame":
        mediator.end_frame()
    else:
        mediator.end_transaction_by_request_id(session.request.request_id)

    assert ran == [True]


@pytest.mark.parametrize("ending", ["by frame", "by request id"])
def test_an_aborted_root_runs_no_callback(ending: str) -> None:
    """A change that rolls back has lent nothing, so nothing runs after it."""
    mediator, identity = _world()
    ran: List[str] = []
    session = _bind_root(mediator, identity)
    session.register_after_release("loans", lambda: ran.append("ran"))

    if ending == "by frame":
        mediator.end_frame(success=False)
    else:
        mediator.end_transaction_by_request_id(session.request.request_id, success=False)

    assert ran == []


def test_a_nested_frame_that_failed_leaves_no_callback_to_run() -> None:
    """One failed frame aborts the root, and the callbacks registered anywhere in it don't run."""
    mediator, identity = _world()
    ran: List[str] = []
    session = _bind_root(mediator, identity)
    mediator.begin_frame()
    session.register_after_release("loans", lambda: ran.append("ran"))

    mediator.end_frame(success=False)
    mediator.end_frame()

    assert ran == []


@pytest.mark.parametrize(("lenders", "shared"), [
    (None, ()),
    (("book-2", "book-3"), ("book-2", "book-3")),
    (("book-1", "book-2"), ("book-2",)),
])
def test_a_check_claims_each_lenders_book_shared(
        lenders: Optional[Tuple[str, ...]], shared: Tuple[str, ...]) -> None:
    """Its own Book and check scope stay exclusive; each other Book whose classes it judges is claimed shared."""
    manager = ChangeControlTransactionManager()
    _mediator_unused, identity = _world()
    metadata: Dict[str, object] = {"spellbook_id": "book-1"}
    if lenders is not None:
        metadata["lender_spellbook_ids"] = lenders

    plan = ValidateTransactionStrategy.build_start_plan(
        transaction_manager=manager,
        devops_information_registry=DevopsInformationRegistry("frame-2"),
        identity=identity,
        metadata=metadata,
    )

    expected = {
        manager.make_scope_key_spellbook("book-1"): ClaimMode.EXCLUSIVE.wire_value,
        manager.make_scope_key_spellbook_check("book-1"): ClaimMode.EXCLUSIVE.wire_value,
    }
    expected.update({manager.make_scope_key_spellbook(book): ClaimMode.SHARED.wire_value for book in shared})
    assert dict(plan["scope_claims"]) == expected
