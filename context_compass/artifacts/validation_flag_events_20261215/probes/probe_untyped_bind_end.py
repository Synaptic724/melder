"""
Probe (patch documents of #372, 2026-12-15; read-only, melder 0.2.8334): what an untyped `Spellbook.end_transaction()`
leaves behind when it ends a post-conjure bind window that late-bound a spell.

World: one dynamic frame, caching off, one Book conjured with Seed. The main thread opens a bind window with
`begin_transaction("bind")`, late-binds Alpha inside it, and ends it with `end_transaction()` (no type) - then, for
comparison, the same with `end_transaction("bind")`. After each end the probe prints whether the mediator still holds
a bind session on this thread, the Book's window list, the published late-bind marks, the Book flag and Alpha's
lineage validity, then what a meld of Alpha on another thread does.
"""
import sys
import threading
from typing import Any, Dict

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Seed:
    """Bound before conjure."""


class Alpha:
    """Late-bound inside the explicit window."""


def _reset() -> None:
    """Fresh singletons."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _other_thread_meld(conduit: Conduit, spell_id: str) -> str:
    """Meld on a fresh thread; return 'built' or the error's type and reason."""
    out: Dict[str, Any] = {}

    def run() -> None:
        """Thread body."""
        try:
            conduit.meld(spell_id=spell_id)
            out["result"] = "built"
        except Exception as error:
            first = str(error).splitlines()[0]
            marker = "is being late-bound by another thread"
            out["result"] = f"{type(error).__name__} ({marker if marker in first else first[:120]})"

    worker = threading.Thread(target=run)
    worker.start()
    worker.join(10)
    return out.get("result", "did not finish")


def run(typed: bool) -> None:
    """One window ended untyped or typed."""
    _reset()
    frame = f"probe_untyped_bind_end_{typed}"
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                system_caching_enabled=False)
    book.bind(spell=Seed, existence=Existence.many, permissions="create")
    conduit = book.conjure(dynamic=True, name="root")
    try:
        print(f"end_transaction({'\"bind\"' if typed else ''})")
        book.begin_transaction("bind")
        alpha_id = book.bind(spell=Alpha, existence=Existence.many, permissions="create")
        try:
            if typed:
                book.end_transaction("bind")
            else:
                book.end_transaction()
            print("    end returned")
        except Exception as error:
            print(f"    end raised {type(error).__name__}: {str(error).splitlines()[0][:120]}")
        mediator = book._get_required_transaction_mediator()
        session = mediator.get_session_for_identity(identity=book._transaction_identity,
                                                    transaction_type=ChangeTransactionType.BIND)
        states = book._spell_system_states
        alpha = book.find_spell_by_spell_id(alpha_id)
        lineage = states.get_by_index_id(alpha.spell_index.id)
        print(f"    bind session still on this thread: {session is not None}")
        print(f"    Book window list: {['alpha' if item == alpha_id else item for item in book._pending_late_bind_spell_ids]}")
        print(f"    late-bind marks: {['alpha' if item == alpha_id else item for item in states.late_bind_thread_ids]}")
        print(f"    Book flag: {book._spellbook_validation_required} | Alpha lineage: {lineage.validity.value} "
              f"| Phase-4 result: {alpha.validation_result_phase4 is not None}")
        print(f"    meld Alpha on another thread: {_other_thread_meld(conduit, alpha_id)}")
    finally:
        conduit.cleanup()
        _reset()


print(f"python {sys.version.split()[0]} | GIL enabled: {sys._is_gil_enabled()}")
run(typed=False)
run(typed=True)
