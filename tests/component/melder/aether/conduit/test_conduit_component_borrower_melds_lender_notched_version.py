"""
Component: a borrower melds the version its lender notched to - one the lender staged after conjure and never melded -
compiling it through the meld-time gate as the lender's own first meld does (C9 of GitHub #209; the owner's go of
2026-12-13; 0.2.8333).

Until 0.2.8333 such a meld raised RuntimeError "Cannot build CreationContext before spell_codegen_creation exists. ..."
in every meld form, and kept raising until the lender melded the version itself. The notch compiles a version staged
after conjure only through Phase 4; its first meld runs the rest inside the meld-time validation gate, which a meld
enters only while its Book's validation-required flag is up. The lender's notch keeps the lender's flag up. On the
borrower's side the notch makes the borrower's parked copy active (`Spellbook._reactivate_contracted_spell`), and that
step did not register the copy with the RiskManager the way a borrower's first copy is registered, so the borrower's
flag stayed down and its meld skipped the gate. Now the reactivated copy is registered too.

The worlds: one dynamic frame with caching off. The lender binds Resource (version 1), conjures, and stages version 2
on the same index after conjure (new code under Resource's own name, so the same address). A borrower root of the frame
is linked to the lender and borrows either the whole index (index link) or both versions by spell_id (version grants:
version 2's copy starts parked); it melds version 1, then the lender notches to version 2.
"""
from typing import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Resource:
    """Version 1 of the borrowed index, bound before conjure."""

    version: int = 1


def _resource_version_2() -> type:
    """
    Return version 2: new code under Resource's own name and module, so it is staged at version 1's address.

    Returns:
        type: The version 2 class.
    """
    return type(
        "Resource", (), {"version": 2, "__module__": __name__, "__qualname__": "Resource",
                         "__doc__": "Version 2 of the borrowed index, staged after conjure."},
    )


class World:
    """A lender root holding Resource version 1 active and version 2 staged after conjure, and a linked borrower."""

    def __init__(self, frame: str) -> None:
        """
        Build the world in `frame`.

        Args:
            frame: The frame's name; the lender's Book sets it dynamic with caching off.
        """
        self.lender_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        self.lender_book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.v1_id = self.lender_book.bind(spell=Resource, existence=Existence.unique, permissions="create")
        self.lender = self.lender_book.conjure(dynamic=True, name="lender")
        self.index = self.lender.get_spell_by_spell_id(self.v1_id).spell_index
        self.v2_id = self.lender.bind_inactive(
            spell=_resource_version_2(), spell_index=self.index, existence=Existence.unique, permissions="create",
        )
        self.borrower_book = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults(),
        )
        self.borrower = self.borrower_book.conjure(dynamic=True, name="borrower")
        self.lender.link(self.borrower)

    def borrower_meld(self, form: str) -> object:
        """
        Meld the index's active version from the borrower, named one way.

        Args:
            form: "spell_id" (version 2's), "class", "name" or "spell_index_id".

        Returns:
            object: The built object.
        """
        if form == "spell_id":
            return self.borrower.meld(spell_id=self.v2_id)
        if form == "class":
            return self.borrower.meld(Resource)
        if form == "name":
            return self.borrower.meld("Resource")
        return self.borrower.meld(spell_index_id=self.index.id)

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


@pytest.mark.parametrize("form", ["spell_id", "class", "name", "spell_index_id"])
def test_an_index_link_borrower_melds_the_version_its_lender_notched_to_before_the_lender_does(form: str) -> None:
    """
    Regression (C9 of #209): the borrower's meld raised RuntimeError "Cannot build CreationContext before
    spell_codegen_creation exists." until the lender melded the version.

    Contract:
        - After the lender's notch to version 2, the borrower's first meld of the index's active version builds
          version 2 in every meld form, and its next meld builds it again.
    """
    world = World("index_link_borrower_follows_notch_" + form)
    world.borrower.add_index_to_contract(index=world.index, conduit=world.lender, permissions="create")
    assert world.borrower.meld(spell_id=world.v1_id).version == 1

    world.lender.notch_spell(spell_index=world.index, spell_id=world.v2_id)

    assert world.borrower_meld(form).version == 2
    assert world.borrower_meld(form).version == 2
    world.cleanup()


def test_a_borrower_granted_the_parked_version_melds_it_after_the_lenders_notch() -> None:
    """
    Regression (C9 of #209): a version grant of the parked version, reactivated by the notch, failed the same way.

    Contract:
        - The borrower is granted version 1 and the parked version 2; after the lender's notch to version 2 its meld of
          version 2 by spell_id builds it.
    """
    world = World("granted_borrower_follows_notch")
    world.borrower.add_spell_to_contract(spell_id=world.v1_id, conduit=world.lender, permissions="create")
    world.borrower.add_spell_to_contract(spell_id=world.v2_id, conduit=world.lender, permissions="create")
    assert world.borrower.meld(spell_id=world.v1_id).version == 1

    world.lender.notch_spell(spell_index=world.index, spell_id=world.v2_id)

    assert world.borrower.meld(spell_id=world.v2_id).version == 2
    world.cleanup()


def test_the_lenders_own_meld_of_the_notched_version_is_unchanged() -> None:
    """
    The lender's side of the notch is untouched: its first meld of the version compiles and builds it, and the
    borrower then builds it too.

    Contract:
        - After the notch the lender's meld of version 2 builds it, and so does the borrower's.
    """
    world = World("lender_meld_unchanged")
    world.borrower.add_index_to_contract(index=world.index, conduit=world.lender, permissions="create")
    assert world.borrower.meld(spell_id=world.v1_id).version == 1

    world.lender.notch_spell(spell_index=world.index, spell_id=world.v2_id)

    assert world.lender.meld(spell_id=world.v2_id).version == 2
    assert world.borrower.meld(spell_id=world.v2_id).version == 2
    world.cleanup()
