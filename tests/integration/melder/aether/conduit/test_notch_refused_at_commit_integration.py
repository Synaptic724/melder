"""
Integration: a notch to a version that fails its structural check stands - the version is active and broken, for the
lender and its borrowers - and the call says so and names the version to notch back to (C15 of GitHub #209; the
owner's direction of 2026-12-13; patch notch_commits_then_checks_2026_12_13; 0.2.8334). The file's name is the
contract it pinned until then.

A notch takes the late bind's approach (#362): compiling never undoes the change. The incoming version's Phases 1-4
still run inside the notch's window, right after the switch and before the borrowers move, while no other meld runs -
every time, fresh, since the owner's `validate` parameter of 2026-12-14 (`validate=False` runs none); a version that
fails them stays active and broken, the borrowers follow it, the notch commits, and the call raises
SpellbookValidationError afterwards. Its melds raise SpellbookValidationError too, and
mapping the change ahead and rolling it back is the agent's job: a notch back restores the version it replaced.
From 0.2.8262 to 0.2.8333 a version that failed that check was refused with nothing moved
(STORY-2026-10-17-failed_notch_keeps_switch_without_borrowers, patch failed_notch_refusal_2026_10_18); before that it
ran at the commit, after the switch, and the borrowers were left behind. On 0.2.8333 thirteen of these tests fail.

Two broken versions are used. `SelfMade`'s constructor takes a `Greeter`, the contract every version is staged
under, so once SelfMade is active that parameter resolves to SelfMade itself (SELF_DEPENDENCY at Phase 4).
`TimedGreeter`'s constructor needs a `Clock` while two are registered (AMBIGUOUS_PROVIDER): nothing in it loops, so it
shows the notch stands for any failing check, not recursion. Each is only checked once it is active, because a parked
version is not in the pool Phase 3 resolves against.

Worlds follow probe N1-N3 (artifacts/correctness_defects_20261017/probes/probe_failed_notch_commit.py): a dynamic
frame with caching off, English active on the lender's index and, when a borrower is asked for, a second Book that
links and contracts the whole index. Every version is staged under English's binding (Greeter, 'greeter'): every
version of an index is bound the way its first version was (2026-10-25).
"""
import contextlib
from typing import Any, Iterator, List, Optional, Protocol, Set, Tuple

import pytest

from melder.aether.spellbook.spell import Spell
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError

pytestmark = pytest.mark.integration


class Greeter(Protocol):
    """The contract every version implements."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The version bound active."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """A sound version staged beside it."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class SelfMade:
    """
    A broken version: its constructor takes a `Greeter`, the contract it is staged under, so once it is the index's
    active version that parameter resolves to SelfMade itself (SELF_DEPENDENCY once it is active).

    Until 2026-11-07 the parameter named SelfMade's own class. A class lookup now reaches only a spell bound bare (no
    spellframe, the default binding), and every version here is staged under (Greeter, 'greeter'), so that annotation
    would compile to an unresolved input, not a self-dependency; the Protocol annotation reaches the active version
    through the frame and keeps the failure a structural one.
    """

    def __init__(self, other: Greeter) -> None:
        """
        Keep the other instance.

        Args:
            other: Another Greeter; once SelfMade is the index's active version the only Greeter the lender's Book
                resolves is SelfMade itself, so no meld can supply one.
        """
        self.other = other

    def greet(self) -> str:
        """Return a greeting."""
        return "hi"


class Speaker:
    """The borrower Book's consumer of the lender's index."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The version the borrower's contracted copy of the index makes active.
        """
        self.greeter = greeter


class Clock(Protocol):
    """What `TimedGreeter` needs; a world built with `clocks=True` registers two providers of it."""

    def now(self) -> str:
        """Return the time of day."""
        ...


class UtcClock:
    """One registered provider of `Clock`."""

    def now(self) -> str:
        """Return the time in UTC."""
        return "12:00 UTC"


