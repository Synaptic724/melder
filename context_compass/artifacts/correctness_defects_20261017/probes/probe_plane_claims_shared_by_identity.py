"""Probe: the Aetheric Mediator files claims under an identity, so two frame births on two threads share them.

Each actor opens and ends one plane session on its own thread, as Aether's frame doors do. Births use Aether's own
identity (kind "aether", Aether's id), built fresh per call exactly as Aether._frame_creation_transaction builds it.
"""
import queue
import threading
import time
from typing import Dict, Optional

from melder.aether.aether import Aether
from melder.aether.aetheric_mediator.identity import Identity
from melder.aether.aetheric_mediator.transaction_type import TransactionType


class Actor:
    """One thread that opens one plane session on itself, holds it, and ends it on command."""

    def __init__(self, name: str, identity: Identity, transaction_type: TransactionType,
                 metadata: Dict[str, str]) -> None:
        """Remember what this actor will open; nothing starts until `start`."""
        self.name: str = name
        self.identity: Identity = identity
        self.transaction_type: TransactionType = transaction_type
        self.metadata: Dict[str, str] = metadata
        self.admitted: threading.Event = threading.Event()
        self.finished: threading.Event = threading.Event()
        self.error: Optional[str] = None
        self.commands: "queue.Queue[str]" = queue.Queue()
        self.thread: threading.Thread = threading.Thread(target=self._run, name=name, daemon=True)

    def start(self) -> None:
        """Start the actor's thread, which begins its session."""
        self.thread.start()

    def _run(self) -> None:
        """Begin the session, report admission, hold it until told to finish, then leave and commit."""
        try:
            session = MEDIATOR.begin(transaction_type=self.transaction_type, submitter=self.identity,
                                     metadata=self.metadata)
        except RuntimeError as error:
            self.error = str(error)[:160]
            self.finished.set()
            return
        self.admitted.set()
        self.commands.get()
        session.leave()
        MEDIATOR.commit(session)
        self.finished.set()

    def finish(self) -> None:
        """End the actor's session on its own thread."""
        self.commands.put("finish")
        self.finished.wait(10.0)


def claims() -> str:
    """Render the plane's current claim table."""
    snapshot = MEDIATOR.describe()["claims"]
    return "scope_count={0} scopes={1}".format(snapshot["scope_count"], snapshot["scopes"])


AETHER = Aether()
MEDIATOR = AETHER._aetheric_mediator


def aether_identity() -> Identity:
    """Build the identity Aether's frame doors claim under, as they build it for every birth."""
    return Identity(kind="aether", identity_id=AETHER._id, label="aether:frame_create")


birth_a = Actor("A", aether_identity(), TransactionType.FRAME_CREATE, {"frame_name": "tenant"})
birth_a.start()
print("1. A (Aether's identity) opens the birth of 'tenant'; admitted:", birth_a.admitted.wait(2.0))
print("   claims while A's birth is open:", claims())
birth_c = Actor("C", Identity(kind="nexus", identity_id="probe-nexus"), TransactionType.FRAME_CREATE,
                {"frame_name": "tenant"})
birth_c.start()
print("2. C (another identity) asks to birth 'tenant' while A holds it; admitted within 0.5 s:",
      birth_c.admitted.wait(0.5), "(correct: it waits)")
birth_b = Actor("B", aether_identity(), TransactionType.FRAME_CREATE, {"frame_name": "tenant"})
birth_b.start()
print("3. B (Aether's identity, a second thread) asks to birth 'tenant' while A holds it; admitted within 0.5 s:",
      birth_b.admitted.wait(0.5))
birth_b.finish()
print("4. B ends; A's birth is still open. Claims now:", claims())
print("5. C admitted within 1.5 s after B ended, while A's birth is still open:", birth_c.admitted.wait(1.5))
birth_c.finish()
load_d = Actor("D", Identity(kind="crystallizer", identity_id="probe-loader"), TransactionType.CHECKPOINT_LOAD,
               {"checkpoint_id": "probe"})
load_d.start()
print("6. D (a checkpoint load, world EXCLUSIVE) admitted within 1.5 s while A's birth is still open:",
      load_d.admitted.wait(1.5))
load_d.finish()
birth_a.finish()
print("7. All ended. Claims:", claims(), "| errors:", [a.error for a in (birth_a, birth_b, birth_c, load_d) if a.error])
AETHER.cleanup()
