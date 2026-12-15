"""
Unit tests: an untyped `Conduit.end_transaction()` ends a bind window as `end_transaction("bind")` does (patch
incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section C; Settled Choice 7; story #372,
melder 0.2.8335).

WHY THIS EXISTS. A conduit's bind window is opened under its Book's identity (`begin_transaction("bind")` delegates to
the Book). Until 0.2.8334 an untyped `end_transaction()` ended the thread's innermost frame through the mediator, so a
bind window ended that way skipped the Book's window end: its late binds were never compiled, their marks stayed
published and other threads' melds of them were refused (the probe of 2026-12-15). Since 0.2.8335 the untyped end asks
whether the thread's innermost session is the Book's bind session and, exactly then, calls the Book's typed bind end;
otherwise it ends the innermost frame as before.

The conduits are the conftest's, over a stub Book whose mediator is a MagicMock, so each test sees which end ran.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.conduit.conduit import Conduit


def _mediator(spellbook_stub: MagicMock, *, active: object, bind_session: object) -> MagicMock:
    """
    Give the stub mediator its innermost session and the Book's bind session.

    Args:
        spellbook_stub: The conftest's Book double.
        active: What `get_active_session()` returns.
        bind_session: What `get_session_for_identity(...)` returns.

    Returns:
        MagicMock: The stub mediator.
    """
    mediator: MagicMock = spellbook_stub._transaction_mediator
    mediator.get_active_session.return_value = active
    mediator.get_session_for_identity.return_value = bind_session
    return mediator


def test_untyped_end_runs_the_books_bind_end_when_the_innermost_session_is_its_bind_session(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    The innermost session is the Book's bind session (the same object): the Book's typed bind end runs, with the
    caller's `success`, and the mediator's frame end does not.
    """
    bind_session = SimpleNamespace(name="bind")
    mediator = _mediator(spellbook_stub, active=bind_session, bind_session=bind_session)

    conduit_dynamic_normal.end_transaction(success=False)

    spellbook_stub.end_transaction.assert_called_once_with(ChangeTransactionType.BIND, success=False)
    mediator.end_transaction.assert_not_called()
    mediator.get_session_for_identity.assert_called_once_with(
        identity=spellbook_stub._transaction_identity, transaction_type=ChangeTransactionType.BIND,
    )


def test_untyped_end_ends_the_innermost_frame_when_it_is_another_session(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A bind session below another innermost session (a nested notch, say) is not ended: the innermost frame is."""
    mediator = _mediator(
        spellbook_stub, active=SimpleNamespace(name="notch"), bind_session=SimpleNamespace(name="bind"),
    )

    conduit_dynamic_normal.end_transaction()

    mediator.end_transaction.assert_called_once_with(expected_type=None, success=True)
    spellbook_stub.end_transaction.assert_not_called()


def test_untyped_end_ends_the_innermost_frame_when_the_book_has_no_bind_session(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """With no bind session of the Book on the thread, the untyped end is the mediator's frame end, as before."""
    mediator = _mediator(spellbook_stub, active=SimpleNamespace(name="link"), bind_session=None)

    conduit_dynamic_normal.end_transaction(success=False)

    mediator.end_transaction.assert_called_once_with(expected_type=None, success=False)
    spellbook_stub.end_transaction.assert_not_called()


def test_untyped_end_with_no_session_at_all_reaches_the_mediators_refusal(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    No innermost session and no bind session: the two Nones are not "the same session", so the mediator's frame end
    runs and refuses as it always has.
    """
    mediator = _mediator(spellbook_stub, active=None, bind_session=None)
    mediator.end_transaction.side_effect = RuntimeError("No active transaction session exists on this thread.")

    with pytest.raises(RuntimeError, match="No active transaction session"):
        conduit_dynamic_normal.end_transaction()

    spellbook_stub.end_transaction.assert_not_called()


def test_a_typed_bind_end_still_delegates_without_reading_the_sessions(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """`end_transaction("bind")` is unchanged: it calls the Book's bind end and reads no session."""
    mediator = _mediator(spellbook_stub, active=None, bind_session=None)

    conduit_dynamic_normal.end_transaction("bind", success=True)

    spellbook_stub.end_transaction.assert_called_once_with(ChangeTransactionType.BIND, success=True)
    mediator.get_active_session.assert_not_called()
    mediator.end_transaction.assert_not_called()


def test_a_typed_end_of_another_kind_still_ends_the_mediators_frame(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A typed non-bind end keeps today's path: the mediator's frame end with the type asserted."""
    bind_session = SimpleNamespace(name="bind")
    mediator = _mediator(spellbook_stub, active=bind_session, bind_session=bind_session)

    conduit_dynamic_normal.end_transaction("notch")

    mediator.end_transaction.assert_called_once_with(expected_type="notch", success=True)
    spellbook_stub.end_transaction.assert_not_called()