class LocalClock:
    """A second registered provider of `Clock`, so a single `Clock` parameter has two candidates."""

    def now(self) -> str:
        """Return the local time."""
        return "06:00 local"


class TimedGreeter:
    """
    A broken version with no recursion: its constructor needs a `Clock` and two are registered
    (AMBIGUOUS_PROVIDER once it is active).
    """

    def __init__(self, clock: Clock) -> None:
        """
        Keep the clock.

        Args:
            clock: The clock to read; with `UtcClock` and `LocalClock` both registered no meld can pick one.
        """
        self.clock = clock

    def greet(self) -> str:
        """Return a greeting with the time."""
        return "hello at " + self.clock.now()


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


def _make_spellbook(frame: str, *, configure_frame: bool, rift_enabled: bool = False) -> Spellbook:
    """
    A Book in `frame`; the first Book of a frame also sets the frame's posture.

    Args:
        frame: The frame the Book lives in.
        configure_frame: Set the frame dynamic with caching off (probe N1-N3's posture); only the first Book does.
        rift_enabled: Make the frame publish into passive Nexus records.

    Returns:
        Spellbook: A new Book.
    """
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    if configure_frame:
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
            rift_enabled=rift_enabled,
        )
    return book


class _World:
    """Handles of one lender and, when one was built, its index-linked borrower."""

    def __init__(self, book: Spellbook, lender: Conduit, index: SpellIndex, english_id: str, frame: str) -> None:
        """
        Keep the lender's handles; `_world` sets the borrower's when it builds one.

        Args:
            book: The lender's Book.
            lender: The lender's root conduit.
            index: The index English is active on.
            english_id: English's spell_id.
            frame: The frame the Books live in.
        """
        self.book = book
        self.lender = lender
        self.index = index
        self.english_id = english_id
        self.frame = frame
        self.borrower_book: Optional[Spellbook] = None
        self.borrower: Optional[Conduit] = None
        self.speaker_id: Optional[str] = None

    def stage(self, spell: type, binding_name: str = "greeter") -> str:
        """
        Stage `spell` on the lender's index through the lender.

        Args:
            spell: The class to stage.
            binding_name: The address it is staged at.

        Returns:
            str: The staged version's spell_id.
        """
        return self.lender.bind_inactive(
            spell=spell, spell_index=self.index, spellframe=Greeter, binding_name=binding_name,
            existence=Existence.many, permissions="create",
        )

    def frame_claim(self, key: Tuple[str, str]) -> Optional[str]:
        """
        The spell_id the frame's lookup holds for `key`, or None.

        Args:
            key: A binding signature `(frame_key, bind_key)`.

        Returns:
            Optional[str]: The claiming spell_id.
        """
        return Aether().get_frame(self.frame).get_lookup(key)

    def borrower_copies(self) -> Tuple[Set[str], Set[str]]:
        """
        The borrower's active and parked copies of the lender's versions, by spell_id.

        Returns:
            Tuple[Set[str], Set[str]]: (active spell_ids, parked spell_ids).
        """
        assert self.borrower_book is not None
        active = set(self.borrower_book._contracted_spells_by_id.get(self.lender._id, {}))
        parked = set(self.borrower_book._inactive_contracted_spells.get(self.lender._id, {}))
        return active, parked

    def nexus_spell_records(self) -> Set[Tuple[str, str]]:
        """
        The passive Nexus spell-record keys of the frame, `(spellbook id, spell_id)`.

        Returns:
            Set[Tuple[str, str]]: The published keys.
        """
        return set(Nexus()._get_required_frame_descriptor(self.frame).spell_records_by_key)


