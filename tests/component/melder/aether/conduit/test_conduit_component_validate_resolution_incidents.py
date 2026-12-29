"""
Component tests: `Conduit.validate_resolution()` records the broken spells its structural run finds, in a real
dynamic frame (producer P7; patch incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section
E; Settled Choice 8; story #372, melder 0.2.8335).

WHY THIS EXISTS. `validate_resolution()` is the check an agent runs after a fix that does not re-gate a broken spell
- disposing one of two competing providers, for one (Settled Choice 11). Since 0.2.8335 it records what its
structural run finds broken: one `spell_broken` incident per broken spell, found by "validate_resolution", pinned to
the lineage's owner Book, naming the dependents that are waiting for a check in their own Book - all of them since
0.2.8367, because the run marks what stands on a broken spell before it raises (GitHub #535) - while it raises the
same error it raised before (no first line is added: Scope 7 gives that to the meld's errors only). When a later run
passes and its verdicts leave the spell with nothing to check, the incident resolves "validated" like any other.

THE WORLD. One dynamic Book, caching off: English provides Greeter ("english"); Mid(greeter: Greeter); Top(mid: Mid);
Side(mid: Mid). All are melded once; a committed bind window then late-binds Spanish under Greeter, which makes Mid's
own structural check fail (AMBIGUOUS_PROVIDER) without re-gating it - only a structural run finds it.
"""
from collections.abc import Iterator
from typing import Dict, List, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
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
    """The second provider, late-bound."""

    def greet(self) -> str:
        """
        Returns:
            str: "hola".
        """
        return "hola"


class Mid:
    """Needs one Greeter."""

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


class ResolutionWorld:
    """
    The Book of these tests, conjured and melded once, with the competing provider late-bound.

    Contract:
        - `ids` maps each class name to its spell id; `lineage(name)` its SpellIndex id.
        - `records_of(name)` reads the root conduit's records of one lineage.
    """

    def __init__(self, frame_name: str) -> None:
        """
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


@pytest.fixture(autouse=True)
def reset_aether_for_validate_resolution_incidents() -> Iterator[None]:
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
def world(request: pytest.FixtureRequest) -> Iterator[ResolutionWorld]:
    """
    The world on a frame named after the test; its root conduit is cleaned after.

    Yields:
        ResolutionWorld: The world.
    """
    built = ResolutionWorld(request.node.name[:40])
    yield built
    built.root.cleanup()


def test_validate_resolution_opens_spell_broken_for_the_spell_its_run_finds_broken(world: ResolutionWorld) -> None:
    """
    The structural run finds Mid broken: `validate_resolution()` raises the same report as before - its first line
    is the report's, no incident line - and Mid's `spell_broken` incident is open, found by "validate_resolution",
    with no change id, the root conduit and the AMBIGUOUS_PROVIDER root cause.
    """
    change_records = world.book._aetheric_frame.dev_ops_manager.change_control_manager
    records_before = change_records.list_change_records()

    with pytest.raises(SpellbookValidationError) as raised:
        world.root.validate_resolution()

    # A check writes no change record (architecture Scope 5).
    assert change_records.list_change_records() == records_before
    assert str(raised.value).splitlines()[0] == "Spellbook validation failed. Broken spells: Mid."
    assert [spell.spell_name for spell in raised.value.broken_spells] == ["Mid"]
    [record] = world.records_of("Mid")
    assert (record.kind, record.status) == ("spell_broken", "open")
    assert (record.found_by, record.change_id) == (IncidentManager.FOUND_BY_VALIDATE_RESOLUTION, None)
    assert record.conduit_ids == (world.root._id,)
    assert record.spellbook_id == world.book._id
    assert record.root_cause_code == "AMBIGUOUS_PROVIDER"
    assert record.summary.startswith(
        f"'Mid' (spell_id {world.ids['Mid']}) is broken: validate_resolution() found it failing its structural check; "
    )


def test_validate_resolution_names_every_dependent_of_the_broken_spell(world: ResolutionWorld) -> None:
    """
    Top and Side stand on Mid, and both wait for a check once the run has found Mid broken: Mid's root names both as
    `impacted_by_dependency` (0.2.8367, GitHub #535; until then only one that something else had marked).
    """
    with pytest.raises(SpellbookValidationError):
        world.root.validate_resolution()

    [root] = world.records_of("Mid")
    [side] = world.records_of("Side")
    [top] = world.records_of("Top")
    assert (side.kind, top.kind) == ("impacted_by_dependency", "impacted_by_dependency")
    assert (side.root_incident_id, top.root_incident_id) == (root.incident_id, root.incident_id)
    assert set(root.dependent_incident_ids) == {side.incident_id, top.incident_id}


def test_a_lesser_conduits_check_records_its_root_conduit(world: ResolutionWorld) -> None:
    """A lesser conduit's `validate_resolution()` runs in its root conduit's scope, which its incident names."""
    lesser = world.root.create_lesser_conduit(name="validate-resolution-lesser")

    with pytest.raises(SpellbookValidationError):
        lesser.validate_resolution()

    [record] = world.records_of("Mid")
    assert record.conduit_ids == (world.root._id,)
    assert record in lesser._list_incidents(None)
    assert lesser._list_incidents(None) == world.root._list_incidents(None)


def test_a_run_that_passes_after_the_fix_resolves_the_incident_validated(world: ResolutionWorld) -> None:
    """
    Disposing the competing provider fixes Mid but does not re-gate it (Settled Choice 11): the incident stays open
    until a `validate_resolution()` that passes, whose verdicts leave Mid with nothing to check - then it resolves
    "validated".
    """
    with pytest.raises(SpellbookValidationError):
        world.root.validate_resolution()
    world.root.cleanup_spell(spell_id=world.ids["Spanish"])
    assert [record.status for record in world.records_of("Mid")] == ["open"]

    world.root.validate_resolution()

    [record] = world.records_of("Mid")
    assert (record.status, record.resolved_by) == ("resolved", "validated")
