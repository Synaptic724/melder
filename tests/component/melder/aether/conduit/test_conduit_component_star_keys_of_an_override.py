"""
Component tests: a key with a star in an `override` reaches the parameter that it names, also on a class that needs
nothing from Melder (GitHub #542, melder 0.2.8370).

Until 0.2.8369, such a class got the key as it stood. `override={"**title": "final"}` raised "unexpected keyword
argument '**title'", and a constructor with `**more` got a value that was called `**title`. As soon as the class had a
dependency, the same key worked.
"""
import marshal
from collections.abc import Iterator
from typing import Any, Dict, List, Tuple, Union

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.manifest_creation_cache import (
    build_package,
    load_creation_context_lazy,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.override_key_resolver import (
    OverrideKeyResolution,
    OverrideKeyResolver,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.site_plan_override_runtime import (
    SitePlanOverrideRuntime,
)
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import World
from tests._threads_beside_changes_support import new_book, reset_aether


class Ink:
    """What `Letter` needs, so that Melder builds `Letter` the long way."""


class Author:
    """A class that nobody binds."""


class Report:
    """A class that needs nothing from Melder."""

    def __init__(self, title: Any = "draft", pages: int = 1) -> None:
        """
        Keep the values.

        Args:
            title: Whatever a test hands in.
            pages: The same.
        """
        self.title = title
        self.pages = pages


class Letter:
    """`Report` with one dependency."""

    def __init__(self, ink: Ink, title: Any = "draft", pages: int = 1) -> None:
        """
        Keep the values.

        Args:
            ink: Filled in by Melder.
            title: Whatever a test hands in.
            pages: The same.
        """
        self.ink = ink
        self.title = title
        self.pages = pages


class Signed:
    """A class whose only parameter has a type that nobody provides."""

    def __init__(self, author: Author) -> None:
        """
        Keep the value.

        Args:
            author: Whatever a test hands in.
        """
        self.author = author


class Commissioned:
    """A class whose only parameter waits for something that nobody lends."""

    def __init__(self, author: Any = SpellContract(spell=Author)) -> None:
        """
        Keep the value.

        Args:
            author: Whatever a test hands in.
        """
        self.author = author


class Collage:
    """A class that takes any other name as well."""

    def __init__(self, title: Any = "draft", **more: Any) -> None:
        """
        Keep the values.

        Args:
            title: Whatever a test hands in.
            **more: Whatever else a test hands in.
        """
        self.title = title
        self.more = more


def write_report(title: Any = "draft") -> Report:
    """
    Make a report, for the case that a function is bound.

    Args:
        title: Whatever a test hands in.

    Returns:
        Report: The new report.
    """
    return Report(title)


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def conjure(*classes: type, existence: str = "many", dynamic: bool = True) -> Conduit:
    """
    Bind classes in a new world, and conjure its root.

    Args:
        *classes: What to bind.
        existence: How long their objects live.
        dynamic: Which kind of world it is.

    Returns:
        Conduit: The root.
    """
    book = new_book("star-keys")
    for bound in classes:
        book.bind(spell=bound, existence=existence)
    return book.conjure(dynamic=dynamic, name="root")


def outcome(root: Conduit, asked: type, payload: Dict[str, Any]) -> Union[Tuple[Any, int], str]:
    """
    Meld a class with an override, and say what came out.

    Args:
        root: Who melds.
        asked: `Report` or `Letter`.
        payload: The override.

    Returns:
        Union[Tuple[Any, int], str]: The title and the pages, or the cause of the error.
    """
    try:
        made = root.meld(asked, override=payload)
    except MeldExecutionError as failed:
        return str(failed.inner)
    return made.title, made.pages


@pytest.mark.parametrize("dynamic", [True, False], ids=["dynamic", "automatic"])
@pytest.mark.parametrize("key", ["**title", "*title"])
@pytest.mark.parametrize(
    "existence", ["many", "unique", "unique_per_conduit", "unique_per_conduit_lineage", "unique_per_spell_space"]
)
def test_a_star_key_reaches_a_class_without_dependencies(existence: str, key: str, dynamic: bool) -> None:
    """The value arrives, whatever the lifetime, and in both kinds of worlds."""
    root = conjure(Report, existence=existence, dynamic=dynamic)

    with root.enter_spellspace() as space:
        melds = space if existence == "unique_per_spell_space" else root
        made = melds.meld(Report, override={key: "final"})

    assert (made.title, made.pages) == ("final", 1)


def test_a_star_key_reaches_an_object_that_a_cluster_shares() -> None:
    """The one lifetime that needs more than a root."""
    world = World("star-keys-cluster")
    root = world.root("lead", {"spell": Report, "existence": "unique_per_conduit_cluster", "permissions": "create"})
    cloud = root.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(root, "team")
    cloud.get_cluster("team").elect_leader(root.id)

    assert root.meld(Report, override={"**title": "final"}).title == "final"


@pytest.mark.parametrize(
    "payload, expected",
    [
        ({"title": "final"}, ("final", 1)),
        ({"**title": "final"}, ("final", 1)),
        ({"*title": "final"}, ("final", 1)),
        ({" ** title ": "final"}, ("final", 1)),
        ({"**title": "final", "**pages": 3}, ("final", 3)),
        ({"**title": "final", "pages": 3}, ("final", 3)),
        ({"**title": "by star", "title": "by name"}, ("by name", 1)),
        ({"title": "by name", "**title": "by star"}, ("by name", 1)),
        ({"**title": "by two", "*title": "by one"}, ("by one", 1)),
        ({"*title": "by one", "**title": "by two"}, ("by one", 1)),
        ({"**nothing": 1}, "No sockets found for broadcast override '**nothing'."),
        ({"*nothing": 1}, "No sockets found for unique override '*nothing'."),
        ({"title": "final", "**nothing": 1}, "No sockets found for broadcast override '**nothing'."),
        ({"**": 1}, "Broadcast override key '**' is missing a parameter name."),
        ({"*": 1}, "Unique override key '*' is missing a parameter name."),
    ],
    ids=lambda value: " ".join(value) if isinstance(value, dict) else "",
)
def test_a_star_key_means_the_same_with_and_without_a_dependency(
        payload: Dict[str, Any],
        expected: Union[Tuple[Any, int], str],
) -> None:
    """One set of rules: what counts more, and what an unknown name says, don't hang on what else the class takes."""
    root = conjure(Ink, Report, Letter)

    assert outcome(root, Letter, payload) == expected
    assert outcome(root, Report, payload) == expected


def test_a_value_by_position_counts_more_than_a_star_key() -> None:
    """As with a dependency: the list names the parameter by its place, and the star only by chance."""
    root = conjure(Ink, Report, Letter)

    letter = root.meld(Letter, override={"__args__": [Ink(), "by place"], "**title": "by star", "**pages": 3})
    report = root.meld(Report, override={"__args__": ["by place"], "**title": "by star", "**pages": 3})

    assert (letter.title, letter.pages) == ("by place", 3)
    assert (report.title, report.pages) == ("by place", 3)


def test_values_by_position_have_to_be_a_list_or_a_tuple() -> None:
    """Also beside a star key. The error says what is wrong with them."""
    root = conjure(Report)

    assert root.meld(Report, override={"__args__": ("by place",), "**pages": 3}).pages == 3
    for payload in ({"__args__": "by place"}, {"__args__": "by place", "**pages": 3}):
        with pytest.raises(RuntimeError, match="__args__ override must be a list or tuple"):
            root.meld(Report, override=payload)


@pytest.mark.parametrize("asked", [Signed, Commissioned])
def test_a_star_key_supplies_what_nobody_provides(asked: type) -> None:
    """Until 0.2.8369, the class still said that `author` was missing. Without the key, it does."""
    root = conjure(asked)
    author = Author()

    assert root.meld(asked, override={"**author": author}).author is author
    assert root.meld(asked, override={"*author": author}).author is author
    with pytest.raises(UnresolvedInputError, match="author"):
        root.meld(asked)


def test_a_constructor_that_takes_any_name_gets_no_starred_one() -> None:
    """A plain name goes into `**more`, as before. One with a star has to name a parameter."""
    root = conjure(Collage)

    assert root.meld(Collage, override={"colour": "red"}).more == {"colour": "red"}
    made = root.meld(Collage, override={"**title": "final", "colour": "red"})
    assert (made.title, made.more) == ("final", {"colour": "red"})
    with pytest.raises(MeldExecutionError) as refused:
        root.meld(Collage, override={"**colour": "red"})
    assert str(refused.value.inner) == "No sockets found for broadcast override '**colour'."


def test_a_star_key_reaches_a_function() -> None:
    """A function that is bound has parameters like a constructor."""
    book = new_book("star-keys")
    book.bind(spell=write_report, existence="unique")
    root = book.conjure(dynamic=True, name="root")

    assert root.meld(write_report, override={"**title": "final"}).title == "final"


def test_a_star_key_reaches_a_class_whose_plan_comes_from_the_cache() -> None:
    """A program that starts again builds from the saved plan, and reads the key there, too."""
    root = conjure(Report)
    spell = next(iter(root._spellbook._spells.values()))
    package = marshal.loads(marshal.dumps(build_package(spell)))
    spell._cleanup_creation_context()
    load_creation_context_lazy(spell, package, publish=True)

    assert root.meld(Report, override={"**title": "final"}).title == "final"


def test_the_same_keys_are_read_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """The next meld with them only looks up what they mean. A key that can't be read is read again."""
    root = conjure(Report)
    resolve = OverrideKeyResolver.resolve
    read: List[Tuple[str, ...]] = []

    def counted(site_graph: Any, keys: Tuple[str, ...], positional_arity: int = 0) -> OverrideKeyResolution:
        """Write down what is read, and read it."""
        read.append(keys)
        return resolve(site_graph, keys, positional_arity)

    monkeypatch.setattr(OverrideKeyResolver, "resolve", counted)

    titles = [root.meld(Report, override={"**title": title}).title for title in ("one", "two", "three")]
    for _ in range(2):
        with pytest.raises(MeldExecutionError):
            root.meld(Report, override={"**nothing": 1})

    assert titles == ["one", "two", "three"]
    assert read == [("**title",), ("**nothing",), ("**nothing",)]


def test_the_same_keys_with_more_values_by_position_are_read_again() -> None:
    """What a star key gets depends on how many values the list has."""
    root = conjure(Report)

    assert root.meld(Report, override={"__args__": [], "**title": "by star"}).title == "by star"
    assert root.meld(Report, override={"__args__": ["by place"], "**title": "by star"}).title == "by place"
    assert root.meld(Report, override={"__args__": [], "**title": "by star"}).title == "by star"


def test_star_keys_go_on_working_when_too_many_sets_were_used(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only so many sets of keys are remembered. Any further one is read each time, and means the same."""
    root = conjure(Collage)
    resolve = OverrideKeyResolver.resolve
    read: List[Tuple[str, ...]] = []

    def counted(site_graph: Any, keys: Tuple[str, ...], positional_arity: int = 0) -> OverrideKeyResolution:
        """Write down what is read, and read it."""
        read.append(keys)
        return resolve(site_graph, keys, positional_arity)

    monkeypatch.setattr(OverrideKeyResolver, "resolve", counted)
    turns = SitePlanOverrideRuntime.MAX_PLANS + 5

    for turn in [*range(turns), *range(turns)]:
        made = root.meld(Collage, override={"**title": turn, f"extra_{turn}": turn})
        assert (made.title, made.more) == (turn, {f"extra_{turn}": turn})

    assert len(read) == turns + 5


def test_the_callers_override_stays_as_it_is() -> None:
    """The same dict can be handed in again."""
    root = conjure(Report)
    payload = {"**title": "final", "pages": 3}

    first = root.meld(Report, override=payload)
    second = root.meld(Report, override=payload)

    assert payload == {"**title": "final", "pages": 3}
    assert (first.title, first.pages) == (second.title, second.pages) == ("final", 3)
