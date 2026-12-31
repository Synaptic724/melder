"""
Unit tests - a function cached with `functools.cache` or `lru_cache` is the function it wraps (GitHub #561).

Its id was made from the word for the cache alone, so every cached function was the same spell, and an edit inside a
cached method didn't move its class's id.
"""
import functools
from typing import Any, ClassVar, Dict

import pytest

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


def _made(source: str, name: str = "T") -> Any:
    """Run source as a module of the program would, and return one thing it defines."""
    space: Dict[str, Any] = {"__name__": "userworld", "functools": functools}
    exec(source, space)
    return space[name]


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


class TestCachedFunctionsAreTheirOwn:
    """A cached function counts by the function inside, wherever it is held."""

    SHAPES: ClassVar[Dict[str, str]] = {
        "a_function": "@functools.cache\ndef T():\n    return BODY\n",
        "a_sized_cache": "@functools.lru_cache(maxsize=4)\ndef T():\n    return BODY\n",
        "a_method": "class T:\n    @functools.cache\n    def run(self):\n        return BODY\n",
        "a_static_method": "class T:\n    @staticmethod\n    @functools.lru_cache\n    def run():\n        return BODY\n",
        "a_class_method": "class T:\n    @classmethod\n    @functools.cache\n    def run(cls):\n        return BODY\n",
        "a_property": "class T:\n    @property\n    @functools.cache\n    def run(self):\n        return BODY\n",
        "a_class": "@functools.cache\nclass T:\n    def run(self):\n        return BODY\n",
        "an_objects_data": ("@functools.cache\ndef load():\n    return BODY\n"
                            "class Job:\n    def __init__(self):\n        self.load = load\n"
                            "T = Job()\n"),
        "a_value_in_a_list": "@functools.cache\ndef load():\n    return BODY\nT = [load]\n",
    }

    @pytest.mark.parametrize("shape", sorted(SHAPES))
    def test_an_edit_inside_it_moves_the_id(self, shape: str) -> None:
        """Two bodies, two ids; the same source built again gives the same one."""
        one, two = (self.SHAPES[shape].replace("BODY", body) for body in ("1", "2"))

        assert _id(_made(one)) != _id(_made(two))
        assert _id(_made(one)) == _id(_made(one))

    def test_two_cached_functions_are_two_spells(self) -> None:
        """The second `bind` was refused as already registered."""
        source = "@functools.cache\ndef get_settings():\n    return 1\n@functools.cache\ndef get_database():\n    return 1\n"

        assert _id(_made(source, "get_settings")) != _id(_made(source, "get_database"))

    @pytest.mark.parametrize(
        "one, other",
        [
            pytest.param("functools.lru_cache(maxsize=4)", "functools.lru_cache(maxsize=8)", id="another_size"),
            pytest.param("functools.lru_cache(maxsize=4)", "functools.lru_cache(maxsize=4, typed=True)", id="typed"),
            pytest.param("functools.cache", "functools.lru_cache", id="no_limit_or_the_default"),
        ],
    )
    def test_the_caches_settings_count(self, one: str, other: str) -> None:
        """A decorator's argument is part of the code, as for any decorator."""
        source = "@WRAP\ndef T(x):\n    return x\n"

        assert _id(_made(source.replace("WRAP", one))) != _id(_made(source.replace("WRAP", other)))

    def test_using_the_cache_keeps_the_id(self) -> None:
        """What has been cached is not code and not data of the spell."""
        cached = _made("@functools.cache\ndef T(x):\n    return [x]\n")
        before = _id(cached)

        for value in range(50):
            cached(value)

        assert _id(cached) == before
        cached.cache_clear()
        assert _id(cached) == before

    def test_it_reads_as_the_function_and_the_settings(self) -> None:
        """The text behind the id."""
        text = SpellCodeDigest().target_encoding(_made("@functools.cache\ndef T():\n    return 1\n"))

        assert text.startswith("value cached(fn:")
        assert text.endswith(",None,builtins.bool:False)")

    def test_a_cached_builtin_counts_by_its_name(self) -> None:
        """A library function kept in a cache is named, so two of them differ."""
        assert _id(functools.cache(len)) != _id(functools.cache(abs))
        assert _id(functools.cache(len)) == _id(functools.cache(len))

    def test_a_cached_function_that_calls_itself_has_an_id(self) -> None:
        """A nested recursive cached function holds itself through its closure."""
        source = ("def build():\n    @functools.cache\n    def step(n):\n        return step(n - 1) if n else BODY\n"
                  "    return step\nT = build()\n")

        assert _id(_made(source.replace("BODY", "1"))) == _id(_made(source.replace("BODY", "1")))
        assert _id(_made(source.replace("BODY", "1"))) != _id(_made(source.replace("BODY", "2")))

    def test_a_wrapper_without_its_function_still_gets_an_id(self) -> None:
        """Somebody deleted `__wrapped__`; an id is made and nothing raises."""
        cached = _made("@functools.cache\ndef T():\n    return 1\n")
        del cached.__wrapped__

        assert len(_id(cached)) == 64