@contextlib.contextmanager
def _world(
    frame: str, *, borrower: bool = False, rift_enabled: bool = False, clocks: bool = False,
) -> Iterator[_World]:
    """
    English active on the lender's index; optionally a borrower that contracts the whole index.

    Args:
        frame: The frame for both Books.
        borrower: Build an index-linked borrower Book with a consumer (`Speaker`) of the index.
        rift_enabled: Make the frame publish passive Nexus records.
        clocks: Register `UtcClock` and `LocalClock` as `Clock` providers in the lender's Book, so `TimedGreeter`'s
            `clock` parameter has two candidates.

    Yields:
        _World: The handles; both roots are torn down on exit.
    """
    book = _make_spellbook(frame, configure_frame=True, rift_enabled=rift_enabled)
    borrower_book = _make_spellbook(frame, configure_frame=False) if borrower else None
    english_id = book.bind(
        spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
    )
    if clocks:
        book.bind(
            spell=UtcClock, spellframe=Clock, binding_name="utc", existence=Existence.many, permissions="create",
        )
        book.bind(
            spell=LocalClock, spellframe=Clock, binding_name="local", existence=Existence.many, permissions="create",
        )
    speaker_id = None
    if borrower_book is not None:
        speaker_id = borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="lender")
    world = _World(book, lender, book.find_spell_by_spell_id(english_id).spell_index, english_id, frame)
    try:
        if borrower_book is not None:
            world.borrower_book = borrower_book
            world.borrower = borrower_book.conjure(dynamic=True, name="borrower")
            world.speaker_id = speaker_id
            lender.link(world.borrower)
            with world.borrower.transaction("link", conduits=[world.borrower, lender]):
                assert world.borrower.add_index_to_contract(index=world.index, conduit=lender, permissions="create")
        yield world
    finally:
        if world.borrower is not None:
            world.borrower.cleanup()
        lender.cleanup()


def _broken_notch(world: _World, spell_id: str, index: Optional[SpellIndex] = None) -> SpellbookValidationError:
    """
    Notch to `spell_id`, a version that fails its structural check, and return the SpellbookValidationError the call
    raises once the notch has stood.

    Args:
        world: The handles.
        spell_id: The broken version's spell_id.
        index: The index to notch; the world's index when None.

    Returns:
        SpellbookValidationError: The report of the version left active and broken.
    """
    with pytest.raises(SpellbookValidationError) as broken:
        world.lender.notch_spell(spell_index=world.index if index is None else index, spell_id=spell_id)
    return broken.value


def _assert_broken_version_stands(world: _World, broken_id: str) -> None:
    """
    Assert the notch to the broken version stood: the index selects it, it is active, claimed and routed and checked
    broken, English is parked, and the lender's melds of the broken version raise SpellbookValidationError.

    Args:
        world: The handles.
        broken_id: The broken version's spell_id.
    """
    broken = world.book.find_spell_by_spell_id(broken_id)
    assert world.index.selected_spell_id == broken_id
    assert world.index.spells_in_index() >= {world.english_id, broken_id}
    assert world.frame_claim(broken.key) == broken_id
    assert world.book._lookup_spells[broken.key] is world.index
    assert broken_id in world.book._spells_by_id
    assert world.english_id in world.book._inactive_spells
    assert broken.validation_result_phase4 is not None and broken.is_broken
    with pytest.raises(SpellbookValidationError):
        world.lender.meld(spellframe=Greeter, binding_name="greeter")
    with pytest.raises(SpellbookValidationError):
        world.lender.meld(spell_id=broken_id)
    with pytest.raises(KeyError):
        world.lender.meld(spell_id=world.english_id)


def _assert_english_is_active(world: _World) -> None:
    """
    Assert English is the index's active version again and melds by address and by spell_id.

    Args:
        world: The handles.
    """
    english = world.book.find_spell_by_spell_id(world.english_id)
    assert world.index.selected_spell_id == world.english_id
    assert world.frame_claim(english.key) == world.english_id
    assert world.english_id in world.book._spells_by_id
    assert isinstance(world.lender.meld(spellframe=Greeter, binding_name="greeter"), English)
    assert isinstance(world.lender.meld(spell_id=world.english_id), English)


