"""
Component: Aether's two frame doors and the Aetheric Mediator plane (patch plane_load_claims_2026_12_17; GitHub #209,
point 1 the 0.2.8336 C13/C14 fixes left open; the owner's decisions of 2026-12-19).

A frame birth takes the plane's FRAME_CREATE claim (`world` INTENT plus `frame:<name>` EXCLUSIVE) through both doors -
`Aether._ensure_frame` and `Aether._create_frame`, the one Nexus uses - so it waits while a load holds `world`
EXCLUSIVE. A lookup of a frame that already exists takes no claim and never waits. An enrolled restore worker is
covered by the load's own claim; a birth on a thread inside a plane session nests under it (GitHub #382, 0.2.8341).

These tests hold the `world` claim directly through the plane, as a checkpoint load does, without a crystallizer;
the loads themselves are in tests/integration/melder/crystallizer/test_load_plane_claims_integration.py.
"""
import threading
from contextlib import contextmanager
from typing import Callable, Dict, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_mediator.identity import Identity
from melder.aether.aetheric_mediator.mediator import Mediator
from melder.aether.aetheric_mediator.transaction_type import TransactionType
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


def _reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


@contextmanager
def _held_world_claim(aether: Aether) -> Iterator[None]:
    """
    Hold `world` EXCLUSIVE on the plane from the calling thread, as a checkpoint load does, for the `with` body.

    Args:
        aether: The live Aether whose plane is claimed.

    Yields:
        None: While the claim is held.
    """
    mediator = aether.aetheric_mediator
    identity = Identity(kind="crystallizer", identity_id="frame-doors-test", label="crystallizer:test_load")
    session = mediator.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=identity)
    try:
        yield
    finally:
        session.leave()
        mediator.commit(session)
        identity.cleanup()


def _start(work: Callable[[], object]) -> Tuple[threading.Thread, Dict[str, object]]:
    """
    Run `work` on a daemon thread and record what it returns or raises.

    Args:
        work: The call to run.

    Returns:
        Tuple[threading.Thread, Dict[str, object]]: The started thread, and its outcome ("result" or "error") once done.
    """
    outcome: Dict[str, object] = {}

    def run() -> None:
        """Record the call's result or its error."""
        try:
            outcome["result"] = work()
        except BaseException as error:
            outcome["error"] = error

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, outcome


def test_a_lookup_of_an_existing_frame_does_not_wait_on_a_held_world_claim() -> None:
    """
    Contract: while `world` is held EXCLUSIVE, another thread's `_ensure_frame` of a frame that already exists returns
    that frame at once - a lookup births nothing and takes no claim.
    """
    aether = Aether()
    kept = aether._ensure_frame("kept")

    with _held_world_claim(aether):
        thread, outcome = _start(lambda: aether._ensure_frame("kept"))
        thread.join(2.0)
        assert not thread.is_alive(), "a lookup of an existing frame waited on the plane"

    assert outcome.get("result") is kept


