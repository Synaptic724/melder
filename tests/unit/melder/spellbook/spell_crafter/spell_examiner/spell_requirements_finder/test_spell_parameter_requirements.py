import inspect
import typing
from typing import Any, List, Optional, Union

import pytest

from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.spellbook.spell_compiler.spell_requirements_finder.parameter_di_shape import (
    ParameterDIShape,
)
from melder.aether.spellbook.spell_compiler.spell_requirements_finder.spell_parameter_requirements import (
    SpellParameterRequirement,
)
from tests._cleanup_recheck_support import CleanupRecheckHandshake


def _make_requirement(
    *,
    name: str = "dep",
    di_shape: ParameterDIShape = ParameterDIShape.SINGLE_BY_ANNOTATION,
    has_default: bool = False,
    default_value=None,
    collection_element_annotation=None,
    spellmap_default=None,
) -> SpellParameterRequirement:
    return SpellParameterRequirement(
        name=name,
        position=1,
        kind=inspect.Parameter.POSITIONAL_OR_KEYWORD,
        annotation=int,
        default_value=default_value,
        has_default=has_default,
        is_var_positional=False,
        is_var_keyword=False,
        is_keyword_only=False,
        is_optional=True,
        di_shape=di_shape,
        collection_element_annotation=collection_element_annotation,
        spellmap_default=spellmap_default,
    )


def test_properties_reflect_constructor_values_and_spellmap_default():
    sm = SpellMap("Concrete")
    req = _make_requirement(
        di_shape=ParameterDIShape.SPELLMAP_DEFAULT,
        has_default=True,
        default_value=sm,
        spellmap_default=sm,
    )

    assert req.name == "dep"
    assert req.position == 1
    assert req.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert req.annotation is int
    assert req.default_value is sm
    assert req.has_default is True
    assert req.is_var_positional is False
    assert req.is_var_keyword is False
    assert req.is_keyword_only is False
    assert req.is_optional is True
    assert req.di_shape is ParameterDIShape.SPELLMAP_DEFAULT
    assert req.collection_element_annotation is None
    assert req.spellmap_default is sm


def test_collection_element_annotation_preserved_for_collection_shape():
    req = _make_requirement(
        di_shape=ParameterDIShape.COLLECTION_BY_ANNOTATION,
        collection_element_annotation=str,
    )
    assert req.collection_element_annotation is str
    assert req.di_shape is ParameterDIShape.COLLECTION_BY_ANNOTATION


def test_empty_name_rejected():
    with pytest.raises(ValueError):
        _make_requirement(name="")


def test_cleanup_nulls_and_blocks_property_access():
    req = _make_requirement()
    req.cleanup()
    assert req.cleaned is True

    with pytest.raises(RuntimeError):
        _ = req.name
    with pytest.raises(RuntimeError):
        _ = req.di_shape

    # Idempotent
    req.cleanup()


def test_cleanup_rechecks_cleaned_inside_lock() -> None:
    """
    Verify a second cleanup caller that passed the outer check returns at the inner `_cleaned` recheck.

    The handshake holds the first caller inside the lock until the second has passed the outer check and is about
    to block, then marks the requirement cleaned, as a cleanup racing in from elsewhere would. Both callers must
    return at the inner recheck and finish without raising - without it the teardown would run twice and the
    second run would raise on attributes the first had already deleted - and the requirement must read cleaned.
    The handshake also fails the test if either caller is still running after its bounded join. The callers are
    ordered by the handshake, not by timing: the earlier hand-made lock could lose its signal and failed on CI
    (GitHub #206; TASK-2026-11-08-deterministic_cleanup_recheck_handshake).

    Returns:
        None.
    """
    req = _make_requirement()

    def _mark_cleaned() -> None:
        """Mark the requirement cleaned while the first caller holds the lock and the second waits for it."""
        req._cleaned = True

    handshake = CleanupRecheckHandshake(on_holder_ready=_mark_cleaned)
    req._lock = handshake.lock

    handshake.run(req.cleanup)

    assert req.cleaned is True


class _First:
    """A class that a parameter can ask for."""

    def build(self) -> None:
        """A method, which has a module and a qualified name, too."""


