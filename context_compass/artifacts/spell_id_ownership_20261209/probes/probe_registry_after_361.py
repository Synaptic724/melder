"""Can two Books still own one object once the spell-id registry claims it at bind (GitHub #361)? Scratch probe, not a
test. The registry-era twin of probe_two_books_mediator.py and probe_conjure_sequential_control.py, whose hooks and
reads (the old duplicate check, the frame's per-Book links, conjure's whole-set read) #361 retired.
Part 1 (forced interleaving, deterministic): two conjured dynamic Books bind one fresh class; a wrapper holds each
bind at the registry's claim until both have reached it, then lets both claim at once.
Part 2 (natural race, the GIL as launched): each round two Books bind one class at the same moment before conjure,
then conjure at the same moment - automatic and dynamic frames - and the probe counts the rounds where both Books own
the spell_id.
Part 3 (the sequential control): Book A binds, Book B binds the same class, then both conjure, one after the other.
Part 4: per-frame spell ids - one object in two frames' Books, and a second Book within one frame.
Part 5: a spell_id released by cleanup_spell is bound again by another Book.
Usage: python probe_registry_after_361.py <repo root> <rounds>
"""
import collections
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, sys.argv[1])

from melder.aether.aether import Aether  # imported after the repo root is put on sys.path
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    apply_dynamic_defaults_for_spellbook_configuration,
)

ROUNDS = int(sys.argv[2])
ORIGINAL_CLAIM = SpellIdRegistry.claim
HOLD = {"claim": None}


def claim_together(self: SpellIdRegistry, spell_id: str, owner: Spellbook) -> object:
    """The registry's claim, after a rendezvous: neither bind claims until both have reached the claim."""
    if HOLD["claim"] is not None:
        HOLD["claim"].wait(timeout=30)
    return ORIGINAL_CLAIM(self, spell_id, owner)


SpellIdRegistry.claim = claim_together


def fresh_aether(process_wide: bool = True) -> Aether:
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(process_wide)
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


def bind_in(target_book: Spellbook, target: type, binding_name: str, barrier: object = None) -> str:
    if barrier is not None:
        barrier.wait(timeout=30)
    try:
        return target_book.bind(spell=target, existence=Existence.many, permissions="create",
                                binding_name=binding_name)
    except SpellIdCollisionError:
        return "collision"


def owns(target_book: Spellbook, spell_id: str) -> bool:
    return target_book.find_spell_by_spell_id(spell_id) is not None


def forced_case(label: str, frames: tuple, binding_names: tuple) -> None:
    aether = fresh_aether(True)
    book_a, book_b = book(frames[0], True), book(frames[1], True)
    book_a.conjure(dynamic=True, name="root_a")
    book_b.conjure(dynamic=True, name="root_b")
    target = type("Shared", (), {"__module__": __name__})
    HOLD["claim"] = threading.Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        fa = pool.submit(bind_in, book_a, target, binding_names[0])
        fb = pool.submit(bind_in, book_b, target, binding_names[1])
        outcome_a, outcome_b = fa.result(timeout=60), fb.result(timeout=60)
    HOLD["claim"] = None
    spell_id = outcome_a if outcome_a != "collision" else outcome_b
    registry = aether.get_frame(frames[0]).spell_id_registry
    holder = registry.owner_of(spell_id)
    holder_tag = "A" if holder is book_a else "B" if holder is book_b else repr(holder)
    print(f"  {label}: A={'registered' if outcome_a != 'collision' else 'collision'}, "
          f"B={'registered' if outcome_b != 'collision' else 'collision'}; both Books own the spell_id: "
          f"{owns(book_a, spell_id) and owns(book_b, spell_id)}; registry owner: {holder_tag}; one registry for both "
          f"frames: {aether.get_frame(frames[0]).spell_id_registry is aether.get_frame(frames[1]).spell_id_registry}")