def test_a_notch_to_a_broken_version_stands_with_the_version_active_and_broken() -> None:
    """
    Regression (C15): the notch was refused with nothing moved, compiling undoing the switch.

    Contract:
        - The index selects SelfMade, which is active, holds the address and is checked broken; English is parked;
          the lender's melds of SelfMade raise SpellbookValidationError.
    """
    with _world("broken_stands") as world:
        broken_id = world.stage(SelfMade)

        _broken_notch(world, broken_id)

        _assert_broken_version_stands(world, broken_id)


def test_a_notch_to_a_broken_version_says_it_happened_and_how_to_go_back() -> None:
    """
    The error's first line says the notch happened, names the broken version and the version to notch back to; the
    validation report follows, chained from the check's own error.
    """
    with _world("broken_message") as world:
        broken_id = world.stage(SelfMade)

        error = _broken_notch(world, broken_id)

        lines = str(error).splitlines()
        assert lines[0] == (
            f"notch_spell: 'SelfMade' (spell_id {broken_id}) is now the active version of the index but failed its "
            f"structural check, so it stays active and broken; notch back to 'English' (spell_id {world.english_id}) "
            "to restore the version it replaced."
        )
        assert lines[1] == "Spellbook validation failed. Broken spells: SelfMade."
        assert "[SELF_DEPENDENCY]" in str(error)
        assert isinstance(error.__cause__, SpellbookValidationError)


def test_a_notch_to_the_broken_version_again_is_a_no_op() -> None:
    """A second notch to the version already active - broken - moves nothing, checks nothing and raises nothing."""
    with _world("broken_again") as world:
        broken_id = world.stage(SelfMade)
        _broken_notch(world, broken_id)

        result = world.lender.notch_spell(spell_index=world.index, spell_id=broken_id)

        assert result.spell_id == broken_id
        _assert_broken_version_stands(world, broken_id)


def test_a_version_cannot_be_staged_at_another_address_of_the_index() -> None:
    """
    A version cannot be staged at another address of an index: every version of an index is bound the way its first
    version was (2026-10-25), so the staging is refused before anything is registered or claimed.

    Contract:
        - `bind_inactive` under another binding name raises ValueError naming both bindings; that address stays
          unclaimed and unrouted, also after a notch to SelfMade staged at the index's binding stands.
    """
    with _world("broken_other_address") as world:
        other_key = ("greeter", "greeter_v2")
        with pytest.raises(ValueError, match="keeps the binding its first version was bound with"):
            world.stage(SelfMade, binding_name="greeter_v2")
        assert world.frame_claim(other_key) is None
        assert other_key not in world.book._lookup_spells

        broken_id = world.stage(SelfMade)
        _broken_notch(world, broken_id)

        assert world.frame_claim(other_key) is None
        _assert_broken_version_stands(world, broken_id)


def test_borrowers_follow_a_notch_to_a_broken_version() -> None:
    """
    The lender and its borrowers stay on one version: the borrower follows the notch to SelfMade, and its meld of
    SelfMade raises SpellbookValidationError, as the lender's does.
    """
    with _world("broken_borrower", borrower=True) as world:
        broken_id = world.stage(SelfMade)
        assert world.borrower_copies() == ({world.english_id}, {broken_id})

        _broken_notch(world, broken_id)

        assert world.borrower_copies() == ({broken_id}, {world.english_id})
        assert world.borrower is not None
        with pytest.raises(SpellbookValidationError):
            world.borrower.meld(spell_id=broken_id)
        _assert_broken_version_stands(world, broken_id)


