"""
Component tests: the meld gate records what it finds broken, in a real dynamic frame (patch
incidents_and_change_records_2026_12_15, component_patch_meld_resolution_runtime.md; producers P3 and P4 of
code_description_patch_incident_lifecycle.md; story #372, melder 0.2.8335).

WHY THIS EXISTS. Until 0.2.8334 a meld whose gate found a spell broken pinned it invalid and raised
SpellbookValidationError, and nothing recorded it: the next meld met the pin, and an agent could not ask what was
broken, since when, or what it took down with it. Since 0.2.8335 a dynamic frame's gate opens - or refreshes - the
lineage's `spell_broken` incident on its owner Book, found by "meld", naming as `impacted_by_dependency` incidents the
spells downstream of it that are waiting for a check in their own Book; the meld's error gains a first line naming the
incident, which `devops_list_incidents` in a Nexus capability or codegen room returns (through
`Conduit._list_incidents`; until ticket #380 the public `Conduit.list_incidents()`). A meld that passes after a fix
settles the lineage, and the incident resolves "validated", its dependents with it ("root_resolved").

THE WORLD. One dynamic Book, caching off: English provides Greeter ("english"); Mid(greeter: Greeter); Top(mid: Mid)
and Side(mid: Mid). All are melded once. Then a committed bind window late-binds Spanish under Greeter ("spanish"):
Mid now has two providers for one parameter, so its own structural check fails (AMBIGUOUS_PROVIDER) - but the late bind
does not re-gate a single-provider consumer, so Mid stays valid until something re-gates it. The tests re-gate it with
the registry's own marking walk from English's lineage (`SpellSystemStates.mark_dependents_for_revalidation`, the walk
a notch and a provider change run), which gates Mid, Top and Side. Re-gating without a notch keeps these tests
independent of the Book's notch producer (another part of the same change).
"""
from collections.abc import Iterator
from typing import Callable, ClassVar, Dict, List, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Greeter(Protocol):
    """The contract the providers are bound under."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The provider bound before conjure."""

    def greet(self) -> str:
        """
        Returns:
            str: "hello".
        """
        return "hello"


class Spanish:
    """The second provider, late-bound: it makes Mid's Greeter parameter ambiguous."""

    def greet(self) -> str:
        """
        Returns:
            str: "hola".
        """
        return "hola"


class Mid:
    """Needs one Greeter: broken once two providers are bound."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Args:
            greeter: The Greeter provider.
        """
        self.greeter = greeter


class Top:
    """A consumer of Mid."""

    def __init__(self, mid: Mid) -> None:
        """
        Args:
            mid: Its Mid.
        """
        self.mid = mid


class Side:
    """Another consumer of Mid."""

    def __init__(self, mid: Mid) -> None:
        """
        Args:
            mid: Its Mid.
        """
        self.mid = mid


