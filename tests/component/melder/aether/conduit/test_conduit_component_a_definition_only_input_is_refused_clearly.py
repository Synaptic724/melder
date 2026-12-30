"""
Component: a constructor that needs a definition-only class is refused with a clear error (#551, D93).

A class bound with `resolvable=False` is never built, so a constructor that asks for one, by its annotation or by a
`SpellMap`, and gets no value raises `UnresolvedInputError` naming the parameter and the class. Before, the annotation
form raised Python's bare `TypeError` and the `SpellMap` form handed the constructor the `SpellMap` itself. A plain
default, a supplied value and every other constructor error are as before.

A refusal names every input that nobody supplies, of every kind, in the constructor's order (#578). Before, a solo
root named the definitions asked by annotation only once nothing else was missing.
"""
import marshal
from collections.abc import Iterator
from typing import Any, Optional

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.manifest_creation_cache import (
    build_package,
    load_creation_context_lazy,
)
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError

FAMILIES = ["solo", "many_only", "generalized"]


class Definition:
    """A class bound as a definition only: its values come from the caller."""


class NeedsByAnnotation:
    """Asks for the definition by its annotation."""

    def __init__(self, external: Definition) -> None:
        """Keep what came."""
        self.external = external


class NeedsBySpellMap:
    """Asks for the definition through a SpellMap."""

    wanted = SpellMap(spell=Definition)

    def __init__(self, external: Definition = wanted) -> None:
        """Keep what came, which must never be the SpellMap."""
        self.external = external


class HasADefault:
    """Asks for the definition and has a default of its own."""

    def __init__(self, external: Optional[Definition] = None) -> None:
        """Keep what came."""
        self.external = external


class BreaksInside:
    """Raises a TypeError of its own while it is built."""

    def __init__(self, external: Definition) -> None:
        """Fail on what was supplied."""
        raise TypeError("the body's own mistake")


class SharedDependency:
    """Makes the generalized family."""


class Around:
    """Holds a consumer, so that the whole child can be supplied."""

    def __init__(self, child: NeedsByAnnotation, shared: SharedDependency) -> None:
        """Keep both."""
        self.child = child
        self.shared = shared


@pytest.fixture
def runtime_book() -> Iterator[Spellbook]:
    """Create and tear down an isolated world with deterministic compilation and no disk cache."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    book = Spellbook()
    book.get_configuration().set_property("phase_scheduler_workers_per_spellbook", 1)
    book._aetheric_frame_configuration.with_system_caching_enabled(False)
    try:
        yield book
    finally:
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether


def _runtime(
    book: Spellbook, consumer: type, family: str, cached: bool, dynamic: bool = False,
) -> tuple[Conduit, str]:
    """
    Bind the definition and the consumer in the family asked for, and reinstall its cached package.

    A consumer with a SpellContract needs a dynamic world.
    """
    book.bind(spell=Definition, existence="unique", resolvable=False)
    root_id = book.bind(spell=consumer, existence="many")
    if family != "solo":
        book.bind(spell=SharedDependency, existence="unique" if family == "generalized" else "many")

        class Outer:
            """Holds the consumer beside another dependency."""

            def __init__(self, child: consumer, shared: SharedDependency) -> None:
                """Keep both."""
                self.child = child

        root_id = book.bind(spell=Outer, existence="many")
    conduit = book.conjure(dynamic=dynamic)
    root = book._spells_by_id[root_id]
    package = build_package(root)
    if cached:
        detached = marshal.loads(marshal.dumps(package))
        root._cleanup_creation_context()
        load_creation_context_lazy(root, detached, publish=True)
    return conduit, root_id


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("consumer", [NeedsByAnnotation, NeedsBySpellMap])
def test_a_missing_definition_is_refused_by_name(
    runtime_book: Spellbook, family: str, cached: bool, consumer: type,
) -> None:
    """Both ways of asking give the named error, and the constructor never runs with a marker."""
    conduit, root_id = _runtime(runtime_book, consumer, family, cached)

    with pytest.raises(UnresolvedInputError, match="definition-only") as refusal:
        conduit.meld(spell_id=root_id)

    assert "external" in str(refusal.value)
    assert "Definition" in str(refusal.value)
    assert "override=" in str(refusal.value)
    assert isinstance(refusal.value, MeldExecutionError)


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("consumer", [NeedsByAnnotation, NeedsBySpellMap])
def test_a_supplied_value_still_reaches_the_constructor(runtime_book: Spellbook, family: str, consumer: type) -> None:
    """`override=` gives the value as before."""
    conduit, root_id = _runtime(runtime_book, consumer, family, False)
    value = Definition()
    key = "external" if family == "solo" else "child>external"

    built = conduit.meld(spell_id=root_id, override={key: value})

    assert (built if family == "solo" else built.child).external is value


@pytest.mark.parametrize("family", FAMILIES)
def test_a_plain_default_is_used(runtime_book: Spellbook, family: str) -> None:
    """A default of the constructor's own stands in for the missing value."""
    conduit, root_id = _runtime(runtime_book, HasADefault, family, False)

    built = conduit.meld(spell_id=root_id)

    assert (built if family == "solo" else built.child).external is None


