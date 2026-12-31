"""
Proof (GitHub #209, notes 7892471758 and 7893063255): a late scan that stops at a refused declaration leaves the one
it did bind unannounced to the consumers waiting on it, and the fixed module cannot simply be scanned again.

Nothing is patched. The world is one dynamic frame with caching off: Seed, Speaker (one Greeter) and Choir (a list of
Greeters) are bound before conjure, so both consumers have waited on a Greeter since conjure. The module declares
English and Welsh with `scan_bind` at one address (the Greeter protocol, binding name "greeter") - a mistake bind
refuses, since a frame serves one active spell per address (P07 in
tests/integration/melder/aether/conduit/test_one_active_spell_per_address_integration.py pins that refusal). The live
root's scan binds English, is refused at Welsh, and raises.

The assertions pin what melder does on 0.2.8343, not what it should do.

Run from the repository root: python -X gil=0 -m pytest <this file> -q -p no:cacheprovider
"""
from types import ModuleType
from typing import Iterator, List, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.bind.scan import scan_bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError


class Greeter(Protocol):
    """The frame both consumers wait on."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class EnglishGreeter:
    """The base of the English declaration."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class WelshGreeter:
    """The base of the Welsh declaration."""

    def greet(self) -> str:
        """Return the Welsh greeting."""
        return "helo"


class Seed:
    """Bound before conjure, beside the two consumers."""


class Speaker:
    """A consumer of one Greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter it is built with.

        Args:
            greeter: The Greeter the Book resolves.
        """
        self.greeter = greeter


class Choir:
    """A consumer of every Greeter the Book holds."""

    def __init__(self, greeters: list[Greeter]) -> None:
        """
        Keep the greeters it is built with.

        Args:
            greeters: Every Greeter the Book resolves.
        """
        self.greeters = greeters


class ScanWorld:
    """One dynamic frame with caching off: Seed, Speaker and Choir bound before conjure, then conjured."""

    def __init__(self, frame: str) -> None:
        """
        Build and conjure the world in `frame`.

        Args:
            frame: The frame's name, one per test.
        """
        self.book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.book.bind(spell=Seed, existence=Existence.many, permissions="create")
        self.speaker_id = self.book.bind(spell=Speaker, existence=Existence.many, permissions="create")
        self.choir_id = self.book.bind(spell=Choir, existence=Existence.many, permissions="create")
        self.root = self.book.conjure(dynamic=True, name=f"{frame}-root")

    def speaker_greeter(self) -> str:
        """
        Meld Speaker and name the class of the greeter it was built with.

        Returns:
            str: The greeter's class name.
        """
        return type(self.root.meld(spell_id=self.speaker_id).greeter).__name__

    def choir_greeters(self) -> List[str]:
        """
        Meld Choir and name the classes of the greeters it was built with.

        Returns:
            List[str]: The greeters' class names, in the order Choir holds them.
        """
        return [type(greeter).__name__ for greeter in self.root.meld(spell_id=self.choir_id).greeters]

    def incident_kinds(self) -> List[str]:
        """
        Read the kinds of the incidents an agent would see through the root conduit.

        Returns:
            List[str]: One kind per incident, open or resolved.
        """
        return [record.kind for record in self.root._list_incidents(None)]

    def is_bound(self, declaration: type) -> bool:
        """
        Say whether the Book holds `declaration`.

        Args:
            declaration: A scanned class.

        Returns:
            bool: True when the Book holds the declaration's spell id.
        """
        return self.book.find_spell_by_spell_id(Bind.spell_id_inspector(declaration)) is not None


def _declare(name: str, base: type, module_name: str, binding_name: str) -> type:
    """
    Declare a fresh subclass of `base` for a scanned module, under the Greeter protocol.

    Args:
        name: The declaration's class name.
        base: The class it extends.
        module_name: Its module (a scan refuses re-exports, so `__module__` must name the scanned module).
        binding_name: Its binding name.

    Returns:
        type: The declaration, carrying its `scan_bind` metadata.
    """
    declaration = type(name, (base,), {"__module__": module_name})
    scan_bind(existence="many", permissions="create", spellframe=Greeter, binding_name=binding_name)(declaration)
    return declaration


