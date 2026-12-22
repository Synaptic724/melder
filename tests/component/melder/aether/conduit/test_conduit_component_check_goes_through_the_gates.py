"""
Component: a check of the whole Book goes through its spells' creation gates (GitHub #392; the owner's decisions of
2026-12-22; 0.2.8347).

Until 0.2.8347 `Conduit.validate_resolution()` rebuilt every spell of its Book while melds were using them. A check that
landed while a meld was building a spell left that spell marked "being built" with nobody building it, so every later
meld of it waited forever; two checks at once broke each other; and a meld beside a check often raised "Cannot build
CreationContext before spell_codegen_creation exists". Now a dynamic check closes the gates of its Book's spells, lets
the melds inside finish, rebuilds, publishes and opens the gates again. It waits one second for those melds and then
throws. In an automatic frame nothing can change after conjure, so the check returns what conjure recorded.

The world: English provides a Greeter, Speaker needs a Greeter, Show needs a Speaker. Caching is off. Every wait in
this file has a limit, so a meld that hangs fails its test instead of the run.
"""
import threading
import time
from typing import Any, Callable, Dict, Iterator, List, Optional, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.creation_context import creation_context_factory
from melder.aether.conduit.meld.creation_context.creation_context_rebuild import CreationContextRebuild
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Greeter(Protocol):
    """What Speaker needs."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The Greeter bound before conjure."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class Spanish:
    """A second Greeter, bound late, which leaves Speaker with two."""

    def greet(self) -> str:
        """Return the Spanish greeting."""
        return "hola"


class Speaker:
    """Needs a Greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter it is built with.

        Args:
            greeter: The Greeter the Book resolves.
        """
        self.greeter = greeter


class Show:
    """Needs a Speaker."""

    def __init__(self, speaker: Speaker) -> None:
        """
        Keep the speaker it is built with.

        Args:
            speaker: The Speaker the Book resolves.
        """
        self.speaker = speaker


class Stage:
    """Needs nothing."""


class Theatre:
    """Needs nothing; the borrowing Book's own."""


class Call(threading.Thread):
    """Runs one call on its own thread and keeps how it ended."""

    def __init__(self, call: Callable[[], Any]) -> None:
        """
        Start the call.

        Args:
            call: What to run.
        """
        super().__init__(daemon=True)
        self._call = call
        self.result: Any = None
        self.error: Optional[BaseException] = None
        self.start()

    def run(self) -> None:
        """Run the call and keep its result or its error."""
        try:
            self.result = self._call()
        except BaseException as error:
            self.error = error

    def ended(self, seconds: float = 10.0) -> bool:
        """
        Wait for the call.

        Args:
            seconds: The longest to wait.

        Returns:
            bool: Whether it ended in that time.
        """
        self.join(seconds)
        return not self.is_alive()


class HeldBuild:
    """Holds the first context build of one spell between the build and its publication."""

    def __init__(self, spell_id: str) -> None:
        """
        Prepare the hold.

        Args:
            spell_id: The spell whose first build is held.
        """
        self._spell_id = spell_id
        self._builder = creation_context_factory.CreationContextBuilder
        self._held = False
        self.built = threading.Event()
        self.go_on = threading.Event()

    def build(self, spell: Any, **options: Any) -> Any:
        """
        Build as melder does, then hold the first build of the watched spell until `go_on`.

        Args:
            spell: The spell melder builds for.
            options: The builder's other arguments.

        Returns:
            Any: The built CreationContext.
        """
        context = self._builder.build(spell, **options)
        if spell.spell_id == self._spell_id and not self._held:
            self._held = True
            self.built.set()
            self.go_on.wait(10)
        return context


