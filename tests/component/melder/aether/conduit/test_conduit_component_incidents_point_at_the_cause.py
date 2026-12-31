"""
Component tests: an incident of a class that fails because of a class it's built on points to that class's incident
(GitHub #529, design D25; D99 for a borrower), in a real dynamic frame.

WHY THIS EXISTS. A check of one class walks the classes it is built on, so it finds their faults too. It used to record
such a fault under the class that was checked: with Wide breaking the lifetime rule and Both built on Wide, the incident
list showed two broken classes with no link between them, or Both broken alone when it was melded first.

THE WORLD. One dynamic Book, caching off, conjured with a Seed; then late-bound: Narrow (one per conduit), Wide (one for
everything, holding a Narrow - the fault), Both and Also (each holding Wide), Top (holding Both).
"""
from collections.abc import Callable, Iterator
from threading import RLock, Thread
from typing import Dict, List, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.conduit_meld import ConduitMeld
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Seed:
    """So the Book has a class at conjure."""


class Narrow:
    """One per conduit."""


class Wide:
    """One for everything, holding a per-conduit Narrow: the lifetime rule it breaks."""

    def __init__(self, narrow: Narrow) -> None:
        """
        Args:
            narrow: Held longer than it lives.
        """
        self.narrow = narrow


class Both:
    """Holds Wide."""

    def __init__(self, wide: Wide) -> None:
        """
        Args:
            wide: Its Wide.
        """
        self.wide = wide


class Also:
    """Holds Wide, too."""

    def __init__(self, wide: Wide) -> None:
        """
        Args:
            wide: Its Wide.
        """
        self.wide = wide


class Top:
    """Holds Both."""

    def __init__(self, both: Both) -> None:
        """
        Args:
            both: Its Both.
        """
        self.both = both


class Small:
    """One per conduit, for Mixed's own fault."""


class Mixed:
    """One for everything, holding a per-conduit Small (a fault of its own) and Wide (a broken one)."""

    def __init__(self, small: Small, wide: Wide) -> None:
        """
        Args:
            small: Held longer than it lives.
            wide: Its Wide.
        """
        self.small = small
        self.wide = wide


class Greeter(Protocol):
    """What Mid needs one of."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """A Greeter."""

    def greet(self) -> str:
        """
        Returns:
            str: "hello".
        """
        return "hello"


class Spanish:
    """A second Greeter, which makes Mid's need ambiguous."""

    def greet(self) -> str:
        """
        Returns:
            str: "hola".
        """
        return "hola"


class Mid:
    """Needs one Greeter; with two bound it is broken before any check of what stands on it."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Args:
            greeter: The Greeter.
        """
        self.greeter = greeter


class Over:
    """Holds Mid."""

    def __init__(self, mid: Mid) -> None:
        """
        Args:
            mid: Its Mid.
        """
        self.mid = mid


class Part:
    """A part a borrower leaves with its lender."""


class NeedsPart:
    """Built with a Part."""

    def __init__(self, part: Part) -> None:
        """
        Args:
            part: Its Part.
        """
        self.part = part


class FaultWorld:
    """
    The Book of these tests: conjured, then Narrow, Wide, Both, Also and Top late-bound.

    Contract:
        - `ids` maps each class name to its spell id.
        - `records_of(name)` reads the root conduit's records of one lineage, resolved ones too.
    """

    def __init__(self, frame_name: str) -> None:
        """
        Args:
            frame_name: The frame of this test.
        """
        book = Spellbook(aetheric_frame=frame_name)
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        book.bind(spell=Seed, existence=Existence.unique)
        self.book = book
        self.root: Conduit = book.conjure(name=f"{frame_name}-root")
        self.ids: Dict[str, str] = {}
        for cls, existence in (
            (Narrow, Existence.unique_per_conduit), (Wide, Existence.unique), (Both, Existence.unique),
            (Also, Existence.unique), (Top, Existence.unique),
        ):
            self.ids[cls.__name__] = self.root.bind(spell=cls, existence=existence, permissions="create")

    def lineage(self, name: str) -> str:
        """
        Returns:
            str: The SpellIndex id of the named spell's active version.
        """
        return self.book.find_spell_by_spell_id(self.ids[name]).spell_index.id

    def records_of(self, name: str) -> List[IncidentRecord]:
        """
        Returns:
            List[IncidentRecord]: The root conduit's records of the named spell's lineage.
        """
        return [record for record in self.root._list_incidents(None) if record.spell_index_id == self.lineage(name)]

    def open_of(self, name: str) -> IncidentRecord:
        """
        Returns:
            IncidentRecord: The named spell's one unresolved record.
        """
        [record] = [record for record in self.records_of(name) if record.status != "resolved"]
        return record


