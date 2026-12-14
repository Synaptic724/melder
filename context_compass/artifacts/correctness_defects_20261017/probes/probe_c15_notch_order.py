"""
Probe (C15 of #209, 0.2.8334): what a notch to a broken version flags, and what each meld does after it.

World: one dynamic frame, caching off. The lender Book binds English (Greeter, 'greeter'), Listener (needs a Greeter)
and Audience (needs a Listener - two hops from the index). A borrower Book binds Speaker (needs a Greeter) and
contracts the lender's index. Everything is melded once (objects built with English), then SelfMade - broken: it
needs a Greeter, which once it is active is itself - is staged and notched to. The probe prints, for every lineage
and Book, the flags right after the notch, then what each meld does, then notches back and melds again.
"""
from typing import Any, Protocol

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state import SpellState
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The contract."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The sound version."""

    def greet(self) -> str:
        """Return hello."""
        return "hello"


class SelfMade:
    """Broken once active: its Greeter parameter resolves to itself."""

    def __init__(self, other: Greeter) -> None:
        """Keep the other greeter."""
        self.other = other

    def greet(self) -> str:
        """Never reached."""
        return "self"


class Listener:
    """A dependent of the index in the lender's own Book."""

    def __init__(self, greeter: Greeter) -> None:
        """Keep the greeter."""
        self.greeter = greeter


class Audience:
    """A dependent two hops from the index (it needs a Listener)."""

    def __init__(self, listener: Listener) -> None:
        """Keep the listener."""
        self.listener = listener


class Speaker:
    """The borrower Book's consumer of the lender's index."""

    def __init__(self, greeter: Greeter) -> None:
        """Keep the greeter."""
        self.greeter = greeter


def _reset() -> None:
    """Fresh singletons."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _flags(book: Spellbook, spell_id: str) -> str:
    """The lineage's validity and flags for a spell_id of `book`."""
    spell = book.find_spell_by_spell_id(spell_id)
    state = book._spell_system_states.get_by_index_id(spell.spell_index.id)
    flags = [member.value for member in SpellState if state.has_flag(member)]
    return f"validity={state.validity.value} flags={flags}"


def _try(label: str, call: Any) -> None:
    """Run one meld and print what it did."""
    try:
        result = call()
        print(f"  {label}: built -> {result}")
    except Exception as error:
        first = str(error).splitlines()[0]
        print(f"  {label}: {type(error).__name__}: {first[:170]}")


def main() -> None:
    """Run the scenario and print each step."""
    _reset()
    frame = "probe_c15_order"
    lender_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    lender_book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    borrower_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    english_id = lender_book.bind(spell=English, spellframe=Greeter, binding_name="greeter",
                                  existence=Existence.many, permissions="create")
    listener_id = lender_book.bind(spell=Listener, existence=Existence.many, permissions="create")
    audience_id = lender_book.bind(spell=Audience, existence=Existence.many, permissions="create")
    speaker_id = borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
    lender = lender_book.conjure(dynamic=True, name="lender")
    borrower = borrower_book.conjure(dynamic=True, name="borrower")
    lender.link(borrower)
    index = lender_book.find_spell_by_spell_id(english_id).spell_index
    with borrower.transaction("link", conduits=[borrower, lender]):
        assert borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    try:
        print("1. Everything melded once, built with English:")
        old_listener = lender.meld(spell_id=listener_id)
        old_audience = lender.meld(spell_id=audience_id)
        old_speaker = borrower.meld(spell_id=speaker_id)
        print("  listener/audience/speaker greet:", old_listener.greeter.greet(),
              old_audience.listener.greeter.greet(), old_speaker.greeter.greet())
        broken_id = lender.bind_inactive(spell=SelfMade, spell_index=index, spellframe=Greeter,
                                         binding_name="greeter", existence=Existence.many, permissions="create")
        print("2. notch_spell to SelfMade (never compiled, broken):")
        try:
            lender.notch_spell(spell_index=index, spell_id=broken_id)
            print("  notch returned without an error")
        except Exception as error:
            print(f"  {type(error).__name__}: {str(error).splitlines()[0][:200]}")
        selfmade = lender_book.find_spell_by_spell_id(broken_id)
        print("3. State right after the call returned:")
        print("  index selects:", "SelfMade" if index.selected_spell_id == broken_id else index.selected_spell_id)
        print("  SelfMade phase-4 checked:", selfmade.validation_result_phase4 is not None,
              "is_broken:", selfmade.is_broken)
        print("  Greeter index lineage:", _flags(lender_book, broken_id))
        print("  Listener lineage (lender, 1 hop):", _flags(lender_book, listener_id))
        print("  Audience lineage (lender, 2 hops):", _flags(lender_book, audience_id))
        print("  Speaker lineage (borrower):", _flags(borrower_book, speaker_id))
        print("  borrower's active copy:", sorted(borrower_book._contracted_spells_by_id.get(lender._id, {})) ==
              [broken_id] and "SelfMade" or "other")
        print("  lender Book validation flag:", lender_book._spellbook_validation_required,
              "| borrower Book validation flag:", borrower_book._spellbook_validation_required)
        print("  late-bind marks:", dict(lender_book._spell_system_states.late_bind_thread_ids))
        print("4. Objects built before the notch are untouched:",
              old_listener.greeter.greet(), old_audience.listener.greeter.greet(), old_speaker.greeter.greet())
        print("5. Melds after the notch (nothing is built until a meld asks):")
        _try("lender meld of the index address", lambda: lender.meld(spellframe=Greeter, binding_name="greeter"))
        _try("lender meld Listener", lambda: lender.meld(spell_id=listener_id))
        _try("lender meld Audience", lambda: lender.meld(spell_id=audience_id))
        _try("borrower meld Speaker", lambda: borrower.meld(spell_id=speaker_id))
        print("  after those melds:")
        print("    Listener lineage:", _flags(lender_book, listener_id))
        print("    Audience lineage:", _flags(lender_book, audience_id))
        print("    Speaker lineage:", _flags(borrower_book, speaker_id))
        print("6. notch_spell back to English:")
        _try("notch back", lambda: lender.notch_spell(spell_index=index, spell_id=english_id).spell_name)
        _try("lender meld Listener", lambda: lender.meld(spell_id=listener_id).greeter.greet())
        _try("lender meld Audience", lambda: lender.meld(spell_id=audience_id).listener.greeter.greet())
        _try("borrower meld Speaker", lambda: borrower.meld(spell_id=speaker_id).greeter.greet())
        print("  Listener lineage:", _flags(lender_book, listener_id))
        print("  Speaker lineage:", _flags(borrower_book, speaker_id))
    finally:
        borrower.cleanup()
        lender.cleanup()
        _reset()


main()
