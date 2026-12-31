"""
Probe: which consumers are told when a provider comes or goes. It starts from a consumer refused because two providers
compete, after one of them goes away (GitHub #209, side finding (6) of note 7751959227; cell D1 of the watcher matrix
on #221), and follows the same marks one level up, to what depends on the consumers they reach.

Mid needs one Greeter and Top needs Mid. With two Greeters bound, Mid's check refuses it with AMBIGUOUS_PROVIDER, whose
message offers "bind only one provider of this type" as a way out. This probe takes that way out and then melds Mid and
Top again.

Part 1, one Book: English serves Mid and Top, Spanish is late-bound beside it, `validate_resolution()` refuses Mid,
both consumers are melded during the refusal, and `cleanup_spell` disposes Spanish. Four runs of the same world
differ only in what follows the cleanup:
    today           - nothing;
    marked          - the call a bind's commit makes for an arriving provider, made for the departed one: the watchers
                      of its frame key are marked (`Spellbook._mark_collection_dependents_dirty`);
    marked, walked  - the same mark, and the registry's downstream walk from the consumers it marked
                      (`SpellSystemStates.mark_dependents_for_revalidation`);
    validated       - `validate_resolution()`, the agent's repair today.
Part 2, one Book: Mid is late-bound while both providers are there, so its own bind refuses it; then Spanish is
disposed.
Part 3, one Book: Spanish comes and goes with no check in between.
Part 4, two Books: Spanish reaches Mid's Book as a borrowed copy and leaves by each way a copy can leave, or is Mid's
Book's own and leaves by an ownership transfer.
Part 5, one Book: Top is checked while Mid is refused - bound then, or re-gated by a notch of English - so it is
refused too; Spanish is then disposed, and the runs differ as in part 1.
Part 6, one Book: a provider arrives, which marks its watchers today - Choir, a list of Greeters, and Mid, waiting for
its first Greeter. Stage needs Choir and Top needs Mid; only the consumer one level up is melded.
Part 7, two Books: part 5's notch world, Spanish leaving by an ownership transfer, which announces it today - what
Top's incident says beside what Top's meld does.
Part 8, one Book: Choir is a singleton and nothing is built before Spanish arrives; Stage or Choir is melded first.

Only public verbs change the worlds; the marks of parts 1, 5, 6, 7 and 8 are the candidate fix, applied from here
with src untouched.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`.
"""
import platform
import re
from typing import Callable, Dict, List, Optional, Protocol

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The contract both providers are bound under."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The provider that stays."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class EnglishAgain:
    """A second version of English's index, for part 5's notch."""

    def greet(self) -> str:
        """Return the second English greeting."""
        return "hello again"


class Spanish:
    """The competing provider, which goes away."""

    def greet(self) -> str:
        """Return the Spanish greeting."""
        return "hola"


class Mid:
    """Needs one Greeter, so two of them break it."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter it is built with.

        Args:
            greeter: The Greeter its Book resolves.
        """
        self.greeter = greeter


class Top:
    """Needs Mid, so it is refused while Mid is."""

    def __init__(self, mid: Mid) -> None:
        """
        Keep the Mid it is built with.

        Args:
            mid: The Mid its Book resolves.
        """
        self.mid = mid


class Choir:
    """Takes every Greeter its Book holds."""

    def __init__(self, greeters: list[Greeter]) -> None:
        """
        Keep the greeters it is built with.

        Args:
            greeters: Every Greeter its Book resolves.
        """
        self.greeters = greeters


class Stage:
    """Needs a Choir."""

    def __init__(self, choir: Choir) -> None:
        """
        Keep the choir it is built with.

        Args:
            choir: The Choir its Book resolves.
        """
        self.choir = choir


