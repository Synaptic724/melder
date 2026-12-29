"""
Unit: which installed package a module comes from (wave 4 of #497; #463, #486).

The version of that package counts for the spell id of a class (D6). Until 0.2.8362 only the first part of the module's
name was looked at. So a class from `google.cloud.storage` counted with the version of `google-api-core`, and one from
`attrs` with that of a package that is called `attr`. And every Book searched all installed packages again.
"""
import importlib.metadata
import threading
from pathlib import Path
from typing import Callable, Dict, Iterator, List

import pytest

from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest
from tests._made_up_packages_support import MadeUpSite

EMPTY = "class Thing:\n    pass\n"


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpSite]:
    """A site-packages folder for made-up packages."""
    folder = MadeUpSite(tmp_path, monkeypatch)
    yield folder
    folder.end()


@pytest.fixture
def packages() -> Iterator[InstalledPackages]:
    """What the test asks; it ends with the test."""
    asked = InstalledPackages()
    yield asked
    asked.cleanup()


@pytest.fixture
def searches(monkeypatch: pytest.MonkeyPatch) -> List[int]:
    """One entry for each search of all installed packages."""
    log: List[int] = []
    search: Callable[[], Dict[str, List[str]]] = importlib.metadata.packages_distributions

    def counted() -> Dict[str, List[str]]:
        """Search as usual, and write it down."""
        log.append(1)
        return search()

    monkeypatch.setattr(importlib.metadata, "packages_distributions", counted)
    return log


# --- which package it is


