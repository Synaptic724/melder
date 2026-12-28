"""
The saved build plans have a limit, and all worlds share one folder (0.2.8354, GitHub #509 and #488).

Nothing deleted a plan until 0.2.8353. A program that builds a world for each customer got a folder that grew for ever.
"""
import os
from pathlib import Path
from threading import Barrier, Thread
from typing import List

import pytest

from melder.utilities.caching_system.caching_system import CachingSystem


def _save(folder: Path, world: str, root: str = "root", stamp: str = "") -> Path:
    """
    Save the plan of one world.

    Args:
        folder: The folder that the plans lie in.
        world: The name of the world.
        root: The name of its root conduit.
        stamp: Something to find again in the file.

    Returns:
        Path: The file of the plan.
    """
    plan = CachingSystem(frame_name=world, conduit_name=root, cache_root_path=folder)
    plan.set_world_stamp(stamp)
    assert plan.emit() is True
    path = plan.bundle_path
    plan.cleanup()
    return path


def _age(path: Path, seconds: int) -> None:
    """Set back the time at which a plan was saved, because several are saved within one tick of the clock."""
    then = path.stat().st_mtime - seconds
    os.utime(path, (then, then))


def test_the_plan_that_was_saved_longest_ago_goes_first(tmp_path: Path) -> None:
    """A hundred plans fit. With one more, the one that nobody has saved for the longest time goes."""
    paths = [_save(tmp_path, "world_{0}".format(number)) for number in range(100)]
    for number, path in enumerate(paths):
        _age(path, 1000 - number)
    _save(tmp_path, "world_0")

    newest = _save(tmp_path, "world_100")

    assert len(list(tmp_path.iterdir())) == 100
    assert not paths[1].exists(), "it was saved longest ago, because the first one was saved again"
    assert paths[0].exists() and paths[2].exists() and newest.exists()


def test_a_plan_that_was_just_saved_never_goes(tmp_path: Path) -> None:
    """The clock was set back, so every other plan seems to be newer."""
    for number in range(100):
        _age(_save(tmp_path, "world_{0}".format(number)), -3600)

    assert _save(tmp_path, "the_new_one").exists()
    assert len(list(tmp_path.iterdir())) == 100


def test_many_writers_keep_the_limit_and_none_fails(tmp_path: Path) -> None:
    """Several processes save new plans into the full folder, and want to delete the same old ones."""
    for number in range(100):
        _save(tmp_path, "old_{0}".format(number))
    together = Barrier(6)
    failures: List[BaseException] = []

    def work(name: int) -> None:
        """Save ten new worlds beside the others."""
        together.wait()
        try:
            for number in range(10):
                _save(tmp_path, "new_{0}_{1}".format(name, number))
        except BaseException as error:
            failures.append(error)

    threads = [Thread(target=work, args=(name,)) for name in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert failures == []
    assert len(list(tmp_path.glob("*.meldercache"))) <= 100


def test_a_folder_that_cannot_be_listed_fails_no_save(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A folder can take a new file and still refuse to be listed. The plan is saved, and only the limit waits."""
    def refuse(path: Path) -> None:
        """Answer as such a folder does."""
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(os, "scandir", refuse)

    assert _save(tmp_path, "ops").exists()


@pytest.mark.parametrize("world", ["tenant:42", "a/b", "..", "50%", "Kunde Müller", "con"])
def test_a_world_can_have_any_name(world: str, tmp_path: Path) -> None:
    """The name of a world isn't made for files. Its plan is saved in the folder all the same, and found again."""
    path = _save(tmp_path, world, stamp="found")

    assert path.parent == tmp_path
    again = CachingSystem(frame_name=world, conduit_name="root", cache_root_path=tmp_path)
    assert again.world_stamp == "found"
    again.cleanup()


def test_two_worlds_whose_names_differ_in_case_never_read_each_other(tmp_path: Path) -> None:
    """Windows and macOS take "Shop" and "shop" for one file. The rename makes it one on every system."""
    _save(tmp_path, "Shop", stamp="the first one's").rename(tmp_path / "shop__root.meldercache")

    other = CachingSystem(frame_name="shop", conduit_name="root", cache_root_path=tmp_path)

    assert other.world_stamp == ""
    other.cleanup()


def test_two_worlds_whose_names_meet_never_read_each_other(tmp_path: Path) -> None:
    """World "a__b" with the root "c", and world "a" with the root "b__c", would have the same file."""
    _save(tmp_path, "a__b", "c", stamp="the first one's")

    other = CachingSystem(frame_name="a", conduit_name="b__c", cache_root_path=tmp_path)

    assert other.world_stamp == ""
    other.cleanup()