class GateWorld:
    """
    The Book of these tests, conjured, melded once, with the competing provider late-bound.

    Contract:
        - `ids` maps each class name to its spell id; `lineage(name)` gives its SpellIndex id.
        - `regate()` runs the registry's marking walk from English's lineage (Mid, Top and Side become gated).
        - `records()` reads the root conduit's `_list_incidents(None)`; `record_of(name)` the one unresolved record of
          a lineage.
    """

    SUMMARY_TAIL: ClassVar[str] = (
        "it stays broken until its cause is fixed and a check passes - after a fix that does not re-gate it (such "
        "as disposing one of two competing providers), run validate_resolution()."
    )

    def __init__(self, frame_name: str) -> None:
        """
        Build, conjure and meld the world; late-bind Spanish in a committed bind window.

        Args:
            frame_name: The frame of this test.
        """
        book = Spellbook(aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults())
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.book = book
        self.ids: Dict[str, str] = {
            "English": book.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many),
            "Mid": book.bind(spell=Mid, existence=Existence.many),
            "Top": book.bind(spell=Top, existence=Existence.many),
            "Side": book.bind(spell=Side, existence=Existence.many),
        }
        self.root: Conduit = book.conjure(dynamic=True, name=f"{frame_name}-root")
        for name in ("Mid", "Top", "Side"):
            self.root.meld(spell_id=self.ids[name])
        with book.transaction("bind"):
            self.ids["Spanish"] = book.bind(
                spell=Spanish, spellframe=Greeter, binding_name="spanish", existence=Existence.many,
            )
        self.states: SpellSystemStates = book._spell_system_states

    def lineage(self, name: str) -> str:
        """
        Returns:
            str: The SpellIndex id of the named spell's active version.
        """
        return self.book.find_spell_by_spell_id(self.ids[name]).spell_index.id

    def regate(self) -> None:
        """Run the registry's marking walk from English's lineage: Mid, Top and Side become gated."""
        self.states.mark_dependents_for_revalidation({self.lineage("English")})

    def regate_mid(self) -> None:
        """
        Gate Mid's lineage again as the marking walk gates a dependent (`mark_transitively_dirty`).

        A failed rerun records the topology it found, so the walk from English's lineage may no longer reach Mid;
        this is the walk's own write, applied to Mid directly.
        """
        self.states.get_by_index_id(self.lineage("Mid")).mark_transitively_dirty()

    def records(self) -> Tuple[IncidentRecord, ...]:
        """
        Returns:
            Tuple[IncidentRecord, ...]: The root conduit's `_list_incidents(None)`.
        """
        return self.root._list_incidents(None)

    def record_of(self, name: str) -> IncidentRecord:
        """
        Returns:
            IncidentRecord: The one record of the named spell's lineage.
        """
        [record] = [record for record in self.records() if record.spell_index_id == self.lineage(name)]
        return record

    def meld_error(self, name: str) -> SpellbookValidationError:
        """
        Meld the named spell and return the SpellbookValidationError it must raise.

        Returns:
            SpellbookValidationError: The error.
        """
        with pytest.raises(SpellbookValidationError) as raised:
            self.root.meld(spell_id=self.ids[name])
        return raised.value

    def incident_line(self, record: IncidentRecord) -> str:
        """
        Returns:
            str: The end of a gate preface naming `record`'s incident and this Book.
        """
        return (
            f"incident {record.incident_id} is open for it on Spellbook {self.book._id} "
            "(devops_list_incidents in a Nexus capability or codegen room)."
        )


@pytest.fixture(autouse=True)
def reset_aether_for_gate_incidents() -> Iterator[None]:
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
def world(request: pytest.FixtureRequest) -> Iterator[GateWorld]:
    """
    The gate world on a frame named after the test; its root conduit is cleaned after.

    Yields:
        GateWorld: The world.
    """
    built = GateWorld(request.node.name[:40])
    yield built
    built.root.cleanup()


def test_p3_a_spells_failed_rerun_opens_its_root_and_the_melds_error_names_it(world: GateWorld) -> None:
    """
    P3: a meld of re-gated Mid reruns its structure, which fails: the error's first line names the `spell_broken`
    incident `_list_incidents` returns - found by "meld", no change id, the root conduit, the AMBIGUOUS_PROVIDER root
    cause - and the report follows; Top and Side, gated downstream, are its dependents.
    """
    world.regate()
    change_records = world.book._aetheric_frame.dev_ops_manager.change_control_manager
    records_before = change_records.list_change_records()

    error = world.meld_error("Mid")

    # A meld is a check: it records an incident and writes no change record (architecture Scope 5).
    assert change_records.list_change_records() == records_before
    root = world.record_of("Mid")
    lines = str(error).splitlines()
    assert lines[0] == (
        f"'Mid' (spell_id {world.ids['Mid']}) failed its structural check at this meld; "
        + world.incident_line(root)
    )
    assert lines[1] == "Spellbook validation failed. Broken spells: Mid."
    assert (root.kind, root.severity, root.status) == ("spell_broken", "error", "open")
    assert (root.found_by, root.change_id) == (IncidentManager.FOUND_BY_MELD, None)
    assert root.conduit_ids == (world.root._id,)
    assert root.root_ids == (world.ids["Mid"],)
    assert root.root_cause_code == "AMBIGUOUS_PROVIDER"
    assert root.summary == (
        f"'Mid' (spell_id {world.ids['Mid']}) failed its structural check at a meld; {GateWorld.SUMMARY_TAIL}"
    )
    assert root.occurrence_count == 1
    dependents = [world.record_of(name) for name in ("Top", "Side")]
    assert sorted(root.dependent_incident_ids) == sorted(record.incident_id for record in dependents)
    for dependent in dependents:
        assert dependent.kind == "impacted_by_dependency"
        assert dependent.root_incident_id == root.incident_id
        assert dependent.root_cause_code == "AMBIGUOUS_PROVIDER"


