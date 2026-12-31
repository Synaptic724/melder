"""
Component tests: `Conduit._validate_pending(spell_ids)` in a real dynamic frame (patch
incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section B; architecture Scope 4 and
Settled Choice 13; story #372, melder 0.2.8335). Until ticket #380 (patch devops_room_commands_2026_12_17, melder
0.2.8338) it was the public `Conduit.validate_pending(*, spell_ids=None)`; it is now the check behind the
`devops_validate_pending` command of the Nexus capability and codegen rooms.

WHY THIS EXISTS. A notch or a late bind makes a version active that still owes its full check (every phase, as a meld
runs them), recorded as a `validation_required` incident that holds its Book's flag up. The version's next direct meld
runs that check; `_validate_pending` runs the owed checks of a whole batch in one call - 7 to 10 notches, a group
notch - through the conduit's own Meld: the gate, the deferred lane, and the full target pass whatever the verdicts
read, which also clears the one case a direct meld cannot (a version with no Phase-5 root blueprint of its own whose
spell-level verdict a consumer's pass already stamped valid). A passing check settles its lineage and the incident
resolves "validated"; a failing one converts it into `spell_broken` in place, keeping its change id, and the call
raises one error after checking the rest. It is a check: it writes no change record, and like a meld it waits out a
notch's frozen gate.

THE WORLD. One dynamic Book, caching off: English provides Greeter ("english"); Mid(greeter: Greeter); Top(mid: Mid);
Solo and Lone (no dependencies); a Cfg instance, an existing object bound bare, and Service(cfg: Cfg). Everything is
conjured and melded once. In the first group of tests the producers are simulated, so the batch can be checked without
the Book's notch and late-bind producers (another part of this change): a lineage is re-gated the way a change leaves
it - the registry's marking walk, a structural `gated`, or the root-level `gated` a notch writes - and its
`validation_required` incident is opened through the frame's IncidentManager as the producer opens it. The last test
drives real notches end to end and needs those producers.
"""
import threading
from collections.abc import Iterator
from typing import Callable, ClassVar, Dict, List, Optional, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import (
    SpellStateChangeReason,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Greeter(Protocol):
    """The contract the Greeter providers are bound under."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The Greeter bound before conjure."""

    def greet(self) -> str:
        """
        Returns:
            str: "hello".
        """
        return "hello"


class Spanish:
    """A second Greeter: late-bound it competes with English; bound inactive it is a version of English's index."""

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


class Solo:
    """No dependencies."""


class Lone:
    """No dependencies."""


class Cfg:
    """The existing object's class, bound bare as an instance."""

    def value(self) -> str:
        """
        Returns:
            str: "cfg".
        """
        return "cfg"


class Service:
    """A consumer of the existing object."""

    def __init__(self, cfg: Cfg) -> None:
        """
        Args:
            cfg: The existing object.
        """
        self.cfg = cfg


class PendingWorld:
    """
    The Book of these tests, conjured and melded once.

    Contract:
        - `ids` maps a class name to its spell id; `lineage(name)` gives its SpellIndex id.
        - `owe(name, change_id)` opens the named lineage's `validation_required` incident, as a notch's producer does.
        - `record_of(name)` returns the root conduit's one record of the lineage.
    """

    JOIN_TIMEOUT_SECONDS: ClassVar[float] = 30.0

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
            "Solo": book.bind(spell=Solo, existence=Existence.many),
            "Lone": book.bind(spell=Lone, existence=Existence.many),
            "Cfg": book.bind(spell=Cfg(), existence=Existence.unique),
            "Service": book.bind(spell=Service, existence=Existence.many),
        }
        self.root: Conduit = book.conjure(dynamic=True, name=f"{frame_name}-root")
        for name in ("Mid", "Top", "Solo", "Lone", "Service"):
            self.root.meld(spell_id=self.ids[name])
        self.states = book._spell_system_states
        dev_ops_manager = book._aetheric_frame.dev_ops_manager
        self.incidents: IncidentManager = dev_ops_manager.incident_manager
        self.change_records = dev_ops_manager.change_control_manager

    def lineage(self, name: str) -> str:
        """
        Returns:
            str: The SpellIndex id of the named spell's active version.
        """
        return self.book.find_spell_by_spell_id(self.ids[name]).spell_index.id

    def gate_structure(self, name: str) -> None:
        """Gate the named lineage's structure, as a notch of it leaves it."""
        self.states.get_by_index_id(self.lineage(name)).set_validity(SpellValidity.gated)

    def owe(self, name: str, change_id: str) -> str:
        """
        Open the named lineage's `validation_required` incident, as the notch's producer does.

        Returns:
            str: The incident id.
        """
        return self.incidents.open_validation_required_incident(
            spellbook_id=self.book._id, spell_index_id=self.lineage(name), spell_id=self.ids[name], spell_name=name,
            summary=f"{name} owes its full check", change_id=change_id, conduit_ids=(self.root._id,),
        )

    def record_of(self, name: str) -> IncidentRecord:
        """
        Returns:
            IncidentRecord: The root conduit's one record of the named lineage.
        """
        [record] = [
            record for record in self.root._list_incidents(None) if record.spell_index_id == self.lineage(name)
        ]
        return record