@pytest.fixture(autouse=True)
def reset_aether_for_incidents_at_the_cause() -> Iterator[None]:
    """
    Give each test a clean Aether singleton and frame registry, before and after.

    Returns:
        Iterator[None]: The generator pytest drives.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture()
def world(request: pytest.FixtureRequest) -> Iterator[FaultWorld]:
    """
    The world on a frame named after the test; its root conduit is cleaned after.

    Yields:
        FaultWorld: The world.
    """
    built = FaultWorld(request.node.name[:40])
    yield built
    built.root.cleanup()


def refused(call: Callable[[], object]) -> SpellbookValidationError:
    """
    Run a call that has to be refused.

    Returns:
        SpellbookValidationError: The refusal.
    """
    with pytest.raises(SpellbookValidationError) as raised:
        call()
    return raised.value


def assert_points_at(world: FaultWorld, name: str, root_name: str) -> None:
    """The named class's one unresolved incident is a pointing one under the root class's `spell_broken` incident."""
    root = world.open_of(root_name)
    dependent = world.open_of(name)
    assert (root.kind, root.root_incident_id) == ("spell_broken", None)
    assert (dependent.kind, dependent.root_incident_id) == ("impacted_by_dependency", root.incident_id)
    assert dependent.incident_id in world.open_of(root_name).dependent_incident_ids
    assert f"'{root_name}' (spell_id {world.ids[root_name]})" in dependent.summary


def test_a_meld_of_a_class_built_on_a_broken_one_opens_the_cause_and_points_at_it(world: FaultWorld) -> None:
    """Melding Both first checks Wide for its fault: Wide is the broken one and Both points to it."""
    refusal = refused(lambda: world.root.meld(Both))

    assert_points_at(world, "Both", "Wide")
    assert world.open_of("Wide").root_cause_code == "scope_ordering_violation"
    assert f"incident {world.open_of('Both').incident_id} is open for it" in str(refusal).splitlines()[0]


def test_a_check_of_a_class_built_on_a_broken_one_opens_the_cause_and_points_at_it(world: FaultWorld) -> None:
    """`validate_resolution()` finds one broken class; the classes built on it point to it, and the error says so."""
    refusal = refused(world.root.validate_resolution)

    assert [spell.spell_name for spell in refusal.broken_spells] == ["Wide"]
    assert any("Also refused, for what they are built on: Also, Both, Top." in note for note in refusal.__notes__)
    for name in ("Both", "Also", "Top"):
        assert_points_at(world, name, "Wide")


@pytest.mark.parametrize("first", ["meld", "check"])
def test_both_orders_give_the_same_incidents(world: FaultWorld, first: str) -> None:
    """Whether the meld or the check comes first, one root and the pointing incidents under it remain."""
    steps = {"meld": lambda: world.root.meld(Both), "check": world.root.validate_resolution}
    refused(steps[first])
    refused(steps["check" if first == "meld" else "meld"])

    for name in ("Both", "Also", "Top"):
        assert_points_at(world, name, "Wide")
    assert [record.kind for record in world.records_of("Wide") if record.status != "resolved"] == ["spell_broken"]


def test_two_classes_built_on_one_cause_point_to_one_root(world: FaultWorld) -> None:
    """Melding Both, then Also, gives Wide one root with both under it."""
    refused(lambda: world.root.meld(Both))
    refused(lambda: world.root.meld(Also))

    assert_points_at(world, "Both", "Wide")
    assert_points_at(world, "Also", "Wide")
    assert len([record for record in world.records_of("Wide")]) == 1


def test_a_class_two_above_the_cause_points_to_the_cause_itself(world: FaultWorld) -> None:
    """Top holds Both, which holds Wide: Top points at Wide, the cause, not at Both."""
    refused(lambda: world.root.meld(Top))

    assert_points_at(world, "Top", "Wide")


def test_a_repair_of_the_cause_resolves_the_root_and_the_classes_that_point_to_it(world: FaultWorld) -> None:
    """Rebinding Narrow with one for everything mends Wide; a passing check resolves Wide's root and what points."""
    refused(world.root.validate_resolution)
    root_id = world.open_of("Wide").incident_id

    world.root.cleanup_spell(spell_id=world.ids["Narrow"])
    world.ids["Narrow"] = world.root.bind(spell=Narrow, existence=Existence.unique, permissions="create")
    world.root.validate_resolution()

    for name in ("Wide", "Both", "Also", "Top"):
        assert [record.status for record in world.records_of(name) if record.status != "resolved"] == []
    [resolved_root] = [record for record in world.records_of("Wide") if record.incident_id == root_id]
    assert resolved_root.status == "resolved"
    assert isinstance(world.root.meld(Top).both.wide.narrow, Narrow)


