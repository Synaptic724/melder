"""
Component tests - the names in a constructor's annotations mean what they mean where the constructor is written
(GitHub #390).

A class that inherited its constructor had the names looked up in its own module and body, so a base module's
`from __future__ import annotations` broke it: conjure refused the class, or another object arrived without an error.
`__new__` and a metaclass's `__call__` weren't looked up at all.
"""
import sys
import types
from typing import Any, Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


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


@pytest.fixture()
def modules(monkeypatch: pytest.MonkeyPatch) -> Modules:
    """A writer of modules, with the engines every case asks for."""
    made = Modules(monkeypatch)
    made.write("engines", "class Engine: pass\nclass Motor: pass\n")
    return made


BASE_HEADER = "from __future__ import annotations\nfrom typing import Any\nfrom engines import Engine\n"


def _melded(modules: Modules, base: str, sub: str, **override: Any) -> Any:
    """
    Bind the engines and `Sub`, which inherits `Base` from a module with its annotations as text, and meld `Sub`.

    Args:
        modules: The module writer.
        base: The source of `Base`, after the header of its module.
        sub: The source of `Sub`'s module, after it imports `Base`.
        **override: Arguments given to the meld.

    Returns:
        Any: The melded `Sub`.
    """
    modules.write("bases", BASE_HEADER + base)
    subclass = modules.write("subs", "from bases import Base\n" + sub).Sub
    engines = sys.modules["engines"]
    book = Spellbook()
    book.get_configuration().set_property("phase_scheduler_workers_per_spellbook", 1)
    book.bind(spell=engines.Engine, existence=Existence.unique)
    book.bind(spell=engines.Motor, existence=Existence.unique)
    part = sys.modules["bases"].__dict__["Base"].__dict__.get("Part")
    if part is not None:
        book.bind(spell=part, existence=Existence.unique)
    book.bind(spell=subclass, existence=Existence.many)
    conduit = book.conjure(name="root")
    return conduit.meld(spell=subclass, override=override) if override else conduit.meld(spell=subclass)


def test_any_on_kwargs_of_an_inherited_constructor_is_no_dependency(modules: Modules) -> None:
    """The subclass's module didn't know `Any`, so conjure refused the class."""
    made = _melded(modules, "class Base:\n    def __init__(self, **kwargs: Any) -> None:\n        self.got = kwargs\n",
                   "class Sub(Base): ...\n")

    assert made.got == {}


def test_any_on_a_parameter_of_an_inherited_constructor_is_left_to_the_caller(modules: Modules) -> None:
    """Melder looked for something called "Any"."""
    base = "class Base:\n    def __init__(self, value: Any) -> None:\n        self.got = value\n"

    assert _melded(modules, base, "class Sub(Base): ...\n", value=5).got == 5
    with pytest.raises(TypeError, match="value"):
        _reset_world()
        _melded(modules, base, "class Sub(Base): ...\n")


@pytest.mark.parametrize(
    "sub",
    [
        pytest.param("from engines import Motor as Engine\nclass Sub(Base): ...\n", id="its_module_calls_motor_engine"),
        pytest.param("class Sub(Base):\n    Engine = int\n", id="its_body_calls_int_engine"),
    ],
)
def test_the_engine_the_base_asks_for_arrives(modules: Modules, sub: str) -> None:
    """The subclass's module or body gave the name another meaning."""
    made = _melded(modules, "class Base:\n    def __init__(self, engine: Engine) -> None:\n        self.got = engine\n",
                   sub)

    assert type(made.got) is sys.modules["engines"].Engine


@pytest.mark.parametrize(
    "base",
    [
        pytest.param("class Base:\n    class Part: pass\n    def __init__(self, part: Part) -> None:\n"
                     "        self.got = part\n", id="a_class_in_the_base_body"),
        pytest.param("class Base:\n    Power = Engine\n    def __init__(self, part: Power) -> None:\n"
                     "        self.got = part\n", id="an_alias_in_the_base_body"),
    ],
)
def test_a_name_from_the_body_of_the_base_class_is_found(modules: Modules, base: str) -> None:
    """The base's body is where the constructor is written."""
    made = _melded(modules, base, "class Sub(Base): ...\n")

    expected = sys.modules["bases"].Base.__dict__.get("Part", sys.modules["engines"].Engine)
    assert type(made.got) is expected


def test_a_new_with_text_annotations_is_read_where_it_is_written(modules: Modules) -> None:
    """`__new__`'s names weren't looked up at all: `int` became a thing Melder searched for."""
    base = ("from engines import Engine as Power\nclass Base:\n"
            "    def __new__(cls, size: int, power: Power):\n        made = super().__new__(cls)\n"
            "        made.got = (size, power)\n        return made\n")

    size, power = _melded(modules, base, "class Sub(Base): ...\n", size=3).got

    assert size == 3
    assert type(power) is sys.modules["engines"].Engine


def test_a_metaclass_call_is_read_where_it_is_written(modules: Modules) -> None:
    """When a metaclass gives the signature, its names are the metaclass module's."""
    base = ("from engines import Engine as Power\n"
            "class Meta(type):\n    def __call__(cls, power: Power):\n        made = super().__call__()\n"
            "        made.got = power\n        return made\n"
            "class Base(metaclass=Meta): ...\n")

    made = _melded(modules, base, "class Sub(Base): ...\n")

    assert type(made.got) is sys.modules["engines"].Engine