@pytest.fixture(autouse=True)
def reset_aether_for_validate_pending() -> Iterator[None]:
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
def world(request: pytest.FixtureRequest) -> Iterator[PendingWorld]:
    """
    The world on a frame named after the test; its root conduit is cleaned after.

    Yields:
        PendingWorld: The world.
    """
    built = PendingWorld(request.node.name[:40])
    yield built
    built.root.cleanup()


def test_a_batch_is_checked_in_one_call_and_its_incidents_resolve_validated(world: PendingWorld) -> None:
    """
    Four versions owe their full check - Solo and Lone gated, Mid and Top re-gated by the marking walk from English's
    lineage. One `_validate_pending(None)` checks them in list order and returns their ids; each incident resolves
    "validated"; with nothing else holding it the Book's flag drops; no change record is written.
    """
    world.states.mark_dependents_for_revalidation({world.lineage("English")})
    for name in ("Solo", "Lone"):
        world.gate_structure(name)
    for name in ("Solo", "Mid", "Lone", "Top"):
        world.owe(name, f"tx-{name.lower()}")
    assert world.book._spellbook_validation_required is True
    records_before = world.change_records.list_change_records()

    passed = world.root._validate_pending(None)

    assert passed == tuple(world.ids[name] for name in ("Solo", "Mid", "Lone", "Top"))
    for name in ("Solo", "Mid", "Lone", "Top"):
        record = world.record_of(name)
        assert (record.status, record.resolved_by) == ("resolved", RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert world.book._spellbook_validation_required is False
    assert world.change_records.list_change_records() == records_before


def test_a_broken_version_converts_and_one_error_is_raised_after_the_rest_are_checked(world: PendingWorld) -> None:
    """
    A late bind gives Mid a competing provider, so its full check fails. In a batch of Solo, Mid and Lone, Solo and
    Lone pass and resolve; Mid's incident converts into `spell_broken` in place - same id, its change id kept, found
    by "meld" - and the call raises one error naming Mid, with Mid's own error as its note.
    """
    with world.book.transaction("bind"):
        world.book.bind(spell=Spanish, spellframe=Greeter, binding_name="spanish", existence=Existence.many)
    # Settle whatever the late bind itself left owed, so the batch below is exactly the three.
    world.root._validate_pending(None)
    world.states.mark_dependents_for_revalidation({world.lineage("English")})
    for name in ("Solo", "Lone"):
        world.gate_structure(name)
    owed = {name: world.owe(name, f"tx-{name.lower()}") for name in ("Solo", "Mid", "Lone")}

    with pytest.raises(SpellbookValidationError) as raised:
        world.root._validate_pending(None)

    assert [spell.spell_name for spell in raised.value.broken_spells] == ["Mid"]
    assert str(raised.value).splitlines()[0] == (
        "devops_validate_pending: 1 of 3 pending spells failed their full check; each failure's own error is a note "
        "below, and devops_list_incidents shows what melder recorded for it."
    )
    [note] = raised.value.__notes__
    mid = world.record_of("Mid")
    assert note.splitlines()[0].endswith(
        f"incident {mid.incident_id} is open for it on Spellbook {world.book._id} "
        "(devops_list_incidents in a Nexus capability or codegen room)."
    )
    assert (mid.incident_id, mid.kind, mid.status) == (owed["Mid"], "spell_broken", "open")
    assert (mid.change_id, mid.found_by) == ("tx-mid", IncidentManager.FOUND_BY_MELD)
    assert mid.root_cause_code == "AMBIGUOUS_PROVIDER"
    for name in ("Solo", "Lone"):
        assert world.record_of(name).status == "resolved"


def test_spell_ids_narrow_the_batch(world: PendingWorld) -> None:
    """
    Only the lineages of the given ids are checked: Lone's id checks Lone; an id with nothing pending (Top's) and an
    unknown id are neither checked nor returned; Solo's incident stays open.
    """
    for name in ("Solo", "Lone"):
        world.gate_structure(name)
        world.owe(name, f"tx-{name.lower()}")

    passed = world.root._validate_pending([world.ids["Lone"], world.ids["Top"], "0" * 64])

    assert passed == (world.ids["Lone"],)
    assert world.record_of("Lone").status == "resolved"
    assert world.record_of("Solo").status == "open"


def test_the_full_pass_clears_the_case_a_direct_meld_leaves_open(world: PendingWorld) -> None:
    """
    The known limit (component_patch_meld_resolution_runtime.md): Cfg, an existing object, has no Phase-5 root
    blueprint of its own and Service's pass stamped its spell-level verdict valid. A notch gates its root-level verdict
    (simulated here as `_apply_notch` writes it); its direct meld reads the valid spell-level verdict and runs no pass,
    so the root-level reason stays open and so does the incident. `_validate_pending` runs the full target pass
    whatever the verdicts read: the root-level verdict is published and the incident resolves.
    """
    resolution_state = world.states.get_conduit_resolution_state(world.root._id)
    resolution_state.set_root_validity(world.ids["Cfg"], SpellValidity.gated)
    world.owe("Cfg", "tx-cfg")

    built = world.root.meld(spell_id=world.ids["Cfg"])

    assert built.value() == "cfg"
    assert world.record_of("Cfg").status == "open"

    assert world.root._validate_pending(None) == (world.ids["Cfg"],)
    record = world.record_of("Cfg")
    assert (record.status, record.resolved_by) == ("resolved", RiskManager.LINEAGE_SETTLED_VALIDATED)


class _BlockedNotch:
    """
    Holds a notch inside its window: the Book's switch is replaced by one that waits for `release`.

    Contract:
        - `entered` is set once the notch is inside its window (its gates frozen).
        - `seam()` is the replacement for `Spellbook._notch_spell`: it returns no check error and switches nothing.
    """

    def __init__(self) -> None:
        """Create the two events."""
        self.entered = threading.Event()
        self.release = threading.Event()

    def seam(self) -> Callable[..., Optional[SpellbookValidationError]]:
        """
        Build the replacement method (a plain function, so the Book binds it as its own method).

        Returns:
            Callable[..., Optional[SpellbookValidationError]]: The replacement.
        """
        def _held_notch(book: Spellbook, **kwargs: object) -> Optional[SpellbookValidationError]:
            """Signal that the window is held, then wait for the release; no check error."""
            self.entered.set()
            self.release.wait(PendingWorld.JOIN_TIMEOUT_SECONDS)
            return None

        return _held_notch


def test_a_notch_in_its_window_holds_validate_pending_until_it_ends(
        world: PendingWorld,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    The checks take a creation-gate ticket as a meld does: while a notch holds its window - the root's gate frozen -
    `_validate_pending` on another thread waits and checks nothing; once the notch ends it runs and returns.
    """
    world.gate_structure("Solo")
    world.owe("Solo", "tx-solo")
    english_index = world.book.find_spell_by_spell_id(world.ids["English"]).spell_index
    spanish_id = world.root.bind_inactive(
        spell=Spanish, spell_index=english_index, spellframe=Greeter, binding_name="english",
        existence=Existence.many,
    )
    blocked = _BlockedNotch()
    monkeypatch.setattr(Spellbook, "_notch_spell", blocked.seam())
    outcome: List[Tuple[str, object]] = []

    def _notch() -> None:
        """The notch, held in its window."""
        world.root.notch_spell(spell_index=english_index, spell_id=spanish_id)

    def _validate() -> None:
        """The batch check, on its own thread."""
        outcome.append(("returned", world.root._validate_pending(None)))

    notch = threading.Thread(target=_notch, name="held-notch", daemon=True)
    check = threading.Thread(target=_validate, name="validate-pending", daemon=True)
    notch.start()
    assert blocked.entered.wait(PendingWorld.JOIN_TIMEOUT_SECONDS), "the notch never entered its window"
    check.start()
    check.join(0.5)
    held = check.is_alive()
    status_while_held = world.record_of("Solo").status
    blocked.release.set()
    notch.join(PendingWorld.JOIN_TIMEOUT_SECONDS)
    check.join(PendingWorld.JOIN_TIMEOUT_SECONDS)

    assert held, f"_validate_pending finished inside the notch's window: {outcome}"
    assert status_while_held == "open"
    assert not notch.is_alive() and not check.is_alive()
    assert outcome == [("returned", (world.ids["Solo"],))]
    assert world.record_of("Solo").status == "resolved"


def test_real_notches_leave_owed_checks_that_one_call_settles(world: PendingWorld) -> None:
    """
    End to end with the Book's notch producer (needs that part of the change): two notches with `validate=False` -
    English's index to Spanish, and back - each leave the lineage's `validation_required` incident with the NOTCH
    change id (the latest wins); one `_validate_pending(None)` checks the version and the incident resolves "validated".
    """
    english_index = world.book.find_spell_by_spell_id(world.ids["English"]).spell_index
    spanish_id = world.root.bind_inactive(
        spell=Spanish, spell_index=english_index, spellframe=Greeter, binding_name="english",
        existence=Existence.many,
    )
    world.root.notch_spell(spell_index=english_index, spell_id=spanish_id, validate=False)
    first = world.record_of("English")
    world.root.notch_spell(spell_index=english_index, spell_id=world.ids["English"], validate=False)
    second = world.record_of("English")

    assert first.kind == second.kind == "validation_required"
    assert second.incident_id == first.incident_id and second.change_id != first.change_id
    notch_records = [record for record in world.change_records.list_change_records() if record.change_type == "notch"]
    assert [record.change_id for record in notch_records][-1] == second.change_id
    # The notch's metadata carries its `change_reason`; its record keeps it as `why`.
    assert notch_records[-1].why == SpellStateChangeReason.selected_different_spell.value

    assert world.root._validate_pending(None) == (world.ids["English"],)
    assert world.record_of("English").status == "resolved"
