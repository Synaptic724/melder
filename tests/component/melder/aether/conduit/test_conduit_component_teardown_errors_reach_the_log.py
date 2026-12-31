"""
Component: an error late in a teardown is logged, because a part that borrows a logger doesn't end it (GitHub #493,
wave 1 of #497).

Until then the ward ended the logger that it shares with its Conduit, and the Book's cache utility the one that it
shares with its Book. Whatever failed after that in the same teardown was logged nowhere.
"""
import logging
from typing import Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.creations.creations import Creations
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.helpers.init_helpers import InitHelpers
from melder.utilities.logger.safe_logger import SafeLogger


class Service:
    """A plain spell."""


class _Lines(logging.Handler):
    """Keeps the text of every record that it gets."""

    def __init__(self) -> None:
        """Start with no line."""
        super().__init__()
        self.texts: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        """
        Keep one record's text.

        Args:
            record: The logged record.
        """
        self.texts.append(record.getMessage())


def _reset_aether() -> None:
    """Make a fresh Aether and rebind it on Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    _reset_aether()
    yield
    _reset_aether()


@pytest.fixture
def lines() -> Iterator[_Lines]:
    """Give a standard logger of this test's own, and take its handler off again."""
    handler = _Lines()
    logger = logging.getLogger("melder-teardown-errors")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)


def _root(frame: str) -> Conduit:
    """
    Conjure one dynamic root with a bound class.

    Args:
        frame: The frame's name.

    Returns:
        Conduit: The root.
    """
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.bind(spell=Service, existence="unique")
    return book.conjure(dynamic=True, name="root")


def test_an_error_after_the_wards_end_is_logged(lines: _Lines, monkeypatch: pytest.MonkeyPatch) -> None:
    """The store ends after the ward; what goes wrong there stands in the Conduit's log."""
    root = _root("teardown-ward")
    shared: SafeLogger = InitHelpers.resolve_safe_logger(logging.getLogger("melder-teardown-errors"))
    root._logger = shared
    root._conduit_ward._logger = shared

    def _fail(self: Creations) -> None:
        """Fail in place of the store's cleanup."""
        raise RuntimeError("forced: the store can't end")

    monkeypatch.setattr(Creations, "cleanup", _fail)
    root.cleanup()

    assert any("Error cleaning creations" in text for text in lines.texts)
    assert shared.cleaned is True, "the Conduit still ends its own logger, last"


def test_the_books_cache_utility_leaves_the_books_logger_alone() -> None:
    """The Book goes on logging with its logger after its cache utility has ended."""
    root = _root("teardown-cache")
    book = root._spellbook
    caching_system = book._get_or_create_caching_system()
    assert caching_system._logger is book._logger

    caching_system.cleanup()

    assert book._logger.cleaned is False
    book._caching_system = None
    root.cleanup()
