"""
Probe (patch documents of #372, 2026-12-15; read-only, run against melder 0.2.8334): what a dynamic conjure's
resolution phases (5-11) do when spells its structural run found broken stay bound, and what a resolution scope that
leaves them and their dependents out does.

World per case: one dynamic frame, caching off, one Book with a healthy chain (Engine, Car(engine)), one broken spell
and one dependent of it. Case AMBIGUOUS: TimedGreeter(clock: Clock) with two Clock providers bound (AMBIGUOUS_PROVIDER);
dependent UsesTimed(timed: TimedGreeter). Case SELF: SelfMade(other: SelfMade) (SELF_DEPENDENCY); dependent
UsesSelf(made: SelfMade).

Modes:
  today  - plain conjure(dynamic=True).
  keep   - the conjure's structural-run SpellbookValidationError is caught (Phases 1-4 have run; the verdicts stay), so
           conjure goes on into Phases 5-11 with the broken spells in the pool; `_enforce_conduit_resolution_valid` is
           run but its raise is recorded, not raised, so conjure returns its conduit.
  leave  - as keep, and during conjure Phase 5's visible set drops the broken spells and every spell that depends on
           one (closure over the registered dependencies), so Phases 5-11 build the rest only.
For keep and leave the probe prints the diagnostics, what the gate would raise, whether the plan group ran and for
whom, each spell's structural and conduit verdict, the Book flag, then each spell's meld; for AMBIGUOUS-leave it then
disposes one Clock (cleanup_spell) and melds the broken spell and its dependent again.
Nothing in the repository is written; patches are in-process and restored.
"""
import sys
from typing import Any, Callable, Dict, List, Optional, Protocol, Set

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_5 import CompilerPhase5
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.spellbook.spellbook_creation_system import SpellbookCreationSystem
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Engine:
    """Healthy leaf."""


class Car:
    """Healthy consumer."""

    def __init__(self, engine: Engine) -> None:
        """Keep the engine."""
        self.engine = engine


class Clock(Protocol):
    """Two providers are bound, so a Clock parameter is ambiguous."""

    def now(self) -> str:
        """Return the time."""
        ...


class UtcClock:
    """First Clock provider."""

    def now(self) -> str:
        """Return the time."""
        return "utc"


class LocalClock:
    """Second Clock provider."""

    def now(self) -> str:
        """Return the time."""
        return "local"


class TimedGreeter:
    """Broken: its Clock parameter has two candidates (AMBIGUOUS_PROVIDER)."""

    def __init__(self, clock: Clock) -> None:
        """Keep the clock."""
        self.clock = clock


class UsesTimed:
    """Structurally sound, but it depends on the broken TimedGreeter."""

    def __init__(self, timed: TimedGreeter) -> None:
        """Keep the greeter."""
        self.timed = timed


class SelfMade:
    """Broken: its constructor takes its own class (SELF_DEPENDENCY)."""

    def __init__(self, other: SelfMade) -> None:
        """Keep the other."""
        self.other = other


class UsesSelf:
    """Structurally sound, but it depends on the broken SelfMade."""

    def __init__(self, made: SelfMade) -> None:
        """Keep it."""
        self.made = made