def test_a_notch_to_a_version_with_an_ambiguous_provider_stands_active_and_broken() -> None:
    """
    The notch stands for any failing check, not recursion: TimedGreeter needs a Clock and two are registered.

    Contract:
        - The report names the reason ([AMBIGUOUS_PROVIDER]); TimedGreeter is active and broken.
    """
    with _world("broken_ambiguous", clocks=True) as world:
        broken_id = world.stage(TimedGreeter)

        error = _broken_notch(world, broken_id)

        assert "[AMBIGUOUS_PROVIDER]" in str(error)
        _assert_broken_version_stands(world, broken_id)


def test_borrowers_follow_a_notch_to_a_version_with_an_ambiguous_provider_and_back() -> None:
    """
    The borrower follows the notch to TimedGreeter and, once the lender notches back, follows it back: its consumer
    of the index (`Speaker`) melds English and greets "hello".
    """
    with _world("broken_ambiguous_borrower", borrower=True, clocks=True) as world:
        broken_id = world.stage(TimedGreeter)
        _broken_notch(world, broken_id)
        assert world.borrower_copies() == ({broken_id}, {world.english_id})

        world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)

        assert world.borrower_copies() == ({world.english_id}, {broken_id})
        assert world.borrower is not None
        assert world.borrower.meld(spell_id=world.speaker_id).greeter.greet() == "hello"


def test_a_notch_back_after_a_broken_notch_restores_the_old_version() -> None:
    """
    The agent's rollback: a notch back to English, compiled before, raises nothing and restores it on both sides.
    """
    with _world("broken_notch_back", borrower=True) as world:
        broken_id = world.stage(SelfMade)
        _broken_notch(world, broken_id)

        result = world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)

        assert result.spell_id == world.english_id
        assert world.borrower_copies() == ({world.english_id}, {broken_id})
        _assert_english_is_active(world)


def test_a_sound_notch_after_a_broken_notch_moves_owner_and_borrower() -> None:
    """Probe N1 after a broken notch: a sound version notched in is followed by the borrower, as always."""
    with _world("broken_then_sound", borrower=True) as world:
        broken_id = world.stage(SelfMade)
        french_id = world.stage(French)
        _broken_notch(world, broken_id)

        world.lender.notch_spell(spell_index=world.index, spell_id=french_id)

        assert world.index.selected_spell_id == french_id
        assert isinstance(world.lender.meld(spellframe=Greeter, binding_name="greeter"), French)
        active, parked = world.borrower_copies()
        assert active == {french_id}
        assert parked == {world.english_id, broken_id}


def test_a_broken_notch_moves_the_nexus_record_to_the_new_version() -> None:
    """On a frame that publishes into Nexus, the notch that stood publishes SelfMade's record in English's place."""
    with _world("broken_nexus", rift_enabled=True) as world:
        broken_id = world.stage(SelfMade)
        assert (world.book.id, world.english_id) in world.nexus_spell_records()

        _broken_notch(world, broken_id)

        records = world.nexus_spell_records()
        assert (world.book.id, broken_id) in records
        assert (world.book.id, world.english_id) not in records


def test_a_broken_activation_of_a_minted_index_stands() -> None:
    """
    A version split into its own index (`remove_from_spell_index`) has no active version; activating it takes a
    notch. The split version keeps English's binding, so the notch is refused for the address while English holds it
    (2026-10-25, nothing moved); once English is disposed the notch stands and the version is active and broken.
    """
    with _world("broken_minted", rift_enabled=True) as world:
        broken_id = world.stage(SelfMade)
        world.lender.remove_from_spell_index(spell_id=broken_id, source_index=world.index)
        minted = world.book.find_spell_by_spell_id(broken_id).spell_index
        broken_key = world.book.find_spell_by_spell_id(broken_id).key
        assert minted is not world.index
        with pytest.raises(RuntimeError, match=f"is held by spell_id '{world.english_id}'"):
            world.lender.notch_spell(spell_index=minted, spell_id=broken_id)
        assert world.frame_claim(broken_key) == world.english_id
        world.lender.cleanup_spell(spell=world.book.find_spell_by_spell_id(world.english_id))

        error = _broken_notch(world, broken_id, index=minted)

        assert "had no active version before it" in str(error).splitlines()[0]
        assert minted.selected_spell_id == broken_id
        assert minted in world.book._spells
        assert broken_id in world.book._spells_by_id
        assert world.book._spell_system_states.get_by_index_id(minted.id) is not None
        assert world.frame_claim(broken_key) == broken_id
        assert world.book._lookup_spells[broken_key] is minted
        assert (world.book.id, broken_id) in world.nexus_spell_records()
        with pytest.raises(SpellbookValidationError):
            world.lender.meld(spell_id=broken_id)