class World:
    """One conjured Book of the frame "check_gates" with English, Speaker, Show and Stage."""

    def __init__(self, name: str = "owner", *, state: str = "dynamic", extra: Optional[type] = None) -> None:
        """
        Build the Book and conjure it.

        Args:
            name: The root conduit's name; "owner" also configures the frame.
            state: The frame's state, "dynamic" or "automatic".
            extra: One more class to bind before conjure.
        """
        self.book = Spellbook(aetheric_frame="check_gates")
        if name == "owner":
            self.book.configure_aether_frame(
                system_state=state, disposal=None, disposal_method_names=None, system_caching_enabled=False,
            )
        self.ids: Dict[str, str] = {
            "English": self.book.bind(
                spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many,
            ),
        }
        for spell in (Speaker, Show, Stage, extra):
            if spell is not None:
                self.ids[spell.__name__] = self.book.bind(spell=spell, existence=Existence.many)
        self.root = self.book.conjure(dynamic=state == "dynamic", name=name)

    def meld(self, name: str) -> Any:
        """
        Meld one of the Book's spells.

        Args:
            name: The class's name.

        Returns:
            Any: The object.
        """
        return self.root.meld(spell_id=self.ids[name])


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


def _errors_beside_checks(check: Callable[[], Any], *others: Callable[[], Any], checks: int = 60) -> List[str]:
    """
    Repeat a check while other calls repeat on their own threads.

    Args:
        check: The check, run `checks` times.
        others: Calls repeated until the checks are done.
        checks: How many times to check.

    Returns:
        List[str]: Every error any of them raised, and a line for a thread that did not come back.
    """
    errors: List[str] = []
    done = threading.Event()

    def repeat(call: Callable[[], Any]) -> None:
        """Repeat one call until the checks are done."""
        while not done.is_set():
            try:
                call()
            except Exception as error:
                errors.append(f"{type(error).__name__}: {error}")

    def run_checks() -> None:
        """Run the checks, one after another."""
        try:
            for _ in range(checks):
                try:
                    check()
                except Exception as error:
                    errors.append(f"{type(error).__name__}: {error}")
        finally:
            done.set()

    threads = [threading.Thread(target=run_checks, daemon=True)]
    threads.extend(threading.Thread(target=repeat, args=(call,), daemon=True) for call in others)
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    errors.extend("a thread never came back" for thread in threads if thread.is_alive())
    return errors