class Patches:
    """In-process wrappers around the conjure steps; nothing changes until `in_conjure` is set."""

    def __init__(self, mode: str) -> None:
        """Install the wrappers for `mode` ('keep' or 'leave')."""
        self.mode = mode
        self.in_conjure = False
        self.broken: List[Any] = []
        self.excluded: Set[str] = set()
        self.plan_group: Optional[List[str]] = None
        self.diagnostics: List[str] = []
        self.would_raise: str = "nothing"
        self.original_structural = SpellbookCreationSystem.run_structural_phases
        self.original_enforce = SpellbookCreationSystem._enforce_conduit_resolution_valid
        self.original_plan = SpellbookCreationSystem.phase_plan_group_factory
        self.original_filter = CompilerPhase5._filter_snapshot_to_visible_spells
        patches = self

        def structural(spellbook: Spellbook, phase_scheduler_cls: Any = None) -> Any:
            """Catch the conjure's structural verdict; Phases 1-4 have run and their verdicts stay."""
            try:
                if phase_scheduler_cls is None:
                    return patches.original_structural(spellbook)
                return patches.original_structural(spellbook, phase_scheduler_cls)
            except SpellbookValidationError as error:
                if not patches.in_conjure:
                    raise
                patches.broken = list(error.broken_spells)
                return {}

        def enforce(*, spellbook: Spellbook, conduit_id: str) -> None:
            """Record the diagnostics and what the gate would raise; raise nothing."""
            state = spellbook._spell_system_states.get_conduit_resolution_state(conduit_id)
            names = _names(spellbook)
            if state is not None:
                for diagnostic in state.list_diagnostics():
                    patches.diagnostics.append(
                        f"{diagnostic.severity.name} {diagnostic.code} spell={names.get(diagnostic.spell_id)} "
                        f"root={names.get(diagnostic.root_id)}"
                    )
            try:
                patches.original_enforce(spellbook=spellbook, conduit_id=conduit_id)
            except SpellbookValidationError as error:
                patches.would_raise = "SpellbookValidationError naming " + str(
                    sorted(spell.spell_name for spell in error.broken_spells)
                )

        def plan_group(spellbook: Spellbook, scheduler: Any, compiler_system: Any, conduit_id: str) -> Any:
            """Note that the plan group ran and for which spells."""
            patches.plan_group = sorted(
                spell.spell_name for spell in list(spellbook._spells.values())
                if SpellbookCreationSystem._is_spell_plan_phase_eligible(spell)
            )
            return patches.original_plan(spellbook, scheduler, compiler_system, conduit_id)

        def visible_filter(phase: CompilerPhase5, *, snapshot: Any, visible_spell_ids: Any) -> Any:
            """In 'leave' mode during conjure: drop the broken spells and everything that depends on one."""
            if patches.mode != "leave" or not patches.in_conjure or not patches.broken:
                return patches.original_filter(phase, snapshot=snapshot, visible_spell_ids=visible_spell_ids)
            excluded = {spell.spell_id for spell in patches.broken}
            changed = True
            while changed:
                changed = False
                for spell_id, dependencies in snapshot.dependencies.items():
                    if spell_id not in excluded and dependencies & excluded:
                        excluded.add(spell_id)
                        changed = True
            patches.excluded = excluded
            kept = {spell_id for spell_id in visible_spell_ids if spell_id not in excluded}
            return patches.original_filter(phase, snapshot=snapshot, visible_spell_ids=kept)

        SpellbookCreationSystem.run_structural_phases = staticmethod(structural)
        SpellbookCreationSystem._enforce_conduit_resolution_valid = staticmethod(enforce)
        SpellbookCreationSystem.phase_plan_group_factory = staticmethod(plan_group)
        CompilerPhase5._filter_snapshot_to_visible_spells = visible_filter

    def restore(self) -> None:
        """Put the originals back."""
        SpellbookCreationSystem.run_structural_phases = staticmethod(self.original_structural)
        SpellbookCreationSystem._enforce_conduit_resolution_valid = staticmethod(self.original_enforce)
        SpellbookCreationSystem.phase_plan_group_factory = staticmethod(self.original_plan)
        CompilerPhase5._filter_snapshot_to_visible_spells = self.original_filter


def _names(book: Spellbook) -> Dict[Optional[str], str]:
    """spell_id -> class name for the Book's active spells."""
    return {spell.spell_id: spell.spell_name for spell in list(book._spells.values())}


def _reset() -> None:
    """Fresh singletons."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _book(frame: str, case: str) -> Dict[str, Any]:
    """Bind the case's world before conjure; return the Book and the spell ids by name."""
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                system_caching_enabled=False)
    ids: Dict[str, str] = {}
    ids["Engine"] = book.bind(spell=Engine, existence=Existence.many, permissions="create")
    ids["Car"] = book.bind(spell=Car, existence=Existence.many, permissions="create")
    if case == "AMBIGUOUS":
        ids["UtcClock"] = book.bind(spell=UtcClock, spellframe=Clock, binding_name="utc", existence=Existence.many,
                                    permissions="create")
        ids["LocalClock"] = book.bind(spell=LocalClock, spellframe=Clock, binding_name="local",
                                      existence=Existence.many, permissions="create")
        ids["TimedGreeter"] = book.bind(spell=TimedGreeter, existence=Existence.many, permissions="create")
        ids["UsesTimed"] = book.bind(spell=UsesTimed, existence=Existence.many, permissions="create")
    else:
        ids["SelfMade"] = book.bind(spell=SelfMade, existence=Existence.many, permissions="create")
        ids["UsesSelf"] = book.bind(spell=UsesSelf, existence=Existence.many, permissions="create")
    return {"book": book, "ids": ids}


def _first_line(error: BaseException) -> str:
    """Type and first line of an error, with the broken spells a SpellbookValidationError names."""
    first = str(error).splitlines()[0][:150]
    if isinstance(error, SpellbookValidationError):
        first += " | names " + str(sorted(spell.spell_name for spell in error.broken_spells))
    return f"{type(error).__name__}: {first}"


def _meld(conduit: Conduit, name: str, spell_id: str) -> None:
    """Meld one spell by id and print the outcome."""
    try:
        result = conduit.meld(spell_id=spell_id)
        print(f"    meld {name}: built {type(result).__name__}")
    except Exception as error:
        print(f"    meld {name}: {_first_line(error)}")


def _verdicts(book: Spellbook, conduit: Conduit, ids: Dict[str, str]) -> None:
    """Each spell's structural validity and its conduit-level (spell) resolution verdict."""
    states = book._spell_system_states
    resolution = states.get_conduit_resolution_state(conduit._id)
    rows = []
    for name, spell_id in ids.items():
        spell = book.find_spell_by_spell_id(spell_id)
        structural = states.get_by_index_id(spell.spell_index.id).validity.value
        verdict = resolution.get_spell_validity(spell_id) if resolution is not None else None
        rows.append(f"{name}=({structural},{verdict.value if verdict is not None else None})")
    print(f"    verdicts (structural, conduit): {' '.join(rows)}")
    print(f"    Book validation flag: {book._spellbook_validation_required}")


