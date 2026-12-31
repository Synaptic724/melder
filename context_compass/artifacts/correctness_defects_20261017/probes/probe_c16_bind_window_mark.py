"""
Probe (C16 of #209, found in passing on C15, 0.2.8334): can a late bind's mark outlive its window when a second
thread binds on the same Book while the first bind's post-commit check is running?

World: one dynamic frame, caching off, one Book conjured. Thread A late-binds Alpha. Its window commits, the mediator
releases its claims, and its post-commit check (`_compile_committed_late_binds` ->
`_run_post_conjure_structural_phases`) is held open on an Event. While A is held, thread B late-binds Beta on the same
Book and finishes. Then A is released. The probe prints each step, the published late-bind marks
(`late_bind_thread_ids`) and the Book's validation flag, then what melds of Alpha do from the main thread and a fresh
thread: before and after `validate_resolution()`, after a third late bind (Gamma) raises the flag again, and after
`cleanup_spell`. A control run does the same with no second bind.
"""
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Seed:
    """A spell bound before conjure, so the Book has something to conjure."""


class Alpha:
    """Thread A's late bind."""


class Beta:
    """Thread B's late bind."""


class Gamma:
    """A later late bind on the main thread, which raises the Book's validation flag again."""


class Hold:
    """Holds thread A inside its post-commit check, after the snapshot of its late binds is taken."""

    def __init__(self) -> None:
        """Wrap the two Spellbook methods; nothing is held until `thread_a` is set."""
        self.thread_a: Optional[int] = None
        self.in_finish = False
        self.reached = threading.Event()
        self.release = threading.Event()
        self.original_compile = Spellbook._compile_committed_late_binds
        self.original_phases = Spellbook._run_post_conjure_structural_phases
        hold = self

        def compile_wrapper(book: Spellbook) -> None:
            """Note that thread A is inside its post-commit compile."""
            mine = threading.get_ident() == hold.thread_a
            if mine:
                hold.in_finish = True
            try:
                hold.original_compile(book)
            finally:
                if mine:
                    hold.in_finish = False

        def phases_wrapper(book: Spellbook, spells: Any) -> None:
            """Hold thread A's post-commit phases until released."""
            if threading.get_ident() == hold.thread_a and hold.in_finish:
                hold.reached.set()
                hold.release.wait(10)
            hold.original_phases(book, spells)

        Spellbook._compile_committed_late_binds = compile_wrapper
        Spellbook._run_post_conjure_structural_phases = phases_wrapper

    def restore(self) -> None:
        """Put the original methods back."""
        Spellbook._compile_committed_late_binds = self.original_compile
        Spellbook._run_post_conjure_structural_phases = self.original_phases


def _reset() -> None:
    """Fresh singletons."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _why(error: Exception) -> str:
    """The error's type and the part of its first line that says why."""
    first = str(error).splitlines()[0]
    marker = "is being late-bound by another thread"
    reason = marker if marker in first else first[:150]
    return f"{type(error).__name__} ({reason})"


def _try(label: str, call: Callable[[], Any]) -> None:
    """Run one step and print what it returned or raised."""
    try:
        result = call()
        print(f"  {label}: returned {type(result).__name__}")
    except Exception as error:
        print(f"  {label}: RAISED {_why(error)}")


def _in_thread(call: Callable[[], Any], timeout: float) -> Dict[str, Any]:
    """Run `call` on a new thread; report whether it finished in `timeout` and what it returned or raised."""
    out: Dict[str, Any] = {"done": False}

    def run() -> None:
        """The thread body."""
        try:
            out["result"] = call()
        except Exception as error:
            out["error"] = _why(error)
        out["done"] = True

    worker = threading.Thread(target=run)
    worker.start()
    worker.join(timeout)
    out["thread"] = worker
    return out