def test_after_a_broken_notch_the_book_flag_stays_up_until_a_notch_back_melds() -> None:
    """The broken version keeps the Book's flag up; after a notch back, one meld recompiles English and it falls."""
    with _world("broken_flag") as world:
        broken_id = world.stage(SelfMade)
        _broken_notch(world, broken_id)
        assert world.book._spellbook_validation_required is True

        world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)
        world.lender.meld(spell_id=world.english_id)

        assert world.book._spellbook_validation_required is False


def test_a_second_notch_to_a_broken_version_after_a_notch_back_raises_again() -> None:
    """
    Every notch checks the version it makes active, fresh (the owner's direction of 2026-12-14): SelfMade, notched in,
    notched away and notched in again, is checked again, and the second notch raises as the first did. Before the
    `validate` parameter the second notch read SelfMade's remembered result, skipped the check and raised nothing.
    """
    with _world("broken_twice") as world:
        broken_id = world.stage(SelfMade)
        _broken_notch(world, broken_id)
        world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)

        error = _broken_notch(world, broken_id)

        assert "stays active and broken" in str(error).splitlines()[0]
        _assert_broken_version_stands(world, broken_id)


def test_a_version_fixed_since_its_failed_check_passes_its_next_notch() -> None:
    """
    A remembered failure is not trusted: TimedGreeter fails its check while two Clocks are registered; with LocalClock
    disposed after the notch back, the next notch checks it fresh, passes and raises nothing, and it melds with the one
    Clock left. Before the `validate` parameter that notch skipped the check on the remembered failure.
    """
    with _world("fixed_since", clocks=True) as world:
        timed_id = world.stage(TimedGreeter)
        _broken_notch(world, timed_id)
        world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)
        local_id = world.lender.inspect_spell(LocalClock, world.frame)
        assert local_id is not None
        world.lender.cleanup_spell(spell_id=local_id)

        result = world.lender.notch_spell(spell_index=world.index, spell_id=timed_id)

        timed = world.book.find_spell_by_spell_id(timed_id)
        assert result.spell_id == timed_id
        assert timed.validation_result_phase4 is not None and not timed.is_broken
        assert world.lender.meld(spell_id=timed_id).greet() == "hello at 12:00 UTC"


def test_a_version_broken_since_its_passed_check_raises_on_its_next_notch() -> None:
    """
    A remembered pass is not trusted either: with one Clock TimedGreeter passes its check; with LocalClock bound again
    after the notch back, the next notch checks it fresh and raises ([AMBIGUOUS_PROVIDER]), the version active and
    broken. Before the `validate` parameter that notch skipped the check on the remembered pass and raised nothing.
    """
    with _world("broken_since", clocks=True) as world:
        local_id = world.lender.inspect_spell(LocalClock, world.frame)
        assert local_id is not None
        world.lender.cleanup_spell(spell_id=local_id)
        timed_id = world.stage(TimedGreeter)
        world.lender.notch_spell(spell_index=world.index, spell_id=timed_id)
        world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)
        world.book.bind(
            spell=LocalClock, spellframe=Clock, binding_name="local", existence=Existence.many, permissions="create",
        )

        error = _broken_notch(world, timed_id)

        assert "stays active and broken" in str(error).splitlines()[0]
        assert "[AMBIGUOUS_PROVIDER]" in str(error)
        _assert_broken_version_stands(world, timed_id)