class World:
    """One dynamic Book with caching off, its root conduit, and the ids of what it bound."""

    def __init__(self, frame: str, name: str, *, first: bool = True) -> None:
        """
        Build an empty, unconjured Book in `frame`.

        Args:
            frame: The frame's name.
            name: The root conduit's name, given at conjure.
            first: True for the frame's first Book, which sets the frame dynamic with caching off.
        """
        self.frame = frame
        self.name = name
        self.book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        if first:
            self.book.configure_aether_frame(
                system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
            )
        self.ids: Dict[str, str] = {}
        self.lineages: Dict[str, str] = {}
        self.root: Optional[Conduit] = None

    def bind(self, spell: type, existence: Existence = Existence.many) -> Optional[str]:
        """
        Bind one of the probe's classes; a provider goes under Greeter at its own lowercase name.

        Args:
            spell: The class.
            existence: Its existence; every class but part 8's Choir is `many`.

        Returns:
            Optional[str]: None when the bind returned, else the codes its report carries.
        """
        where = {"spellframe": Greeter, "binding_name": spell.__name__.lower()} if spell in (English, Spanish) else {}
        try:
            self.ids[spell.__name__] = self.book.bind(
                spell=spell, existence=existence, permissions="create", **where,
            )
            return None
        except Exception as error:
            [bound] = [held for held in self.book._spells_by_id.values() if held.spell_name == spell.__name__]
            self.ids[spell.__name__] = bound.spell_id
            return codes_of(error)

    def conjure(self) -> "World":
        """
        Conjure the Book's root conduit.

        Returns:
            World: This world.
        """
        self.root = self.book.conjure(dynamic=True, name=self.name)
        return self

    def remember_lineages(self) -> None:
        """Keep each bound spell's index id, so an incident can be named after its spell is gone."""
        for name, spell_id in self.ids.items():
            spell = self.book._spells_by_id.get(spell_id)
            if spell is not None:
                self.lineages[spell.spell_index.id] = name

    def validate(self) -> str:
        """
        Run the agent's check.

        Returns:
            str: "returns", or "raises" with the codes its report carries.
        """
        return outcome(lambda: "returns" if self.root.validate_resolution() is not None else "returns None")

    def meld(self, name: str) -> str:
        """
        Meld one consumer by its spell id.

        Args:
            name: "Mid", "Top", "Choir" or "Stage".

        Returns:
            str: "builds with <the greeters it ends in>", or "refused" with the codes of the report.
        """
        def build() -> str:
            built = self.root.meld(spell_id=self.ids[name])
            if name in ("Choir", "Stage"):
                choir = built if name == "Choir" else built.choir
                return "builds with " + str(sorted(type(greeter).__name__ for greeter in choir.greeters))
            return "builds with " + type(built.greeter if name == "Mid" else built.mid.greeter).__name__
        return outcome(build)

    def incidents(self) -> str:
        """
        Read the incidents an agent would list for this Book.

        Returns:
            str: "<spell>: <kind> <status> (<resolved by>)" for each, or "none".
        """
        listed: List[str] = []
        for record in self.root._list_incidents(None):
            name = self.lineages.get(record.spell_index_id, record.spell_index_id)
            how = f" ({record.resolved_by})" if record.resolved_by else ""
            listed.append(f"{name}: {record.kind} {record.status}{how}")
        return "; ".join(listed) if listed else "none"


def codes_of(error: Exception) -> str:
    """
    Reduce an error to what matters here.

    Args:
        error: The error raised.

    Returns:
        str: The bracketed validation codes of its report and whether it still names Spanish, or its type and first
            line.
    """
    text = str(error)
    codes = sorted(set(re.findall(r"\[([A-Za-z_]{8,})\]", text)))
    if "No validation error was recorded" in text:
        codes.append("no validation error was recorded")
    if not codes:
        return f"{type(error).__name__}: {text.splitlines()[0][:110] if text else ''}"
    return ", ".join(codes) + (" naming Spanish" if "Spanish at" in text else "")


def outcome(action: Callable[[], str]) -> str:
    """
    Run one step and say how it ended.

    Args:
        action: The step; it returns its own success text.

    Returns:
        str: The success text, or "refused: " and the codes of the error.
    """
    try:
        return action()
    except Exception as error:
        return "refused: " + codes_of(error)


def reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def refused_world(frame: str) -> World:
    """
    Part 1's world up to the cleanup: Mid and Top served by English, then refused because Spanish joined.

    Args:
        frame: The frame's name.

    Returns:
        World: The world, both consumers refused and melded during the refusal.
    """
    world = World(frame, f"{frame}-root")
    for spell in (English, Mid, Top):
        world.bind(spell)
    world.conjure()
    print(f"    before Spanish:      Mid {world.meld('Mid')}; Top {world.meld('Top')}")
    world.bind(Spanish)
    world.remember_lineages()
    print(f"    Spanish late-bound:  validate_resolution() {world.validate()}")
    print(f"    during the refusal:  Mid {world.meld('Mid')}; Top {world.meld('Top')}")
    return world


def part_one() -> None:
    """Dispose the competing provider in one Book, four times: today, marked, marked and walked, validated."""
    print("PART 1 - one Book: Spanish joins, Mid is refused, cleanup_spell disposes Spanish")
    for label in ("today", "marked", "marked, walked", "validated"):
        reset_world()
        print(f"  [{label}]")
        world = refused_world(f"competitor_{label.replace(', ', '_')}")
        frame_key = world.book._spells_by_id[world.ids["Spanish"]].key[0]
        world.root.cleanup_spell(spell_id=world.ids["Spanish"])
        if label == "marked":
            world.book._mark_collection_dependents_dirty({frame_key})
        elif label == "marked, walked":
            states = world.book._spell_system_states
            woken = states.mark_collection_dependents_dirty(spellbook_id=world.book._id, frame_keys={frame_key})
            walked = states.mark_dependents_for_revalidation(woken)
            print(f"    marks:               {sorted(world.lineages[one] for one in woken)}, then "
                  f"{sorted(world.lineages[one] for one in walked)}")
        elif label == "validated":
            print(f"    after the cleanup:   validate_resolution() {world.validate()}")
        print(f"    after the cleanup:   incidents: {world.incidents()}")
        print(f"    after the cleanup:   Mid {world.meld('Mid')}; Top {world.meld('Top')}")
        print(f"    in the end:          incidents: {world.incidents()}")
        world.root.cleanup()


def part_two() -> None:
    """Bind Mid while both providers are there; its bind refuses it, and disposing Spanish follows the report."""
    print("PART 2 - one Book: Mid is bound while both providers are there")
    reset_world()
    world = World("competitor_at_bind", "competitor_at_bind-root")
    world.bind(English)
    world.bind(Spanish)
    world.conjure()
    print(f"    late bind of Mid:    refused: {world.bind(Mid)}")
    world.remember_lineages()
    world.root.cleanup_spell(spell_id=world.ids["Spanish"])
    print(f"    after the cleanup:   Mid {world.meld('Mid')}")
    print(f"    in the end:          incidents: {world.incidents()}")
    world.root.cleanup()


def part_three() -> None:
    """Let Spanish come and go with nothing checking Mid in between."""
    print("PART 3 - one Book: Spanish comes and goes, nothing checks Mid in between")
    reset_world()
    world = World("competitor_unnoticed", "competitor_unnoticed-root")
    world.bind(English)
    world.bind(Mid)
    world.conjure()
    world.meld("Mid")
    world.bind(Spanish)
    print(f"    Spanish late-bound:  Mid {world.meld('Mid')}")
    world.root.cleanup_spell(spell_id=world.ids["Spanish"])
    print(f"    after the cleanup:   Mid {world.meld('Mid')}; incidents: {world.incidents()}")
    world.root.cleanup()


