"""
Component tests: a bind that is refused ends what it had made (GitHub #500).

Contract:
    - A bind refused by the Protocol check, or by `Spell` itself, leaves no `SpellIndex` uncleaned.
    - A bind that succeeds keeps its index.
"""
from typing import Any, Iterator, List, Protocol

import pytest

from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.spellbook import Spellbook
from tests._threads_beside_changes_support import new_book, reset_aether


class _Needs(Protocol):
    """A Protocol that the plain classes here don't meet."""

    def missing(self) -> None:
        """Never there."""


class _LacksTheMethod:
    """A class that doesn't meet `_Needs`."""


class _ExtraName:
    """A class that is fine to bind, and a bind of it may still be refused."""


class _Bound:
    """A class that binds."""


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


@pytest.fixture()
def made_indexes(monkeypatch: pytest.MonkeyPatch) -> List[SpellIndex]:
    """Write down every index that a bind makes."""
    made: List[SpellIndex] = []
    real = SpellIndex.for_binding

    def spy(*args: Any, **kwargs: Any) -> SpellIndex:
        """Make the index as the bind would, and keep it."""
        made.append(real(*args, **kwargs))
        return made[-1]

    monkeypatch.setattr(SpellIndex, "for_binding", spy)
    return made


def _book(frame: str) -> Spellbook:
    """Return a book for one test."""
    return new_book(frame)


def test_a_bind_refused_by_the_protocol_check_leaves_no_index_uncleaned(made_indexes: List[SpellIndex]) -> None:
    """The index that the bind had made, if it made one, is cleaned."""
    with pytest.raises(TypeError, match="does not structurally implement"):
        _book("refused_protocol").bind(spell=_LacksTheMethod, spellframe=_Needs, existence="unique")

    assert [index for index in made_indexes if not index.cleaned] == []


def test_a_bind_refused_by_spell_itself_leaves_no_index_uncleaned(made_indexes: List[SpellIndex]) -> None:
    """A metadata name that `Spell` takes itself is refused by `Spell`, and its index is cleaned."""
    with pytest.raises(TypeError, match="multiple values for keyword argument"):
        _book("refused_spell").bind(spell=_ExtraName, existence="unique", spell_index=1)

    assert [index for index in made_indexes if not index.cleaned] == []


def test_a_bind_that_succeeds_keeps_its_index(made_indexes: List[SpellIndex]) -> None:
    """The index of a bound spell stays."""
    _book("kept_index").bind(spell=_Bound, existence="unique")

    assert len(made_indexes) == 1
    assert not made_indexes[0].cleaned