def test_a_check_waits_for_a_meld_that_is_building_and_later_melds_work(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Regression (#392): a check that ran while a meld was building Show left every later meld of Show waiting forever.

    Contract:
        - While a meld is inside a spell's gate, a check has rebuilt nothing and does not return.
        - Once the meld leaves, the check returns, the meld has its object and later melds work.
    """
    world = World()
    held = HeldBuild(world.ids["Show"])
    monkeypatch.setattr(creation_context_factory, "CreationContextBuilder", held)
    first = Call(lambda: world.meld("Show"))
    assert held.built.wait(5)

    check = Call(world.root.validate_resolution)
    assert not check.ended(0.3)

    held.go_on.set()
    assert first.ended() and isinstance(first.result, Show)
    assert check.ended() and check.error is None
    later = Call(lambda: world.meld("Show"))
    assert later.ended() and isinstance(later.result, Show)


def test_a_check_in_an_automatic_frame_returns_what_conjure_recorded_and_rebuilds_nothing(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Regression (#392): in an automatic frame, where nothing can change after conjure, a check rebuilt every spell too
    and froze later melds the same way.

    Contract:
        - The check returns the state conjure recorded, at once, even while a meld is building.
        - It leaves every spell's context as it was, so melds before, during and after it are the same melds.
    """
    world = World(state="automatic")
    recorded = world.root.get_resolution_state()
    world.meld("Stage")
    stage_context = world.root.get_spell_by_spell_id(world.ids["Stage"])._creation_context
    held = HeldBuild(world.ids["Show"])
    monkeypatch.setattr(creation_context_factory, "CreationContextBuilder", held)
    first = Call(lambda: world.meld("Show"))
    assert held.built.wait(5)

    check = Call(world.root.validate_resolution)
    assert check.ended() and check.result is recorded and not recorded.has_errors()
    assert world.root.get_spell_by_spell_id(world.ids["Stage"])._creation_context is stage_context

    held.go_on.set()
    assert first.ended() and isinstance(first.result, Show)
    later = Call(lambda: world.meld("Show"))
    assert later.ended() and isinstance(later.result, Show)


def test_two_checks_at_once_both_pass() -> None:
    """
    Regression (#392): two checks of one Book at once cleaned what the other was using, and about one in seven raised.

    Contract:
        - Checks of one Book run one after the other, whichever thread they come from.
    """
    world = World()
    assert _errors_beside_checks(world.root.validate_resolution, world.root.validate_resolution) == []


def test_melds_beside_checks_never_fail() -> None:
    """
    Regression (#392): melds beside a check raised internal errors about two times in five, and one could hang.

    Contract:
        - A meld of the Book's spells, through its root or a lesser conduit, waits for a check and then builds.
    """
    world = World()
    lesser = world.root.create_lesser_conduit(name="scope")
    assert _errors_beside_checks(
        world.root.validate_resolution,
        lambda: world.meld("Show"),
        lambda: lesser.meld(spell_id=world.ids["Speaker"]),
    ) == []


def test_melds_and_checks_of_a_borrowing_book_never_meet_the_owners_check() -> None:
    """
    The gate belongs to the spell's index, so a Book that borrows a spell waits at the same gate as its owner.

    Contract:
        - Melds of the borrowed Show through the borrower, and the borrower's own checks, run beside the owner's checks
          without an error on either side.
    """
    owner = World()
    borrower = Spellbook(aetheric_frame="check_gates")
    borrower.bind(spell=Theatre, existence=Existence.many)
    borrowing = borrower.conjure(dynamic=True, name="borrower")
    owner.root.link(borrowing)
    with borrowing.transaction("link", conduits=[borrowing, owner.root]):
        borrowing.add_spell_to_contract(
            spell_id=owner.ids["Show"], conduit=owner.root, permissions="create", link_dependencies=True,
        )

    assert _errors_beside_checks(
        owner.root.validate_resolution,
        lambda: borrowing.meld(spell_id=owner.ids["Show"]),
        borrowing.validate_resolution,
        lambda: owner.meld("Show"),
    ) == []


def test_a_spell_cleaned_up_while_a_check_waits_is_left_out_of_the_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    `cleanup_spell` does not wait for a check that has not reached its spell's gate, so it can finish in between.

    Contract:
        - A check that waits at one gate while another spell is cleaned up passes over what is left of the Book.
        - Every gate is open afterwards.
    """
    monkeypatch.setattr(Conduit, "_CHECK_TIMEOUT_SECONDS", 10.0)
    book = Spellbook(aetheric_frame="check_gates")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    ids = [book.bind(spell=spell, existence=Existence.many) for spell in (Stage, Theatre)]
    root = book.conjure(dynamic=True, name="owner")
    # The check takes the gates in the order of their indexes' ids, so it waits at the first one.
    first, last = sorted(
        (root.get_spell_by_spell_id(spell_id) for spell_id in ids), key=lambda spell: spell.spell_index.id,
    )
    first_id = first.spell_id
    with CreationContextRebuild((first,)):
        check = Call(root.validate_resolution)
        assert not check.ended(0.3)
        root.cleanup_spell(spell=last)

    assert check.ended() and check.error is None
    after = Call(lambda: root.meld(spell_id=first_id))
    assert after.ended() and after.error is None


def test_a_check_throws_after_a_second_when_a_constructor_melds_and_cannot_leave() -> None:
    """
    A constructor that melds another spell itself waits at a gate the check has closed, while the check waits for it.

    Contract:
        - The check throws after about one second and names the spell still being built.
        - It changed nothing and its gates are open again: the meld finishes, and the next check passes.
    """
    inside, go_on = threading.Event(), threading.Event()

    class Host:
        """Melds a Speaker itself."""

        def __init__(self) -> None:
            """Wait until the check has closed the gates, then meld."""
            inside.set()
            go_on.wait(5)
            self.speaker = world.meld("Speaker")

    world = World(extra=Host)
    host = Call(lambda: world.meld("Host"))
    assert inside.wait(5)

    began = time.perf_counter()
    check = Call(world.root.validate_resolution)
    time.sleep(0.2)
    go_on.set()
    assert check.ended()
    waited = time.perf_counter() - began

    assert isinstance(check.error, RuntimeError)
    assert "'Host'" in str(check.error) and "'Speaker'" not in str(check.error)
    assert 0.9 <= waited < 5.0
    assert host.ended() and isinstance(host.result.speaker, Speaker)
    assert not world.root.validate_resolution().has_errors()
    assert isinstance(world.meld("Host").speaker, Speaker)


def test_a_check_throws_after_a_second_behind_a_rebuild_that_does_not_end() -> None:
    """
    A meld's own rebuild holds its spell's gate while it waits for a slow meld, for up to 30 seconds. A check that
    meets it there does not wait along.

    Contract:
        - The check throws after about one second and names the spell whose gate is held.
        - It changed nothing: once the rebuild ends, melds and the next check work.
    """
    world = World()
    show = world.root.get_spell_by_spell_id(world.ids["Show"])
    with CreationContextRebuild((show,)):
        began = time.perf_counter()
        check = Call(world.root.validate_resolution)
        assert check.ended()
        waited = time.perf_counter() - began

    assert isinstance(check.error, RuntimeError)
    assert "'Show'" in str(check.error) and "'Speaker'" not in str(check.error)
    assert 0.9 <= waited < 5.0
    assert isinstance(world.meld("Show"), Show)
    assert not world.root.validate_resolution().has_errors()


def test_a_check_run_inside_a_constructor_throws_instead_of_waiting_for_itself(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A check started by a constructor waits for the meld that is running it, so it can never have the gate.

    Contract:
        - The check throws, the constructor's own code decides what to do with it, and the meld goes on.
    """
    monkeypatch.setattr(Conduit, "_CHECK_TIMEOUT_SECONDS", 0.1)
    caught: List[str] = []

    class Inspector:
        """Checks the Book it is being built by."""

        def __init__(self) -> None:
            """Run the check and keep its error."""
            try:
                world.root.validate_resolution()
            except RuntimeError as error:
                caught.append(str(error))

    world = World(extra=Inspector)
    meld = Call(lambda: world.meld("Inspector"))
    assert meld.ended() and isinstance(meld.result, Inspector)
    assert len(caught) == 1 and "'Inspector'" in caught[0]
    assert not world.root.validate_resolution().has_errors()


def test_a_check_that_finds_a_broken_spell_opens_the_gates_again() -> None:
    """
    A check ends the same way whatever it finds: with every gate it closed open.

    Contract:
        - Two providers leave Speaker broken, and the check raises SpellbookValidationError naming it.
        - Melds of a spell that does not need Speaker go on, during such checks and after them.
    """
    world = World()
    world.root.bind(spell=Spanish, spellframe=Greeter, binding_name="spanish", existence=Existence.many)
    with pytest.raises(SpellbookValidationError, match="Speaker"):
        world.root.validate_resolution()

    after = Call(lambda: world.meld("Stage"))
    assert after.ended() and isinstance(after.result, Stage)


def test_a_check_keeps_the_objects_the_book_already_has() -> None:
    """
    Going through the gates rebuilds plans and contexts, never objects.

    Contract:
        - A `unique` spell melds to the same object before and after a check.
    """
    book = Spellbook(aetheric_frame="check_gates")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    theatre_id = book.bind(spell=Theatre, existence=Existence.unique)
    root = book.conjure(dynamic=True, name="owner")
    before = root.meld(spell_id=theatre_id)

    root.validate_resolution()

    assert root.meld(spell_id=theatre_id) is before
