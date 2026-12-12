"""
Component: a root's teardown closes the creation gates it owns, gives the melds already inside up to one second to
finish, and releases its indexes' gates (C10 of GitHub #209; the owner's decisions of 2026-12-12; 0.2.8331).

Until 0.2.8331 a root's teardown cleaned its own conduit gate at once, with melds still inside, and left every gate
its Book's indexes had registered with the frame's CreationGateController until the frame itself was torn down: a
dynamic frame whose roots came and went kept one live gate per index of every torn-down root (measured on 0.2.8330
by artifacts/correctness_defects_20261017/probes/probe_c10_index_gates_after_root_teardown.py). Now the teardown
first closes terminally its own gate, its lessers' and its Book's index gates - a meld arriving afterwards is refused
- then waits up to one second for the melds already inside, and the Book's teardown unregisters and cleans each
index's gate, as a single lineage end does.

The worlds are dynamic frames with caching off. `SlowGreeter` holds a meld inside the gates: its constructor signals
`entered` and waits for `release`, both supplied by the meld's override.
"""
import threading
import time
from typing import Callable, Iterator, List, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.synchronization.creation_gate_controller import CreationGateController


class Greeter(Protocol):
    """The contract the greeting versions implement."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """A version bound active."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """A version staged beside English."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class Alpha:
    """A spell with no dependencies."""


class Beta:
    """A spell with no dependencies."""


class Gamma:
    """A spell that depends on Alpha."""

    def __init__(self, alpha: Alpha) -> None:
        """
        Keep the Alpha it was built with.

        Args:
            alpha: The Alpha the Book resolves.
        """
        self.alpha = alpha


class Speaker:
    """A borrower Book's consumer of the lender's index."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The version the borrower's contracted copy of the index makes active.
        """
        self.greeter = greeter


class SlowGreeter:
    """A spell whose constructor holds its meld inside the gates until the test releases it."""

    def __init__(self, entered: threading.Event, release: threading.Event) -> None:
        """
        Signal that the meld is inside, then wait to be released.

        Args:
            entered: Set as soon as the constructor runs.
            release: Waited on, at most ten seconds, before the constructor returns.
        """
        entered.set()
        release.wait(timeout=10.0)


def _reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


def _book(frame: str, *, configure_frame: bool) -> Spellbook:
    """
    A Book in `frame`; the first Book of a frame sets it dynamic with caching off.

    Args:
        frame: The frame the Book lives in.
        configure_frame: Whether this Book sets the frame's posture.

    Returns:
        Spellbook: A new Book.
    """
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    if configure_frame:
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
    return book


def _controller(frame: str) -> CreationGateController:
    """
    The frame's CreationGateController (an internal read: the registry the gates live in).

    Args:
        frame: The frame's name.

    Returns:
        CreationGateController: The frame's controller, which outlives every root of the frame.
    """
    return Aether().get_frame(frame).dev_ops_manager._creation_gate_controller


def _in_thread(action: Callable[[], object]) -> Tuple[threading.Thread, List[object]]:
    """
    Start `action` on a thread; its result, or the exception it raised, lands in the returned list.

    Args:
        action: The call to run.

    Returns:
        Tuple[threading.Thread, List[object]]: The started thread and the list its outcome is appended to.
    """
    outcome: List[object] = []

    def _run() -> None:
        try:
            outcome.append(action())
        except Exception as error:  # the test inspects whatever the call raised
            outcome.append(error)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return thread, outcome


def test_a_root_teardown_releases_the_gates_of_its_indexes() -> None:
    """
    Regression (C10 of #209): a torn-down root left one live gate per index registered with the frame's controller.

    Contract:
        - After the root's teardown the controller holds no gate under any index the Book had, and each of those
          gates is cleaned.
    """
    frame = "teardown_releases_index_gates"
    book = _book(frame, configure_frame=True)
    spell_ids = [book.bind(spell=cls, existence=Existence.many, permissions="create") for cls in (Alpha, Beta, Gamma)]
    root = book.conjure(dynamic=True, name="root")
    for spell_id in spell_ids:
        root.meld(spell_id=spell_id)
    controller = _controller(frame)
    index_ids = [book.find_spell_by_spell_id(spell_id).spell_index.id for spell_id in spell_ids]
    gates = [controller.get_spell_index_gate(index_id) for index_id in index_ids]
    assert all(gate is not None for gate in gates)

    root.cleanup()

    assert [controller.get_spell_index_gate(index_id) for index_id in index_ids] == [None, None, None]
    assert all(gate is not None and gate.cleaned for gate in gates)