def run(case: str, mode: str) -> None:
    """One case in one mode."""
    _reset()
    print(f"{case} / {mode}")
    world = _book(f"probe_conjure_{case.lower()}_{mode}", case)
    book: Spellbook = world["book"]
    ids: Dict[str, str] = world["ids"]
    if mode == "today":
        try:
            book.conjure(dynamic=True, name="root")
            print("    conjure returned")
        except Exception as error:
            print(f"    conjure: {_first_line(error)}")
        _reset()
        return
    patches = Patches(mode)
    conduit: Optional[Conduit] = None
    try:
        patches.in_conjure = True
        try:
            conduit = book.conjure(dynamic=True, name="root")
        except Exception as error:
            print(f"    conjure raised past the patches: {_first_line(error)}")
        finally:
            patches.in_conjure = False
        names = _names(book)
        print(f"    structural run found broken: {sorted(spell.spell_name for spell in patches.broken)}")
        for spell in patches.broken:
            result = spell.validation_result_phase4
            codes = sorted({issue.code for issue in result.errors}) if result is not None else None
            print(f"      Phase-4 errors of {spell.spell_name}: {codes}")
        if mode == "leave":
            print(f"    left out of Phases 5-11: {sorted(names.get(spell_id, spell_id) for spell_id in patches.excluded)}")
        print(f"    plan group (8-11) ran for: {patches.plan_group if patches.plan_group is not None else 'SKIPPED'}")
        for line in patches.diagnostics:
            print(f"    diagnostic: {line}")
        print(f"    _enforce_conduit_resolution_valid would raise: {patches.would_raise}")
        if conduit is None:
            return
        _verdicts(book, conduit, ids)
        for name, spell_id in ids.items():
            _meld(conduit, name, spell_id)
        if case == "AMBIGUOUS" and mode == "leave":
            conduit.cleanup_spell(spell_id=ids.pop("LocalClock"))
            print("    after cleanup_spell(LocalClock):")
            _verdicts(book, conduit, ids)
            _meld(conduit, "TimedGreeter", ids["TimedGreeter"])
            _meld(conduit, "UsesTimed", ids["UsesTimed"])
            _verdicts(book, conduit, ids)
            try:
                conduit.validate_resolution()
                print("    validate_resolution(): returned")
            except Exception as error:
                print(f"    validate_resolution(): {_first_line(error)}")
            _verdicts(book, conduit, ids)
            _meld(conduit, "TimedGreeter", ids["TimedGreeter"])
            _meld(conduit, "UsesTimed", ids["UsesTimed"])
    finally:
        patches.restore()
        if conduit is not None:
            conduit.cleanup()
        _reset()


def main() -> None:
    """Every case in every mode."""
    print(f"python {sys.version.split()[0]} | GIL enabled: {sys._is_gil_enabled()}")
    for case in ("AMBIGUOUS", "SELF"):
        for mode in ("today", "keep", "leave"):
            run(case, mode)





def edge(label: str, classes: List[Any]) -> None:
    """Leave mode with the given bind order; report the conjure, verdicts and melds."""
    _reset()
    print(label)
    frame = "probe_conjure_edge_" + label.split()[0].lower()
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                system_caching_enabled=False)
    ids: Dict[str, str] = {}
    for cls in classes:
        ids[cls.__name__] = book.bind(spell=cls, existence=Existence.many, permissions="create")
    print(f"    Phase-5 lead spell (first in _spells): {next(iter(book._spells.values())).spell_name}")
    patches = Patches("leave")
    conduit = None
    try:
        patches.in_conjure = True
        try:
            conduit = book.conjure(dynamic=True, name="root")
            print("    conjure returned its conduit")
        except Exception as error:
            print(f"    conjure raised: {_first_line(error)}")
        finally:
            patches.in_conjure = False
        names = _names(book)
        print(f"    left out: {sorted(names.get(spell_id, spell_id) for spell_id in patches.excluded)}")
        print(f"    plan group ran for: {patches.plan_group if patches.plan_group is not None else 'SKIPPED'}")
        for line in patches.diagnostics:
            print(f"    diagnostic: {line}")
        print(f"    gate would raise: {patches.would_raise}")
        if conduit is None:
            return
        _verdicts(book, conduit, ids)
        for name, spell_id in ids.items():
            _meld(conduit, name, spell_id)
    finally:
        patches.restore()
        if conduit is not None:
            conduit.cleanup()
        _reset()


print(f"python {sys.version.split()[0]} | GIL enabled: {sys._is_gil_enabled()}")
edge("LEAD broken spell bound first", [SelfMade, UsesSelf, Engine, Car])
edge("ALL every spell broken", [SelfMade, UsesSelf])