def part_four() -> None:
    """Take a borrowed or a transferred competing provider away from Mid's Book by each way it can leave."""
    print("PART 4 - two Books: how else a competing provider can leave Mid's Book")
    for how in ("the lender's cleanup_spell", "remove_spell_from_contract", "remove_index_from_contract",
                "sever_link", "transfer_spell_ownership"):
        reset_world()
        frame = "competitor_" + re.sub("[^a-z]+", "_", how)
        other = World(frame, "other")
        home = World(frame, "home", first=False)
        home.bind(English)
        home.bind(Mid)
        owner = home if how == "transfer_spell_ownership" else other
        owner.bind(Spanish)
        if how == "transfer_spell_ownership":
            other.bind(Top)
            home.ids.pop("Mid")
            home.book.cleanup_spell(spell=[held for held in home.book._spells_by_id.values()
                                           if held.spell_name == "Mid"][0])
        other.conjure()
        home.conjure()
        spanish_id = owner.ids["Spanish"]
        index = owner.book._spells_by_id[spanish_id].spell_index
        if how == "transfer_spell_ownership":
            refused = home.bind(Mid)
        else:
            other.root.link(home.root)
            with home.root.transaction("link", conduits=[home.root, other.root]):
                if how == "remove_index_from_contract":
                    home.root.add_index_to_contract(index=index, conduit=other.root, permissions="create")
                else:
                    home.root.add_spell_to_contract(spell_id=spanish_id, conduit=other.root, permissions="create")
            refused = home.validate()
        during = home.meld("Mid")
        if how == "the lender's cleanup_spell":
            other.root.cleanup_spell(spell_id=spanish_id)
        elif how == "remove_spell_from_contract":
            with home.root.transaction("link", conduits=[home.root, other.root]):
                home.root.remove_spell_from_contract(spell_id=spanish_id, conduit=other.root)
        elif how == "remove_index_from_contract":
            home.root.remove_index_from_contract(index_id=index.id, conduit=other.root)
        elif how == "sever_link":
            other.root.sever_link(home.root)
        else:
            home.root.transfer_spell_ownership(spell=spanish_id, target_conduit=other.root)
        after = home.meld("Mid")
        repaired = home.validate()
        print(f"  [{how}]")
        print(f"    refused by:          {refused}")
        print(f"    during the refusal:  Mid {during}")
        print(f"    after Spanish left:  Mid {after}")
        print(f"    validate_resolution() {repaired}, then Mid {home.meld('Mid')}")
        home.root.cleanup()
        other.root.cleanup()


def part_five() -> None:
    """Check Top while Mid is refused, dispose Spanish, and see whether Top comes back with Mid."""
    print("PART 5 - one Book: Top, which needs Mid, is checked while Mid is refused")
    for how in ("Top bound during the refusal", "Top re-gated by a notch of English"):
        for label in ("today", "marked", "marked, walked", "validated"):
            reset_world()
            frame = "dependent_" + re.sub("[^a-z]+", "_", (how + label).lower())
            world = World(frame, f"{frame}-root")
            for spell in (English, Mid) if how.startswith("Top bound") else (English, Mid, Top):
                world.bind(spell)
            world.conjure()
            for name in ("Mid", "Top"):
                if name in world.ids:
                    world.meld(name)
            world.bind(Spanish)
            if how.startswith("Top bound"):
                refused = world.validate()
                bound = world.bind(Top)
                refused += f"; bind(Top) {'returns' if bound is None else 'refused: ' + bound}"
            else:
                index = world.book._spells_by_id[world.ids["English"]].spell_index
                again = world.root.bind_inactive(
                    spell=EnglishAgain, spell_index=index, spellframe=Greeter, binding_name="english",
                    existence=Existence.many, permissions="create",
                )
                world.root.notch_spell(spell_index=index, spell_id=again)
                refused = "the notch returns"
            world.remember_lineages()
            during = f"Top {world.meld('Top')}; Mid {world.meld('Mid')}; Top again {world.meld('Top')}"
            listed = world.incidents()
            frame_key = world.book._spells_by_id[world.ids["Spanish"]].key[0]
            world.root.cleanup_spell(spell_id=world.ids["Spanish"])
            states = world.book._spell_system_states
            if label.startswith("marked"):
                woken = states.mark_collection_dependents_dirty(spellbook_id=world.book._id, frame_keys={frame_key})
                if label.endswith("walked"):
                    states.mark_dependents_for_revalidation(woken)
            elif label == "validated":
                world.validate()
            print(f"  [{how}; {label}]")
            if label == "today":
                print(f"    refused by:          {refused}")
                print(f"    during the refusal:  {during}")
                print(f"    during the refusal:  incidents: {listed}")
            print(f"    after the cleanup:   Mid {world.meld('Mid')}; Top {world.meld('Top')}")
            print(f"    in the end:          incidents: {world.incidents()}")
            world.root.cleanup()


