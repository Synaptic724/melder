"""
Probe C11 of GitHub #209 (re-checked 2026-12-12 on 0.2.8331): what does an ownership transfer leave, and say, when
its rollback fails part-way?

Not a test: it prints what it observes; src is read-only (the failures are injected by patching, inside this process
only). One dynamic frame, two roots: `owner` binds A and stages B and C beside it in one index (A active, B and C
parked); `target` is empty. A transfer of the index from owner to target is made to fail right after the parked
members moved (`TransferOfOwnership._move_creations` raises), so the transfer rolls back.

- control: the rollback runs untouched.
- partial: inside `_rollback_inactive_members`, the spell-id registry refuses to move the SECOND parked member back,
  so that rollback step stops part-way.
- partial_repaired: as partial, then the target retires the version left with it (`cleanup_spell`) before it goes -
  the repair an agent could make if it knew (added after the 0.2.8330 run).

For each case it prints what the caller got, the incidents the frame recorded, where A, B and C ended up (which
Book's maps hold them, which Book each Spell points at, which Book the spell-id registry names), and then what the
split does next: the owner notches to C, the target is torn down, and the owner melds A again.

Run with the GIL off: `.venv_new/Scripts/python.exe -X gil=0 <this file>`.
"""
import sys
from typing import Callable, Dict, List, Protocol

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Service(Protocol):
    """The contract the three versions implement."""

    def tag(self) -> str:
        """Return the version's tag."""
        ...


class VersionA:
    """The active version."""

    def tag(self) -> str:
        """Return A."""
        return "A"


class VersionB:
    """A parked version."""

    def tag(self) -> str:
        """Return B."""
        return "B"


class VersionC:
    """A parked version."""

    def tag(self) -> str:
        """Return C."""
        return "C"


def reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def outcome(action: Callable[[], object]) -> str:
    """Run `action` and describe its result or the exception it raised, in one line."""
    try:
        result = action()
    except Exception as error:  # the probe reports whatever the call raised
        return f"raised {type(error).__name__}: {str(error).splitlines()[0][:150]}"
    return f"returned {type(result).__name__}" + (f" (tag {result.tag()})" if hasattr(result, "tag") else "")


def where(book_names: Dict[int, str], owner_book: Spellbook, target_book: Spellbook, spell_id: str,
          spell: object) -> str:
    """Describe which Book holds `spell_id` in each map and which Book the Spell and the registry name."""
    maps = []
    for name, book in (("owner", owner_book), ("target", target_book)):
        held = []
        if spell_id in book._spells_by_id:
            held.append("active")
        if spell_id in book._inactive_spells:
            held.append("parked")
        if spell_id in book._spell_ids:
            held.append("ids")
        maps.append(f"{name}[{','.join(held) or '-'}]")
    registry_holder = owner_book._spell_id_registry.owner_of(spell_id)
    spell_book = "cleaned" if spell.cleaned else book_names.get(id(spell._spellbook), "?")
    return (f"{' '.join(maps)} | Spell._spellbook={spell_book} | "
            f"registry={book_names.get(id(registry_holder), '?')}")