def test_a_root_teardown_releases_the_gate_of_an_index_only_parked_versions_hold() -> None:
    """
    Regression (C10 of #209): an index only a parked version holds - one `remove_from_spell_index` minted - keeps a
    gate too, and the Book's teardown ends that index as well.

    Contract:
        - The split re-points French to its minted index's gate; after the root's teardown the controller holds
          no gate for the minted index or the original one, and the minted index's gate is cleaned.
    """
    frame = "teardown_releases_parked_index_gate"
    book = _book(frame, configure_frame=True)
    english_id = book.bind(
        spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
    )
    root = book.conjure(dynamic=True, name="root")
    index = book.find_spell_by_spell_id(english_id).spell_index
    french_id = root.bind_inactive(
        spell=French, spell_index=index, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
        permissions="create",
    )
    root.meld(spell_id=english_id)
    root.remove_from_spell_index(spell_id=french_id, source_index=index)
    minted = book.find_spell_by_spell_id(french_id).spell_index
    controller = _controller(frame)
    minted_gate = controller.get_spell_index_gate(minted.id)
    assert minted is not index
    assert minted_gate is not None

    root.cleanup()

    assert controller.get_spell_index_gate(minted.id) is None
    assert controller.get_spell_index_gate(index.id) is None
    assert minted_gate.cleaned


def test_a_root_teardown_leaves_the_gates_of_a_lender_it_borrows_from() -> None:
    """
    A borrower's teardown closes and releases only its own Book's gates, never a lender's.

    Contract:
        - After the borrower's teardown the lender's index gate is still registered and open, and the lender
          still melds the index.
    """
    frame = "teardown_leaves_lender_gates"
    lender_book = _book(frame, configure_frame=True)
    borrower_book = _book(frame, configure_frame=False)
    english_id = lender_book.bind(
        spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
    )
    speaker_id = borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
    lender = lender_book.conjure(dynamic=True, name="lender")
    borrower = borrower_book.conjure(dynamic=True, name="borrower")
    index = lender_book.find_spell_by_spell_id(english_id).spell_index
    lender.link(borrower)
    with borrower.transaction("link", conduits=[borrower, lender]):
        assert borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    assert isinstance(borrower.meld(spell_id=speaker_id).greeter, English)
    controller = _controller(frame)
    lender_gate = controller.get_spell_index_gate(index.id)
    assert lender_gate is not None

    borrower.cleanup()

    assert controller.get_spell_index_gate(index.id) is lender_gate
    assert lender_gate.is_closed() is False
    assert isinstance(lender.meld(spell_id=english_id), English)
    lender.cleanup()


def test_a_root_teardown_lets_a_meld_already_inside_finish() -> None:
    """
    The teardown waits for a meld that entered before it, within its one-second deadline.

    Contract:
        - While the meld is inside, the teardown does not finish.
        - Released, the meld returns its object, and then the teardown finishes.
    """
    frame = "teardown_waits_for_meld_inside"
    book = _book(frame, configure_frame=True)
    slow_id = book.bind(spell=SlowGreeter, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name="root")
    entered = threading.Event()
    release = threading.Event()
    meld_thread, melded = _in_thread(
        lambda: root.meld(spell_id=slow_id, override={"entered": entered, "release": release})
    )
    assert entered.wait(timeout=5.0)

    teardown_thread, torn_down = _in_thread(root.cleanup)
    time.sleep(0.2)
    assert teardown_thread.is_alive()

    release.set()
    meld_thread.join(timeout=5.0)
    teardown_thread.join(timeout=5.0)

    assert not meld_thread.is_alive()
    assert not teardown_thread.is_alive()
    assert len(melded) == 1 and isinstance(melded[0], SlowGreeter)
    assert torn_down == [None]