def test_a_unique_built_with_a_value_is_returned_again_without_it(runtime_book: Spellbook) -> None:
    """The retained object comes back without asking again."""
    runtime_book.bind(spell=Definition, existence="unique", resolvable=False)
    root_id = runtime_book.bind(spell=NeedsByAnnotation, existence="unique")
    conduit = runtime_book.conjure()
    first = conduit.meld(spell_id=root_id, override={"external": Definition()})

    assert conduit.meld(spell_id=root_id) is first


def test_a_supplied_child_is_never_built(runtime_book: Spellbook) -> None:
    """A whole child given by `override=` asks for nothing."""
    runtime_book.bind(spell=Definition, existence="unique", resolvable=False)
    runtime_book.bind(spell=NeedsByAnnotation, existence="many")
    runtime_book.bind(spell=SharedDependency, existence="many")
    root_id = runtime_book.bind(spell=Around, existence="many")
    conduit = runtime_book.conjure()
    child = NeedsByAnnotation(Definition())

    assert conduit.meld(spell_id=root_id, override={"child": child}).child is child


@pytest.mark.parametrize("family", FAMILIES)
def test_a_type_error_from_the_constructors_own_body_stays_a_type_error(
    runtime_book: Spellbook, family: str,
) -> None:
    """Only a missing input is renamed."""
    conduit, root_id = _runtime(runtime_book, BreaksInside, family, False)
    key = "external" if family == "solo" else "child>external"

    with pytest.raises((TypeError, MeldExecutionError), match="the body's own mistake") as failure:
        conduit.meld(spell_id=root_id, override={key: Definition()})

    assert not isinstance(failure.value, UnresolvedInputError)


def test_a_lambda_like_consumer_without_the_definition_is_untouched(runtime_book: Spellbook) -> None:
    """A consumer that asks for no definition builds as before."""
    runtime_book.bind(spell=Definition, existence="unique", resolvable=False)
    root_id = runtime_book.bind(spell=SharedDependency, existence="many")
    conduit = runtime_book.conjure()

    assert isinstance(conduit.meld(spell_id=root_id), SharedDependency)


def test_a_type_error_stays_itself_when_the_value_came_by_position(runtime_book: Spellbook) -> None:
    """A positional value counts as supplied, so the constructor's own error isn't renamed."""
    conduit, root_id = _runtime(runtime_book, BreaksInside, "solo", False)

    with pytest.raises(TypeError, match="the body's own mistake"):
        conduit.meld(spell_id=root_id, override=[Definition()])


@pytest.mark.parametrize("family", FAMILIES)
def test_a_missing_definition_beside_a_supplied_one_names_only_the_missing(
    runtime_book: Spellbook, family: str,
) -> None:
    """Only what nobody gave is named."""

    class Two:
        """Asks for two definitions."""

        def __init__(self, external: Definition, other: Definition) -> None:
            """Keep both."""
            self.external = external
            self.other = other

    conduit, root_id = _runtime(runtime_book, Two, family, False)
    key = "other" if family == "solo" else "child>other"

    with pytest.raises(UnresolvedInputError) as refusal:
        conduit.meld(spell_id=root_id, override={key: Definition()})

    assert refusal.value.unresolved_params == ("external",)


class NeedsAfterALabel:
    """Asks for a label first and the definition after it."""

    def __init__(self, label: str, external: Definition) -> None:
        """Keep both."""
        self.label = label
        self.external = external


def test_a_definition_after_positional_values_is_named_alone(runtime_book: Spellbook) -> None:
    """A positional value supplies only its own parameter."""
    conduit, root_id = _runtime(runtime_book, NeedsAfterALabel, "solo", False)

    with pytest.raises(UnresolvedInputError, match="external") as refusal:
        conduit.meld(spell_id=root_id, override=["first"])

    assert "label" not in str(refusal.value)
    assert conduit.meld(spell_id=root_id, override=["first", Definition()]).label == "first"


class Unbound:
    """Never registered."""


class NeedsAnUnboundToo:
    """Asks for an input that nothing provides and for the definition."""

    def __init__(self, label: Unbound, external: Definition) -> None:
        """Keep both."""
        self.label = label
        self.external = external


@pytest.mark.parametrize("family", FAMILIES)
def test_missing_inputs_of_both_kinds_are_each_named(runtime_book: Spellbook, family: str) -> None:
    """The unregistered input is named first; with it supplied, the definition is still named."""
    conduit, root_id = _runtime(runtime_book, NeedsAnUnboundToo, family, False)
    prefix = "" if family == "solo" else "child>"

    with pytest.raises(UnresolvedInputError, match="label"):
        conduit.meld(spell_id=root_id)
    with pytest.raises(UnresolvedInputError, match="definition-only"):
        conduit.meld(spell_id=root_id, override={f"{prefix}label": Unbound()})
    built = conduit.meld(spell_id=root_id, override={f"{prefix}label": Unbound(), f"{prefix}external": Definition()})
    assert (built if family == "solo" else built.child).external is not None


