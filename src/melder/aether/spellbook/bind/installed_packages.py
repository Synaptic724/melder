import csv
import importlib.metadata
import inspect
import pathlib
import sys
import threading
import types
from typing import TYPE_CHECKING, ClassVar, Dict, FrozenSet, List, NamedTuple, Optional, Set, Tuple

from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.init_helpers import InitHelpers

if TYPE_CHECKING:
    from importlib.machinery import ModuleSpec


class InstalledPackage(NamedTuple):
    """
    What `InstalledPackages` keeps about one installed package.

    Contract:
        - Plain values, read once and never changed.

    Attributes:
        version: The version that is installed.
        described_in: The folder that describes the package, such as `PyYAML-6.0.dist-info`. An installer names it after
            the version, so it shows whether another one has been installed since.
        folder: The folder that the package's files are listed from, resolved. That's its site-packages folder.
        files: The listed files, relative to that folder and with "/" between the parts.

    Registration:
        MELDER KERNEL - guarded. Built only by `InstalledPackages`; never bound as a spell.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The version and the files of one installed package. Melder kernel machinery: read it to
        understand the runtime, do not drive it directly.
    """

    version: str
    described_in: str
    folder: str
    files: FrozenSet[str]


class InstalledPackages(Cleanable):
    """
    Which installed package each module comes from, with its version.

    Purpose:
        The spell_id of an installed class is its name and the version of its package (D6), so somebody has to know
        which package that is. Until 0.2.8362 every `SpellCodeDigest` looked it up for itself, by the first part of the
        module's name. So a class from `google.cloud.storage` counted with the version of `google-api-core` (GitHub
        #463), and each Book searched all installed packages again (GitHub #486).

    Contract:
        - `package_of(module)` answers `<package>==<version>` for the package whose files hold the module. A package
          with the import's own name is asked first, and is written like the import. The others that share the first
          part of the name follow in alphabetical order, so the answer never depends on what was asked before.
        - When no package lists the module's file, the answer is the one from before 0.2.8363: the package with the
          import's own name, then the first in alphabetical order, then `UNKNOWN`.
        - An answer is kept for each load of a module. When a package is upgraded while the program runs, a module that
          is loaded already keeps the old version here, like its code. When it's loaded again, with `importlib.reload`
          or a new import, it's looked up again, so its new classes count with the new version (GitHub #526). What was
          read about a package counts as long as that version is installed.
        - Whoever asks about a module that isn't loaded can say where its file is. Such an answer isn't kept, because
          nothing would show that it's out of date (GitHub #537).
        - All installed packages are searched only when the one with the import's own name doesn't hold the module, and
          once for all. A first name that this search didn't find starts one more search, because its package may have
          been installed since. After that, it stays unknown.
        - A module of Python itself comes from no package, so nothing is searched for it.
        - A package that can't be read is left out: one of the files that describe it can't be opened or isn't text, or
          the search finds no name in it. It stops no answer about another one, and a module that comes from it is
          `UNKNOWN`. One warning names it, in the log that the program has given to Melder. Until 0.2.8367, the search
          was Python's own, which stops at such a package, so the bind of a class from another one failed (GitHub #538).

    Threading / Concurrency:
        `package_of` can be called from any thread. An answer that is there is one dictionary read without a lock.
        `_lock` is a leaf that is held for a look-up, so threads that ask at once wait for one search. The look-up reads
        package files and `sys.modules`, and calls nothing of Melder's. A warning is written after it, without the lock,
        because the program's own log can ask here again.

    Lifecycle / Cleanup:
        Made by the `Aether`, which ends it right after its frames, when none of their Books asks any more. Every
        `SpellCodeDigest` of a Book borrows it. A digest that stands alone makes one for itself, and ends it.
        It holds no module, only the `__spec__` of the load that an answer was made for, until a new load replaces it.
        `cleanup()` drops what is kept, can run twice, and every later `package_of` raises.

    Registration:
        MELDER KERNEL - guarded. Constructed by `Aether`, or by a `SpellCodeDigest` that wasn't given one; never bound
        as a spell.

    Subsystem Context:
        The one place in the binding pipeline that asks `importlib.metadata`. `SpellCodeDigest` decides which modules
        are installed code, and asks here only for those.

    System Context:
        One program can hold many Books, and they all run on the same installed packages. That's why the answers belong
        to the Aether, and not to a Book.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Which installed package a module comes from, for the spell_id of a class from a library.
        Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + ["_lock", "_answers", "_packages", "_names", "_unreadable"]

    # The answer for a module of no package.
    UNKNOWN: ClassVar[str] = "?==?"

    def __init__(self) -> None:
        """
        Start without any answer. Nothing is read before the first question.

        Contract:
            Owns its lock and four dictionaries: the answer for each module with the `__spec__` of the load that it
            was made for, what was read about each package, the names of the packages behind the first part of an
            import name, and what is wrong with each package that can't be read, by the folder that describes it.

        Returns:
            None.
        """
        super().__init__()
        self._lock: threading.Lock = threading.Lock()
        self._answers: Dict[str, Tuple[str, Optional[ModuleSpec]]] = {}
        self._packages: Dict[str, InstalledPackage] = {}
        self._names: Dict[str, List[str]] = {}
        self._unreadable: Dict[str, str] = {}

    def cleanup(self) -> None:
        """
        Drop everything that is kept.

        Contract:
            A second call does nothing. The owner calls it when nobody asks any more.

        Threading:
            Waits for a look-up that is running, and marks the object cleaned under the lock.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            del self._answers
            del self._packages
            del self._names
            del self._unreadable
        del self._lock

    def package_of(self, module: str, file: Optional[pathlib.Path] = None) -> str:
        """
        Return the installed package that a module comes from.

        Contract:
            - The answer goes with the load of the module that it was made for. A module that was loaded again since
              then has another `__spec__`, and is looked up again. When a module is no longer loaded, its last answer
              stays.
            - The answer for a module that hasn't been loaded names the version that is installed now. It isn't kept.

        Args:
            module: The full name of a module, such as `google.cloud.storage.client`.
            file: Where a module lies that isn't loaded, resolved. Without it, only the first part of the name counts
                for such a module. A loaded one knows its file itself.

        Returns:
            str: `<package>==<version>`, or `UNKNOWN` when no package has the first part of that name.

        Raises:
            RuntimeError: If this object has been cleaned.

        Threading:
            Without a lock when the answer is there. Otherwise it's looked up under the lock. A thread that waited for
            the same module finds everything read, and works out the same answer. The packages that this look-up had to
            leave out are taken from the list under the lock, and named in the log after it.
        """
        self.check_cleaned()
        loaded = sys.modules.get(module)
        spec = loaded.__dict__.get("__spec__") if isinstance(loaded, types.ModuleType) else None
        known = self._answers.get(module)
        # Compared with `is`: the specs of two loads of one file are equal.
        if known is None or (spec is not None and known[1] is not spec):
            with self._lock:
                self.check_cleaned()
                reported = len(self._unreadable)
                known = (self._look_up(module, file), spec)
                if loaded is not None:
                    self._answers[module] = known
                left_out = list(self._unreadable.items())[reported:]
            for folder, problem in left_out:
                self._warn(folder, problem)
        return known[0]

    def _look_up(self, module: str, file: Optional[pathlib.Path]) -> str:
        """
        Find the package of a module that nobody has asked for since it was loaded (the class Contract has the order).

        Args:
            module: The module's full name.
            file: The resolved file of a module that isn't loaded, or None.

        Returns:
            str: `<package>==<version>`, or `UNKNOWN`.

        Threading:
            The caller holds the lock.
        """
        first_name = module.partition(".")[0]
        if first_name in sys.stdlib_module_names:
            return self.UNKNOWN
        file = self._file_of(module) or file
        answers: List[str] = []

        own = self._package(first_name)
        if own is not None:
            answers.append(f"{first_name}=={own.version}")
            if self._holds(own, file):
                return answers[0]

        for name in self._names_behind(first_name):
            package = self._package(name)
            if package is None:
                continue
            answers.append(f"{name}=={package.version}")
            if self._holds(package, file):
                return answers[-1]
        return answers[0] if answers else self.UNKNOWN

    def _names_behind(self, first_name: str) -> List[str]:
        """
        Return the packages that install something under the first part of an import name.

        Contract:
            Searches all installed packages when the name isn't known yet, and keeps what it finds for every name. A
            name without a package is kept, too, so that it isn't searched for again.

        Args:
            first_name: The part before the first dot, such as `google`.

        Returns:
            List[str]: The package names, each once and in alphabetical order. Empty when there is none.

        Threading:
            The caller holds the lock.
        """
        if first_name not in self._names:
            self._names.update(self._search())
            self._names.setdefault(first_name, [])
        return sorted(set(self._names[first_name]))

    def _search(self) -> Dict[str, List[str]]:
        """
        Read from every installed package what it can be imported by.

        Contract:
            Finds what Python's `packages_distributions` finds, but leaves out a package that it can't read, where that
            one stops. It takes about a third of the time, because it doesn't look whether each listed file is there.

        Returns:
            Dict[str, List[str]]: The first parts of import names, each with the names of its packages. A package is
                there twice when the search path leads to it twice.

        Threading:
            The caller holds the lock.
        """
        found: Dict[str, List[str]] = {}
        for distribution in importlib.metadata.distributions():
            try:
                package = distribution.metadata.get("Name")
                if not package:
                    raise ValueError("its METADATA has no name")
                first_names = self._first_names_of(distribution)
            except (OSError, ValueError, csv.Error) as error:
                self._leave_out(distribution, error)
                continue
            for first_name in first_names:
                found.setdefault(first_name, []).append(package)
        return found

    @classmethod
    def _first_names_of(cls, distribution: importlib.metadata.Distribution) -> Set[str]:
        """
        Return the first parts of the names that a package can be imported by.

        Contract:
            Some packages say it themselves, in `top_level.txt`. For the others, it's everything at the top of their
            list of files. That has names that nobody can import, such as `PyYAML-6.0.dist-info`. They do no harm,
            because nobody asks for them.

        Args:
            distribution: The package.

        Returns:
            Set[str]: Such as `yaml` and `_yaml` for PyYAML.

        Raises:
            OSError: If one of its files can't be opened.
            ValueError: If one of them isn't text.
            csv.Error: If its list of files is no table.
        """
        declared = (distribution.read_text("top_level.txt") or "").split()
        if declared:
            return set(declared)
        first_names: Set[str] = set()
        for path in cls._listed(distribution):
            folder, inside, _ = path.partition("/")
            first_names.add(folder if inside else inspect.getmodulename(path) or path)
        return first_names

    @staticmethod
    def _listed(distribution: importlib.metadata.Distribution) -> List[str]:
        """
        Return the files that a package lists as its own.

        Contract:
            The list is the `RECORD` that installers write. For a package without one, `importlib.metadata` knows the
            older lists. A package without any list has no files here.

        Args:
            distribution: The package.

        Returns:
            List[str]: The files, relative to its site-packages folder, with "/" between the parts.

        Raises:
            OSError: If the list can't be opened.
            ValueError: If it isn't text.
            csv.Error: If it's no table, such as with a quote that never ends.
        """
        record = distribution.read_text("RECORD")
        if record is None:
            return [str(path) for path in distribution.files or []]
        return [row[0] for row in csv.reader(record.splitlines()) if row]

    def _leave_out(self, distribution: importlib.metadata.Distribution, error: Exception) -> None:
        """
        Remember that a package can't be read, and why.

        Contract:
            Each package is remembered once, so it's named in the log once.

        Args:
            distribution: The package.
            error: What went wrong.

        Threading:
            The caller holds the lock.
        """
        # Its name can be what isn't readable, so the folder that describes it names it.
        self._unreadable.setdefault(self._described_in(distribution), str(error))

    @staticmethod
    def _described_in(distribution: importlib.metadata.Distribution) -> str:
        """
        Return the folder that describes a package.

        Args:
            distribution: The package.

        Returns:
            str: Such as `.../site-packages/PyYAML-6.0.dist-info`. For a distribution that isn't of Python's own kind,
                it's the site-packages folder.
        """
        # Python has no public name for this folder.
        return str(getattr(distribution, "_path", None) or distribution.locate_file(""))

    def _warn(self, folder: str, problem: str) -> None:
        """
        Name a package in the log that was left out.

        Args:
            folder: The folder that describes the package. Its name and version are in the folder's name.
            problem: Why it can't be read.

        Threading:
            The caller doesn't hold the lock, because the program's own log can ask here again.
        """
        logger = InitHelpers.resolve_channel_logger(self, groups=["bind"], system_groups=["aether"], channels="system")
        logger.warning(
            f"The installed package in {folder} can't be read ({problem}). Melder leaves it out, and a class from it "
            "counts with an unknown version. Install the package again.",
            "package_of",
        )
        logger.cleanup()

    def _package(self, name: str) -> Optional[InstalledPackage]:
        """
        Return the version and the files of an installed package.

        Contract:
            Reads the version and the list of files the first time, and again when another version is installed.
            Compiled files in `__pycache__` are left out, because no module is ever loaded as one of them.

        Args:
            name: The package's name, in any spelling that `importlib.metadata` understands.

        Returns:
            Optional[InstalledPackage]: The package, or None when it isn't installed, or can't be read.

        Threading:
            The caller holds the lock.
        """
        # Not `importlib.metadata.distribution(name)`: since Python 3.15 it reads the METADATA itself. So it would raise
        # here, and nobody could say which folder is broken.
        distribution = next(iter(importlib.metadata.distributions(name=name)), None)
        if distribution is None:
            return None
        described_in = self._described_in(distribution)
        package = self._packages.get(name)
        if package is not None and package.described_in == described_in:
            return package
        try:
            package = self._packages[name] = InstalledPackage(
                # A package that doesn't say its version counts as `<package>==None`.
                version=str(distribution.metadata.get("Version")),
                described_in=described_in,
                folder=str(pathlib.Path(str(distribution.locate_file(""))).resolve()),
                files=frozenset(path for path in self._listed(distribution) if "__pycache__" not in path),
            )
        except (OSError, ValueError, csv.Error) as error:
            self._leave_out(distribution, error)
            return None
        return package

    @staticmethod
    def _file_of(module: str) -> Optional[pathlib.Path]:
        """
        Return the file that a module was loaded from.

        Args:
            module: The module's full name.

        Returns:
            Optional[pathlib.Path]: The resolved file, or None when the module isn't loaded or has no file.
        """
        loaded = sys.modules.get(module)
        file = loaded.__dict__.get("__file__") if isinstance(loaded, types.ModuleType) else None
        return pathlib.Path(file).resolve() if isinstance(file, str) else None

    @staticmethod
    def _holds(package: InstalledPackage, file: Optional[pathlib.Path]) -> bool:
        """
        Return whether a package lists a file as its own.

        Args:
            package: The package.
            file: The resolved file of a module, or None when it has none.

        Returns:
            bool: True when the file is in the package's list.
        """
        if file is None or not file.is_relative_to(package.folder):
            return False
        return file.relative_to(package.folder).as_posix() in package.files
