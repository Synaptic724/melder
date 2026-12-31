"""
Component tests: a program with an open SpellContract starts again from its cache (GitHub #532, melder 0.2.8367).

A plan that comes from the cache asks for the contract like a fresh one, and never hands the SpellContract object over.
Until 0.2.8366, the plan of a class further up was saved and loaded with that fault in it.
"""
import shutil
from typing import Any, List, Set

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.spellbook.spellbook_creation_system import SpellbookCreationSystem
from tests._open_contracts_support import Chain, Handed, refused, thing_of
from tests._threads_beside_changes_support import new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Restarts:
    """
    One program that starts again and again, each time in a fresh Aether, over the same cache folder.

    Contract:
        - `from_cache` has the names of the classes whose plan came from the cache, the lender's as well, one set for
          each start.
        - The folder is empty at the first start.
    """

    def __init__(self, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Name the program, empty its cache folder, and watch what is loaded.

        Args:
            name: The frame's name, and the folder's. Each test needs one of its own.
            monkeypatch: Takes the watching away at the end.
        """
        self.chain: Chain = Chain(name)
        self.from_cache: List[Set[str]] = []
        shutil.rmtree(Aether().storage_folders.cache_folder / name, ignore_errors=True)
        original = SpellbookCreationSystem._load_cached_spell_payloads_for_conjure

        def watched(**options: Any) -> Set[str]:
            """Load, and write the names down."""
            loaded: Set[str] = original(**options)
            pool = options["spellbook"]._spell_id_pool
            self.from_cache[-1].update(pool[spell_id].spell_name for spell_id in loaded)
            return loaded

        monkeypatch.setattr(
            SpellbookCreationSystem, "_load_cached_spell_payloads_for_conjure", staticmethod(watched)
        )

    def start(self) -> Conduit:
        """
        Start the program: a fresh Aether, the same classes, and their conjure.

        Returns:
            Conduit: The root "root", which owns the three classes above Thing.
        """
        reset_aether()
        self.chain.built.clear()
        self.from_cache.append(set())
        configuration = Aether()._ensure_frame(self.chain.frame).frame_configuration
        configuration.with_system_caching_enabled(True)
        configuration.with_system_cache_root_path(self.chain.frame)
        book: Spellbook = new_book(self.chain.frame)
        self.chain.bind(book)
        return book.conjure(dynamic=True, name="root")


def test_a_plan_from_the_cache_asks_for_the_contract_too(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every start refuses each class, builds nothing, takes the value from an override, and the late provider."""
    program = Restarts("restart-open", monkeypatch)

    for _ in range(3):
        root = program.start()
        for name in Chain.CLASSES:
            refused(lambda: root.meld(name))
        assert program.chain.built == []
        value = Handed()
        assert thing_of(root.meld("Top", override={"**thing": value})) is value

        program.chain.fill(root)

        for name in Chain.CLASSES:
            assert isinstance(thing_of(root.meld(name)), program.chain.classes["Thing"])
    everything = {"Thing", *Chain.CLASSES}
    assert program.from_cache == [set(), everything, everything]


def test_a_plan_that_was_saved_with_its_provider_asks_again_without_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """The provider belongs to one run of the program. In the next one, nobody has lent it yet."""
    program = Restarts("restart-filled", monkeypatch)
    for _ in range(2):
        root = program.start()
        refused(lambda: root.meld("Top"))
        program.chain.fill(root)
        assert isinstance(thing_of(root.meld("Top")), program.chain.classes["Thing"])

    root = program.start()

    refused(lambda: root.meld("Top"))
    program.chain.fill(root)
    assert isinstance(thing_of(root.meld("Top")), program.chain.classes["Thing"])
