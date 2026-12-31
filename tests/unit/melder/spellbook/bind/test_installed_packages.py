"""
Unit: which installed package a module comes from (wave 4 of #497; #463, #486).

The version of that package counts for the spell id of a class (D6). Until 0.2.8362 only the first part of the module's
name was looked at. So a class from `google.cloud.storage` counted with the version of `google-api-core`, and one from
`attrs` with that of a package that is called `attr`. And every Book searched all installed packages again.
"""
import importlib
import importlib.metadata
import logging
import threading
from pathlib import Path
from typing import Callable, Dict, Iterable, Iterator, List, Optional

import pytest

from melder.aether.aether import Aether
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
    search: Callable[..., Iterable[importlib.metadata.Distribution]] = importlib.metadata.distributions

    def counted(**chosen: str) -> Iterable[importlib.metadata.Distribution]:
        """Search as usual, and write it down when it's for all of them, and not for one by its name."""
        if not chosen:
            log.append(1)
        return search(**chosen)

    monkeypatch.setattr(importlib.metadata, "distributions", counted)
    return log


def damages() -> Dict[str, Dict[str, Optional[bytes]]]:
    """
    Name the ways in which the files that describe a package can be broken.

    Returns:
        Dict[str, Dict[str, Optional[bytes]]]: For each way, what is in a file then. None means that it's gone.
    """
    return {
        "a list that isn't text": {"RECORD": b"broken/__init__.py,,\nbroken/caf\xe9.py,,\n"},
        "a list with a quote that never ends": {"RECORD": b'"broken/__init__.py,,\n' + b"broken/more.py,,\n" * 9000},
        "a METADATA that isn't text": {"METADATA": b"Metadata-Version: 2.1\nName: caf\xe9\nVersion: 1.0\n"},
        "no METADATA": {"METADATA": None},
        "an empty METADATA": {"METADATA": b""},
        "nothing at all": {"METADATA": None, "RECORD": None},
        "no version": {"METADATA": b"Metadata-Version: 2.1\nName: broken\n"},
        "no name": {"METADATA": b"Metadata-Version: 2.1\nVersion: 1.0\n"},
    }


def install_broken(site: MadeUpSite, way: str) -> Path:
    """
    Install a package, and break it.

    Args:
        site: Where to install it.
        way: The name of the damage.

    Returns:
        Path: The folder that describes it.
    """
    site.install("broken", "1.0", {"broken/__init__.py": EMPTY})
    folder = site.folder / "broken-1.0.dist-info"
    for name, content in damages()[way].items():
        if content is None:
            (folder / name).unlink()
        else:
            (folder / name).write_bytes(content)
    return folder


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


# --- a package that can't be read


@pytest.mark.parametrize("way", damages())
def test_a_broken_package_stopped_the_lookup_of_another_one(
        site: MadeUpSite, packages: InstalledPackages, way: str,
) -> None:
    """The import of `fine-tools` has another name, so all packages are searched, the broken one too (GitHub #538)."""
    site.install("fine-tools", "2.0", {"finer/__init__.py": EMPTY})
    install_broken(site, way)
    site.load("finer")

    assert packages.package_of("finer") == "fine-tools==2.0"


@pytest.mark.parametrize("way, answer", [
    ("a list that isn't text", "?==?"),
    ("a list with a quote that never ends", "?==?"),
    ("a METADATA that isn't text", "?==?"),
    ("no version", "broken==None"),
])
def test_a_module_of_a_broken_package_counts_with_an_unknown_version(
        site: MadeUpSite, packages: InstalledPackages, way: str, answer: str,
) -> None:
    """Python loads it all the same. Once the package is installed again, the module counts with it."""
    install_broken(site, way)
    site.load("broken")
    assert packages.package_of("broken") == answer

    site.install("broken", "1.1", {"broken/__init__.py": EMPTY})
    site.reload("broken")

    assert packages.package_of("broken") == "broken==1.1"


@pytest.mark.parametrize("way", ["no METADATA", "an empty METADATA", "nothing at all"])
def test_a_module_of_a_package_without_metadata_is_answered(
        site: MadeUpSite, packages: InstalledPackages, way: str,
) -> None:
    """The folder's name still names the package on Python 3.14. Python 3.15 refuses to read it."""
    install_broken(site, way)
    site.load("broken")

    assert packages.package_of("broken") in ("broken==None", "?==?")


def test_a_package_without_a_name_stopped_the_lookup_of_its_neighbors(
        site: MadeUpSite, packages: InstalledPackages,
) -> None:
    """A leftover without its METADATA, whose files share a first name with those of another package."""
    site.install("shared-a", "1.0", {"made_up_shared/a.py": EMPTY})
    site.install("shared-b", "1.0", {"made_up_shared/b.py": EMPTY})
    (site.folder / "shared_b-1.0.dist-info" / "METADATA").unlink()
    site.load("made_up_shared.a")

    assert packages.package_of("made_up_shared.a") == "shared-a==1.0"


class Listener(logging.Handler):
    """A logger's handler that keeps each message, and asks the lookup something while it's called."""

    def __init__(self, asks: Callable[[], object]) -> None:
        """
        Start without a message.

        Args:
            asks: What to do at each message.
        """
        super().__init__()
        self._asks = asks
        self.messages: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        """
        Keep a message.

        Args:
            record: What was logged.
        """
        self.messages.append(f"{record.levelname}: {record.getMessage()}")
        self._asks()