def run(second_bind: bool) -> None:
    """One run: A's late bind held in its post-commit check, with or without B's late bind meanwhile."""
    _reset()
    frame = "probe_c16_bind_window_mark"
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                system_caching_enabled=False)
    book.bind(spell=Seed, existence=Existence.many, permissions="create")
    conduit = book.conjure(dynamic=True, name="root")
    states = book._spell_system_states
    hold = Hold()
    ids: Dict[str, str] = {}
    try:
        def bind_alpha() -> str:
            """Thread A: late-bind Alpha."""
            hold.thread_a = threading.get_ident()
            ids["alpha"] = book.bind(spell=Alpha, existence=Existence.many, permissions="create")
            return ids["alpha"]

        a = _in_thread(bind_alpha, timeout=0.0)
        print(f"  A reached its post-commit check: {hold.reached.wait(10)}")
        print(f"  marks while A is held: {_marks(states, ids)}")
        if second_bind:
            def bind_beta() -> str:
                """Thread B: late-bind Beta."""
                ids["beta"] = book.bind(spell=Beta, existence=Existence.many, permissions="create")
                return ids["beta"]

            b = _in_thread(bind_beta, timeout=10)
            print(f"  B's late bind finished while A was held: {b['done']} {b.get('error', '')}")
            print(f"  Book's window list after B: {list(book._pending_late_bind_spell_ids)}")
            print(f"  marks after B: {_marks(states, ids)}")
        hold.release.set()
        a["thread"].join(10)
        print(f"  A's bind returned: {a.get('result', '')[:12]} {a.get('error', '')}")
        print(f"  marks after A's bind returned: {_marks(states, ids)}")
        print(f"  Book validation flag: {book._spellbook_validation_required}")
        alpha_id = ids["alpha"]
        _try("meld Alpha from the main thread", lambda: conduit.meld(spell_id=alpha_id))
        time.sleep(1.0)
        _try("meld Alpha again one second later", lambda: conduit.meld(spell_id=alpha_id))
        c = _in_thread(lambda: conduit.meld(spell_id=alpha_id), timeout=10)
        print(f"  meld Alpha from a fresh thread: {'built' if 'result' in c else c.get('error', '')}")
        _try("validate_resolution()", lambda: conduit.validate_resolution())
        print(f"  marks after validate_resolution: {_marks(states, ids)} | flag {book._spellbook_validation_required}")
        _try("meld Alpha after validate_resolution", lambda: conduit.meld(spell_id=alpha_id))
        c = _in_thread(lambda: conduit.meld(spell_id=alpha_id), timeout=10)
        print(f"  meld Alpha from a fresh thread after it: {'built' if 'result' in c else c.get('error', '')}")
        ids["gamma"] = book.bind(spell=Gamma, existence=Existence.many, permissions="create")
        print(f"  late-bound Gamma on the main thread | marks {_marks(states, ids)} | "
              f"flag {book._spellbook_validation_required}")
        c = _in_thread(lambda: conduit.meld(spell_id=alpha_id), timeout=10)
        print(f"  meld Alpha from a fresh thread after Gamma: {'built' if 'result' in c else c.get('error', '')}")
        _try("cleanup_spell(Alpha)", lambda: conduit.cleanup_spell(spell_id=alpha_id))
        print(f"  marks after cleanup_spell: {_marks(states, ids)}")
    finally:
        hold.restore()
        conduit.cleanup()
        _reset()


def _marks(states: Any, ids: Dict[str, str]) -> List[str]:
    """The published late-bind marks, by spell name."""
    names = {spell_id: name for name, spell_id in ids.items()}
    return sorted(names.get(spell_id, spell_id[:12]) for spell_id in states.late_bind_thread_ids)


def main() -> None:
    """The control run, then the run with the second bind."""
    print("Control: A's late bind held in its post-commit check, no other bind meanwhile")
    run(second_bind=False)
    print("Case: while A is held, thread B late-binds Beta on the same Book")
    run(second_bind=True)


main()