def test_a_meld_arriving_during_a_root_teardown_is_refused() -> None:
    """
    Once the teardown has closed the root's gates, a meld through one of its lessers is refused at once.

    Contract:
        - While the teardown waits for the meld inside, a lesser's meld raises RuntimeError
          ("CreationGate is closed.") instead of waiting or building.
    """
    frame = "teardown_refuses_arriving_meld"
    book = _book(frame, configure_frame=True)
    slow_id = book.bind(spell=SlowGreeter, existence=Existence.many, permissions="create")
    alpha_id = book.bind(spell=Alpha, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name="root")
    lesser = root.create_lesser_conduit()
    assert isinstance(lesser.meld(spell_id=alpha_id), Alpha)
    entered = threading.Event()
    release = threading.Event()
    meld_thread, _ = _in_thread(lambda: root.meld(spell_id=slow_id, override={"entered": entered, "release": release}))
    assert entered.wait(timeout=5.0)
    teardown_thread, _ = _in_thread(root.cleanup)
    time.sleep(0.1)
    assert teardown_thread.is_alive()

    with pytest.raises(RuntimeError, match="CreationGate is closed"):
        lesser.meld(spell_id=alpha_id)

    release.set()
    meld_thread.join(timeout=5.0)
    teardown_thread.join(timeout=5.0)
    assert not teardown_thread.is_alive()


def test_a_borrowers_meld_of_the_lenders_spell_during_the_lenders_teardown_is_refused() -> None:
    """
    A borrower holds the lender's own Spell, so its meld of that spell passes the borrower's conduit gate, which the
    lender's teardown does not touch, and then the lender's index gate, which it closes (the owner's call of
    2026-12-12; C10 of #209).

    Contract:
        - While the lender's teardown waits for a meld inside the lender, the borrower's meld of the lender's spell
          raises RuntimeError ("CreationGate is closed.") instead of building it.
        - The borrower is not torn down with the lender: it is still live afterwards.
    """
    frame = "teardown_refuses_borrower_meld"
    lender_book = _book(frame, configure_frame=True)
    borrower_book = _book(frame, configure_frame=False)
    english_id = lender_book.bind(
        spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
    )
    slow_id = lender_book.bind(spell=SlowGreeter, existence=Existence.many, permissions="create")
    lender = lender_book.conjure(dynamic=True, name="lender")
    borrower = borrower_book.conjure(dynamic=True, name="borrower")
    index = lender_book.find_spell_by_spell_id(english_id).spell_index
    lender.link(borrower)
    with borrower.transaction("link", conduits=[borrower, lender]):
        assert borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    assert isinstance(borrower.meld(spell_id=english_id), English)
    entered = threading.Event()
    release = threading.Event()
    meld_thread, _ = _in_thread(
        lambda: lender.meld(spell_id=slow_id, override={"entered": entered, "release": release})
    )
    assert entered.wait(timeout=5.0)
    teardown_thread, _ = _in_thread(lender.cleanup)
    time.sleep(0.1)
    assert teardown_thread.is_alive()

    with pytest.raises(RuntimeError, match="CreationGate is closed"):
        borrower.meld(spell_id=english_id)

    release.set()
    meld_thread.join(timeout=5.0)
    teardown_thread.join(timeout=5.0)
    assert not teardown_thread.is_alive()
    assert borrower.cleaned is False
    borrower.cleanup()


def test_a_root_teardown_goes_ahead_after_one_second_when_a_meld_stays_inside() -> None:
    """
    The teardown never waits past its one-second deadline: it goes ahead and the late meld fails loudly.

    Contract:
        - With the meld inside never released during it, the teardown returns after about one second.
        - Released afterwards, the meld raises: it outlived its root.
    """
    frame = "teardown_deadline"
    book = _book(frame, configure_frame=True)
    slow_id = book.bind(spell=SlowGreeter, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name="root")
    entered = threading.Event()
    release = threading.Event()
    meld_thread, melded = _in_thread(
        lambda: root.meld(spell_id=slow_id, override={"entered": entered, "release": release})
    )
    assert entered.wait(timeout=5.0)

    started = time.perf_counter()
    root.cleanup()
    elapsed = time.perf_counter() - started

    release.set()
    meld_thread.join(timeout=5.0)
    assert 0.9 <= elapsed < 5.0
    assert not meld_thread.is_alive()
    assert len(melded) == 1 and isinstance(melded[0], Exception)
