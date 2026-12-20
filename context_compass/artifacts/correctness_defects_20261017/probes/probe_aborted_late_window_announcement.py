"""
Probe: an aborted late bind window and the consumers waiting on what it bound (GitHub #209, note 7891961437).

An aborted bind window undoes nothing - the spells it bound stay registered - but it skips the commit, and the
commit's dirty marker (`ChangeControlManager._default_dirty_marker`) is what announces the window's new frame keys to
the Book's consumers waiting on them. This probe late-binds English under the Greeter protocol in three worlds - its
window committed, aborted by the window's body, and aborted by a second bind in the window that is refused - and
melds two consumers that have waited on a Greeter since conjure: Speaker (one Greeter; refused, nothing provided one)
and Choir (a list of Greeters; built empty). For each world it prints what the melds return or raise and the
incidents an agent would read: before the late bind, after it, and after `validate_resolution()`, the agent's repair.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`.
"""
import platform
from typing import Callable, Protocol

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The frame both consumers wait on."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The provider each world late-binds."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class Welsh:
    """A second Greeter, whose bind at English's signature is refused and so aborts the window it runs in."""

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


class ProbeWorld:
    """One dynamic frame with caching off: Seed, Speaker and Choir bound before conjure, then conjured."""

    def __init__(self, frame: str) -> None:
        """
        Build and conjure the world in `frame`.

        Args:
            frame: The frame's name, one per world.
        """
        self.book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.book.bind(spell=Seed, existence=Existence.many, permissions="create")
        self.speaker_id = self.book.bind(spell=Speaker, existence=Existence.many, permissions="create")
        self.choir_id = self.book.bind(spell=Choir, existence=Existence.many, permissions="create")
        self.root = self.book.conjure(dynamic=True, name=f"{frame}-root")

    def bind_greeter(self, spell: type) -> str:
        """
        Late-bind `spell` under the Greeter protocol, at the binding name every world uses.

        Args:
            spell: English, or Welsh to be refused at English's signature.

        Returns:
            str: The bound spell's id.
        """
        return self.book.bind(
            spell=spell, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
        )

    def describe(self) -> str:
        """
        Meld both consumers and read the root conduit's incidents.

        Returns:
            str: Three indented lines: Speaker's meld, Choir's meld, the incidents.
        """
        speaker = self._meld(self.speaker_id, lambda built: type(built.greeter).__name__)
        choir = self._meld(self.choir_id, lambda built: str([type(greeter).__name__ for greeter in built.greeters]))
        records = self.root._list_incidents(None)
        incidents = "none" if not records else "; ".join(
            f"{record.kind}/{record.status} {record.summary.splitlines()[0][:80]}" for record in records
        )
        return f"    Speaker: {speaker}\n    Choir:   {choir}\n    incidents: {incidents}"

    def _meld(self, spell_id: str, show: Callable[[object], str]) -> str:
        """
        Meld one consumer and say what happened.

        Args:
            spell_id: The consumer's spell id.
            show: What to print of the built object.

        Returns:
            str: "builds with ..." or "raises <Error>: <its first line>".
        """
        try:
            return "builds with " + show(self.root.meld(spell_id=spell_id))
        except Exception as error:
            return f"raises {type(error).__name__}: {str(error).splitlines()[0][:100] if str(error) else ''}"


def reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def run_world(label: str, how: str) -> None:
    """
    Run one world: describe it, late-bind English the way `how` says, describe it again, repair, describe again.

    Args:
        label: The world's heading.
        how: "committed" (English's own window), "body" (the window's body raises) or "refused_bind" (Welsh's bind
            at English's signature is refused inside the window).
    """
    reset_world()
    world = ProbeWorld(f"probe_aborted_late_window_{how}")
    print(f"[{label}]")
    print("  before the late bind:")
    print(world.describe())
    if how == "committed":
        world.bind_greeter(English)
        print("  late bind of English in its own window: committed")
    else:
        try:
            with world.book.transaction("bind"):
                world.bind_greeter(English)
                if how == "body":
                    raise RuntimeError("the window's body raises")
                world.bind_greeter(Welsh)
        except RuntimeError as error:
            print(f"  late bind of English, then the window aborted on: {str(error).splitlines()[0][:100]}")
    english_bound = world.book._spells_by_id.get(Bind.spell_id_inspector(English)) is not None
    print(f"  English still bound: {english_bound}")
    print("  after the late bind:")
    print(world.describe())
    try:
        world.root.validate_resolution()
        print("  validate_resolution(): returned")
    except Exception as error:
        print(f"  validate_resolution() raises {type(error).__name__}: {str(error).splitlines()[0][:100]}")
    print("  after validate_resolution():")
    print(world.describe())
    world.root.cleanup()


def main() -> None:
    """Run the three worlds and print their results."""
    print(f"melder {__version__}  Python {platform.python_version()}")
    run_world("committed window", "committed")
    run_world("window aborted by its body", "body")
    run_world("window aborted by a refused second bind", "refused_bind")


if __name__ == "__main__":
    main()
