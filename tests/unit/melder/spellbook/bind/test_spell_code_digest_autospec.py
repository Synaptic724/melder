"""
Unit tests - a function made by `create_autospec` gets an id (GitHub #563).

`create_autospec` returns a real function that keeps a mock in its `__dict__`. The mock claims to be a function
(`__class__`), and its `__code__` is a mock too, so computing the id raised `TypeError`. A function row takes only what
has a real code object; what only claims to be a function is read as the object it is.
"""
import os
import pathlib
import subprocess
import sys
import types
from typing import Any, Dict
from unittest.mock import MagicMock, create_autospec

from melder import __file__ as melder_file
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest

WORK = "def work(left, right=2):\n    return left + right\n"


def work(left: int, right: int = 2) -> int:
    """The function that the mocks stand in for."""
    return left + right


class Pretender:
    """Claims to be a function and has no code."""

    @property
    def __class__(self) -> type:
        """Claim to be a function."""
        return types.FunctionType


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


def _encoding(target: Any) -> str:
    """Return a target's encoding from a fresh digest."""
    return SpellCodeDigest().target_encoding(target)


class TestAFunctionFromCreateAutospecGetsAnId:
    """The autospecced function is a function; the mock inside it is an object."""

    def test_binding_an_autospecced_function_does_not_raise(self) -> None:
        """The function that `create_autospec` returns gets an id."""
        assert len(_id(create_autospec(work))) == 64

    def test_a_class_that_holds_an_autospecced_function_gets_an_id(self) -> None:
        """Held as a class value, it is read the same way."""
        holding = type("Holding", (), {"__module__": __name__, "run": create_autospec(work)})

        assert len(_id(holding)) == 64

    def test_a_mock_that_claims_to_be_a_function_is_read_as_the_object_it_is(self) -> None:
        """A `spec`'d mock is a mock: named by its type, never read by a mocked `__code__`."""
        assert _encoding([MagicMock(spec=work)]) == "value builtins.list[ref:unittest.mock.MagicMock]"

    def test_an_object_that_claims_to_be_a_function_and_has_no_code_is_read_as_an_object(self) -> None:
        """Without a code object it isn't a function, whatever its `__class__` says."""
        assert _encoding([Pretender()]).startswith(f"value builtins.list[obj:{__name__}.Pretender{{")

    def test_the_id_is_the_same_in_another_process(self) -> None:
        """The mock holds addresses; none of them enters the id."""
        script = (
            "from unittest.mock import create_autospec\n"
            "from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest\n"
            "space = {'__name__': 'userworld'}\n"
            f"exec({WORK!r}, space)\n"
            "print(SpellCodeDigest().spell_id(create_autospec(space['work'])))\n"
        )
        source_root = str(pathlib.Path(melder_file).resolve().parents[1])
        environment = dict(os.environ, PYTHONPATH=source_root)
        done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=environment,
                              check=True, timeout=120)
        space: Dict[str, Any] = {"__name__": "userworld"}
        exec(WORK, space)

        assert done.stdout.strip() == _id(create_autospec(space["work"]))
