"""
Component tests - a class annotation takes the class that it names, or another version from the same index (#408).

The class's name alone used to decide, so another class of that name arrived without an error. The numbered cases are
those of the design, `constructor_parameters.md`, "What counts as that class"; its tenth, the time of a warm meld, is
measured apart.
"""
import sys
import types
from typing import Any, Callable, Iterator, List, Optional, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import World, pull


def _reset_world() -> None:
    """Replace the process singletons with a fresh Aether and Nexus."""
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def isolated_worlds() -> Iterator[None]:
    """Give each case a fresh world and leave a fresh one behind."""
    _reset_world()
    yield
    _reset_world()


class Modules:
    """Modules of the program, written from source and taken out again after the test."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Keep the patcher that removes the modules."""
        self._monkeypatch = monkeypatch

    def write(self, name: str, source: str) -> types.ModuleType:
        """Make a module from source and let it be imported by its name."""
        module = types.ModuleType(name)
        self._monkeypatch.setitem(sys.modules, name, module)
        exec(source, module.__dict__)
        return module


POOL = "class Pool:\n    pass\n"
STORE = "from work_pools import Pool\nclass Store:\n    def __init__(self, *, pool: Pool):\n        self.pool = pool\n"
CONTRACT = "from typing import Protocol\nclass Greets(Protocol):\n    def greet(self) -> str: ...\n"
SPEAKERS = ("class Speaker:\n    def greet(self) -> str:\n        return 'hi'\n"
            "class Talker:\n    def greet(self) -> str:\n        return 'yo'\n")


@pytest.fixture()
def modules(monkeypatch: pytest.MonkeyPatch) -> Modules:
    """Two modules that each have a class called `Pool`, and two that each have a Protocol called `Greets`."""
    made = Modules(monkeypatch)
    for name in ("work_pools", "garden_pools"):
        made.write(name, POOL)
    for name in ("a_contracts", "b_contracts"):
        made.write(name, CONTRACT)
    made.write("speakers", SPEAKERS)
    return made


def _conjured(*bindings: Tuple[Any, dict], dynamic: bool) -> Tuple[Spellbook, Conduit, List[str]]:
    """
    Bind each spell and conjure.

    Args:
        *bindings: `(spell, bind keyword arguments)` pairs; existence is "unique" when they name none.
        dynamic: Whether the world is dynamic.

    Returns:
        Tuple[Spellbook, Conduit, List[str]]: The Book, its root conduit and the spell ids in bind order.
    """
    book = Spellbook()
    ids = [book.bind(spell=spell, **{"existence": "unique", **options}) for spell, options in bindings]
    conduit = book.conjure(dynamic=True, name="root") if dynamic else book.conjure()
    return book, conduit, ids