def run_case(name: str, partial: bool, repair: bool = False) -> None:
    """Build the world, fail one transfer (optionally its rollback part-way) and print what is left; with `repair`,
    retire the version the rollback left in the target through the target's `cleanup_spell` before the target goes."""
    reset_world()
    frame = f"c11_{name}"
    owner_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    owner_book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    target_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    id_a = owner_book.bind(
        spell=VersionA, spellframe=Service, binding_name="svc", existence=Existence.many, permissions="create",
    )
    owner = owner_book.conjure(dynamic=True, name="owner")
    target = target_book.conjure(dynamic=True, name="target")
    index = owner_book.find_spell_by_spell_id(id_a).spell_index
    ids: Dict[str, str] = {"A": id_a}
    for label, cls in (("B", VersionB), ("C", VersionC)):
        ids[label] = owner.bind_inactive(
            spell=cls, spell_index=index, spellframe=Service, binding_name="svc", existence=Existence.many,
            permissions="create",
        )
    spells = {label: owner_book.find_spell_by_spell_id(spell_id) for label, spell_id in ids.items()}
    book_names = {id(owner_book): "owner", id(target_book): "target"}
    print(f"== {name}: owner melds A before the transfer: {outcome(lambda: owner.meld(spell_id=id_a))}")

    original_move_creations = TransferOfOwnership._move_creations
    original_rollback_inactive = TransferOfOwnership._rollback_inactive_members
    original_registry_move = SpellIdRegistry.move
    in_rollback: List[int] = []

    def failing_move_creations(self: TransferOfOwnership, spell_obj: object) -> None:
        raise RuntimeError("forced: the creations move fails after the parked members moved")

    def tracking_rollback(self: TransferOfOwnership, moved: list, src_book: Spellbook, tgt_book: Spellbook) -> None:
        in_rollback.append(0)
        try:
            original_rollback_inactive(self, moved, src_book, tgt_book)
        finally:
            in_rollback.clear()

    def failing_registry_move(self: SpellIdRegistry, spell_id: str, holder: object, new_holder: object) -> None:
        if partial and in_rollback:
            in_rollback[0] += 1
            if in_rollback[0] == 2:
                raise RuntimeError("forced: the registry refuses to move the second parked member back")
        original_registry_move(self, spell_id, holder, new_holder)

    TransferOfOwnership._move_creations = failing_move_creations
    TransferOfOwnership._rollback_inactive_members = tracking_rollback
    SpellIdRegistry.move = failing_registry_move
    try:
        print(f"   transfer: {outcome(lambda: owner.transfer_spell_ownership(spell=id_a, target_conduit=target))}")
    finally:
        TransferOfOwnership._move_creations = original_move_creations
        TransferOfOwnership._rollback_inactive_members = original_rollback_inactive
        SpellIdRegistry.move = original_registry_move

    incidents = Aether()._get_incident_manager(frame).list_incidents()
    for incident in incidents:
        print(f"   incident: kind={incident.kind} severity={incident.severity} summary={incident.summary[:90]!r}"
              f" details keys={sorted(incident.details)}")
    for label in ("A", "B", "C"):
        print(f"   {label}: {where(book_names, owner_book, target_book, ids[label], spells[label])}")
    print(f"   owner melds A after the failed transfer: {outcome(lambda: owner.meld(spell_id=id_a))}")
    # The member the rollback left in the target, if any (the index's member order varies between processes).
    stranded = [label for label in ("B", "C") if spells[label]._spellbook is target_book]
    label = stranded[0] if stranded else "C"
    print(f"   left in the target: {stranded or 'none'}; notching to {label}")
    print(f"   target notches to {label}: "
          f"{outcome(lambda: target.notch_spell(spell_index=index, spell_id=ids[label]))}")
    print(f"   owner notches to {label}: "
          f"{outcome(lambda: owner.notch_spell(spell_index=index, spell_id=ids[label]))}")
    print(f"   owner melds the index's active version: {outcome(lambda: owner.meld(spell_index_id=index.id))}")
    if repair and stranded:
        print(f"   repair - the target retires {label}: "
              f"{outcome(lambda: target.cleanup_spell(spell=spells[label]))}")
        print(f"   {label} after the repair: {where(book_names, owner_book, target_book, ids[label], spells[label])}")
        members = [member for member in ("A", "B", "C") if ids[member] in index.spells_in_index()]
        print(f"   index members after the repair: {members}")
    print(f"   target tears down: {outcome(target.cleanup)}")
    print(f"   index cleaned after the target's teardown: {index.cleaned}")
    print(f"   owner melds the index's active version after the target's teardown: "
          f"{outcome(lambda: owner.meld(spell_index_id=index.id))}")
    print(f"   owner tears down: {outcome(owner.cleanup)}")


def main() -> None:
    """Run both cases."""
    print(f"GIL enabled: {sys._is_gil_enabled()}  Python {sys.version.split()[0]}")
    run_case("control", partial=False)
    run_case("partial", partial=True)
    run_case("partial_repaired", partial=True, repair=True)
    reset_world()


if __name__ == "__main__":
    main()
