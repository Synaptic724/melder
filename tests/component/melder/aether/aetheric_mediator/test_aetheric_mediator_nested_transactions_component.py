"""
Component tests: nested transactions on the Aetheric Mediator plane (GitHub #382, 0.2.8341).

The plane's nesting, identity-first and modelled on the frame-level mediator: the same identity on the same thread is
one session, and a call that joins it claims its own plan into it; `begin(existing_request_id=...)` nests another
identity's call under an open session on the calling thread; a joined call whose plan meets another holder's claim,
or needs an upgrade, is refused at once and never waits; anything else opens a new root.
`Mediator.get_active_session()` answers the calling thread's newest open session.

Real plane, real claim table; the strategies are test-only, registered on vocabulary members no subsystem submits yet.
"""
import threading
import time
from typing import Dict, Iterator, List

import pytest

from melder.aether.aetheric_mediator.admission_orchestrator import AdmissionOrchestrator
from melder.aether.aetheric_mediator.claim_mode import ClaimMode
from melder.aether.aetheric_mediator.identity import Identity
from melder.aether.aetheric_mediator.mediator import Mediator
from melder.aether.aetheric_mediator.scope_keys import ScopeKey
from melder.aether.aetheric_mediator.transaction_session import TransactionSession
from melder.aether.aetheric_mediator.transaction_strategy import TransactionStrategy
from melder.aether.aetheric_mediator.transaction_type import TransactionType


class WholeWorld(TransactionStrategy):
    """Test-only: `world` EXCLUSIVE, as a checkpoint load claims it."""

    @staticmethod
    def build_start_plan(*, submitter: Identity, metadata: Dict[str, object]) -> Dict[str, ClaimMode]:
        """Claim the whole world."""
        return {ScopeKey.world(): ClaimMode.EXCLUSIVE}

    @staticmethod
    def on_start(*, submitter: Identity, staged: object) -> None:
        """Nothing to start."""
        return None

    @staticmethod
    def on_end(*, submitter: Identity, staged: object) -> None:
        """Nothing to end."""
        return None


class FrameWork(TransactionStrategy):
    """Test-only: `world` INTENT plus `frame:<metadata["frame"]>` EXCLUSIVE, as a frame birth claims it."""

    @staticmethod
    def build_start_plan(*, submitter: Identity, metadata: Dict[str, object]) -> Dict[str, ClaimMode]:
        """Claim one frame under the world."""
        return {ScopeKey.world(): ClaimMode.INTENT, ScopeKey.frame(str(metadata["frame"])): ClaimMode.EXCLUSIVE}

    @staticmethod
    def on_start(*, submitter: Identity, staged: object) -> None:
        """Nothing to start."""
        return None

    @staticmethod
    def on_end(*, submitter: Identity, staged: object) -> None:
        """Nothing to end."""
        return None


@pytest.fixture()
def plane() -> Iterator[Mediator]:
    """
    A real plane: WholeWorld on CHECKPOINT_LOAD and AGENT_REPAIR, FrameWork on INDEX_GRAFT and SUBSYSTEM_CONFIGURE.

    Yields:
        Mediator: The plane, with a 5 s wait so a refusal that waited would show in the timings.
    """
    built = Mediator(max_wait_seconds=5.0)
    built.strategies.register(transaction_type=TransactionType.CHECKPOINT_LOAD, strategy=WholeWorld)
    built.strategies.register(transaction_type=TransactionType.AGENT_REPAIR, strategy=WholeWorld)
    built.strategies.register(transaction_type=TransactionType.INDEX_GRAFT, strategy=FrameWork)
    built.strategies.register(transaction_type=TransactionType.SUBSYSTEM_CONFIGURE, strategy=FrameWork)
    yield built
    if not built.cleaned:
        built.cleanup()


def _who(kind: str, identity_id: str) -> Identity:
    """
    Build an identity.

    Args:
        kind: The claimant's family.
        identity_id: Its id within the family.

    Returns:
        Identity: The claimant.
    """
    return Identity(kind=kind, identity_id=identity_id)


def _holders(plane: Mediator, scope_key: str) -> List[str]:
    """
    Return the "holder mode" pairs recorded on one scope.

    Args:
        plane: The plane.
        scope_key: The scope to read.

    Returns:
        List[str]: One "<holder description> <mode>" per claim; empty when nobody holds the scope.
    """
    scopes: Dict[str, List[List[str]]] = plane.describe()["claims"]["scopes"]
    return ["{0} {1}".format(holder, mode) for holder, mode in scopes.get(scope_key, [])]


