"""
Component: a change of a version beside running melds, ending borrowers and constructors (wave 2 of #497; #473, #479
and #481, 0.2.8357).

A notch closes the creation gates of its own conduit and of every linked one, waits until the melds inside have left,
makes the switch, and opens the gates again. Until 0.2.8356:

- A borrower that ended in between made the notch fail, or kept the gates of the others closed for good (#479).
- A meld in a spell space never told the gate that it was there, and failed beside a notch (#481).
- A constructor that asked for a notch waited 30 seconds for its own meld. One that only melded beside another
  thread's notch stood still with it, just as long (#473).

Each test forces the order: one side is held until the other one has got to the point in question.
"""
import threading
import time
from typing import Any, Callable, ClassVar, Dict, Iterator, List, Optional, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.strategies.notch_transaction_strategy import (
    NotchTransactionStrategy,
)
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.meld import Meld
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.synchronization.creation_gate import CreationGate
from melder.utilities.synchronization.creation_gate_controller import CreationGateController
from tests._threads_beside_changes_support import Threads, TwoVersions, make_class, new_book, reset_aether, wait_until

@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


# --- #479: a borrower's root ends during a notch ----------------------------------------------------------------------

@pytest.mark.parametrize("moment", ["start", "end"])
def test_a_notch_works_and_every_other_gate_opens_when_a_borrower_ends_meanwhile(
        moment: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The borrower ends right after the notch has read which gates there are: when it closes them, or opens them."""
    world = TwoVersions(f"ends-at-the-{moment}")
    borrowers = [world.borrower(f"borrower-{number}") for number in range(3)]
    # The one whose gate comes first, so that the others would be the ones that stay closed.
    ending = min(borrowers, key=lambda borrower: borrower.id)
    ending_id = ending.id
    read = CreationGateController.get_conduit_lineage_gates
    armed: List[bool] = []

    def _read_and_end(self: CreationGateController, root_conduit_id: str) -> Dict[str, CreationGate]:
        """Read the gates as always, and then let the borrower end, once, on another thread."""
        gates = read(self, root_conduit_id)
        if root_conduit_id == ending_id and armed and gates:
            armed.clear()
            ends = threading.Thread(target=ending.cleanup, daemon=True)
            ends.start()
            ends.join(10)
            assert not ends.is_alive()
        return gates

    switch = Spellbook._notch_spell

    def _switch(self: Spellbook, **values: Any) -> Any:
        """Make the switch, and from here on the next read is the one that opens the gates."""
        result = switch(self, **values)
        if moment == "end":
            armed.append(True)
        return result

    close_the_gates = NotchTransactionStrategy.on_start

    def _start(**values: Any) -> None:
        """Close the gates, and let the next read be the one for that."""
        if moment == "start":
            armed.append(True)
        close_the_gates(**values)

    monkeypatch.setattr(CreationGateController, "get_conduit_lineage_gates", _read_and_end)
    monkeypatch.setattr(Spellbook, "_notch_spell", _switch)
    monkeypatch.setattr(NotchTransactionStrategy, "on_start", staticmethod(_start))

    world.notch()

    assert ending.cleaned, "the borrower has to have ended during the notch, or this shows nothing"
    others = [world.root, *(borrower for borrower in borrowers if borrower is not ending)]
    assert [conduit._creation_gate.enabled for conduit in others] == [True, True, True]
    assert [conduit.meld("Dep").version for conduit in others] == [2, 2, 2]


# --- #481: a meld in a spell space beside a notch ---------------------------------------------------------------------

@pytest.mark.parametrize("asks", ["by name", "by index id"])
def test_a_meld_in_a_spell_space_and_a_notch_beside_it_both_work(asks: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The notch comes while the space's meld checks its spell. It waits for the meld."""
    world = TwoVersions("space-beside-a-notch", existence="many")
    world.notch(validate=False)  # so that the next meld owes the check
    checking, go_on = threading.Event(), threading.Event()
    check = Meld._ensure_resolution_resolvable

    def _held_check(self: Meld, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> Any:
        """Hold the first check until the test lets it go on."""
        if not checking.is_set():
            checking.set()
            assert go_on.wait(10)
        return check(self, spell, override_map)

    monkeypatch.setattr(Meld, "_ensure_resolution_resolvable", _held_check)
    melded: List[int] = []

    def _meld() -> None:
        """Meld once in a space."""
        with world.root.enter_spellspace() as space:
            made = space.meld("Dep") if asks == "by name" else space.meld(spell_index_id=world.index.id)
            melded.append(made.version)

    with Threads() as threads:
        threads.start(_meld, "meld")
        assert checking.wait(10)
        notch = threads.start(
            lambda: world.root.notch_spell(spell_index=world.index, spell_id=world.first), "notch"
        )
        wait_until(lambda: not world.root._creation_gate.enabled, "the notch closes the gates")
        notch.join(0.05)
        assert notch.is_alive(), "the notch has to wait for the meld in the space"
        go_on.set()

    assert melded == [2]
    with world.root.enter_spellspace() as space:
        assert space.meld("Dep").version == 1
    world.notch()
    assert world.root.meld("Dep").version == 2, "both versions still work"


def test_a_meld_in_a_spell_space_waits_until_the_notch_is_through() -> None:
    """While a change holds the gates closed, a meld in a space waits, as one through the conduit does."""
    world = TwoVersions("space-waits")
    world.root._creation_gate.close()
    melded: List[int] = []

    def _meld() -> None:
        """Meld once in a space."""
        with world.root.enter_spellspace() as space:
            melded.append(space.meld("Dep").version)

    with Threads() as threads:
        meld = threads.start(_meld)
        meld.join(0.1)
        assert melded == []
        world.root._creation_gate.open()

    assert melded == [1]
    assert not world.root._creation_gate.has_active_tickets()


@pytest.mark.parametrize("asks", ["by id", "by id with an override", "by name", "by class", "by index id"])
def test_every_way_to_meld_in_a_dynamic_space_holds_a_ticket_and_gives_it_back(asks: str) -> None:
    """While the constructor runs, a notch would wait for it, whichever way the space was asked."""
    world = TwoVersions("every-way")
    gate = world.root._creation_gate

    class Counted:
        """Notes whether its meld is inside the gate."""

        def __init__(self, number: int = 1) -> None:
            """
            Look at the gate.

            Args:
                number: Something to override.
            """
            self.number = number
            self.inside = gate.has_active_tickets()

    spell_id = world.root.bind(spell=Counted, existence="many")
    index_id = world.root.get_spell_by_spell_id(spell_id).spell_index.id
    with world.root.enter_spellspace() as space:
        made = {
            "by id": lambda: space.meld(spell_id=spell_id),
            "by id with an override": lambda: space.meld(spell_id=spell_id, override={"number": 2}),
            "by name": lambda: space.meld("Counted"),
            "by class": lambda: space.meld(spell=Counted),
            "by index id": lambda: space.meld(spell_index_id=index_id),
        }[asks]()

    assert made.inside is True
    assert made.number == (2 if "override" in asks else 1)
    assert not gate.has_active_tickets()


def test_a_failed_meld_in_a_spell_space_leaves_no_ticket_behind() -> None:
    """A ticket that stays would make every later notch wait 30 seconds and fail."""
    world = TwoVersions("space-fails")
    with world.root.enter_spellspace() as space:
        with pytest.raises(KeyError):
            space.meld("Unknown")
        with pytest.raises(KeyError):
            space.meld(spell_index_id="unknown")

    assert not world.root._creation_gate.has_active_tickets()
    world.notch()


# --- #473: a constructor that melds, or makes a change ----------------------------------------------------------------

class _Entry:
    """
    A class whose constructor runs a test's step in the middle of its own meld.

    Contract:
        - `inside` is set once a constructor runs, and `step` is what it does then.
        - `REFUSED` is what a change says that would have to wait for this meld.
    """

    REFUSED: ClassVar[str] = "can't be made from inside a meld"
    inside: threading.Event = threading.Event()
    step: Callable[[], object] = staticmethod(lambda: None)

    def __init__(self) -> None:
        """Say that the constructor runs, and do the step."""
        type(self).inside.set()
        self.result = type(self).step()


def _entry(step: Callable[[], object]) -> type:
    """
    Make a class whose constructor does `step`.

    Args:
        step: What it does.

    Returns:
        type: The class, with an event of its own.
    """
    return type("Entry", (_Entry,), {"__module__": __name__, "inside": threading.Event(), "step": staticmethod(step)})


def _in_a_space(conduit: Conduit) -> object:
    """
    Meld `Entry` in a new space of a conduit.

    Args:
        conduit: The conduit.

    Returns:
        object: What was melded.
    """
    with conduit.enter_spellspace() as space:
        return space.meld("Entry")


@pytest.mark.parametrize("way", [
    "the same conduit", "a scope, then its root", "a root, then its scope", "a borrower, then its lender",
    "a space, then its conduit", "a conduit, then a space",
])
def test_a_constructor_that_melds_goes_on_while_another_threads_notch_waits_for_it(way: str) -> None:
    """The constructor's meld gets in, the outer meld ends, and the notch goes through. Before, all three hung."""
    world = TwoVersions("constructor-melds")
    root, scope = world.root, world.root.create_lesser_conduit(name="scope")
    borrower = world.borrower("borrower")

    def _other_in_a_space() -> object:
        """Meld `Other` in a new space of the root."""
        with root.enter_spellspace() as space:
            return space.meld("Other")

    outer, inner = {
        "the same conduit": (lambda: root.meld("Entry"), lambda: root.meld("Other")),
        "a scope, then its root": (lambda: scope.meld("Entry"), lambda: root.meld("Other")),
        "a root, then its scope": (lambda: root.meld("Entry"), lambda: scope.meld("Other")),
        "a borrower, then its lender": (lambda: borrower.meld("Entry"), lambda: root.meld("Other")),
        "a space, then its conduit": (lambda: _in_a_space(root), lambda: root.meld("Other")),
        "a conduit, then a space": (lambda: root.meld("Entry"), _other_in_a_space),
    }[way]

    def _meld_beside_the_notch() -> object:
        """Meld once more, as soon as the notch has closed the gates."""
        wait_until(
            lambda: not all(conduit._creation_gate.enabled for conduit in (root, scope, borrower)),
            "the notch closes the gates",
        )
        time.sleep(0.05)  # the others follow the first one at once
        return inner()

    entry = _entry(_meld_beside_the_notch)
    (borrower if way == "a borrower, then its lender" else root).bind(spell=entry, existence="many")
    made: List[Any] = []
    with Threads() as threads:
        threads.start(lambda: made.append(outer()), "meld")
        assert entry.inside.wait(10)
        threads.start(world.notch, "notch")

    assert type(made[0].result).__name__ == "Other"
    assert [conduit.meld("Dep").version for conduit in (root, scope, borrower)] == [2, 2, 2]


def test_a_thread_that_is_not_inside_still_waits_for_the_notch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the thread inside gets in again. Another one waits until the notch has switched, and gets version 2."""
    world = TwoVersions("others-wait")
    entry = _entry(lambda: wait_until(lambda: not world.root._creation_gate.enabled, "the notch closes the gate"))
    world.root.bind(spell=entry, existence="many")
    switch = Spellbook._notch_spell
    order: List[str] = []

    def _slow_switch(self: Spellbook, **values: Any) -> Any:
        """Give the waiting meld time to get in, if it could."""
        time.sleep(0.1)
        order.append("switched")
        return switch(self, **values)

    monkeypatch.setattr(Spellbook, "_notch_spell", _slow_switch)

    def _meld_from_outside() -> None:
        """Come to the gate once it's closed."""
        wait_until(lambda: not world.root._creation_gate.enabled, "the notch closes the gate")
        order.append(f"melded version {world.root.meld('Dep').version}")

    with Threads() as threads:
        threads.start(lambda: world.root.meld("Entry"), "inside")
        assert entry.inside.wait(10)
        threads.start(_meld_from_outside, "outside")
        threads.start(world.notch, "notch")

    assert order == ["switched", "melded version 2"]


def _notch(world: TwoVersions) -> Tuple[Conduit, Callable[[], object]]:
    """Return the root, and a notch of its spell."""
    return world.root, world.notch


def _upgrade(world: TwoVersions) -> Tuple[Conduit, Callable[[], object]]:
    """Return a scope of the root, and its upgrade."""
    scope = world.root.create_lesser_conduit(name="scope")
    return scope, lambda: scope.upgrade_to_normal(name="upgraded")


def _unelect(world: TwoVersions) -> Tuple[Conduit, Callable[[], object]]:
    """Return the root, and the end of its term as the leader of a cluster."""
    cloud = world.root._aetheric_frame._conduit_cloud
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(world.root, "team")
    cluster = cloud.get_cluster("team")
    cluster.elect_leader(world.root.id)
    return world.root, cluster.unelect_leader


@pytest.mark.parametrize("change", [_notch, _upgrade, _unelect])
def test_a_change_that_would_wait_for_its_own_meld_is_refused_at_once(
        change: Callable[[TwoVersions], Tuple[Conduit, Callable[[], object]]],
) -> None:
    """The error says why, nothing stays closed or claimed, and the same change works once the meld is over."""
    world = TwoVersions("refused")
    conduit, make_the_change = change(world)
    refusals: List[str] = []
    seconds: List[float] = []

    def _try() -> None:
        """Ask for the change from inside the constructor."""
        started = time.monotonic()
        with pytest.raises(RuntimeError) as refusal:
            make_the_change()
        seconds.append(time.monotonic() - started)
        refusals.append(str(refusal.value))

    world.root.bind(spell=_entry(_try), existence="many")
    conduit.meld("Entry")

    assert len(refusals) == 1 and _Entry.REFUSED in refusals[0]
    assert seconds[0] < 5, "until 0.2.8356 this took 30 seconds"
    assert world.root._creation_gate.enabled
    make_the_change()


def test_a_constructor_that_notches_beside_another_threads_notch_is_refused_at_once() -> None:
    """The other notch holds the claims and waits for this meld, so waiting for those claims would be a circle."""
    world = TwoVersions("both-notch")

    def _notch_too() -> str:
        """Ask for the notch once the other thread's notch waits."""
        wait_until(lambda: not world.root._creation_gate.enabled, "the other notch closes the gate")
        with pytest.raises(RuntimeError, match=_Entry.REFUSED):
            world.notch()
        return "refused"

    entry = _entry(_notch_too)
    world.root.bind(spell=entry, existence="many")
    made: List[Any] = []
    with Threads() as threads:
        threads.start(lambda: made.append(world.root.meld("Entry")), "meld")
        assert entry.inside.wait(10)
        threads.start(world.notch, "notch")

    assert made[0].result == "refused"
    assert world.root.meld("Dep").version == 2


def test_the_changes_that_wait_for_no_meld_still_work_in_a_constructor() -> None:
    """A late bind, a new version, a cleanup and a link go on as before."""
    world = TwoVersions("still-works")
    peer = new_book(world.frame).conjure(dynamic=True, name="peer")
    gone = world.root.bind(spell=make_class("Gone"), existence="unique")

    def _change_things() -> None:
        """Make four changes from inside the constructor."""
        world.root.bind(spell=make_class("Late"), existence="unique")
        world.root.bind_inactive(spell=make_class("Dep", version=3), spell_index=world.index, existence="unique")
        world.root.cleanup_spell(spell_id=gone)
        world.root.link(peer)

    world.root.bind(spell=_entry(_change_things), existence="many")
    world.root.meld("Entry")

    assert type(world.root.meld("Late")).__name__ == "Late"
    with pytest.raises(KeyError):
        world.root.meld("Gone")


def test_a_batch_of_owed_checks_waits_at_the_gate_before_each_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each check of `_validate_pending` has a ticket of its own. So a notch that waits comes between two of them."""
    world = TwoVersions("owed-checks")
    other = world.root.bind(spell=make_class("Second", version=1), existence="unique")
    other_index = world.root.get_spell_by_spell_id(other).spell_index
    other_two = world.root.bind_inactive(
        spell=make_class("Second", version=2), spell_index=other_index, existence="unique"
    )
    world.root.notch_spell(spell_index=world.index, spell_id=world.second, validate=False)
    world.root.notch_spell(spell_index=other_index, spell_id=other_two, validate=False)
    full_pass, switch = Meld._run_full_target_pass, Spellbook._notch_spell
    first_check = threading.Event()
    order: List[str] = []

    def _check(self: Meld, spell: Spell) -> Any:
        """Hold the first check until the notch waits for it, and note each one."""
        if not first_check.is_set():
            first_check.set()
            wait_until(lambda: not world.root._creation_gate.enabled, "the notch closes the gate")
        order.append("check")
        return full_pass(self, spell)

    def _switch(self: Spellbook, **values: Any) -> Any:
        """Give the second check time to get in, if it could, and note the switch."""
        time.sleep(0.1)
        order.append("switch")
        return switch(self, **values)

    monkeypatch.setattr(Meld, "_run_full_target_pass", _check)
    monkeypatch.setattr(Spellbook, "_notch_spell", _switch)
    with Threads() as threads:
        threads.start(lambda: world.root._validate_pending(None), "checks")
        assert first_check.wait(10)
        threads.start(
            lambda: world.root.notch_spell(spell_index=world.index, spell_id=world.first, validate=False), "notch"
        )

    assert order == ["check", "switch", "check"]
