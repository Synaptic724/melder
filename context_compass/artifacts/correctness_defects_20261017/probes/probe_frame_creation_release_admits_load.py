"""
Probe (GitHub #209, the release gap of note 7873616043), run on the working tree with the C17 fix restored.

Question: while a frame is still being created, can a load be admitted to the whole world?

A frame creation holds `world` INTENT and `frame:<name>` EXCLUSIVE on the Aetheric Mediator plane, under Aether's
identity. A load asks for `world` EXCLUSIVE under its own identity (a crystallizer checkpoint load opens exactly this
CHECKPOINT_LOAD transaction), which conflicts with `world` INTENT and must wait.

Scenario A (control): frame "slow_a" is paused mid-creation - its claim taken, the frame not yet inserted - and a
load asks for the world on another thread.
Scenario B (gap): frame "slow_b" is paused mid-creation; frame "fast_b" is created and finishes on a second thread;
then a load asks for the world.

The pause is a wrapper around `Aether._ensure_frame_locked`, the step that inserts the frame; `_ensure_frame` has
already taken the FRAME_CREATE claim when it calls it. Writes nothing; imports src read-only.
"""
import pathlib
import sys
import threading
import time
from typing import Callable, Dict, List

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[4] / "src"))

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
from melder.aether.aetheric_mediator.identity import Identity
from melder.aether.aetheric_mediator.transaction_type import TransactionType


class LoadOnThread:
    """
    A load's world claim, opened on its own thread and held until told to end.

    Purpose:
        Stand in for a checkpoint load's plane transaction: CHECKPOINT_LOAD under a crystallizer identity, which
        claims `world` EXCLUSIVE, recording when it was admitted and which frames existed then.
    """

    def __init__(self, aether: Aether, label: str) -> None:
        """
        Start the load's thread; it begins the transaction at once and holds it until `end()`.

        Args:
            aether: The live Aether whose plane is claimed.
            label: Distinguishes this load's identity.
        """
        self.aether: Aether = aether
        self.identity: Identity = Identity(kind="crystallizer", identity_id="probe-load-" + label)
        self.admitted: threading.Event = threading.Event()
        self.finish: threading.Event = threading.Event()
        self.frames_at_admission: List[str] = []
        self.thread: threading.Thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        """Begin CHECKPOINT_LOAD (waits while the world is contested), record, hold, then commit."""
        mediator = self.aether.aetheric_mediator
        session = mediator.begin(transaction_type=TransactionType.CHECKPOINT_LOAD, submitter=self.identity)
        self.frames_at_admission = sorted(self.aether.list_frame_names())
        self.admitted.set()
        self.finish.wait(30.0)
        session.leave()
        mediator.commit(session)

    def end(self) -> None:
        """Let the load commit and wait for its thread."""
        self.finish.set()
        self.thread.join(10.0)


def main() -> None:
    """Run scenario A, then scenario B, printing what the plane and the frame registry show at each step."""
    aether = Aether()
    mediator = aether.aetheric_mediator
    original: Callable[[Aether, str], AethericFrame] = Aether._ensure_frame_locked
    paused: Dict[str, threading.Event] = {}
    reached: Dict[str, threading.Event] = {}

    def pausing_insert(self: Aether, aetheric_frame_name: str = "default") -> AethericFrame:
        """Hold a named creation here, its FRAME_CREATE claim taken and its frame not yet inserted."""
        if aetheric_frame_name in paused:
            reached[aetheric_frame_name].set()
            paused[aetheric_frame_name].wait(30.0)
        return original(self, aetheric_frame_name)

    def claims() -> object:
        """The plane's live claims, scope by scope."""
        return mediator.describe()["claims"]["scopes"]

    def start_paused_creation(name: str) -> threading.Thread:
        """Start creating `name` on its own thread and return once it is paused mid-creation."""
        paused[name] = threading.Event()
        reached[name] = threading.Event()
        thread = threading.Thread(target=aether._ensure_frame, args=(name,), daemon=True)
        thread.start()
        assert reached[name].wait(5.0), "the creation never reached its insert"
        return thread

    Aether._ensure_frame_locked = pausing_insert
    try:
        print("A (control): one frame creation in progress, then a load asks for the world")
        slow_a = start_paused_creation("slow_a")
        print("  claims while 'slow_a' is mid-creation:", claims())
        load_a = LoadOnThread(aether, "a")
        print("  load admitted within 1s while 'slow_a' is mid-creation:", load_a.admitted.wait(1.0))
        paused["slow_a"].set()
        slow_a.join(5.0)
        print("  after 'slow_a' finished, load admitted:", load_a.admitted.wait(5.0),
              "| frames when the load got in:", load_a.frames_at_admission)
        load_a.end()

        print("B (gap): a second frame creation finishes while the first is still in progress")
        slow_b = start_paused_creation("slow_b")
        print("  claims while 'slow_b' is mid-creation:", claims())
        fast = threading.Thread(target=aether._ensure_frame, args=("fast_b",), daemon=True)
        fast.start()
        fast.join(5.0)
        print("  'fast_b' created and finished:", "fast_b" in aether.list_frame_names(),
              "| 'slow_b' still mid-creation:", slow_b.is_alive())
        print("  claims now, 'slow_b' still mid-creation:", claims())
        load_b = LoadOnThread(aether, "b")
        print("  load admitted within 1s while 'slow_b' is mid-creation:", load_b.admitted.wait(1.0),
              "| frames when the load got in:", load_b.frames_at_admission)
        print("  claims with the load in:", claims())
        paused["slow_b"].set()
        slow_b.join(5.0)
        print("  'slow_b' inserted while the load holds world EXCLUSIVE:", "slow_b" in aether.list_frame_names(),
              "| load still holding:", not load_b.finish.is_set())
        load_b.end()
    finally:
        Aether._ensure_frame_locked = original
        aether.cleanup()


if __name__ == "__main__":
    main()
