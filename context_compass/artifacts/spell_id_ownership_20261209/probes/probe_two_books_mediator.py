"""Why does the frame mediator let two Books register one object? Scratch probe, not a test.

Part 1 (forced interleaving, deterministic): two conjured dynamic Books bind one fresh class. A wrapper holds each
bind right after its duplicate check until both binds have passed it; each bind then runs on and stops just after
it stages its binding key, where the main thread reads the frame mediator (internal reads, labelled): which
mediator each Book uses, the live sessions, and every claim in the claim table. Then the frame's address claims.
Part 2 (natural race, the GIL as launched): two Books bind one class before conjure (allowed in both modes), then
conjure at the same moment - in an automatic frame and in a dynamic one - and the probe counts the rounds where
both conjures stand with the spell_id registered under both roots. It also checks a bind after an automatic conjure.

Usage: python probe_two_books_mediator.py <repo root> <conjure race rounds>
"""
import collections
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, sys.argv[1])

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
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
ORIGINAL_REGISTERED = Spellbook._spell_id_registered
ORIGINAL_STAGE = Spellbook._stage_spell_for_structural_phases
HOLD = {"guard": None, "staged": None, "release": None}


def registered_then_wait(self: Spellbook, spell_id: str) -> bool:
    """The duplicate check, then a rendezvous: neither bind goes on until both have read the registry."""
    result = ORIGINAL_REGISTERED(self, spell_id)
    if HOLD["guard"] is not None:
        HOLD["guard"].wait(timeout=30)
    return result


def stage_then_wait(self: Spellbook, spell: object) -> None:
    """Stage the binding key (the mediator's claim extension), then park inside the window for the snapshot."""
    ORIGINAL_STAGE(self, spell)
    if HOLD["staged"] is not None:
        HOLD["staged"].wait(timeout=30)
        HOLD["release"].wait(timeout=30)


Spellbook._spell_id_registered = registered_then_wait
Spellbook._stage_spell_for_structural_phases = stage_then_wait


def fresh_aether(process_wide: bool = True) -> None:
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(process_wide)
    aether._configuration = configuration


def book(frame: str, dynamic: bool) -> Spellbook:
    configuration = SpellbookConfiguration(frame)
    if dynamic:
        apply_dynamic_defaults_for_spellbook_configuration(configuration)
    else:
        apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def bind_in(target_book: Spellbook, target: type, binding_name: str) -> str:
    try:
        return target_book.bind(spell=target, existence=Existence.many, permissions="create",
                                binding_name=binding_name)
    except SpellIdCollisionError:
        return "collision"


def short(text: str, names: dict) -> str:
    for long_id, label in names.items():
        text = text.replace(long_id, label)
    return text


def claim_table_lines(mediator: object, names: dict) -> list:
    """Internal read: every claim the mediator's table holds, holder request ids shortened."""
    embargo = mediator._embargo_manager
    with embargo._lock:
        rows = {key: [(r.owner_request_id, r.mode.wire_value) for r in records]
                for key, records in embargo._embargoes_by_scope.items()}
    requests = sorted({owner for holders in rows.values() for owner, _ in holders})
    request_label = {request_id: f"req{i + 1}" for i, request_id in enumerate(requests)}
    lines = []
    for key in sorted(rows):
        holders = ", ".join(f"{request_label[o]}:{m}" for o, m in rows[key])
        lines.append(f"    {short(key, names)}  <- {holders}")
    return lines


