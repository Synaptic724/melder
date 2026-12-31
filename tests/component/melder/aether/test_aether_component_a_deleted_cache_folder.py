"""
Component: the cache folder is deleted while a program runs (promised by GitHub #488, tested by GitHub #513).

`StorageFolders` says that anything in the cache folder may be deleted at any time. A program that runs goes on, and the
next save makes the folder again.
"""
import shutil
import time
from pathlib import Path
from typing import Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from tests._threads_beside_changes_support import Threads, make_class, new_book


@pytest.fixture(autouse=True)
def home(tmp_path: Path) -> Iterator[Path]:
    """Give each test an Aether of its own, which stores everything in a new folder."""
    Aether().cleanup()
    Aether().activate(AetherConfiguration().with_defaults().with_melder_home(tmp_path).activate())
    yield tmp_path
    Aether().cleanup()


def conjured(frame: str) -> Conduit:
    """
    Conjure a dynamic root whose build plans are saved.

    Args:
        frame: The frame's name, which is also the name of its one class.

    Returns:
        Conduit: The root.
    """
    book = new_book(frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=True,
    )
    book.bind(spell=make_class(frame), existence="many")
    return book.conjure(dynamic=True, name="root")


def saved_plans(home: Path) -> List[str]:
    """
    Name the files with saved build plans.

    Args:
        home: Where everything is stored.

    Returns:
        List[str]: Their names, sorted.
    """
    return sorted(path.name for path in (home / "cache").rglob("*.meldercache"))


@pytest.mark.parametrize("levels", [0, 1, 2], ids=["of this copy", "of this version", "the whole cache"])
def test_a_deleted_cache_folder_is_made_again_by_the_next_save(home: Path, levels: int) -> None:
    """What is built already goes on without it. The next class that is bound late brings the folder back."""
    root = conjured("Early")
    root.meld("Early")
    assert saved_plans(home) == ["Early__root.meldercache"]
    folder = [Aether().storage_folders.cache_folder, *Aether().storage_folders.cache_folder.parents][levels]
    assert folder.is_relative_to(home / "cache")

    shutil.rmtree(folder)
    assert type(root.meld("Early")).__name__ == "Early"
    assert saved_plans(home) == []

    root.bind(spell=make_class("Late"), existence="many")
    assert type(root.meld("Late")).__name__ == "Late"
    assert saved_plans(home) == ["Early__root.meldercache"]


def test_another_world_starts_after_the_cache_folder_was_deleted(home: Path) -> None:
    """Its first save makes the folder again. The world from before doesn't notice."""
    first = conjured("First")
    first.meld("First")
    shutil.rmtree(home / "cache")

    second = conjured("Second")

    assert type(second.meld("Second")).__name__ == "Second"
    assert type(first.meld("First")).__name__ == "First"
    assert saved_plans(home) == ["Second__root.meldercache"]


def test_a_root_ends_without_its_cache_folder(home: Path) -> None:
    """There is nothing to save any more, and nothing to complain about."""
    root = conjured("Ending")
    root.meld("Ending")
    shutil.rmtree(home / "cache")

    root.cleanup()

    assert root.cleaned
    assert saved_plans(home) == []


def test_binds_and_melds_go_on_while_another_thread_deletes_the_cache(home: Path) -> None:
    """Three threads bind and meld one new class after the other, and each first meld saves. None of them fails."""
    roots = [conjured(f"Team{number}") for number in range(3)]
    working: List[int] = [0, 1, 2]
    deleted: List[float] = []

    def work(number: int) -> None:
        """Bind and meld new classes in one world, until the folder has been deleted often enough."""
        turn = 0
        try:
            while len(deleted) < 40:
                turn += 1
                name = f"Team{number}Class{turn}"
                roots[number].bind(spell=make_class(name), existence="many")
                assert type(roots[number].meld(name)).__name__ == name
        finally:
            working.remove(number)

    def delete() -> None:
        """Delete the folder whenever it's there, for as long as somebody works."""
        while working:
            if (home / "cache").exists():
                shutil.rmtree(home / "cache", ignore_errors=True)
                deleted.append(time.monotonic())
            time.sleep(0.001)

    with Threads() as threads:
        threads.start(delete, "deletes")
        for number in range(3):
            threads.start(lambda number=number: work(number), f"team {number}")

    assert len(deleted) >= 40