class _Second:
    """Another one."""


class _Sides(typing.Protocol):
    """A contract that a parameter can ask for."""


def _build() -> _First:
    """A function that a SpellMap can name."""
    return _First()


def _asks(
        meaning: Any, shape: ParameterDIShape = ParameterDIShape.SINGLE_BY_ANNOTATION, *, name: str = "storage",
        optional: bool = False,
) -> SpellParameterRequirement:
    """Describe a parameter that asks for something by its type hint. For a list, `meaning` is what its elements are."""
    in_list = shape is ParameterDIShape.COLLECTION_BY_ANNOTATION
    return SpellParameterRequirement(
        name=name, position=1, kind=inspect.Parameter.POSITIONAL_OR_KEYWORD,
        annotation=list[Any] if in_list else meaning, default_value=None, has_default=False,
        is_var_positional=False, is_var_keyword=False, is_keyword_only=False,
        is_optional=optional, di_shape=shape, collection_element_annotation=meaning if in_list else None,
    )


def _given(descriptor: Union[SpellMap, SpellContract]) -> SpellParameterRequirement:
    """Describe a parameter whose default is this descriptor."""
    is_map = isinstance(descriptor, SpellMap)
    return SpellParameterRequirement(
        name="storage", position=1, kind=inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=None,
        default_value=descriptor, has_default=True,
        is_var_positional=False, is_var_keyword=False, is_keyword_only=False,
        is_optional=True, di_shape=ParameterDIShape.SPELLMAP_DEFAULT if is_map else ParameterDIShape.SPELL_CONTRACT,
        spellmap_default=descriptor if is_map else None,
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(_asks(_First), _asks(_Second), id="another class"),
        pytest.param(_asks(_First), _asks(_Sides), id="a Protocol instead"),
        pytest.param(_asks(_First), _asks("_First"), id="a text that nobody could resolve"),
        pytest.param(_asks("_First"), _asks("_Second"), id="another text"),
        pytest.param(_asks(typing.ForwardRef("_First")), _asks(typing.ForwardRef("_Second")), id="another forward ref"),
        pytest.param(
            _asks(Optional[typing.ForwardRef("_First")]), _asks(Optional[typing.ForwardRef("_Second")]),
            id="another forward ref in an Optional",
        ),
        pytest.param(_asks(Union[_First, _Second]), _asks(Union[_First, _Sides]), id="another member of a union"),
        pytest.param(_asks(typing.List[_First]), _asks(typing.List[_Second]), id="another typing construct"),
        pytest.param(
            _asks(_First), _asks(_First, ParameterDIShape.COLLECTION_BY_ANNOTATION), id="a list instead of one",
        ),
        pytest.param(
            _asks(_First, ParameterDIShape.COLLECTION_BY_ANNOTATION),
            _asks(_Second, ParameterDIShape.COLLECTION_BY_ANNOTATION), id="a list of others",
        ),
        pytest.param(_asks(_First), _asks(_First, ParameterDIShape.PLAIN), id="no longer looked up"),
        pytest.param(_asks(_First), _asks(_First, optional=True), id="may stay empty"),
        pytest.param(_asks(_First), _asks(_First, name="other"), id="another parameter"),
        pytest.param(_given(SpellMap(_First)), _given(SpellMap(_Second)), id="map: another class"),
        pytest.param(_given(SpellMap(_build)), _given(SpellMap(_First.build)), id="map: another function"),
        pytest.param(
            _given(SpellMap(_First)), _given(SpellMap(spellframe=_First)), id="map: a frame instead of a class",
        ),
        pytest.param(
            _given(SpellMap(spellframe="sides", binding_name="north")),
            _given(SpellMap(spellframe="sides", binding_name="south")), id="map: another binding name",
        ),
        pytest.param(
            _given(SpellMap(spellframe="sides")), _given(SpellMap(spellframe="corners")), id="map: another frame",
        ),
        pytest.param(_given(SpellMap(_First)), _given(SpellContract(_First)), id="a contract instead of a map"),
        pytest.param(_given(SpellContract(_First)), _given(SpellContract(_Second)), id="contract: another class"),
        pytest.param(
            _given(SpellContract(_First, override=[1])), _given(SpellContract(_First, override=[2])),
            id="contract: another value",
        ),
        pytest.param(_given(SpellMap(_First)), _given(SpellMap(_First, override={"size": 1})), id="an override comes"),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1})), _given(SpellMap(_First, override={"size": 2})),
            id="another number",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1})), _given(SpellMap(_First, override={"size": "1"})),
            id="a text instead of a number",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1})), _given(SpellMap(_First, override={"size": True})),
            id="True instead of 1",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1})), _given(SpellMap(_First, override={"width": 1})),
            id="for another parameter",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1})), _given(SpellMap(_First, override=[1])),
            id="by position instead of by name",
        ),
        pytest.param(
            _given(SpellMap(_First, override=[1, 2])), _given(SpellMap(_First, override=[2, 1])), id="another order",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1})), _given(SpellMap(_First, override={"size": [1]})),
            id="a list instead of a number",
        ),
        pytest.param(
            _given(SpellMap(_First)), _given(SpellMap(_First, override=5)), id="something that conjure refuses",
        ),
    ],
)
def test_meaning_changes_with_what_the_parameter_asks_for(
        before: SpellParameterRequirement, after: SpellParameterRequirement,
) -> None:
    """A saved plan of the one is wrong for the other, so their texts have to differ."""
    assert before.meaning() != after.meaning()