def lend_without_the_part(frame_name: str) -> Tuple[Conduit, Conduit]:
    """
    Link a borrower to a lender of Part and NeedsPart, borrowing NeedsPart alone.

    Returns:
        Tuple[Conduit, Conduit]: The lender's root and the borrower's.
    """
    lending = Spellbook(aetheric_frame=frame_name)
    lending.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    lending.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = lending.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    lender = lending.conjure(dynamic=True, name=f"{frame_name}-lender")
    borrower = Spellbook(aetheric_frame=frame_name).conjure(dynamic=True, name=f"{frame_name}-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)
    return lender, borrower


@pytest.mark.parametrize("step", ["meld", "check"])
def test_a_borrower_refused_for_a_part_it_lacks_opens_nothing_for_the_lender(step: str) -> None:
    """D99: the borrower's missing part is its own fault; the lender's list stays as it was."""
    lender, borrower = lend_without_the_part(f"borrower-{step}")
    steps = {"meld": lambda: borrower.meld(NeedsPart), "check": borrower.validate_resolution}

    refused(steps[step])

    assert lender._list_incidents(None) == ()
    borrower.cleanup()
    lender.cleanup()


def test_a_cause_the_thread_is_inside_a_meld_of_is_not_checked_from_there(world: FaultWorld) -> None:
    """
    A constructor of Wide melding Both again would wait for its own meld if Wide were checked from there, so Wide is
    left for its own check and Both is recorded by itself. The frame below carries the note a meld's door leaves once
    it was let in (`CreationGate.calling_thread_is_inside`).
    """
    wide = world.book.find_spell_by_spell_id(world.ids["Wide"])

    def meld_from_inside_wide() -> None:
        """Meld Both with Wide's gate noted as entered by this call."""
        entered_gate = wide._creation_gate
        assert entered_gate.calling_thread_is_inside()
        refused(lambda: world.root.meld(Both))

    meld_from_inside_wide()

    assert world.open_of("Wide").kind == "validation_required"
    assert world.open_of("Both").kind == "spell_broken"


def test_a_class_built_on_a_structurally_broken_one_points_at_its_incident() -> None:
    """A class refused only for a broken class under it (C4 until #529) points at that class's incident."""
    book = Spellbook(aetheric_frame="structurally-broken")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    book.bind(spell=Seed, existence=Existence.unique)
    root = book.conjure(name="structurally-broken-root")
    root.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many,
              permissions="create")
    root.bind(spell=Spanish, spellframe=Greeter, binding_name="spanish", existence=Existence.many,
              permissions="create")
    refused(lambda: root.bind(spell=Mid, existence=Existence.many, permissions="create"))
    mid_id = book.ensure_bound(spell=Mid, existence=Existence.many, permissions="create")[0]
    over_id = root.bind(spell=Over, existence=Existence.many, permissions="create")

    refused(lambda: root.meld(Over))

    lineages = {book.find_spell_by_spell_id(spell_id).spell_index.id: name
                for name, spell_id in (("Mid", mid_id), ("Over", over_id))}
    live = {lineages[record.spell_index_id]: record for record in root._list_incidents(None)
            if record.status != "resolved" and record.spell_index_id in lineages}
    assert (live["Mid"].kind, live["Over"].kind) == ("spell_broken", "impacted_by_dependency")
    assert live["Over"].root_incident_id == live["Mid"].incident_id
    assert live["Over"].incident_id in live["Mid"].dependent_incident_ids
    root.cleanup()