def test_p3_the_incident_counts_redetections_and_resolves_validated_after_a_fix(world: GateWorld) -> None:
    """
    The lifecycle of one gate incident:
        - a second meld meets the pin (a hard block reruns nothing): today's error, the count stays 1;
        - a re-gating change that does not fix the cause, then a meld, refreshes the same incident to 2;
        - disposing the competing provider fixes the cause but does not re-gate Mid (the known limit): still open;
        - re-gated, Mid's meld passes and settles its lineage: the incident resolves "validated" and its dependents
          resolve with it ("root_resolved").
    """
    world.regate()
    world.meld_error("Mid")
    first = world.record_of("Mid")

    blocked = world.meld_error("Mid")
    assert str(blocked).splitlines()[0] == "Spellbook validation failed. Broken spells: Mid."
    assert world.record_of("Mid").occurrence_count == 1

    world.regate_mid()
    again = world.meld_error("Mid")
    refreshed = world.record_of("Mid")
    assert refreshed.incident_id == first.incident_id
    assert refreshed.occurrence_count == 2
    assert str(again).splitlines()[0].endswith(world.incident_line(refreshed))

    world.root.cleanup_spell(spell_id=world.ids["Spanish"])
    assert world.record_of("Mid").status == "open"

    world.regate_mid()
    built = world.root.meld(spell_id=world.ids["Mid"])

    assert isinstance(built.greeter, English)
    resolved = world.record_of("Mid")
    assert (resolved.status, resolved.resolved_by) == ("resolved", RiskManager.LINEAGE_SETTLED_VALIDATED)
    for name in ("Top", "Side"):
        dependent = world.record_of(name)
        assert (dependent.status, dependent.resolved_by) == ("resolved", IncidentManager.RESOLVED_WITH_ROOT)
    assert [record.status for record in world.root._list_incidents(IncidentStatus.open)] == []


def test_p4_a_dependencys_failed_refresh_opens_its_root_and_names_the_melded_consumer(world: GateWorld) -> None:
    """
    P4: a meld of Top walks its stale dependency Mid, whose refresh fails: the error says Top cannot be melded and
    names Mid's incident; Mid's root lists Top - the melded consumer - and Side among its dependents.
    """
    world.regate()

    error = world.meld_error("Top")

    root = world.record_of("Mid")
    assert str(error).splitlines()[0] == (
        f"Cannot meld 'Top': its dependency 'Mid' (spell_id {world.ids['Mid']}) failed its structural check; "
        + world.incident_line(root)
    )
    assert error.broken_spells[0].spell_name == "Mid"
    assert root.summary == (
        f"'Mid' (spell_id {world.ids['Mid']}) failed its structural check while a meld of 'Top' refreshed it; "
        f"{GateWorld.SUMMARY_TAIL}"
    )
    top = world.record_of("Top")
    assert top.kind == "impacted_by_dependency" and top.root_incident_id == root.incident_id
    assert top.incident_id in root.dependent_incident_ids
    assert world.record_of("Side").incident_id in root.dependent_incident_ids