def test_a_wrapped_constructor_is_read_where_the_function_is_written(modules: Modules) -> None:
    """A decorator from another module copies the signature; the names stay the function's."""
    modules.write("decorators", "import functools\ndef logged(function):\n    @functools.wraps(function)\n"
                                "    def inner(*args, **kwargs):\n        return function(*args, **kwargs)\n"
                                "    return inner\n")
    base = ("from decorators import logged\nfrom engines import Engine as Power\nclass Base:\n"
            "    @logged\n    def __init__(self, power: Power) -> None:\n        self.got = power\n")

    made = _melded(modules, base, "class Sub(Base): ...\n")

    assert type(made.got) is sys.modules["engines"].Engine


def test_a_constructor_without_text_annotations_is_read_as_before(modules: Modules) -> None:
    """Annotations that are objects already need no names."""
    modules.write("plain", "from engines import Engine\nclass Base:\n"
                           "    def __init__(self, engine: Engine) -> None:\n        self.got = engine\n")
    subclass = modules.write("plainsub", "from plain import Base\nEngine = int\nclass Sub(Base): ...\n").Sub
    book = Spellbook()
    book.bind(spell=sys.modules["engines"].Engine, existence=Existence.unique)
    book.bind(spell=subclass, existence=Existence.many)

    made = book.conjure(name="root").meld(spell=subclass)

    assert type(made.got) is sys.modules["engines"].Engine


DATACLASS_HEADER = ("from __future__ import annotations\nimport dataclasses\nfrom typing import Any\n"
                    "from engines import Engine\n")


def _dataclass(modules: Modules, base: str, sub: str, **override: Any) -> Any:
    """
    Bind the engines and the dataclass `Sub`, which inherits `Base`'s fields from a module with text annotations.

    Args:
        modules: The module writer.
        base: The source of `Base`, after the header of its module.
        sub: The source of `Sub`'s module, after it imports `dataclasses` and `Base`.
        **override: Arguments given to the meld.

    Returns:
        Any: The melded `Sub`.
    """
    modules.write("databases", DATACLASS_HEADER + base)
    header = "from __future__ import annotations\nimport dataclasses\nfrom databases import Base\n"
    subclass = modules.write("datasubs", header + sub).Sub
    engines = sys.modules["engines"]
    book = Spellbook()
    book.get_configuration().set_property("phase_scheduler_workers_per_spellbook", 1)
    book.bind(spell=engines.Engine, existence=Existence.unique)
    book.bind(spell=engines.Motor, existence=Existence.unique)
    book.bind(spell=subclass, existence=Existence.many)
    conduit = book.conjure(name="root")
    return conduit.meld(spell=subclass, override=override) if override else conduit.meld(spell=subclass)


PLAIN_SUB = "@dataclasses.dataclass\nclass Sub(Base):\n    pass\n"


@pytest.mark.parametrize(
    "base, sub",
    [
        pytest.param("@dataclasses.dataclass\nclass Base:\n    engine: Engine\n",
                     "from engines import Motor as Engine\n" + PLAIN_SUB, id="its_module_calls_motor_engine"),
        pytest.param("@dataclasses.dataclass\nclass Base:\n    Power = Engine\n    engine: Power\n",
                     PLAIN_SUB, id="a_name_in_the_base_body"),
    ],
)
def test_an_inherited_field_gets_what_the_base_asks_for(modules: Modules, base: str, sub: str) -> None:
    """The generated constructor is written in the subclass's module; the field was written in the base's."""
    made = _dataclass(modules, base, sub)

    assert type(made.engine) is sys.modules["engines"].Engine


def test_an_inherited_any_field_is_left_to_the_caller(modules: Modules) -> None:
    """The subclass's module didn't know `Any`, and Melder looked for something called "Any"."""
    base = "@dataclasses.dataclass\nclass Base:\n    value: Any\n"

    assert _dataclass(modules, base, PLAIN_SUB, value=5).value == 5
    with pytest.raises(TypeError, match="value"):
        _reset_world()
        _dataclass(modules, base, PLAIN_SUB)


@pytest.mark.parametrize(
    "sub, expected",
    [
        pytest.param("from engines import Motor as Engine\n@dataclasses.dataclass\nclass Sub(Base):\n"
                     "    engine: Engine\n", "Motor", id="a_field_the_subclass_declares_again"),
        pytest.param("from engines import Motor as Engine\n@dataclasses.dataclass\nclass Sub(Base):\n"
                     "    def __init__(self, engine: Engine) -> None:\n        self.engine = engine\n",
                     "Motor", id="a_constructor_the_subclass_writes"),
        pytest.param("from engines import Motor\n@dataclasses.dataclass\nclass Sub(Base):\n"
                     "    motor: Motor = None\n", "Engine", id="a_field_the_subclass_adds"),
    ],
)
def test_what_the_subclass_writes_keeps_its_own_meaning(modules: Modules, sub: str, expected: str) -> None:
    """Only the inherited fields take the base's names."""
    made = _dataclass(modules, "@dataclasses.dataclass\nclass Base:\n    engine: Engine\n", sub)

    assert type(made.engine).__name__ == expected