def conjure_race(mode: str) -> None:
    dynamic = mode == "dynamic"
    bind_tally = collections.Counter()
    conjure_tally = collections.Counter()
    both_own = 0
    registry_matches = 0
    for n in range(ROUNDS):
        aether = fresh_aether(True)
        book_a, book_b = book("default", dynamic), book("default", dynamic)
        target = type(f"Shared{n}", (), {"__module__": __name__})
        barrier = threading.Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            fa = pool.submit(bind_in, book_a, target, "via_a", barrier)
            fb = pool.submit(bind_in, book_b, target, "via_b", barrier)
            outcome_a, outcome_b = fa.result(timeout=60), fb.result(timeout=60)
        kinds = ("collision" if o == "collision" else "registered" for o in (outcome_a, outcome_b))
        bind_tally[tuple(sorted(kinds))] += 1
        spell_id = outcome_a if outcome_a != "collision" else outcome_b
        barrier = threading.Barrier(2)

        def conjure(target_book: Spellbook, name: str) -> str:
            barrier.wait(timeout=30)
            try:
                target_book.conjure(dynamic=dynamic, name=name)
                return "conjured"
            except RuntimeError as error:
                return f"{type(error).__name__}: {str(error)[:60]}"

        with ThreadPoolExecutor(max_workers=2) as pool:
            ca = pool.submit(conjure, book_a, "root_a")
            cb = pool.submit(conjure, book_b, "root_b")
            conjure_tally[tuple(sorted((ca.result(timeout=120), cb.result(timeout=120))))] += 1
        if owns(book_a, spell_id) and owns(book_b, spell_id):
            both_own += 1
        holder = aether.get_frame("default").spell_id_registry.owner_of(spell_id)
        if holder is not None and owns(holder, spell_id):
            registry_matches += 1
    print(f"  {mode}: binds {dict(bind_tally)} | conjures {dict(conjure_tally)} | both Books own the spell_id in "
          f"{both_own} of {ROUNDS} rounds | the registry names the owning Book in {registry_matches} of {ROUNDS}")


def sequential_control(mode: str) -> None:
    dynamic = mode == "dynamic"
    aether = fresh_aether(True)
    book_a, book_b = book("default", dynamic), book("default", dynamic)
    target = type("Shared", (), {"__module__": __name__})
    spell_id = bind_in(book_a, target, "via_a")
    outcome_b = bind_in(book_b, target, "via_b")
    book_a.conjure(dynamic=dynamic, name="root_a")
    try:
        book_b.conjure(dynamic=dynamic, name="root_b")
        conjured_b = "conjured"
    except RuntimeError as error:
        conjured_b = f"{type(error).__name__}: {str(error)[:60]}"
    holder = aether.get_frame("default").spell_id_registry.owner_of(spell_id)
    print(f"  {mode}: B's bind of A's class: {'registered' if outcome_b != 'collision' else 'collision'}; "
          f"B's conjure: {conjured_b}; registry owner: {'A' if holder is book_a else repr(holder)}; "
          f"B owns the spell_id: {owns(book_b, spell_id)}")


def per_frame_ids() -> None:
    aether = fresh_aether(False)
    book_a, book_b = book("tenant_a", True), book("tenant_b", True)
    target = type("Tenant", (), {"__module__": __name__})
    outcome_a = bind_in(book_a, target, "via_a")
    outcome_b = bind_in(book_b, target, "via_b")
    book_c = book("tenant_a", True)
    outcome_c = bind_in(book_c, target, "via_c")
    registry_a = aether.get_frame("tenant_a").spell_id_registry
    registry_b = aether.get_frame("tenant_b").spell_id_registry
    print(f"  two frames: A={'registered' if outcome_a != 'collision' else 'collision'}, "
          f"B={'registered' if outcome_b != 'collision' else 'collision'}; one registry per frame: "
          f"{registry_a is not registry_b}; a second Book in A's frame: "
          f"{'registered' if outcome_c != 'collision' else 'collision'}")


def release_and_rebind() -> None:
    fresh_aether(True)
    book_a, book_b = book("default", True), book("default", True)
    root_a = book_a.conjure(dynamic=True, name="root_a")
    target = type("Released", (), {"__module__": __name__})
    spell_id = bind_in(book_a, target, "via_a")
    refused = bind_in(book_b, target, "via_b")
    root_a.cleanup_spell(spell=book_a.find_spell_by_spell_id(spell_id))
    again = bind_in(book_b, target, "via_b")
    print(f"  B before A's cleanup_spell: {'registered' if refused != 'collision' else 'collision'}; "
          f"after: {'registered' if again != 'collision' else 'collision'} (same spell_id: {again == spell_id})")


print(sys.version.split()[0], "gil_enabled=", sys._is_gil_enabled(), "rounds per race", ROUNDS)
print("PART 1 - forced interleaving: both binds held at the registry's claim, then claiming at once")
forced_case("one frame, different binding names", ("default", "default"), ("via_a", "via_b"))
forced_case("one frame, the same binding name", ("default", "default"), ("same", "same"))
forced_case("two frames, process-wide ids", ("tenant_a", "tenant_b"), ("via_a", "via_b"))
print("PART 2 - natural race: two Books bind one class at once before conjure, then conjure at once")
conjure_race("automatic")
conjure_race("dynamic")
print("PART 3 - sequential control: A binds, B binds the same class, then both conjure")
sequential_control("automatic")
sequential_control("dynamic")
print("PART 4 - per-frame spell ids")
per_frame_ids()
print("PART 5 - a released spell_id")
release_and_rebind()