def forced_case(label: str, frames: tuple, binding_names: tuple) -> None:
    fresh_aether(True)
    book_a, book_b = book(frames[0], True), book(frames[1], True)
    book_a.conjure(dynamic=True, name="root_a")
    book_b.conjure(dynamic=True, name="root_b")
    names = {book_a._id: "<bookA>", book_b._id: "<bookB>",
             book_a._conduit._id: "<rootA>", book_b._conduit._id: "<rootB>"}
    target = type("Shared", (), {"__module__": __name__})
    HOLD["guard"] = threading.Barrier(2)
    HOLD["staged"] = threading.Barrier(3)
    HOLD["release"] = threading.Barrier(3)
    print(f"\n== {label}")
    with ThreadPoolExecutor(max_workers=2) as pool:
        fa = pool.submit(bind_in, book_a, target, binding_names[0])
        fb = pool.submit(bind_in, book_b, target, binding_names[1])
        try:
            HOLD["staged"].wait(timeout=30)
        except threading.BrokenBarrierError:
            print("  a bind never reached its staging point:", fa.result(), fb.result())
            return
        mediator_a = book_a._get_required_transaction_mediator()
        mediator_b = book_b._get_required_transaction_mediator()
        print(f"  both binds are inside their windows; one frame mediator for both Books: {mediator_a is mediator_b}")
        for tag, mediator in ((("A+B", mediator_a),) if mediator_a is mediator_b
                              else (("A", mediator_a), ("B", mediator_b))):
            described = mediator.describe()
            print(f"  mediator {tag}: {described['active_session_count']} live sessions; claim table:")
            print("\n".join(claim_table_lines(mediator, names)))
        HOLD["release"].wait(timeout=30)
        outcome_a, outcome_b = fa.result(timeout=60), fb.result(timeout=60)
    HOLD.update(guard=None, staged=None, release=None)
    spell_id = outcome_a if outcome_a != "collision" else outcome_b
    print(f"  outcomes: A={'registered' if outcome_a != 'collision' else outcome_a}, "
          f"B={'registered' if outcome_b != 'collision' else outcome_b}; both Books own the spell_id: "
          f"{book_a.find_spell_by_spell_id(spell_id) is not None and book_b.find_spell_by_spell_id(spell_id) is not None}")
    for tag, frame in ((("frame", book_a._aetheric_frame),) if frames[0] == frames[1]
                       else (("frame A", book_a._aetheric_frame), ("frame B", book_b._aetheric_frame))):
        container = frame._lookup_container
        with container._lock:
            claimed = sorted(key for key, held in container._lookup.items() if held == spell_id)
            reverse = container._reverse.get(spell_id)
        print(f"  {tag} address claims held by the spell_id: {claimed}; reverse entry: {reverse}")


def conjure_race(mode: str) -> None:
    dynamic = mode == "dynamic"
    tally = collections.Counter()
    both_registered = 0
    for n in range(ROUNDS):
        fresh_aether(True)
        book_a, book_b = book("default", dynamic), book("default", dynamic)
        target = type(f"Shared{n}", (), {"__module__": __name__})
        spell_id = book_a.bind(spell=target, existence=Existence.many, permissions="create", binding_name="via_a")
        book_b.bind(spell=target, existence=Existence.many, permissions="create", binding_name="via_b")
        barrier = threading.Barrier(2)

        def conjure(target_book: Spellbook, name: str) -> str:
            barrier.wait(timeout=30)
            try:
                target_book.conjure(dynamic=dynamic, name=name)
                return "conjured"
            except RuntimeError as error:
                return "refused" if "Conjure refused" in str(error) else f"{type(error).__name__}: {str(error)[:60]}"

        with ThreadPoolExecutor(max_workers=2) as pool:
            fa = pool.submit(conjure, book_a, "root_a")
            fb = pool.submit(conjure, book_b, "root_b")
            outcome = tuple(sorted((fa.result(timeout=120), fb.result(timeout=120))))
        tally[outcome] += 1
        if outcome == ("conjured", "conjured"):
            frame = book_a._aetheric_frame
            with frame._lock:  # internal read: the roots whose linked spell ids hold the spell_id
                roots = sum(1 for ids in frame._selected_spell_registry.values() if spell_id in ids)
            if roots == 2:
                both_registered += 1
    print(f"  {mode}: {dict(tally)} | spell_id registered under both roots in {both_registered} of {ROUNDS} rounds")


print(sys.version.split()[0], "gil_enabled=", sys._is_gil_enabled())
print("PART 1 - forced interleaving: both binds past their duplicate checks, held after staging their keys")
forced_case("one frame, different binding names", ("default", "default"), ("via_a", "via_b"))
forced_case("one frame, the same binding name", ("default", "default"), ("same", "same"))
forced_case("two frames, process-wide ids", ("tenant_a", "tenant_b"), ("via_a", "via_b"))

print("\nPART 2 - natural race: one class bound in two Books before conjure, then both conjure at once")
fresh_aether(True)
automatic = book("default", False)
automatic.conjure(dynamic=False, name="root")
try:
    automatic.bind(spell=type("Late", (), {"__module__": __name__}), existence=Existence.many, permissions="create")
    print("  a bind after an automatic conjure: registered")
except RuntimeError as error:
    print(f"  a bind after an automatic conjure: {error}")
conjure_race("automatic")
conjure_race("dynamic")