@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(_asks(_First), _asks(_First), id="the same class"),
        pytest.param(
            _asks(Optional[typing.ForwardRef("_Nowhere", owner=_build)]),
            _asks(Optional[typing.ForwardRef("_Nowhere", owner=_First.build)]), id="a name that nobody can resolve",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": 1, "color": "red"})),
            _given(SpellMap(_First, override={"color": "red", "size": 1})), id="a dict written in another order",
        ),
        pytest.param(
            _given(SpellMap(_First, override=[1])), _given(SpellMap(_First, override=(1,))), id="a tuple as well",
        ),
        pytest.param(
            _given(SpellMap(_First, override=[1])), _given(SpellMap(_First, override={"__args__": [1]})),
            id="positions in a dict",
        ),
        pytest.param(_given(SpellMap(_First)), _given(SpellMap(_First, override={})), id="an empty override"),
        pytest.param(
            _given(SpellMap(_First, binding_name="North")), _given(SpellMap(_First, binding_name="north")),
            id="capital letters in a binding name",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": [1]})), _given(SpellMap(_First, override={"size": [2]})),
            id="a list, which each start reads",
        ),
        pytest.param(
            _given(SpellMap(_First, override={"size": _First()})),
            _given(SpellMap(_First, override={"size": _First()})), id="an object, which each start reads",
        ),
        pytest.param(_given(SpellMap(_First())), _given(SpellMap(_First())), id="a ready object of the same class"),
    ],
)
def test_meaning_stays_when_a_saved_plan_still_fits(
        before: SpellParameterRequirement, after: SpellParameterRequirement,
) -> None:
    """Otherwise an unchanged program would make its plans anew at every start."""
    assert before.meaning() == after.meaning()
    assert " at 0x" not in before.meaning()


def test_meaning_names_a_class_with_its_module() -> None:
    """Two classes of one name in two modules are two different things to ask for."""
    assert "{0}._First".format(__name__) in _asks(_First).meaning()
    assert "{0}._First".format(__name__) in _asks(Optional[_First], optional=True).meaning()
    assert "{0}._First".format(__name__) in _given(SpellMap(_First)).meaning()


def test_meaning_of_an_unusual_frame_holds_no_address() -> None:
    """Its key in the Spellbook is made from its text, which can hold an address. A saved plan would never fit again."""
    texts: List[str] = [_given(SpellMap(_First, spellframe=_Second())).meaning() for _ in range(2)]

    assert texts[0] == texts[1]
    assert " at 0x" not in texts[0]


def test_meaning_is_refused_after_the_cleanup() -> None:
    """A requirement that is gone says nothing any more."""
    requirement = _asks(_First)
    requirement.cleanup()

    with pytest.raises(RuntimeError):
        requirement.meaning()