def test_p4_a_consumer_with_no_open_reason_in_its_book_is_not_named(world: GateWorld) -> None:
    """
    Only Mid's structure and Top's root-level verdict are gated (the reasons a change of each leaves); Side waits for
    nothing. Top's meld refreshes Mid, which fails: Top is named, Side - downstream of Mid but with no open reason in
    its Book - is not, and opens no incident. Spanish's late bind in the world's setup marked what takes Greeter and
    what is built on it (GitHub #531), so Side's verdicts are set valid first.
    """
    resolution_state = world.states.get_conduit_resolution_state(world.root._id)
    resolution_state.set_spell_validity(world.ids["Side"], SpellValidity.valid)
    resolution_state.set_root_validity(world.ids["Side"], SpellValidity.valid)
    mid_state = world.states.get_by_index_id(world.lineage("Mid"))
    mid_state.set_validity(SpellValidity.gated)
    resolution_state.set_root_validity(world.ids["Top"], SpellValidity.gated)

    world.meld_error("Top")

    root = world.record_of("Mid")
    assert [world.record_of("Top").incident_id] == list(root.dependent_incident_ids)
    assert [record for record in world.records() if record.spell_index_id == world.lineage("Side")] == []


def test_a_recording_failure_leaves_todays_error_with_a_note(
        world: GateWorld,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Invariant 9: an IncidentManager that cannot record leaves the meld's error as it was before the patch - no incident
    line - with one note naming the spell and the failure; nothing is opened and the pin stands.
    """
    def _refuse(manager: IncidentManager, **kwargs: object) -> str:
        """Fail every open."""
        raise RuntimeError("incident store unavailable")

    monkeypatch.setattr(IncidentManager, "open_broken_spell_incident", _refuse)
    world.regate()

    error = world.meld_error("Mid")

    assert str(error).splitlines()[0] == "Spellbook validation failed. Broken spells: Mid."
    assert error.__notes__ == [
        f"The incident for 'Mid' (spell_id {world.ids['Mid']}) could not be recorded: RuntimeError: incident store "
        "unavailable",
    ]
    assert [record for record in world.records() if record.spell_index_id == world.lineage("Mid")] == []
    assert world.states.get_by_index_id(world.lineage("Mid")).validity is SpellValidity.invalid


class _CallCounter:
    """
    Counts calls to the producer-side reads and writes a warm meld must never make.

    Contract:
        - `wrap(cls, name)` replaces `cls.name` (through monkeypatch) with a counting pass-through.
        - `calls` maps "<Class>.<name>" to its count.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Args:
            monkeypatch: Pytest's monkeypatch; the wrappers are undone after the test.
        """
        self._monkeypatch = monkeypatch
        self.calls: Dict[str, int] = {}

    def wrap(self, cls: type, name: str) -> None:
        """
        Count every call to `cls.name` and pass it through.

        Args:
            cls: The class.
            name: The method name.
        """
        original: Callable[..., object] = getattr(cls, name)
        key = f"{cls.__name__}.{name}"
        self.calls[key] = 0

        def _counting(*args: object, **kwargs: object) -> object:
            """Count, then call the original."""
            self.calls[key] += 1
            return original(*args, **kwargs)

        self._monkeypatch.setattr(cls, name, _counting)


def test_the_warm_meld_path_makes_no_incident_or_reason_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Invariant 8: with the Book's flag down a warm meld is served from its door and never reaches the gate, so it
    makes no incident, reason or dependents call. (A world with no late bind and nothing broken.)
    """
    book = Spellbook(aetheric_frame="warm-meld", configuration=SpellbookConfiguration("warm-meld").with_defaults())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    book.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many)
    mid_id = book.bind(spell=Mid, existence=Existence.many)
    root = book.conjure(dynamic=True, name="warm-meld-root")
    try:
        root.meld(spell_id=mid_id)
        root.meld(spell_id=mid_id)
        assert book._spellbook_validation_required is False
        counter = _CallCounter(monkeypatch)
        for cls, name in (
                (IncidentManager, "open_broken_spell_incident"),
                (IncidentManager, "on_lineage_settled"),
                (IncidentManager, "list_records"),
                (RiskManager, "lineage_has_open_reason"),
                (SpellSystemStates, "dependents_of"),
                (SpellSystemStates, "owner_spellbook_id"),
        ):
            counter.wrap(cls, name)

        built: List[Mid] = [root.meld(spell_id=mid_id) for _ in range(50)]

        assert all(isinstance(item, Mid) for item in built)
        assert counter.calls == {key: 0 for key in counter.calls}
    finally:
        root.cleanup()