def test_a_notch_with_validate_false_runs_no_check_and_raises_nothing() -> None:
    """
    `validate=False` (the owner's direction of 2026-12-14): the notch to SelfMade runs no Phases 1-4 - not at the
    notch, not at its commit - and raises nothing. SelfMade is active unchecked, the borrower follows it, and
    `validate_resolution()` and its first meld run the check and raise SpellbookValidationError.
    """
    with _world("unvalidated", borrower=True) as world:
        broken_id = world.stage(SelfMade)

        result = world.lender.notch_spell(spell_index=world.index, spell_id=broken_id, validate=False)

        broken = world.book.find_spell_by_spell_id(broken_id)
        assert result.spell_id == broken_id
        assert broken.validation_result_phase4 is None
        assert world.index.selected_spell_id == broken_id
        assert world.borrower_copies() == ({broken_id}, {world.english_id})
        with pytest.raises(SpellbookValidationError):
            world.lender.validate_resolution()
        with pytest.raises(SpellbookValidationError):
            world.lender.meld(spell_id=broken_id)


def _research_acts(spell_id: str) -> List[str]:
    """
    The acts the default research set journaled for `spell_id`.

    Args:
        spell_id: A version's spell_id.

    Returns:
        List[str]: The journaled acts, oldest first.
    """
    history = Aether().mutation_research.research_set().history(spell_id)
    return [entry["act"] for entry in history["transitions"]]


@contextlib.contextmanager
def _research_active() -> Iterator[Any]:
    """
    MutationResearch activated for one test.

    Yields:
        Any: The hosted MutationResearch root.
    """
    root = Aether().mutation_research
    root.configure(root.create_configuration().with_defaults().activate())
    root.activate(hydrate_from_record=False)
    try:
        yield root
    finally:
        root.deactivate()


def test_a_broken_notch_journals_its_promotion() -> None:
    """
    The notch stood, so the research journal records its promotion of SelfMade, once.

    Contract:
        - With MutationResearch active, SelfMade's history gains one "promoted" act.
    """
    with _research_active():
        with _world("broken_journal") as world:
            broken_id = world.stage(SelfMade)
            before = _research_acts(broken_id)

            _broken_notch(world, broken_id)

            assert _research_acts(broken_id) == before + ["promoted"]


def test_a_standing_notch_journals_its_promotion_once() -> None:
    """Control: a sound notch journals one promotion for the incoming version."""
    with _research_active():
        with _world("standing_journal") as world:
            french_id = world.stage(French)
            before = _research_acts(french_id)

            world.lender.notch_spell(spell_index=world.index, spell_id=french_id)

            assert _research_acts(french_id) == before + ["promoted"]


def test_an_activation_whose_commit_fails_is_undone(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    A version split into its own index is activated by a notch; when its check can't run inside the window, the
    activation is undone and the index keeps no active version (0.2.8357, GitHub #483). The departure is announced
    (GitHub #531).
    """
    with _world("undone_activation") as world:
        french_id = world.stage(French)
        world.lender.remove_from_spell_index(spell_id=french_id, source_index=world.index)
        minted = world.book.find_spell_by_spell_id(french_id).spell_index
        world.lender.cleanup_spell(spell=world.book.find_spell_by_spell_id(world.english_id))

        def interrupt(book: Spellbook, spell: Spell) -> None:
            """Fail the check of the version just switched in."""
            raise KeyboardInterrupt("forced")

        with monkeypatch.context() as failing:
            failing.setattr(Spellbook, "_check_notched_version", interrupt)
            with pytest.raises(KeyboardInterrupt, match="forced"):
                world.lender.notch_spell(spell_index=minted, spell_id=french_id)

        assert french_id not in world.book._spells_by_id