def walk_from(world: World, name: str) -> None:
    """
    Walk on from one consumer a mark reached, as a contract mark does since 0.2.8250: mark what depends on it.

    Args:
        world: The consumer's world.
        name: The marked consumer.
    """
    lineage = world.book._spells_by_id[world.ids[name]].spell_index.id
    world.book._spell_system_states.mark_dependents_for_revalidation({lineage})


def part_six() -> None:
    """Let a provider arrive, and meld only the consumer one level above the one its arrival marks."""
    print("PART 6 - one Book: a provider arrives; only the consumer one level up is melded")
    for watcher, above, arriving in ((Choir, Stage, Spanish), (Mid, Top, English)):
        for label in ("today", "walked", "validated"):
            reset_world()
            frame = f"arrival_{watcher.__name__.lower()}_{label}"
            world = World(frame, f"{frame}-root")
            if watcher is Choir:
                world.bind(English)
            world.bind(watcher)
            world.bind(above)
            world.conjure()
            before = world.meld(above.__name__)
            world.bind(arriving)
            if label == "walked":
                walk_from(world, watcher.__name__)
            elif label == "validated":
                world.validate()
            after = [world.meld(above.__name__), world.meld(watcher.__name__), world.meld(above.__name__)]
            world.remember_lineages()
            print(f"  [{above.__name__} needs {watcher.__name__}; {arriving.__name__} arrives; {label}]")
            print(f"    before:              {above.__name__} {before}")
            print(f"    after the arrival:   {above.__name__} {after[0]}; {watcher.__name__} {after[1]}; "
                  f"{above.__name__} again {after[2]}")
            print(f"    incidents:           {world.incidents()}")
            world.root.cleanup()


def part_seven() -> None:
    """Transfer Spanish out of part 5's notch world, and hold Top's incident against Top's meld."""
    print("PART 7 - two Books: Spanish leaves by an ownership transfer, which announces it today")
    for label in ("today", "walked"):
        reset_world()
        frame = f"record_{label}"
        home = World(frame, "home")
        for spell in (English, Mid, Top):
            home.bind(spell)
        home.conjure()
        other = World(frame, "other", first=False).conjure()
        home.meld("Top")
        home.bind(Spanish)
        index = home.book._spells_by_id[home.ids["English"]].spell_index
        again = home.root.bind_inactive(
            spell=EnglishAgain, spell_index=index, spellframe=Greeter, binding_name="english",
            existence=Existence.many, permissions="create",
        )
        home.root.notch_spell(spell_index=index, spell_id=again)
        home.remember_lineages()
        during = f"Top {home.meld('Top')}; Mid {home.meld('Mid')}; Top again {home.meld('Top')}"
        home.root.transfer_spell_ownership(spell=home.ids["Spanish"], target_conduit=other.root)
        if label == "walked":
            walk_from(home, "Mid")
        after = f"Mid {home.meld('Mid')}; Top {home.meld('Top')}"
        print(f"  [{label}]")
        print(f"    during the refusal:  {during}")
        print(f"    Spanish transferred: {after}")
        print(f"    incidents:           {home.incidents()}")
        home.root.cleanup()
        other.root.cleanup()


def part_eight() -> None:
    """Bind Spanish before anything is built, and build the singleton Choir through Stage or on its own first."""
    print("PART 8 - one Book: Choir is a singleton, and nothing is built before Spanish arrives")
    for label in ("today", "walked"):
        for order in (("Stage", "Choir"), ("Choir", "Stage")):
            reset_world()
            frame = f"singleton_{label}_{order[0].lower()}"
            world = World(frame, f"{frame}-root")
            world.bind(English)
            world.bind(Choir, Existence.unique)
            world.bind(Stage)
            world.conjure()
            world.bind(Spanish)
            if label == "walked":
                walk_from(world, "Choir")
            print(f"  [{label}] " + "; then ".join(f"{name} {world.meld(name)}" for name in order))
            world.root.cleanup()


def main() -> None:
    """Run the eight parts and print what each step answered."""
    print(f"melder {__version__}  Python {platform.python_version()}")
    part_one()
    part_two()
    part_three()
    part_four()
    part_five()
    part_six()
    part_seven()
    part_eight()


if __name__ == "__main__":
    main()
