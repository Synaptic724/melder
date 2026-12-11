"""
Unit: `Bind.spell_id_for`, the spell_id a target gets from the Bind's own memoized digest (0.2.8325, GitHub #358).

`Spellbook.ensure_bound` asks it for the id before deciding whether to bind. It must give exactly the id
`Bind.spell_id_inspector` gives - and so the id `_bind_logic` registers - for every kind of target, every time, and a
cleaned Bind must refuse it.
"""
from typing import Any, Callable

import pytest

from melder.aether.spellbook.bind.bind import Bind


class _Target:
    """A class target with a method and a class-level value, both part of its spell_id."""

    LIMIT = 3

    def scaled(self, value: int) -> int:
        """
        Scale a value.

        Args:
            value (int): The value.

        Returns:
            int: The value times LIMIT.
        """
        return value * self.LIMIT


def _function_target(value: int) -> int:
    """
    A function target.

    Args:
        value (int): The value.

    Returns:
        int: The value plus one.
    """
    return value + 1


class _StubSpellbook:
    """The owning Spellbook a Bind is built with; `spell_id_for` reads nothing from it."""


@pytest.mark.parametrize(
    "target_factory",
    [lambda: _Target, lambda: _function_target, lambda: _Target()],
    ids=["class", "function", "existing_object"],
)
def test_spell_id_for_equals_the_inspector_id_and_stays_the_same(target_factory: Callable[[], Any]) -> None:
    """The memoized digest gives the inspector's id, on the first call and again once the memo holds the code."""
    bind = Bind(_StubSpellbook())
    target = target_factory()
    expected = Bind.spell_id_inspector(target)
    assert bind.spell_id_for(target) == expected
    assert bind.spell_id_for(target) == expected
    bind.cleanup()


def test_a_cleaned_bind_refuses_spell_id_for() -> None:
    """After cleanup the Bind holds no digest, so the call is refused with the cleaned RuntimeError."""
    bind = Bind(_StubSpellbook())
    bind.cleanup()
    with pytest.raises(RuntimeError):
        bind.spell_id_for(_Target)
