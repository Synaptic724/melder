"""Control for the conjure race: two Books bind one class before conjure, then conjure ONE AFTER THE OTHER. If the
second conjure stands, conjure's duplicate check is not refusing even without a race. Also re-checks with the frame
registry read the way conjure's preflight reads it (internal read). Scratch probe, not a test.

Usage: python probe_conjure_sequential_control.py <repo root>
"""
import sys

sys.path.insert(0, sys.argv[1])

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    apply_dynamic_defaults_for_spellbook_configuration,
)


def fresh_aether() -> Aether:
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(True)
    aether._configuration = configuration
    return aether


def book(frame: str, dynamic: bool) -> Spellbook:
    configuration = SpellbookConfiguration(frame)
    if dynamic:
        apply_dynamic_defaults_for_spellbook_configuration(configuration)
    else:
        apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


for mode in ("automatic", "dynamic"):
    aether = fresh_aether()
    book_a, book_b = book("default", mode == "dynamic"), book("default", mode == "dynamic")
    target = type("Shared", (), {"__module__": __name__})
    spell_id = book_a.bind(spell=target, existence=Existence.many, permissions="create", binding_name="via_a")
    book_b.bind(spell=target, existence=Existence.many, permissions="create", binding_name="via_b")
    book_a.conjure(dynamic=mode == "dynamic", name="root_a")
    seen_by_b = spell_id in aether._get_all_spell_ids("default")
    try:
        book_b.conjure(dynamic=mode == "dynamic", name="root_b")
        outcome = "conjured"
    except RuntimeError as error:
        outcome = f"refused: {str(error).splitlines()[0][:90]}"
    frame = book_a._aetheric_frame
    with frame._lock:
        roots = sum(1 for ids in frame._selected_spell_registry.values() if spell_id in ids)
    print(f"{mode}: after A's conjure the frame registry holds the spell_id: {seen_by_b}; "
          f"B's conjure: {outcome}; roots holding the spell_id: {roots}")