def test_ensure_frame_of_an_existing_frame_opens_no_plane_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Contract: `_ensure_frame` of an existing frame never begins a plane transaction; a birth begins one FRAME_CREATE.
    """
    aether = Aether()
    aether._ensure_frame("kept")
    begun: List[object] = []
    original_begin = Mediator.begin

    def counting_begin(self: Mediator, **kwargs: object) -> object:
        """Record each transaction type begun, then begin it."""
        begun.append(kwargs["transaction_type"])
        return original_begin(self, **kwargs)

    monkeypatch.setattr(Mediator, "begin", counting_begin)

    aether._ensure_frame("kept")
    assert begun == []

    aether._ensure_frame("new_birth")
    assert begun == [TransactionType.FRAME_CREATE]


def test_a_birth_through_ensure_frame_waits_for_a_held_world_claim_then_proceeds() -> None:
    """
    Contract: another thread's `_ensure_frame` of a new name waits while `world` is held EXCLUSIVE and births the frame
    once the claim is released.
    """
    aether = Aether()

    with _held_world_claim(aether):
        thread, outcome = _start(lambda: aether._ensure_frame("born_after"))
        thread.join(1.0)
        assert thread.is_alive(), "a birth did not wait for the held world claim"
        assert "born_after" not in aether.list_frame_names()

    thread.join(10.0)
    assert "error" not in outcome
    assert "born_after" in aether.list_frame_names()


def test_create_frame_waits_for_a_held_world_claim_then_proceeds() -> None:
    """
    Contract: `_create_frame` - the door Nexus uses - takes FRAME_CREATE too: another thread's strict create waits while
    `world` is held EXCLUSIVE and creates the frame once the claim is released.
    """
    aether = Aether()

    with _held_world_claim(aether):
        thread, outcome = _start(lambda: aether._create_frame("nexus_door"))
        thread.join(1.0)
        assert thread.is_alive(), "_create_frame did not wait for the held world claim"
        assert "nexus_door" not in aether.list_frame_names()

    thread.join(10.0)
    assert "error" not in outcome
    assert "nexus_door" in aether.list_frame_names()


def test_create_frame_refuses_an_existing_name_without_waiting() -> None:
    """
    Contract: a strict create of a name that exists raises ValueError at once, even while `world` is held - it waits on
    nothing.
    """
    aether = Aether()
    aether._create_frame("taken")

    with _held_world_claim(aether):
        thread, outcome = _start(lambda: aether._create_frame("taken"))
        thread.join(2.0)
        assert not thread.is_alive(), "a strict create of an existing name waited"

    error = outcome.get("error")
    assert isinstance(error, ValueError)
    assert "already exists" in str(error)


def test_the_load_holder_and_its_enrolled_worker_are_admitted_and_a_foreign_thread_is_not() -> None:
    """
    Contract: `_frame_creation_is_already_admitted` is True for the LoadGate holder (even with no plane session of its
    own) and for a worker it enrolled, and False for a foreign thread and once the span ends.
    """
    aether = Aether()
    assert aether._frame_creation_is_already_admitted() is False

    aether.acquire_load_authority("frame_doors_test")
    try:
        assert aether._frame_creation_is_already_admitted() is True
        go = threading.Event()
        answers: Dict[str, bool] = {}

        def ask(name: str) -> None:
            """Wait for the go, then record whether this thread is admitted."""
            go.wait(2.0)
            answers[name] = aether._frame_creation_is_already_admitted()

        worker = threading.Thread(target=ask, args=("worker",), daemon=True)
        foreign = threading.Thread(target=ask, args=("foreign",), daemon=True)
        worker.start()
        foreign.start()
        aether.enroll_load_worker(worker.ident)
        go.set()
        worker.join(3.0)
        foreign.join(3.0)
        assert answers == {"worker": True, "foreign": False}
    finally:
        aether.release_load_authority()

    assert aether._frame_creation_is_already_admitted() is False


def test_an_enrolled_worker_births_a_frame_under_its_loads_world_claim_without_waiting() -> None:
    """
    Contract: with `world` held EXCLUSIVE by the load thread and load authority taken, a restore worker it enrolled
    births a frame at once - its load's claim covers it - while a foreign thread's birth waits for the claim.
    """
    aether = Aether()

    with _held_world_claim(aether):
        aether.acquire_load_authority("frame_doors_test")
        try:
            go = threading.Event()
            outcome: Dict[str, object] = {}

            def worker_birth() -> None:
                """Wait for enrolment, then birth a frame as a restore unit does."""
                go.wait(2.0)
                try:
                    outcome["result"] = aether._ensure_frame("worker_born")
                except BaseException as error:
                    outcome["error"] = error

            worker = threading.Thread(target=worker_birth, daemon=True)
            worker.start()
            aether.enroll_load_worker(worker.ident)
            foreign, foreign_outcome = _start(lambda: aether._ensure_frame("foreign_born"))
            go.set()
            worker.join(2.0)
            assert not worker.is_alive(), "the enrolled worker waited on its own load's claim"
            assert "error" not in outcome
            foreign.join(1.0)
            assert foreign.is_alive(), "a foreign birth did not wait for the load's claim"
        finally:
            aether.release_load_authority()

    foreign.join(10.0)
    assert "error" not in foreign_outcome
    assert {"worker_born", "foreign_born"} <= set(aether.list_frame_names())


def test_a_birth_on_the_thread_holding_a_world_claim_nests_its_frame_scope_into_that_session() -> None:
    """
    Contract (GitHub #382, 0.2.8341): a birth on a thread that holds an open plane session - a crystallizer load's
    thread - begins FRAME_CREATE within that session instead of skipping the plane, so its `frame:<name>` claim joins
    the outer identity's claims until that session ends; the birth's own end never ends the outer session.
    """
    aether = Aether()

    with _held_world_claim(aether):
        aether._ensure_frame("nested_birth")
        scopes = aether.aetheric_mediator.describe()["claims"]["scopes"]
        assert [mode for _, mode in scopes.get("frame:nested_birth", [])] == ["x"]
        assert all("crystallizer" in holder for holder, _ in scopes["frame:nested_birth"])
        assert [mode for _, mode in scopes["world"]] == ["x"]

    assert aether.aetheric_mediator.describe()["claims"]["scope_count"] == 0
    assert "nested_birth" in aether.list_frame_names()


def test_a_refused_birth_still_cleans_its_frame_creation_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Contract (0.2.8341): the identity a frame birth builds is cleaned on every path, a refused `begin` included -
    until then `begin` ran outside the try that cleans it, so a refused birth left its identity uncleaned.
    """
    aether = Aether()
    cleaned: List[str] = []
    original_cleanup = Identity.cleanup

    def recording_cleanup(self: Identity) -> None:
        """Record an Aether frame-creation identity being cleaned, then clean it."""
        if not self.cleaned and self.kind == "aether":
            cleaned.append(self.identity_id)
        original_cleanup(self)

    def refusing_begin(self: Mediator, **arguments: object) -> object:
        """Refuse every transaction, as the plane does past its wait."""
        raise RuntimeError("refused for the test")

    monkeypatch.setattr(Identity, "cleanup", recording_cleanup)
    monkeypatch.setattr(Mediator, "begin", refusing_begin)

    with pytest.raises(RuntimeError, match="refused for the test"):
        aether._ensure_frame("never_born")

    assert len(cleaned) == 1
    assert "never_born" not in aether.list_frame_names()
