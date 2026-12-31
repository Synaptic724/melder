"""
Component: all Books of a program share what is known about the installed packages (wave 4 of #497; #463, #486).

A program that binds many classes of a package whose install name isn't its import name had all installed packages
searched once for each Book, and once more for each question about a class. With 71 packages, 20 Books took 2.3 seconds.
Now the Aether owns the answers, and ends them.
"""
import importlib.metadata
from pathlib import Path
from typing import Callable, Iterable, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.spellbook.bind.bind import Bind
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from tests._made_up_packages_support import MadeUpSite
from tests._threads_beside_changes_support import new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


@pytest.fixture
def classes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[List[type]]:
    """Twelve classes from a package that isn't called like its import."""
    site = MadeUpSite(tmp_path, monkeypatch)
    text = "\n".join(f"class Thing{number}:\n    pass\n" for number in range(12))
    site.install("installed-otherwise", "3.0", {"made_up_things/__init__.py": text})
    module = site.load("made_up_things")
    yield [getattr(module, f"Thing{number}") for number in range(12)]
    site.end()


@pytest.fixture
def two_versions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Tuple[type, Callable[[], type]]]:
    """A class of a package, and what brings the one that takes its place: an upgrade, and a new load of the module."""
    site = MadeUpSite(tmp_path, monkeypatch)
    site.install("made-up-tool", "1.0", {"made_up_tool/__init__.py": "class Tool:\n    version = 1\n"})
    old = site.load("made_up_tool").Tool

    def upgrade() -> type:
        """Upgrade the package, load its module again, and return the new class."""
        site.install("made-up-tool", "2.0", {"made_up_tool/__init__.py": "class Tool:\n    version = 2  # upgraded\n"})
        return site.reload("made_up_tool").Tool

    yield old, upgrade
    site.end()


@pytest.fixture
def searches(classes: List[type], monkeypatch: pytest.MonkeyPatch) -> List[int]:
    """One entry for each search of all installed packages."""
    log: List[int] = []
    search: Callable[..., Iterable[importlib.metadata.Distribution]] = importlib.metadata.distributions

    def counted(**chosen: str) -> Iterable[importlib.metadata.Distribution]:
        """Search as usual, and write it down when it's for all of them, and not for one by its name."""
        if not chosen:
            log.append(1)
        return search(**chosen)

    monkeypatch.setattr(importlib.metadata, "distributions", counted)
    return log


def test_many_books_and_every_question_about_a_class_take_one_search(
        classes: List[type], searches: List[int],
) -> None:
    """A Book for each of four classes, and then every other way that asks for a class's id."""
    for number, kind in enumerate(classes[:4]):
        new_book(f"book-{number}").bind(spell=kind, existence="unique")
    book = new_book("questions")
    book.ensure_bound(spell=classes[4], existence="unique")

    assert book.inspect_spell(classes[4])
    assert book.inspect_spell(classes[6]) is None
    assert book.check_if_bound(classes[4])
    assert book.registered_spell_id(classes[5]) is None
    assert len(searches) == 1


def test_a_load_beside_a_running_frame_takes_no_search_of_its_own(classes: List[type], searches: List[int]) -> None:
    """Before it builds, a load asks for the id of each saved class, to see whether somebody has bound it already."""
    def start() -> Crystallizer:
        """Begin as a new program does, with the recording on."""
        reset_aether()
        recorder = Aether().crystallizer
        recorder.activate(CrystallizerConfiguration().with_defaults().activate())
        return recorder

    recorder = start()
    book = new_book("saved")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=False, ai_native=False,
    )
    book.bind(spell=classes[0], existence="unique")
    book.conjure(name="root")
    checkpoint_id = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint_id)
    recorder = start()
    recorder.reload_cached_checkpoint(checkpoint_id)
    new_book("running").bind(spell=classes[1], existence="unique")
    before = len(searches)

    report = recorder.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    assert isinstance(Aether().get_conduit_by_name("root", "saved").meld(classes[0]), classes[0])
    assert len(searches) == before


def test_a_shared_answer_gives_the_id_that_a_class_has_by_itself(classes: List[type]) -> None:
    """The shared answer is the one that a digest finds alone."""
    book = new_book("ids")

    assert book.bind(spell=classes[0], existence="unique") == Bind.spell_id_inspector(classes[0])


def test_after_an_upgrade_the_new_class_can_be_bound_beside_the_old_one(
        two_versions: Tuple[type, Callable[[], type]],
) -> None:
    """Each has an id of its own, and each Spellbook builds what it has bound."""
    old, upgrade = two_versions
    first, second = new_book("first"), new_book("second")
    old_id = first.bind(spell=old, existence="unique")
    new = upgrade()

    new_id = second.bind(spell=new, existence="unique")

    assert new_id != old_id
    assert first.conjure(name="first").meld("Tool").version == 1
    assert second.conjure(name="second").meld("Tool").version == 2


def test_after_an_upgrade_the_new_class_can_be_staged_and_notched_to(
        two_versions: Tuple[type, Callable[[], type]],
) -> None:
    """It's a second version of the same spell, like a changed class of the program itself."""
    old, upgrade = two_versions
    book = new_book("notch")
    old_id = book.bind(spell=old, existence="unique", permissions="create")
    root = book.conjure(dynamic=True, name="root")
    index = root.get_spell_by_spell_id(old_id).spell_index
    new = upgrade()

    new_id = root.bind_inactive(spell=new, spell_index=index, existence="unique", permissions="create")
    root.notch_spell(spell_index=index, spell_id=new_id)

    assert root.meld("Tool").version == 2


def test_the_answers_end_with_the_aether(classes: List[type], searches: List[int]) -> None:
    """The next Aether starts with none."""
    new_book("before").bind(spell=classes[0], existence="unique")
    before = Aether()._installed_packages

    reset_aether()
    assert before.cleaned
    new_book("after").bind(spell=classes[0], existence="unique")

    assert Aether()._installed_packages is not before
    assert len(searches) == 2