def test_of_packages_that_share_a_first_name_the_one_that_holds_the_module_counts(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """The first one in the alphabet no longer counts for all of them."""
    site.install("google-api-core", "1.0", {"google/api_core/__init__.py": EMPTY})
    site.install("google-cloud-storage", "2.0", {"google/cloud/storage/__init__.py": EMPTY,
                                                 "google/cloud/storage/client.py": EMPTY})
    for module in ("google.api_core", "google.cloud.storage", "google.cloud.storage.client"):
        site.load(module)

    assert packages.package_of("google.api_core") == "google-api-core==1.0"
    assert packages.package_of("google.cloud.storage") == "google-cloud-storage==2.0"
    assert packages.package_of("google.cloud.storage.client") == "google-cloud-storage==2.0"


def test_a_package_that_only_has_the_same_name_as_the_import_doesnt_count(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """`made_up_attr` comes from `made-up-attrs`. Another package is called like the import."""
    site.install("made-up-attr", "0.1", {"something_else.py": EMPTY})
    site.install("made-up-attrs", "25.0", {"made_up_attr/__init__.py": EMPTY})
    site.load("made_up_attr")

    assert packages.package_of("made_up_attr") == "made-up-attrs==25.0"


def test_a_package_with_the_imports_own_name_is_written_like_the_import(
        site: MadeUpSite, packages: InstalledPackages, searches: List[int],
) -> None:
    """That's how it has always been written, so the ids stay. It takes no search of all packages."""
    site.install("Made-Up-Tool", "3.1", {"made_up_tool/__init__.py": EMPTY, "made_up_tool/inner.py": EMPTY})
    site.load("made_up_tool.inner")

    assert packages.package_of("made_up_tool") == "made_up_tool==3.1"
    assert packages.package_of("made_up_tool.inner") == "made_up_tool==3.1"
    assert searches == []


@pytest.mark.parametrize("path", ["made_up_single.py", "made_up_single/__init__.py"])
def test_a_module_can_be_one_file_or_a_folder(site: MadeUpSite, packages: InstalledPackages, path: str) -> None:
    """Both are in the list of the package's files."""
    site.install("another-name", "1.2", {path: EMPTY})
    site.install("another-one", "9.9", {"made_up_single_more.py": EMPTY})
    site.load("made_up_single")

    assert packages.package_of("made_up_single") == "another-name==1.2"


# --- when no package lists the module


def test_without_a_list_the_only_package_with_that_first_name_counts(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """Some installers write no list. The answer is the same as before."""
    site.install("unlisted-package", "4.0", {"made_up_unlisted/__init__.py": EMPTY}, listed=False)
    site.load("made_up_unlisted")

    assert packages.package_of("made_up_unlisted") == "unlisted-package==4.0"


def test_a_file_that_no_package_lists_goes_to_the_package_with_the_imports_own_name(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """Somebody has put it there after the install. The answer is the same as before."""
    site.install("made-up-plugins", "1.0", {"made_up_plugins/__init__.py": EMPTY})
    (site.folder / "made_up_plugins" / "added.py").write_text(EMPTY, encoding="utf-8")
    site.load("made_up_plugins.added")

    assert packages.package_of("made_up_plugins.added") == "made_up_plugins==1.0"


def test_of_several_packages_that_dont_list_the_module_the_first_in_the_alphabet_counts(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """Nobody can tell which one it is. The answer is the same as before."""
    site.install("shared-b", "2.0", {"made_up_shared/b.py": EMPTY})
    site.install("shared-a", "1.0", {"made_up_shared/a.py": EMPTY})
    (site.folder / "made_up_shared" / "added.py").write_text(EMPTY, encoding="utf-8")
    site.load("made_up_shared.added")

    assert packages.package_of("made_up_shared.added") == "shared-a==1.0"


def test_a_module_of_no_package_is_unknown_and_that_name_is_searched_once(
        site: MadeUpSite, packages: InstalledPackages, searches: List[int],
) -> None:
    """The id says that it's unknown. More modules of that name don't start another search."""
    (site.folder / "made_up_loose").mkdir()
    for name in ("__init__", "one", "two"):
        (site.folder / "made_up_loose" / f"{name}.py").write_text(EMPTY, encoding="utf-8")
    for module in ("made_up_loose.one", "made_up_loose.two"):
        site.load(module)

    assert {packages.package_of(module) for module in ("made_up_loose.one", "made_up_loose.two")} == {"?==?"}
    assert len(searches) == 1


# --- how often it looks, and how long it remembers


def test_one_search_answers_for_every_package(
        site: MadeUpSite, packages: InstalledPackages, searches: List[int],
) -> None:
    """Three packages with other names than their imports, and two modules each."""
    for number in range(3):
        site.install(f"installed-as-{number}", f"{number}.0", {f"made_up_{number}/__init__.py": EMPTY,
                                                               f"made_up_{number}/more.py": EMPTY})
        site.load(f"made_up_{number}.more")

    for number in range(3):
        for module in (f"made_up_{number}", f"made_up_{number}.more"):
            assert packages.package_of(module) == f"installed-as-{number}=={number}.0"
    assert len(searches) == 1


def test_a_package_that_is_installed_after_the_search_is_found(
        site: MadeUpSite, packages: InstalledPackages, searches: List[int],
) -> None:
    """Its name isn't known yet, so all packages are searched once more."""
    site.install("installed-first", "1.0", {"made_up_first/__init__.py": EMPTY})
    site.load("made_up_first")
    assert packages.package_of("made_up_first") == "installed-first==1.0"

    site.install("installed-later", "2.0", {"made_up_later/__init__.py": EMPTY})
    site.load("made_up_later")

    assert packages.package_of("made_up_later") == "installed-later==2.0"
    assert len(searches) == 2


def test_the_answer_for_a_module_stays_when_the_module_is_gone(site: MadeUpSite, packages: InstalledPackages) -> None:
    """A program can take a module out of `sys.modules`. The class that it had keeps its id."""
    site.install("shared-a", "1.0", {"made_up_shared/a.py": EMPTY})
    site.install("shared-b", "2.0", {"made_up_shared/b.py": EMPTY})
    site.load("made_up_shared.b")
    first = packages.package_of("made_up_shared.b")

    site.end()

    assert first == packages.package_of("made_up_shared.b") == "shared-b==2.0"


def test_an_upgrade_while_the_program_runs_changes_nothing(site: MadeUpSite, packages: InstalledPackages) -> None:
    """The old code is loaded, and goes on running. A new program sees the new version."""
    site.install("made-up-tool", "1.0", {"made_up_tool/__init__.py": EMPTY})
    site.load("made_up_tool")
    assert packages.package_of("made_up_tool") == "made_up_tool==1.0"

    site.install("made-up-tool", "2.0", {"made_up_tool/__init__.py": EMPTY})

    assert packages.package_of("made_up_tool") == "made_up_tool==1.0"
    another = InstalledPackages()
    assert another.package_of("made_up_tool") == "made_up_tool==2.0"
    another.cleanup()


def test_a_module_that_is_loaded_again_after_an_upgrade_counts_with_the_new_version(
        site: MadeUpSite, packages: InstalledPackages, searches: List[int],
) -> None:
    """The other module of the package isn't loaded again, so its old code runs on, and its answer stays."""
    files = {"made_up_tool/one.py": EMPTY, "made_up_tool/two.py": EMPTY}
    site.install("made-up-tool", "1.0", files)
    for module in ("made_up_tool.one", "made_up_tool.two"):
        site.load(module)
        assert packages.package_of(module) == "made_up_tool==1.0"

    site.install("made-up-tool", "2.0", files)
    site.reload("made_up_tool.one")

    assert packages.package_of("made_up_tool.one") == "made_up_tool==2.0"
    assert packages.package_of("made_up_tool.two") == "made_up_tool==1.0"
    assert searches == []


def test_a_module_that_comes_with_an_upgrade_counts_with_the_new_version(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """It's in the new list of files only. Another package shares the first name, so the list decides."""
    site.install("shared-a", "1.0", {"made_up_shared/a.py": EMPTY})
    site.install("shared-b", "1.0", {"made_up_shared/b.py": EMPTY})
    site.load("made_up_shared.b")
    assert packages.package_of("made_up_shared.b") == "shared-b==1.0"

    site.install("shared-b", "2.0", {"made_up_shared/b.py": EMPTY, "made_up_shared/later.py": EMPTY})
    site.load("made_up_shared.later")

    assert packages.package_of("made_up_shared.later") == "shared-b==2.0"
    assert packages.package_of("made_up_shared.b") == "shared-b==1.0"


def test_a_module_that_is_not_loaded_is_found_by_its_file(site: MadeUpSite, packages: InstalledPackages) -> None:
    """Without the file, only the first part of its name says anything, and several packages share it (GitHub #537)."""
    site.install("google-api-core", "1.0", {"google/api_core/__init__.py": EMPTY})
    site.install("google-cloud-storage", "2.0", {"google/cloud/storage/__init__.py": EMPTY})
    file = (site.folder / "google" / "cloud" / "storage" / "__init__.py").resolve()

    assert packages.package_of("google.cloud.storage", file) == "google-cloud-storage==2.0"


def test_an_answer_for_a_module_that_is_not_loaded_is_not_kept(site: MadeUpSite, packages: InstalledPackages) -> None:
    """Its package can be upgraded at any time, and nothing here would notice that."""
    site.install("made-up-tool", "1.0", {"made_up_tool/__init__.py": EMPTY})
    file = (site.folder / "made_up_tool" / "__init__.py").resolve()
    assert packages.package_of("made_up_tool", file) == "made_up_tool==1.0"

    site.install("made-up-tool", "2.0", {"made_up_tool/__init__.py": EMPTY})

    assert packages.package_of("made_up_tool", file) == "made_up_tool==2.0"


def test_an_answer_for_a_module_that_is_not_loaded_does_not_stand_for_a_later_load(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """The code of 2.0 runs in the end, so 2.0 counts, also after another upgrade."""
    site.install("made-up-tool", "1.0", {"made_up_tool/__init__.py": EMPTY})
    file = (site.folder / "made_up_tool" / "__init__.py").resolve()
    assert packages.package_of("made_up_tool", file) == "made_up_tool==1.0"

    site.install("made-up-tool", "2.0", {"made_up_tool/__init__.py": EMPTY})
    site.load("made_up_tool")

    assert packages.package_of("made_up_tool") == "made_up_tool==2.0"
    site.install("made-up-tool", "3.0", {"made_up_tool/__init__.py": EMPTY})
    assert packages.package_of("made_up_tool", file) == "made_up_tool==2.0"


def test_for_a_loaded_module_the_file_that_it_was_loaded_from_counts(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """The file that somebody hands over is only for a module that isn't loaded."""
    site.install("shared-a", "1.0", {"made_up_shared/a.py": EMPTY})
    site.install("shared-b", "2.0", {"made_up_shared/b.py": EMPTY})
    site.load("made_up_shared.b")

    other = (site.folder / "made_up_shared" / "a.py").resolve()

    assert packages.package_of("made_up_shared.b", other) == "shared-b==2.0"


def test_threads_that_ask_at_once_get_one_answer_from_one_search(
        site: MadeUpSite, packages: InstalledPackages, searches: List[int],
) -> None:
    """The others wait for the first one's search, and don't start one of their own."""
    site.install("installed-otherwise", "1.0", {"made_up_busy/__init__.py": EMPTY})
    site.load("made_up_busy")
    start = threading.Barrier(8)
    answers: List[str] = []

    def ask() -> None:
        """Ask at the same moment as the others."""
        start.wait(timeout=10)
        answers.append(packages.package_of("made_up_busy"))

    threads = [threading.Thread(target=ask) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert answers == ["installed-otherwise==1.0"] * 8
    assert len(searches) == 1


def test_after_its_end_it_answers_nothing_and_a_second_end_does_nothing() -> None:
    """Whoever still asks then hears that it has ended."""
    ended = InstalledPackages()
    ended.cleanup()
    ended.cleanup()

    with pytest.raises(RuntimeError, match="cleaned"):
        ended.package_of("pytest")


# --- the digest that asks it


def test_a_digest_ends_what_it_made_itself_and_not_what_it_was_given(packages: InstalledPackages) -> None:
    """A Book's digest borrows the Aether's. One that stands alone has its own."""
    borrower, owner = SpellCodeDigest(packages), SpellCodeDigest()
    own = owner._installed_packages

    borrower.cleanup()
    owner.cleanup()

    assert not packages.cleaned
    assert own.cleaned


def test_the_id_of_a_class_moves_with_its_own_package_and_with_no_other(site: MadeUpSite) -> None:
    """An upgrade of the other package that shares the first name changes nothing."""
    api = {"made_up_ns/api/__init__.py": EMPTY}
    storage = {"made_up_ns/storage/__init__.py": EMPTY}

    def thing_id() -> str:
        """The spell id in a program that starts now."""
        digest = SpellCodeDigest()
        try:
            return digest.spell_id(site.load("made_up_ns.storage").Thing)
        finally:
            digest.cleanup()

    site.install("ns-api", "1.0", api)
    site.install("ns-storage", "1.0", storage)
    first = thing_id()
    site.install("ns-api", "2.0", api)
    after_the_others_upgrade = thing_id()
    site.install("ns-storage", "2.0", storage)

    assert after_the_others_upgrade == first
    assert thing_id() != first