class DefinitionBeforeAnUnbound:
    """Asks for the definition first, and after it for an input that nothing provides."""

    def __init__(self, external: Definition, label: Unbound) -> None:
        """Keep both."""
        self.external = external
        self.label = label


class KeywordDefinitionAfterAnUnbound:
    """Asks for the definition by keyword only, after an input that nothing provides."""

    def __init__(self, label: Unbound, *, external: Definition) -> None:
        """Keep both."""
        self.label = label
        self.external = external


class Wire:
    """Asked for by contract; nothing in these worlds fills it."""


class NeedsADefinitionAndAContract:
    """Asks for the definition by annotation and for a contract that stays open."""

    def __init__(self, external: Definition, wire: Wire = SpellContract(spell=Wire)) -> None:
        """Keep both."""
        self.external = external
        self.wire = wire


class AsksBothWays:
    """Asks for the definition by annotation and, after that, through a SpellMap."""

    wanted = SpellMap(spell=Definition)

    def __init__(self, first: Definition, second: Definition = wanted) -> None:
        """Keep both."""
        self.first = first
        self.second = second


class DefaultBesideAnUnbound:
    """Has a default for the definition, beside an input that nothing provides."""

    def __init__(self, label: Unbound, external: Optional[Definition] = None) -> None:
        """Keep both."""
        self.label = label
        self.external = external


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize(
    "consumer, named",
    [
        (NeedsAnUnboundToo, ("label", "external")),
        (DefinitionBeforeAnUnbound, ("external", "label")),
        (KeywordDefinitionAfterAnUnbound, ("label", "external")),
    ],
)
def test_every_missing_input_is_named_at_once(
    runtime_book: Spellbook, family: str, cached: bool, consumer: type, named: tuple[str, str],
) -> None:
    """Both are named in one refusal, in the constructor's order, and the first one leads the text."""
    conduit, root_id = _runtime(runtime_book, consumer, family, cached)

    with pytest.raises(UnresolvedInputError) as refusal:
        conduit.meld(spell_id=root_id)

    assert refusal.value.unresolved_params == named
    assert refusal.value.param_name == named[0]
    assert f"Also not supplied: {named[1]!r}." in str(refusal.value)
    assert ("definition-only" in str(refusal.value)) == (named[0] == "external")


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("consumer", [NeedsAnUnboundToo, DefinitionBeforeAnUnbound])
@pytest.mark.parametrize("supplied, left", [("label", "external"), ("external", "label")])
def test_with_one_of_two_supplied_only_the_other_is_named(
    runtime_book: Spellbook, family: str, consumer: type, supplied: str, left: str,
) -> None:
    """A supplied value is never named as missing, whichever of the two it is."""
    conduit, root_id = _runtime(runtime_book, consumer, family, False)
    key = supplied if family == "solo" else f"child>{supplied}"
    value = Unbound() if supplied == "label" else Definition()

    with pytest.raises(UnresolvedInputError) as refusal:
        conduit.meld(spell_id=root_id, override={key: value})

    assert refusal.value.unresolved_params == (left,)


@pytest.mark.parametrize("family", FAMILIES)
def test_an_open_contract_and_a_definition_are_both_named(runtime_book: Spellbook, family: str) -> None:
    """A contract that nothing fills doesn't hide the definition that's missing beside it."""
    conduit, root_id = _runtime(runtime_book, NeedsADefinitionAndAContract, family, False, dynamic=True)

    with pytest.raises(UnresolvedInputError) as refusal:
        conduit.meld(spell_id=root_id)

    assert refusal.value.unresolved_params == ("external", "wire")


@pytest.mark.parametrize("family", FAMILIES)
def test_definitions_asked_both_ways_are_both_named(runtime_book: Spellbook, family: str) -> None:
    """The SpellMap form doesn't hide the annotation form."""
    conduit, root_id = _runtime(runtime_book, AsksBothWays, family, False)

    with pytest.raises(UnresolvedInputError) as refusal:
        conduit.meld(spell_id=root_id)

    assert refusal.value.unresolved_params == ("first", "second")


@pytest.mark.parametrize("family", FAMILIES)
def test_a_definition_with_a_default_is_not_named_as_missing(runtime_book: Spellbook, family: str) -> None:
    """A default of the constructor's own stands in, also beside an input that's missing."""
    conduit, root_id = _runtime(runtime_book, DefaultBesideAnUnbound, family, False)

    with pytest.raises(UnresolvedInputError) as refusal:
        conduit.meld(spell_id=root_id)

    assert refusal.value.unresolved_params == ("label",)