@pytest.fixture
def listener(packages: InstalledPackages) -> Iterator[Listener]:
    """The log that a program has given to Melder. It asks the same lookup back, as a program's own handler may."""
    heard = Listener(lambda: packages.package_of("made_up_nothing"))
    logger = logging.Logger("a program's own")
    logger.addHandler(heard)
    Aether._reset_singleton_for_tests()
    aether = Aether()
    configuration = aether.create_configuration().with_channel_logger_activation_enabled(True)
    aether.activate(configuration.with_default_logger(logger).activate())
    yield heard
    Aether._reset_singleton_for_tests()


@pytest.mark.parametrize("way, error", [
    ("a list that isn't text", "'utf-8' codec can't decode byte 0xe9"),
    ("a METADATA that isn't text", "'utf-8' codec can't decode byte 0xe9"),
    ("no name", "its METADATA has no name"),
])
def test_one_warning_names_the_package_that_was_left_out(
        site: MadeUpSite, packages: InstalledPackages, listener: Listener, way: str, error: str,
) -> None:
    """Whoever reads the log can repair it. Later searches meet the same package, and say nothing more."""
    folder = install_broken(site, way)
    site.load("broken")
    packages.package_of("broken")
    for number in range(3):
        site.install(f"installed-as-{number}", "1.0", {f"made_up_{number}/__init__.py": EMPTY})
        site.load(f"made_up_{number}")
        packages.package_of(f"made_up_{number}")

    assert len(listener.messages) == 1
    assert listener.messages[0].startswith("WARNING: ")
    assert str(folder) in listener.messages[0] and error in listener.messages[0]
    assert "Install the package again" in listener.messages[0]


def test_a_package_that_an_upgrade_breaks_is_named_too(
        site: MadeUpSite, packages: InstalledPackages, listener: Listener,
) -> None:
    """All packages have been searched by then, and this one was fine."""
    site.install("installed-otherwise", "1.0", {"made_up_fine/__init__.py": EMPTY})
    site.load("made_up_fine")
    assert packages.package_of("made_up_fine") == "installed-otherwise==1.0"

    site.install("installed-otherwise", "2.0", {"made_up_fine/__init__.py": EMPTY})
    folder = site.folder / "installed_otherwise-2.0.dist-info"
    (folder / "RECORD").write_bytes(b"made_up_fine/caf\xe9.py,,\n")
    site.reload("made_up_fine")

    assert packages.package_of("made_up_fine") == "?==?"
    assert len(listener.messages) == 1 and str(folder) in listener.messages[0]


def test_nothing_is_said_when_every_package_can_be_read(
        site: MadeUpSite, packages: InstalledPackages, listener: Listener,
) -> None:
    """The packages that are installed here are fine, and so is this one."""
    site.install("installed-otherwise", "1.0", {"made_up_fine/__init__.py": EMPTY})
    site.load("made_up_fine")

    assert packages.package_of("made_up_fine") == "installed-otherwise==1.0"
    assert listener.messages == []


# --- what it finds


def test_the_list_that_older_installers_wrote_counts_too(site: MadeUpSite, packages: InstalledPackages) -> None:
    """Before there was a RECORD, setuptools wrote `installed-files.txt` into an `.egg-info` folder."""
    site.install("shared-a", "1.0", {"made_up_shared/a.py": EMPTY})
    (site.folder / "made_up_shared" / "b.py").write_text(EMPTY, encoding="utf-8")
    info = site.folder / "shared_b-2.0.egg-info"
    info.mkdir()
    (info / "PKG-INFO").write_text("Metadata-Version: 1.0\nName: shared-b\nVersion: 2.0\n", encoding="utf-8")
    (info / "installed-files.txt").write_text("../made_up_shared/b.py\nPKG-INFO\n", encoding="utf-8")
    importlib.invalidate_caches()
    site.load("made_up_shared.b")

    assert packages.package_of("made_up_shared.b") == "shared-b==2.0"


def test_it_finds_the_same_packages_as_python(packages: InstalledPackages) -> None:
    """Held against `packages_distributions`, for every name that something installed here can be imported by."""
    found = importlib.metadata.packages_distributions()
    expected = {name: sorted(set(behind)) for name, behind in found.items() if name.isidentifier()}

    assert "pytest" in expected, "the check needs something installed to hold against"
    assert {name: packages._names_behind(name) for name in expected} == expected


def test_a_package_is_read_once_until_another_version_is_installed(
        site: MadeUpSite, packages: InstalledPackages, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every save asks again about each module that isn't loaded. Its answer isn't kept, but the package is."""
    reads: List[str] = []
    read = importlib.metadata.Distribution.metadata.fget

    def noted(package: importlib.metadata.Distribution) -> importlib.metadata.PackageMetadata:
        """Read a package's METADATA, and write down whose it was."""
        told = read(package)
        reads.append(told["Name"])
        return told

    files = {"made_up_tool/__init__.py": EMPTY, "made_up_tool/late.py": EMPTY}
    late = (site.folder / "made_up_tool" / "late.py").resolve()
    site.install("made-up-tool", "1.0", files)
    monkeypatch.setattr(importlib.metadata.Distribution, "metadata", property(noted))
    assert {packages.package_of("made_up_tool.late", late) for _ in range(3)} == {"made_up_tool==1.0"}
    assert reads == ["made-up-tool"]

    site.install("made-up-tool", "2.0", files)
    assert {packages.package_of("made_up_tool.late", late) for _ in range(3)} == {"made_up_tool==2.0"}
    assert reads == ["made-up-tool"] * 2


def test_a_module_of_python_itself_is_answered_without_a_search(
        packages: InstalledPackages, searches: List[int],
) -> None:
    """No package has it. Every one that was asked for cost a search of all packages."""
    assert {packages.package_of(module) for module in ("typing", "collections.abc", "sys")} == {"?==?"}
    assert searches == []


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