def test_a_class_whose_own_fault_is_mended_points_at_the_cause_that_is_left(world: FaultWorld) -> None:
    """Mixed is broken twice over; once its own fault is mended, its incident points at Wide's."""
    world.ids["Small"] = world.root.bind(spell=Small, existence=Existence.unique_per_conduit, permissions="create")
    world.ids["Mixed"] = world.root.bind(spell=Mixed, existence=Existence.unique, permissions="create")
    refused(world.root.validate_resolution)
    assert world.open_of("Mixed").kind == "spell_broken"
    mixed_incident = world.open_of("Mixed").incident_id

    world.root.cleanup_spell(spell_id=world.ids["Small"])
    world.ids["Small"] = world.root.bind(spell=Small, existence=Existence.unique, permissions="create")
    refused(world.root.validate_resolution)

    assert_points_at(world, "Mixed", "Wide")
    assert world.open_of("Mixed").incident_id == mixed_incident


def _free_for_another_thread(lock: RLock) -> bool:
    """
    Returns:
        bool: Whether another thread can take the lock now.
    """
    taken: List[bool] = []

    def take() -> None:
        """Try for a second and let go."""
        got = lock.acquire(timeout=1)
        taken.append(got)
        if got:
            lock.release()

    thread = Thread(target=take)
    thread.start()
    thread.join(timeout=5)
    return taken == [True]


@pytest.mark.parametrize("step", ["meld", "full pass"])
def test_the_cause_is_checked_with_the_refused_class_let_go(world: FaultWorld, monkeypatch: pytest.MonkeyPatch,
                                                           step: str) -> None:
    """A check holds one class at a time (#531): Both is free while Wide is checked for Both's report."""
    both = world.book.find_spell_by_spell_id(world.ids["Both"])
    real = ConduitMeld._check_for_validation
    free: List[bool] = []

    def watched(meld: ConduitMeld, spell: object, book: Spellbook, *, refresh_structural: bool) -> None:
        """Look at Both's lock while Wide is checked."""
        if spell is world.book.find_spell_by_spell_id(world.ids["Wide"]):
            free.append(_free_for_another_thread(both._lock))
        real(meld, spell, book, refresh_structural=refresh_structural)

    monkeypatch.setattr(ConduitMeld, "_check_for_validation", watched)
    steps = {"meld": lambda: world.root.meld(Both),
             "full pass": lambda: world.root._validate_pending([world.ids["Both"]])}

    refused(steps[step])

    assert free == [True]
    assert_points_at(world, "Both", "Wide")


@pytest.mark.parametrize("inside", [False, True], ids=["free", "inside a meld of Wide"])
def test_a_cause_no_change_marked_is_checked_by_the_same_run(world: FaultWorld, monkeypatch: pytest.MonkeyPatch,
                                                             inside: bool) -> None:
    """
    Wide is left out of the classes a change marked, as a missed mark would leave it: the check still finds its
    fault through Both, checks Wide in the same run and reports it as the cause - unless this thread is inside a meld
    of Wide, whose check would wait for that meld.
    """
    wide = world.book.find_spell_by_spell_id(world.ids["Wide"])
    real = Conduit._classes_owed_a_check

    def without_wide(conduit: Conduit, spellbook: Spellbook, conduit_id: str, *,
                     borrowed_only: bool = False) -> List[object]:
        """Every owed class but Wide."""
        owed = real(conduit, spellbook, conduit_id, borrowed_only=borrowed_only)
        return [spell for spell in owed if spell is not wide]

    monkeypatch.setattr(Conduit, "_classes_owed_a_check", without_wide)

    def check() -> SpellbookValidationError:
        """Run the check, with the note of Wide's gate a meld's door leaves when `inside`."""
        entered_gate = wide._creation_gate if inside else None
        assert entered_gate is None or entered_gate.calling_thread_is_inside()
        return refused(world.root.validate_resolution)

    refusal = check()

    if inside:
        assert world.open_of("Wide").kind == "validation_required"
        assert world.open_of("Both").kind == "spell_broken"
    else:
        assert [spell.spell_name for spell in refusal.broken_spells] == ["Wide"]
        assert_points_at(world, "Both", "Wide")
