"""
Component: a borrower's consumer that was refused for lack of a provider while its granted copy was parked resolves
that copy again once its lender's notch makes it active (C14 of GitHub #209; the owner's go of 2026-12-16; 0.2.8336).

Until 0.2.8336 the consumer kept raising UnresolvedInputError ("nothing registered provides it") after the notch back,
while a consumer bound fresh then resolved the copy. Making a parked borrowed copy active again
(`Spellbook._reactivate_contracted_spell`) marked only the copy's SpellContract consumers, and a consumer Phase 4 has
refused waits under the copy's frame key instead; adding a copy announces that key, and now a reactivation does too.

The world: one dynamic frame with caching off. The lender binds English under the Greeter protocol (binding "greeter")
and stages French on the same index after conjure. A borrower root binds Speaker, a Greeter consumer, before conjure,
links the lender and is granted English alone (a version grant), so a notch to French parks the borrower's copy.
"""
from typing import Iterator, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError


class Greeter(Protocol):
    """The contract every version of the lender's index implements."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The version the borrower is granted."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """A version the borrower is not granted."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class Speaker:
    """The borrower's consumer of the granted version."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The lender's version the borrower holds active.
        """
        self.greeter = greeter


class GrantWorld:
    """A lender index with English active and French staged, and a borrower granted English that consumes it."""

    def __init__(self, frame: str) -> None:
        """
        Build the world in `frame`.

        Args:
            frame: The frame's name; the lender's Book sets it dynamic with caching off.
        """
        self.lender_book = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults(),
        )
        self.lender_book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.english_id = self.lender_book.bind(
            spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
        )
        self.borrower_book = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults(),
        )
        self.speaker_id = self.borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
        self.lender = self.lender_book.conjure(dynamic=True, name="lender")
        self.index = self.lender.get_spell_by_spell_id(self.english_id).spell_index
        self.french_id = self.lender.bind_inactive(
            spell=French, spell_index=self.index, spellframe=Greeter, binding_name="greeter",
            existence=Existence.many, permissions="create",
        )
        self.borrower = self.borrower_book.conjure(dynamic=True, name="borrower")
        self.lender.link(self.borrower)
        self.borrower.add_spell_to_contract(spell_id=self.english_id, conduit=self.lender, permissions="create")

    def speaker_greeter(self) -> object:
        """
        Meld the borrower's consumer and return the greeter it was built with.

        Returns:
            object: The Greeter instance the consumer received.
        """
        return self.borrower.meld(spell_id=self.speaker_id).greeter

    def cleanup(self) -> None:
        """Tear the borrower, then the lender, down."""
        self.borrower.cleanup()
        self.lender.cleanup()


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


def test_a_refused_consumer_resolves_its_granted_copy_after_the_lenders_notch_back() -> None:
    """
    Regression (C14 of #209): after the lender notched away from the granted version and back, the borrower's consumer
    kept raising UnresolvedInputError, though the borrower held the version active again.

    Contract:
        - Granted English, the borrower's consumer is built with English.
        - The lender's notch to French parks the borrower's copy, and the consumer's meld raises UnresolvedInputError.
        - The lender's notch back to English makes the copy active again, and the consumer's next meld builds it with
          English.
    """
    world = GrantWorld("reactivated_grant_wakes_refused_consumer")
    assert isinstance(world.speaker_greeter(), English)

    world.lender.notch_spell(spell_index=world.index, spell_id=world.french_id)
    with pytest.raises(UnresolvedInputError):
        world.speaker_greeter()

    world.lender.notch_spell(spell_index=world.index, spell_id=world.english_id)
    assert isinstance(world.speaker_greeter(), English)
    world.cleanup()
