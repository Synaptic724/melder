"""
Unit tests - a `singledispatch` function keeps one spell id (GitHub #566).

Once a class is registered on an abstract class, `singledispatch` keeps abc's cache token in the closures of its
`dispatch` and `register` functions. The token counts every `ABC.register` of the process, so the id moved when any
class was registered anywhere and differed from one process to the next. It is read as the None that the cell holds
while no abstract class is registered.
"""
import abc
import functools
import os
import pathlib
import subprocess
import sys
from typing import Any, Callable, ClassVar, Dict, Set

import pytest

from melder import __file__ as melder_file
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


class Shape(abc.ABC):
    """An abstract class that a dispatcher registers on."""


class Holder:
    """An object whose data holds whatever it's given."""

    def __init__(self, value: Any) -> None:
        """Keep the value."""
        self.value = value


def _dispatcher(*registered: type) -> Callable[..., str]:
    """Make a new `singledispatch` function with one more case for each class given."""

    @functools.singledispatch
    def describe(value: object) -> str:
        """The generic case."""
        return "object"

    def described(value: object) -> str:
        """A registered case."""
        return "registered"

    for cls in registered:
        describe.register(cls, described)
    return describe


def _register_elsewhere() -> None:
    """Register a class on an abstract class of its own, which moves abc's cache token for the whole process."""
    elsewhere = abc.ABCMeta("Elsewhere", (), {})
    elsewhere.register(int)


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


HOLDERS: Dict[str, Callable[[Callable[..., str]], Any]] = {
    "the_function": lambda describe: describe,
    "a_class_value": lambda describe: type("Holding", (), {"__module__": __name__, "run": staticmethod(describe)}),
    "an_objects_data": Holder,
}


class TestASingledispatchFunctionKeepsItsId:
    """What other classes register elsewhere in the process never counts."""

    @pytest.mark.parametrize("holder", sorted(HOLDERS))
    def test_an_abc_register_elsewhere_and_a_call_keep_the_id(self, holder: str) -> None:
        """The token moves with the register and the call; the id doesn't."""
        describe = _dispatcher(Shape)
        target = HOLDERS[holder](describe)
        before = _id(target)

        _register_elsewhere()
        describe(1)

        assert _id(target) == before

    WORLD: ClassVar[str] = (
        "import abc\n"
        "import functools\n"
        "class Shape(abc.ABC):\n"
        "    pass\n"
        "@functools.singledispatch\n"
        "def describe(value):\n"
        "    return 'object'\n"
        "def described(value):\n"
        "    return 'shape'\n"
        "describe.register(Shape, described)\n"
    )

    def test_the_id_is_the_same_in_processes_that_registered_differently(self) -> None:
        """Two processes with different tokens, and this one, agree."""
        source_root = str(pathlib.Path(melder_file).resolve().parents[1])
        environment = dict(os.environ, PYTHONPATH=source_root)
        found: Set[str] = set()
        for registers in (0, 5):
            script = (
                "import abc\n"
                f"for _ in range({registers}):\n"
                "    abc.ABCMeta('Elsewhere', (), {}).register(int)\n"
                "from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest\n"
                "space = {'__name__': 'userworld'}\n"
                f"exec({self.WORLD!r}, space)\n"
                "print(SpellCodeDigest().spell_id(space['describe']))\n"
            )
            done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=environment,
                                  check=True, timeout=120)
            found.add(done.stdout.strip())
        space: Dict[str, Any] = {"__name__": "userworld"}
        exec(self.WORLD, space)
        found.add(_id(space["describe"]))

        assert len(found) == 1


class TestWhatCountedStillCounts:
    """Only singledispatch's own token is left out."""

    def test_registering_another_class_still_moves_the_id(self) -> None:
        """The registry is part of the function."""
        describe = _dispatcher(Shape)
        before = _id(describe)

        describe.register(int, lambda value: "number")

        assert _id(describe) != before

    def test_a_closure_of_your_own_with_the_same_names_still_counts(self) -> None:
        """A captured value of the program's counts, whatever it is called."""

        def capture(cache_token: int) -> Callable[[], Any]:
            """Make a function that keeps both names."""
            dispatch_cache: Dict[type, str] = {}

            def read() -> Any:
                """Return what is kept."""
                return cache_token, dispatch_cache

            return read

        assert _id(capture(1)) != _id(capture(2))
