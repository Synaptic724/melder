"""
Probe (patch documents of #372, 2026-12-15; read-only, melder 0.2.8334): which lineages a notch's
`mark_dependents_for_revalidation` returns (spellbook.py:4642, discarded today), in which Book each is registered,
and what validity each holds right after the notch - for a notch to a broken version and to a sound one.

World (the C15 probe's): one dynamic frame, caching off. The lender Book binds English (Greeter, 'greeter'), Listener
(needs a Greeter) and Audience (needs a Listener). A borrower Book binds Speaker (needs a Greeter) and contracts the
lender's index. Everything is melded once. Then the lender notches to SelfMade (broken: its Greeter resolves to
itself) and, in a fresh world, to Spanish (sound). The registry's owner map is read privately here
(`_index_owner_spellbook_id`); the patch's `owner_spellbook_id` would be its public read.
"""
import sys
from typing import Any, Dict, List, Protocol, Set

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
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
    """The first version."""

    def greet(self) -> str:
        """Return hello."""
        return "hello"


class Spanish:
    """A sound second version."""

    def greet(self) -> str:
        """Return hola."""
        return "hola"


class SelfMade:
    """Broken once active: its Greeter parameter resolves to itself."""

    def __init__(self, other: Greeter) -> None:
        """Keep the other greeter."""
        self.other = other

    def greet(self) -> str:
        """Never reached."""
        return "self"


class Listener:
    """A dependent of the index in the lender's Book."""

    def __init__(self, greeter: Greeter) -> None:
        """Keep the greeter."""
        self.greeter = greeter


class Audience:
    """A dependent two hops from the index."""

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


def run(target: Any) -> None:
    """Build the world, notch to `target`, print what the marking returned."""
    _reset()
    frame = f"probe_notch_marked_{target.__name__.lower()}"
    lender_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    lender_book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                       system_caching_enabled=False)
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
        borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    original = SpellSystemStates.mark_dependents_for_revalidation
    calls: List[Set[str]] = []

    def recording(states: SpellSystemStates, index_ids: Any) -> Set[str]:
        """Record what the marking returns."""
        result = original(states, index_ids)
        calls.append(set(result))
        return result

    try:
        lender.meld(spell_id=listener_id)
        lender.meld(spell_id=audience_id)
        borrower.meld(spell_id=speaker_id)
        target_id = lender.bind_inactive(spell=target, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                         existence=Existence.many, permissions="create")
        states = lender_book._spell_system_states
        names: Dict[str, str] = {}
        for book, label in ((lender_book, "lender"), (borrower_book, "borrower")):
            for spell_id, name in ((english_id, "English index"), (listener_id, "Listener"),
                                   (audience_id, "Audience"), (speaker_id, "Speaker")):
                spell = book.find_spell_by_spell_id(spell_id)
                if spell is not None:
                    names[spell.spell_index.id] = name
        lender_id, borrower_id = lender_book._id, borrower_book._id
        SpellSystemStates.mark_dependents_for_revalidation = recording
        try:
            lender.notch_spell(spell_index=index, spell_id=target_id)
            outcome = "returned"
        except Exception as error:
            outcome = f"{type(error).__name__}: {str(error).splitlines()[0][:90]}"
        finally:
            SpellSystemStates.mark_dependents_for_revalidation = original
        print(f"notch to {target.__name__}: {outcome}")
        print(f"  marking calls during the notch: {len(calls)}")
        for number, marked in enumerate(calls, start=1):
            rows = []
            for index_id in sorted(marked, key=lambda item: names.get(item, item)):
                owner = states._index_owner_spellbook_id.get(index_id)
                owner_label = {lender_id: "lender", borrower_id: "borrower"}.get(owner, str(owner))
                state = states.get_by_index_id(index_id)
                validity = state.validity.value if state is not None else None
                rows.append(f"{names.get(index_id, index_id[:10])} (owner {owner_label}, {validity})")
            print(f"  call {number} returned: {rows}")
    finally:
        borrower.cleanup()
        lender.cleanup()
        _reset()


print(f"python {sys.version.split()[0]} | GIL enabled: {sys._is_gil_enabled()}")
run(SelfMade)
run(Spanish)