def _greeter_module(module_name: str, with_welsh: bool) -> Tuple[ModuleType, type]:
    """
    Build a module declaring English, and Welsh at English's address when `with_welsh`.

    Args:
        module_name: The module's name.
        with_welsh: Whether to declare Welsh at the same address, after English.

    Returns:
        Tuple[ModuleType, type]: The module and its English declaration.
    """
    module = ModuleType(module_name)
    english = _declare("English", EnglishGreeter, module_name, "greeter")
    setattr(module, "English", english)
    if with_welsh:
        setattr(module, "Welsh", _declare("Welsh", WelshGreeter, module_name, "greeter"))
    return module, english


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


def test_a_late_scan_stops_at_the_refused_declaration_and_keeps_the_one_it_bound() -> None:
    """A late scan binds English, is refused at Welsh (one active spell per address), and raises; English stays."""
    world = ScanWorld("scan_stops_at_refusal")
    module, english = _greeter_module("scan_stops_at_refusal_module", with_welsh=True)

    with pytest.raises(RuntimeError, match="Binding signature already active in this frame"):
        world.root.scan(module)

    assert world.is_bound(english)
    assert not world.is_bound(getattr(module, "Welsh"))
    world.root.cleanup()


def test_a_clean_late_scan_tells_the_waiting_consumers() -> None:
    """Control: a scan of English alone commits, and both waiting consumers are built with English."""
    world = ScanWorld("scan_tells_consumers")
    with pytest.raises(UnresolvedInputError):
        world.speaker_greeter()
    assert world.choir_greeters() == []
    module, _english = _greeter_module("scan_tells_consumers_module", with_welsh=False)

    world.root.scan(module)

    assert world.speaker_greeter() == "English"
    assert world.choir_greeters() == ["English"]
    world.root.cleanup()


def test_after_a_stopped_scan_the_waiting_consumers_are_not_told_and_no_incident_opens() -> None:
    """
    English is bound by the stopped scan, but Speaker still raises UnresolvedInputError, Choir is still built with no
    greeter, and no incident points an agent at either; validate_resolution() repairs both.
    """
    world = ScanWorld("scan_consumers_not_told")
    with pytest.raises(UnresolvedInputError):
        world.speaker_greeter()
    assert world.choir_greeters() == []
    module, english = _greeter_module("scan_consumers_not_told_module", with_welsh=True)

    with pytest.raises(RuntimeError, match="Binding signature already active in this frame"):
        world.root.scan(module)

    assert world.is_bound(english)
    with pytest.raises(UnresolvedInputError):
        world.speaker_greeter()
    assert world.choir_greeters() == []
    assert world.incident_kinds() == []

    world.root.validate_resolution()
    assert world.speaker_greeter() == "English"
    assert world.choir_greeters() == ["English"]
    world.root.cleanup()


def test_scanning_the_fixed_module_again_is_refused_at_the_declaration_already_bound() -> None:
    """After the stopped scan Welsh is moved to its own binding name; scanning again raises at English."""
    world = ScanWorld("scan_rescan_refused")
    module, english = _greeter_module("scan_rescan_refused_module", with_welsh=True)
    with pytest.raises(RuntimeError, match="Binding signature already active in this frame"):
        world.root.scan(module)
    fixed_welsh = _declare("Welsh", WelshGreeter, module.__name__, "welsh")
    setattr(module, "Welsh", fixed_welsh)

    with pytest.raises(SpellIdCollisionError):
        world.root.scan(module)

    assert world.is_bound(english)
    assert not world.is_bound(fixed_welsh)
    world.root.cleanup()
