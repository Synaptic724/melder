"""
Probe C10 of GitHub #209 (re-checked 2026-12-12 on 0.2.8330): does a root's teardown leave its indexes' creation
gates registered with the frame's CreationGateController?

Not a test: it prints what it observes; src is read-only. One dynamic frame lives for the whole run. Each cycle
builds a fresh Book in it, binds three classes, conjures a dynamic root (whose owner stamp registers one gate per
index with the frame's controller), melds each spell once, then tears the root and the Book down. After each cycle
it counts the controller's spell-index gates and conduit gates (internal reads, labelled as such).

A control step at the end retires one spell with `cleanup_spell` - the lineage end that `_destroy_spell_index`
handles - and shows whether that one releases its index's gate.

Run with the GIL off: `.venv_new/Scripts/python.exe -X gil=0 <this file> [cycles]`.
"""
import sys
from typing import Dict, List, Tuple

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.synchronization.creation_gate_controller import CreationGateController

FRAME = "c10_probe"


class Alpha:
    """A spell with no dependencies."""


class Beta:
    """A spell with no dependencies."""


class Gamma:
    """A spell that depends on Alpha."""

    def __init__(self, alpha: Alpha) -> None:
        """
        Keep the Alpha it was built with.

        Args:
            alpha: The Alpha the Book resolves.
        """
        self.alpha = alpha


class GateCount:
    """Read the frame controller's registries (internal reads, for the diagnosis only)."""

    def __init__(self, controller: CreationGateController) -> None:
        """
        Keep the frame's controller.

        Args:
            controller: The frame's CreationGateController, which outlives every root of the frame.
        """
        self.controller = controller

    def counts(self) -> Tuple[int, int, int]:
        """
        Count the registered gates.

        Returns:
            Tuple[int, int, int]: (spell-index gates, of those already cleaned, conduit gates).
        """
        index_gates = self.controller._spell_index_creation_gates
        cleaned = sum(1 for gate in index_gates.values() if gate._cleaned)
        return len(index_gates), cleaned, len(self.controller._conduit_creation_gates)


def reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def new_book(first: bool) -> Spellbook:
    """
    A Book in the probe frame; the first one sets the frame dynamic.

    Args:
        first: Whether this Book configures the frame.

    Returns:
        Spellbook: A new Book.
    """
    book = Spellbook(aetheric_frame=FRAME, configuration=SpellbookConfiguration(FRAME).with_defaults())
    if first:
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
    return book


def cycle(number: int, counter_holder: Dict[str, GateCount]) -> None:
    """
    One root's life: bind, conjure, meld each spell, tear down; print the controller's counts after it.

    Args:
        number: The cycle number (1-based).
        counter_holder: Holds the GateCount once the frame exists.
    """
    book = new_book(first=number == 1)
    ids: List[str] = [
        book.bind(spell=cls, existence=Existence.many, permissions="create") for cls in (Alpha, Beta, Gamma)
    ]
    root = book.conjure(dynamic=True, name=f"root_{number}")
    if "counter" not in counter_holder:
        counter_holder["counter"] = GateCount(Aether().get_frame(FRAME).dev_ops_manager._creation_gate_controller)
    counter = counter_holder["counter"]
    for spell_id in ids:
        root.meld(spell_id=spell_id)
    live = counter.counts()
    root.cleanup()
    book_cleaned_by_root = book._cleaned
    if not book._cleaned:
        book.cleanup()
    after = counter.counts()
    print(
        f"cycle {number}: while live index gates={live[0]} conduit gates={live[2]} | after teardown index gates="
        f"{after[0]} (cleaned but still registered: {after[1]}) conduit gates={after[2]}"
        f" | root teardown cleaned the Book: {book_cleaned_by_root}"
    )


def control_single_lineage_end(counter: GateCount) -> None:
    """
    Control: retire one spell with cleanup_spell and show whether its index's gate is released.

    Args:
        counter: The frame controller's counter.
    """
    book = new_book(first=False)
    alpha_id = book.bind(spell=Alpha, existence=Existence.many, permissions="create")
    beta_id = book.bind(spell=Beta, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name="control_root")
    root.meld(spell_id=alpha_id)
    root.meld(spell_id=beta_id)
    before = counter.counts()
    root.cleanup_spell(spell=book.find_spell_by_spell_id(alpha_id))
    after = counter.counts()
    print(f"control: cleanup_spell(Alpha) index gates {before[0]} -> {after[0]} (a lineage end releases its gate)")
    root.cleanup()
    if not book._cleaned:
        book.cleanup()
    print(f"control: after that root's teardown index gates={counter.counts()[0]}")


def main() -> None:
    """Run the cycles, then the control, then tear the Aether down and show the controller is cleaned with it."""
    cycles = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    print(f"GIL enabled: {sys._is_gil_enabled()}  Python {sys.version.split()[0]}  cycles={cycles}")
    reset_world()
    holder: Dict[str, GateCount] = {}
    for number in range(1, cycles + 1):
        cycle(number, holder)
    control_single_lineage_end(holder["counter"])
    controller = holder["counter"].controller
    Aether().cleanup()
    print(f"after Aether teardown: controller cleaned = {controller._cleaned}")


if __name__ == "__main__":
    main()