def _end(plane: Mediator, session: TransactionSession) -> None:
    """
    Leave once and commit when that leave reaches depth 0, as a caller of `begin` does.

    Args:
        plane: The plane.
        session: The session the caller began or joined.
    """
    if session.leave() == 0:
        plane.commit(session)


def test_a_nested_call_of_the_same_identity_claims_its_own_scopes_into_the_session(plane: Mediator) -> None:
    """
    Rules 1 and 3: the same identity on the same thread joins its open session (the same object, depth 2), and the
    joined call's plan is claimed into it - `frame:b` is held by the identity after the nested begin and stays held
    after the nested leave, until the session ends. Until 0.2.8341 a join claimed nothing.
    """
    agent = _who("agent", "a1")
    root = plane.begin(transaction_type=TransactionType.INDEX_GRAFT, submitter=agent, metadata={"frame": "a"})

    nested = plane.begin(transaction_type=TransactionType.SUBSYSTEM_CONFIGURE, submitter=agent, metadata={"frame": "b"})

    assert nested is root
    assert root.depth == 2
    assert _holders(plane, ScopeKey.frame("b")) == ["agent:a1 x"]
    _end(plane, nested)
    assert root.depth == 1
    assert _holders(plane, ScopeKey.frame("b")) == ["agent:a1 x"]
    _end(plane, root)
    assert plane.describe()["claims"]["scope_count"] == 0


def test_a_nested_call_meeting_another_identitys_claim_is_refused_at_once_and_changes_nothing(
        plane: Mediator,
) -> None:
    """
    Rule 3: a joined call whose plan needs a scope another identity holds is refused with RuntimeError at once - well
    inside the plane's 5 s wait - and the outer session keeps its depth and its claims; the free scope of the same
    plan is not granted either.
    """
    agent = _who("agent", "a1")
    other = _who("agent", "a2")
    root = plane.begin(transaction_type=TransactionType.INDEX_GRAFT, submitter=agent, metadata={"frame": "a"})
    holder = plane.begin(transaction_type=TransactionType.INDEX_GRAFT, submitter=other, metadata={"frame": "b"})

    started = time.monotonic()
    with pytest.raises(RuntimeError, match="frame:b"):
        plane.begin(transaction_type=TransactionType.SUBSYSTEM_CONFIGURE, submitter=agent, metadata={"frame": "b"})
    elapsed = time.monotonic() - started

    assert elapsed < 1.0, "the refused nested call waited ({0:.2f} s)".format(elapsed)
    assert root.depth == 1
    assert _holders(plane, ScopeKey.frame("b")) == ["agent:a2 x"]
    _end(plane, holder)
    _end(plane, root)


def test_a_nested_call_needing_a_stronger_mode_than_its_session_holds_is_refused(plane: Mediator) -> None:
    """Rule 3: upgrades are not supported - EXCLUSIVE on `world`, held INTENT by the session, is refused at once."""
    agent = _who("agent", "a1")
    root = plane.begin(transaction_type=TransactionType.INDEX_GRAFT, submitter=agent, metadata={"frame": "a"})

    with pytest.raises(RuntimeError, match="world"):
        plane.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=agent)

    assert root.depth == 1
    assert _holders(plane, ScopeKey.world()) == ["agent:a1 ix"]
    _end(plane, root)


def test_existing_request_id_nests_another_identitys_call_under_the_open_session_at_once(plane: Mediator) -> None:
    """
    Rule 2: with `world` held EXCLUSIVE by a load, `begin(existing_request_id=<the load's>)` by another identity on
    the same thread joins
    the load's session at once (no root that would wait on its own caller), and its `frame:a` is claimed into the
    load's identity; its leave keeps the load open, and the load's end releases everything.
    """
    loader = _who("crystallizer", "load")
    aether = _who("aether", "frames")
    load = plane.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=loader)

    started = time.monotonic()
    nested = plane.begin(
        transaction_type=TransactionType.INDEX_GRAFT, submitter=aether, metadata={"frame": "a"},
        existing_request_id=load.request.request_id,
    )
    elapsed = time.monotonic() - started

    assert nested is load
    assert elapsed < 1.0
    assert _holders(plane, ScopeKey.world()) == ["crystallizer:load x"]
    assert _holders(plane, ScopeKey.frame("a")) == ["crystallizer:load x"]
    _end(plane, nested)
    assert load.depth == 1
    _end(plane, load)
    assert plane.describe()["claims"]["scope_count"] == 0