def test_a_parameter_is_not_given_another_class_of_the_same_name(modules: Modules) -> None:
    """Case 1: only the other class is bound, so the meld says both and takes an override."""
    garden, stores = sys.modules["garden_pools"], modules.write("stores", STORE)
    _, conduit, _ = _conjured((garden.Pool, {}), (stores.Store, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError) as raised:
        conduit.meld(spell=stores.Store)

    assert "work_pools.Pool" in str(raised.value) and "garden_pools.Pool" in str(raised.value)
    given = sys.modules["work_pools"].Pool()
    assert conduit.meld(spell=stores.Store, override={"pool": given}).pool is given


def test_the_asked_class_bound_under_a_name_is_named_instead_of_taking_the_other(modules: Modules) -> None:
    """Case 2: the asked class is bound under a name and another one bare, so conjure refuses and names the place."""
    work, garden = sys.modules["work_pools"], sys.modules["garden_pools"]
    stores = modules.write("stores", STORE)

    with pytest.raises(SpellbookValidationError, match="binding_name='work'"):
        _conjured((garden.Pool, {}), (work.Pool, {"binding_name": "work"}), (stores.Store, {}), dynamic=False)


def test_a_consumer_keeps_its_provider_through_a_notch_and_the_old_versions_cleanup(modules: Modules) -> None:
    """Cases 3 and 4: every version of the index answers for every class the index has had."""
    work, stores = sys.modules["work_pools"], modules.write("stores", STORE)
    newer = modules.write("work_pools_two", POOL)
    book, conduit, (old_id, _) = _conjured(
        (work.Pool, {"existence": "many"}), (stores.Store, {"existence": "many"}), dynamic=True)
    index = book.find_spell_index(spellframe=None, spell_name="Pool", binding_name=None)
    new_id = conduit.bind_inactive(spell=newer.Pool, spell_index=index, existence="many")

    conduit.notch_spell(spell_index=index, spell_id=new_id)
    assert type(conduit.meld(spell=stores.Store).pool) is newer.Pool

    conduit.cleanup_spell(spell_id=old_id)
    assert type(conduit.meld(spell=stores.Store).pool) is newer.Pool
    # A consumer bound after the old version is gone still asks for the old class, and the index still answers.
    later = modules.write("later_stores", STORE.replace("class Store", "class Later"))
    book.bind(spell=later.Later, existence="many")
    assert type(conduit.meld(spell=later.Later).pool) is newer.Pool
    assert type(conduit.meld(spell=work.Pool)) is newer.Pool
    assert type(conduit.meld(spell=newer.Pool)) is newer.Pool


def test_a_version_split_into_its_own_index_answers_for_its_own_class(modules: Modules) -> None:
    """`remove_from_spell_index` gives the version an index that has had only that version's class."""
    work, newer = sys.modules["work_pools"], modules.write("work_pools_two", POOL)
    stores = modules.write("stores", STORE)
    book, conduit, (old_id, _) = _conjured(
        (work.Pool, {"existence": "many"}), (stores.Store, {"existence": "many"}), dynamic=True)
    index = book.find_spell_index(spellframe=None, spell_name="Pool", binding_name=None)
    new_id = conduit.bind_inactive(spell=newer.Pool, spell_index=index, existence="many")

    own = conduit.remove_from_spell_index(spell_id=new_id, source_index=index).spell_index
    conduit.cleanup_spell(spell_id=old_id)
    conduit.notch_spell(spell_index=own, spell_id=new_id)

    assert type(conduit.meld(spell=newer.Pool)) is newer.Pool
    with pytest.raises(KeyError):
        conduit.meld(spell=work.Pool)
    with pytest.raises(UnresolvedInputError):
        conduit.meld(spell=stores.Store)


def test_a_function_named_like_the_class_is_not_found_by_a_lookup_of_the_class(modules: Modules) -> None:
    """`meld(Work.Pool)` used to return what a function called `Pool` returns."""
    functions = modules.write("pool_functions", "def Pool():\n    return 'made by a function'\n")
    _, conduit, _ = _conjured((functions.Pool, {}), dynamic=True)
    asked = sys.modules["work_pools"].Pool

    for door in (conduit.meld, conduit.purge):
        with pytest.raises(KeyError):
            door(asked)
    with pytest.raises(KeyError):
        conduit.has_live_creation(spell=asked)
    assert conduit.meld(spell=functions.Pool) == "made by a function"


def test_a_class_that_differs_only_in_capitals_is_another_class(modules: Modules) -> None:
    """A class called `pool` used to answer for `Pool`."""
    small = modules.write("small_pools", "class pool:\n    pass\n")
    stores = modules.write("stores", STORE)
    _, conduit, _ = _conjured((small.pool, {}), (stores.Store, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError):
        conduit.meld(spell=stores.Store)
    with pytest.raises(KeyError):
        conduit.meld(spell=sys.modules["work_pools"].Pool)


def test_a_version_moved_into_another_index_is_answered_by_it(modules: Modules) -> None:
    """`add_to_spell_index` gives the target the moved version's class, so a lookup of that class finds it."""
    work = sys.modules["work_pools"]
    two, three = modules.write("work_pools_two", POOL), modules.write("work_pools_three", POOL)
    book, conduit, (first_id,) = _conjured((work.Pool, {"existence": "many"}), dynamic=True)
    index = book.find_spell_index(spellframe=None, spell_name="Pool", binding_name=None)
    second = conduit.bind_inactive(spell=two.Pool, spell_index=index, existence="many")
    third = conduit.bind_inactive(spell=three.Pool, spell_index=index, existence="many")
    own = conduit.remove_from_spell_index(spell_id=second, source_index=index).spell_index

    conduit.add_to_spell_index(spell_id=third, target_index=own)
    conduit.cleanup_spell(spell_id=first_id)
    conduit.notch_spell(spell_index=own, spell_id=third)

    assert type(conduit.meld(spell=three.Pool)) is three.Pool
    assert type(conduit.meld(spell=two.Pool)) is three.Pool
    with pytest.raises(KeyError):
        conduit.meld(spell=work.Pool)


YARD = ("from work_pools import Pool\nclass Yard:\n    def __init__(self, *, pools: list[Pool]):\n"
        "        self.pools = pools\n")


@pytest.mark.parametrize("provider", ["another class of the name", "a function of the name", "the class itself"])
def test_a_list_gathers_only_the_asked_class(modules: Modules, provider: str) -> None:
    """Case 5: neither another class of the name nor a function called like it is in the list."""
    yards = modules.write("yards", YARD)
    functions = modules.write("pool_functions", "def Pool():\n    return 'made by a function'\n")
    spell = {"another class of the name": sys.modules["garden_pools"].Pool,
             "a function of the name": functions.Pool,
             "the class itself": sys.modules["work_pools"].Pool}[provider]
    _, conduit, _ = _conjured((spell, {}), (yards.Yard, {}), dynamic=True)

    gathered = conduit.meld(spell=yards.Yard).pools

    assert [type(made) for made in gathered] == ([spell] if provider == "the class itself" else [])


HOST = ("from a_contracts import Greets\nclass Host:\n    def __init__(self, *, greeter: Greets):\n"
        "        self.greeter = greeter\n")


def test_a_protocol_does_not_take_what_is_bound_under_another_one_of_its_name(modules: Modules) -> None:
    """Case 6: the implementation of the other Protocol is left out, and the meld names what is missing."""
    hosts, other = modules.write("hosts", HOST), sys.modules["b_contracts"]
    speaker = sys.modules["speakers"].Speaker
    _, conduit, _ = _conjured((speaker, {"spellframe": other.Greets}), (hosts.Host, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError):
        conduit.meld(spell=hosts.Host)
    with pytest.raises(KeyError):
        conduit.meld(spellframe=sys.modules["a_contracts"].Greets)
    assert type(conduit.meld(spellframe=other.Greets)) is speaker


def test_the_meld_error_names_the_protocol_that_is_missing_and_the_one_that_is_bound(modules: Modules) -> None:
    """Case 6: the error says which Protocol was asked for, and under which one the class is bound."""
    hosts = modules.write("hosts", HOST)
    speaker, other = sys.modules["speakers"].Speaker, sys.modules["b_contracts"].Greets
    _, conduit, _ = _conjured((speaker, {"spellframe": other}), (hosts.Host, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError, match=r"a_contracts\.Greets.*b_contracts\.Greets"):
        conduit.meld(spell=hosts.Host)


@pytest.mark.parametrize("protocol_module", ["a_contracts", "b_contracts"])
def test_a_list_of_a_protocol_gathers_only_its_own_implementations(modules: Modules, protocol_module: str) -> None:
    """Each of two same-named Protocols gathers what is bound under it and nothing else."""
    speakers = sys.modules["speakers"]
    crowd = modules.write("crowds", (
        f"from {protocol_module} import Greets\nclass Crowd:\n    def __init__(self, *, all: list[Greets]):\n"
        "        self.all = all\n"))
    _, conduit, _ = _conjured(
        (speakers.Speaker, {"spellframe": sys.modules["a_contracts"].Greets, "binding_name": "a"}),
        (speakers.Talker, {"spellframe": sys.modules["b_contracts"].Greets, "binding_name": "b"}),
        (crowd.Crowd, {}), dynamic=False)

    gathered = conduit.meld(spell=crowd.Crowd).all

    own = speakers.Speaker if protocol_module == "a_contracts" else speakers.Talker
    assert [type(made) for made in gathered] == [own]


def test_a_protocol_definition_of_another_module_is_not_the_asked_one(modules: Modules) -> None:
    """A described Protocol (`resolvable=False`) answers only for itself."""
    hosts, other = modules.write("hosts", HOST), sys.modules["b_contracts"].Greets
    _, conduit, _ = _conjured((other, {"resolvable": False}), (hosts.Host, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError):
        conduit.meld(spell=hosts.Host)


def test_a_consumer_wakes_when_the_class_it_names_is_bound(modules: Modules) -> None:
    """The stranger is unbound and the asked class bound: the refused consumer is built from it."""
    stores = modules.write("stores", STORE)
    book, conduit, (stranger_id, _) = _conjured(
        (sys.modules["garden_pools"].Pool, {}), (stores.Store, {"existence": "many"}), dynamic=True)
    with pytest.raises(UnresolvedInputError):
        conduit.meld(spell=stores.Store)

    conduit.cleanup_spell(spell_id=stranger_id)
    book.bind(spell=sys.modules["work_pools"].Pool, existence="unique")

    assert type(conduit.meld(spell=stores.Store).pool) is sys.modules["work_pools"].Pool


@pytest.mark.parametrize("asked_first", [True, False], ids=["asked class first", "twin first"])
def test_a_saved_plan_does_not_hand_over_the_twin_of_a_made_class(asked_first: bool) -> None:
    """Two worlds in one process, alike but for which of two made classes is bound: the plan of one isn't reused."""
    asked, twin = _made_pool(), _made_pool()
    store = _store_for(asked)
    for bound in ([asked, twin] if asked_first else [twin, asked]):
        _reset_world()
        _, conduit, _ = _conjured((bound, {}), (store, {}), dynamic=False)
        if bound is asked:
            assert type(conduit.meld(spell=store).pool) is asked
        else:
            with pytest.raises(UnresolvedInputError):
                conduit.meld(spell=store)


def test_a_string_frame_spelled_like_a_class_still_reaches_its_class_by_meld(modules: Modules) -> None:
    """Unchanged: `meld(Base)` reaches a differently named class bound under the string frame "Base"."""
    base = modules.write("bases", "class Repository:\n    pass\nclass SqlRepository:\n    pass\n")
    _, conduit, _ = _conjured((base.SqlRepository, {"spellframe": "Repository"}), dynamic=False)

    assert type(conduit.meld(spell=base.Repository)) is base.SqlRepository
    assert conduit.has_live_creation(spell=base.Repository) is True


def test_a_class_of_the_name_under_a_string_frame_is_still_a_stranger(modules: Modules) -> None:
    """A string frame spelled like the class doesn't let another class of that name through."""
    _, conduit, _ = _conjured((sys.modules["garden_pools"].Pool, {"spellframe": "Pool"}), dynamic=False)

    with pytest.raises(KeyError):
        conduit.meld(spell=sys.modules["work_pools"].Pool)


def test_two_protocols_of_one_name_each_get_their_own_implementation(modules: Modules) -> None:
    """Case 6: bound side by side under binding names, the two are no longer ambiguous."""
    hosts, speakers = modules.write("hosts", HOST), sys.modules["speakers"]
    _, conduit, _ = _conjured(
        (speakers.Speaker, {"spellframe": sys.modules["a_contracts"].Greets, "binding_name": "a"}),
        (speakers.Talker, {"spellframe": sys.modules["b_contracts"].Greets, "binding_name": "b"}),
        (hosts.Host, {}), dynamic=False)

    assert type(conduit.meld(spell=hosts.Host).greeter) is speakers.Speaker


def test_a_name_known_only_to_the_type_checker_still_goes_by_the_name(modules: Modules) -> None:
    """Case 7: with no class at run time, the name decides, as before."""
    garden = sys.modules["garden_pools"]
    stores = modules.write("named_stores", (
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from work_pools import Pool\n"
        "class Store:\n    def __init__(self, *, pool: 'Pool'):\n        self.pool = pool\n"))
    _, conduit, _ = _conjured((garden.Pool, {}), (stores.Store, {}), dynamic=False)

    assert type(conduit.meld(spell=stores.Store).pool) is garden.Pool


@pytest.mark.parametrize("bound", ["work_pools", "garden_pools"])
def test_an_annotation_written_as_text_takes_and_names_its_class(modules: Modules, bound: str) -> None:
    """With `from __future__ import annotations` the class behind the text decides, and the error names it."""
    stores = modules.write("text_stores", "from __future__ import annotations\n" + STORE)
    _, conduit, _ = _conjured((sys.modules[bound].Pool, {}), (stores.Store, {}), dynamic=False)

    if bound == "work_pools":
        assert type(conduit.meld(spell=stores.Store).pool) is sys.modules[bound].Pool
    else:
        with pytest.raises(UnresolvedInputError, match=r"work_pools\.Pool.*garden_pools\.Pool"):
            conduit.meld(spell=stores.Store)


@pytest.mark.parametrize("lent", ["garden_pools", "work_pools"])
def test_a_borrower_gets_a_lent_class_only_when_it_is_the_asked_one(modules: Modules, lent: str) -> None:
    """Case 8: a pulled class of the same name is not handed to the borrower's consumer."""
    stores = modules.write("stores", STORE)
    world = World("default")
    pool = sys.modules[lent].Pool
    lender = world.root("lender", {"spell": pool, "existence": "unique", "permissions": "create"})
    borrower = world.root("borrower", {"spell": stores.Store, "existence": "many"})

    pull(borrower, lender, "Pool")

    if lent == "work_pools":
        assert type(borrower.meld(spell=stores.Store).pool) is pool
    else:
        with pytest.raises(UnresolvedInputError):
            borrower.meld(spell=stores.Store)
        with pytest.raises(KeyError):
            borrower.meld(spell=sys.modules["work_pools"].Pool)


DOORS: List[Tuple[str, Callable[[Conduit, type], Any]]] = [
    ("meld", lambda conduit, asked: conduit.meld(spell=asked)),
    ("purge", lambda conduit, asked: conduit.purge(asked)),
    ("has_live_creation", lambda conduit, asked: conduit.has_live_creation(spell=asked)),
    ("meld_existing_spell", lambda conduit, asked: conduit.meld_existing_spell(spell=asked)),
    ("a lesser conduit's meld", lambda conduit, asked: conduit.create_lesser_conduit().meld(spell=asked)),
    ("a spell space's meld", lambda conduit, asked: conduit.enter_spellspace().meld(spell=asked)),
]


@pytest.mark.parametrize("door", [door for _, door in DOORS], ids=[name for name, _ in DOORS])
def test_a_lookup_by_class_answers_only_for_the_class_passed(
        modules: Modules, door: Callable[[Conduit, type], Any],
) -> None:
    """Case 9: each door finds nothing for a class that only shares its name, and closes nothing."""
    garden = sys.modules["garden_pools"]
    _, conduit, _ = _conjured((garden.Pool, {}), dynamic=True)
    kept = conduit.meld(spell=garden.Pool)

    with pytest.raises(KeyError):
        door(conduit, sys.modules["work_pools"].Pool)

    assert conduit.meld(spell=garden.Pool) is kept
    assert conduit.meld(spellframe="Pool") is kept


def test_a_class_unbound_edited_and_bound_again_reaches_its_consumers(modules: Modules) -> None:
    """The edited class has the same module and qualified name, so the consumer is met by it."""
    stores = modules.write("stores", STORE)
    book, conduit, (old_id, _) = _conjured(
        (sys.modules["work_pools"].Pool, {}), (stores.Store, {"existence": "many"}), dynamic=True)
    conduit.meld(spell=stores.Store)

    conduit.cleanup_spell(spell_id=old_id)
    edited = modules.write("work_pools", "class Pool:\n    def edited(self) -> bool:\n        return True\n")
    book.bind(spell=edited.Pool, existence="unique")

    assert type(conduit.meld(spell=stores.Store).pool) is edited.Pool


def _made_pool() -> type:
    """Make a class inside a function: each call gives another one with the same module and qualified name."""

    class Pool:
        """A pool made by a function."""

    return Pool


def _store_for(asked: type) -> type:
    """Make a consumer of exactly `asked`."""

    class Store:
        """A consumer of one made class."""

        def __init__(self, *, pool: asked) -> None:
            """Keep the pool."""
            self.pool = pool

    return Store


@pytest.mark.parametrize("bound_is_asked", [True, False])
def test_two_classes_made_by_one_function_stay_apart(bound_is_asked: bool) -> None:
    """A class made inside a function is remembered as itself, not by its name."""
    asked, other = _made_pool(), _made_pool()
    store = _store_for(asked)
    bound = asked if bound_is_asked else other
    _, conduit, _ = _conjured((bound, {}), (store, {}), dynamic=False)

    if bound_is_asked:
        assert type(conduit.meld(spell=store).pool) is asked
        assert type(conduit.meld(spell=asked)) is asked
    else:
        with pytest.raises(UnresolvedInputError):
            conduit.meld(spell=store)
        with pytest.raises(KeyError):
            conduit.meld(spell=asked)


class Work:
    """One outer class with a `Pool`."""

    class Pool:
        """The pool of `Work`."""


class Garden:
    """Another outer class with a `Pool`."""

    class Pool:
        """The pool of `Garden`."""


class Shed:
    """A consumer of `Work.Pool`."""

    def __init__(self, *, pool: Work.Pool) -> None:
        """Keep the pool."""
        self.pool = pool


def test_two_nested_classes_of_one_name_are_two_classes() -> None:
    """The reported case: `Garden.Pool` does not stand in for `Work.Pool`."""
    _, conduit, _ = _conjured((Garden.Pool, {}), (Shed, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError, match=r"Work\.Pool"):
        conduit.meld(spell=Shed)


@pytest.mark.parametrize("module", ["app_settings", "other_settings"])
def test_a_supplied_object_counts_as_its_own_class_only(modules: Modules, module: str) -> None:
    """An object bound as it is answers for the class it was made from, not for one that shares the name."""
    settings = {name: modules.write(name, "class Settings:\n    pass\n") for name in ("app_settings", "other_settings")}
    reader = modules.write("readers", (
        "from app_settings import Settings\nclass Reader:\n    def __init__(self, *, settings: Settings):\n"
        "        self.settings = settings\n"))
    held = settings[module].Settings()
    _, conduit, _ = _conjured((held, {}), (reader.Reader, {}), dynamic=False)

    if module == "app_settings":
        assert conduit.meld(spell=reader.Reader).settings is held
    else:
        with pytest.raises(UnresolvedInputError):
            conduit.meld(spell=reader.Reader)


def test_a_class_that_gathers_another_class_of_its_own_name_is_no_cycle(modules: Modules) -> None:
    """The empty list of the other `Pool` is not a way back to the class itself."""
    pools = modules.write("nested_pools", (
        "from work_pools import Pool as Part\nclass Pool:\n    def __init__(self, *, parts: list[Part]):\n"
        "        self.parts = parts\n"))
    _, conduit, _ = _conjured((pools.Pool, {}), dynamic=True)

    assert conduit.meld(spell=pools.Pool).parts == []


def test_a_wrapper_of_a_class_of_its_own_name_is_not_given_itself(modules: Modules) -> None:
    """A wrapper asks for the class it wraps; with that one not bound, the meld asks for it."""
    pools = modules.write("wrapping_pools", (
        "from work_pools import Pool as Inner\nclass Pool:\n    def __init__(self, *, inner: Inner):\n"
        "        self.inner = inner\n"))
    _, conduit, _ = _conjured((pools.Pool, {}), dynamic=False)

    with pytest.raises(UnresolvedInputError, match=r"work_pools\.Pool"):
        conduit.meld(spell=pools.Pool)


SHAPES = {
    "single": "class Asks:\n    def __init__(self, *, got: Pool):\n        self.got = got\n",
    "optional": "from typing import Optional\nclass Asks:\n    def __init__(self, *, got: Optional[Pool]):\n"
                "        self.got = got\n",
    "list": "class Asks:\n    def __init__(self, *, got: list[Pool]):\n        self.got = got\n",
}


@pytest.mark.parametrize("dynamic", [False, True], ids=["automatic", "dynamic"])
@pytest.mark.parametrize("bound", ["the asked class", "another class", "another bare, the asked one named"])
@pytest.mark.parametrize("shape", list(SHAPES))
def test_what_each_shape_of_annotation_gets(modules: Modules, shape: str, bound: str, dynamic: bool) -> None:
    """Every shape takes the asked class and nothing that only shares its name, in both kinds of world."""
    work, garden = sys.modules["work_pools"], sys.modules["garden_pools"]
    asks = modules.write("asks", "from work_pools import Pool\n" + SHAPES[shape])
    bindings = {
        "the asked class": [(work.Pool, {})],
        "another class": [(garden.Pool, {})],
        "another bare, the asked one named": [(garden.Pool, {}), (work.Pool, {"binding_name": "work"})],
    }[bound] + [(asks.Asks, {})]
    refused_at_conjure: Optional[bool] = None
    if bound != "the asked class":
        # A list that must be filled refuses an automatic world; a single one refuses only when the asked class is
        # bound where the annotation does not reach it.
        refused_at_conjure = not dynamic if shape == "list" else bound != "another class"

    if refused_at_conjure:
        with pytest.raises(SpellbookValidationError):
            _conjured(*bindings, dynamic=dynamic)
        return
    _, conduit, _ = _conjured(*bindings, dynamic=dynamic)

    if bound == "the asked class":
        got = conduit.meld(spell=asks.Asks).got
        assert [type(made) for made in got] == [work.Pool] if shape == "list" else type(got) is work.Pool
    elif shape == "list":
        assert conduit.meld(spell=asks.Asks).got == []
    else:
        with pytest.raises(UnresolvedInputError):
            conduit.meld(spell=asks.Asks)