def test_nesting_under_another_threads_session_is_refused(plane: Mediator) -> None:
    """Rule 2: a session belongs to its thread - nesting under it from another thread raises RuntimeError."""
    loader = _who("crystallizer", "load")
    load = plane.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=loader)
    outcome: Dict[str, BaseException] = {}

    def nest_from_another_thread() -> None:
        """Try to nest under the main thread's session."""
        try:
            plane.begin(
                transaction_type=TransactionType.INDEX_GRAFT, submitter=_who("aether", "frames"),
                metadata={"frame": "a"}, existing_request_id=load.request.request_id,
            )
        except BaseException as error:
            outcome["error"] = error

    worker = threading.Thread(target=nest_from_another_thread, daemon=True)
    worker.start()
    worker.join(5.0)

    assert isinstance(outcome.get("error"), RuntimeError)
    assert "owned by thread" in str(outcome["error"])
    assert load.depth == 1
    assert _holders(plane, ScopeKey.frame("a")) == []
    _end(plane, load)


def test_nesting_under_an_ended_request_is_refused(plane: Mediator) -> None:
    """Rule 2: only an OPEN session can be nested under - an ended request is refused with RuntimeError."""
    loader = _who("crystallizer", "load")
    load = plane.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=loader)
    _end(plane, load)

    with pytest.raises(RuntimeError):
        plane.begin(
            transaction_type=TransactionType.INDEX_GRAFT, submitter=_who("aether", "frames"),
            metadata={"frame": "a"}, existing_request_id=load.request.request_id,
        )

    assert plane.describe()["claims"]["scope_count"] == 0


def test_another_identity_not_nested_explicitly_still_opens_its_own_root(plane: Mediator) -> None:
    """Rule 4: a different identity on the same thread, not nested explicitly, opens a root of its own."""
    first = plane.begin(transaction_type=TransactionType.INDEX_GRAFT, submitter=_who("agent", "a1"),
                        metadata={"frame": "a"})
    second = plane.begin(transaction_type=TransactionType.SUBSYSTEM_CONFIGURE, submitter=_who("agent", "a2"),
                         metadata={"frame": "b"})

    assert second is not first
    assert (first.depth, second.depth) == (1, 1)
    _end(plane, second)
    _end(plane, first)


def test_get_active_session_answers_the_calling_threads_newest_open_session(plane: Mediator) -> None:
    """
    `get_active_session()` is None with nothing open, then the newest open session on the calling thread; another
    thread sees None; as sessions end it falls back to the older one, then to None.
    """
    assert plane.get_active_session() is None
    first = plane.begin(transaction_type=TransactionType.INDEX_GRAFT, submitter=_who("agent", "a1"),
                        metadata={"frame": "a"})
    assert plane.get_active_session() is first
    second = plane.begin(transaction_type=TransactionType.SUBSYSTEM_CONFIGURE, submitter=_who("agent", "a2"),
                         metadata={"frame": "b"})
    assert plane.get_active_session() is second

    seen: Dict[str, object] = {}
    reader = threading.Thread(target=lambda: seen.update(answer=plane.get_active_session()), daemon=True)
    reader.start()
    reader.join(5.0)
    assert seen == {"answer": None}

    _end(plane, second)
    assert plane.get_active_session() is first
    _end(plane, first)
    assert plane.get_active_session() is None


def test_a_nested_call_whose_extension_raises_puts_the_outer_depth_back(
        plane: Mediator, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    The joiner puts the outer session's depth back when the extension itself raises (a plane torn down meanwhile),
    not only when it refuses, so the outer session can still end at depth 0.
    """
    loader = _who("crystallizer", "load")
    load = plane.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=loader)

    def raising_extend(self: AdmissionOrchestrator, **arguments: object) -> object:
        """Fail the extension outright."""
        raise RuntimeError("extension failed for the test")

    monkeypatch.setattr(AdmissionOrchestrator, "extend", raising_extend)
    with pytest.raises(RuntimeError, match="extension failed for the test"):
        plane.begin(
            transaction_type=TransactionType.INDEX_GRAFT, submitter=_who("aether", "frames"),
            metadata={"frame": "a"}, existing_request_id=load.request.request_id,
        )
    monkeypatch.undo()

    assert load.depth == 1
    _end(plane, load)
    assert plane.describe()["claims"]["scope_count"] == 0
