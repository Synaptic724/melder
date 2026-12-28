import hashlib
import os
import shutil
import sys
from pathlib import Path
from typing import ClassVar, Optional, Tuple, Union

from melder.__version__ import __version__


class StorageFolders:
    """
    Say where Melder stores things on the disk.

    Purpose:
        One place decides which folder a file lies in. Every part that saves or loads asks it, for both, and no part
        works out a folder itself. Until 0.2.8353, each part had a folder of its own inside the installed package, which
        a read-only install refuses and an upgrade deletes (GitHub #488).

    Contract:
        - `cache_folder` holds what Melder can make again: the saved build plans, and the bundles of its own built
          files. Each version of Melder has a folder there, `melder-<version>`, and in it each installed copy has one,
          named by a short hash of the folder that the package lies in. So neither two versions nor two environments
          read or overwrite each other's files. Anything there may be deleted at any time.
        - `data_folder` holds what people save: checkpoints and formations, in a folder for each profile. It's one for
          all versions and all environments of a user, so an upgrade, a new environment or a moved project still finds
          it. This class deletes nothing there.
        - Without a home, both are the usual folders of the system:

          | System | `cache_folder` lies under | `data_folder` |
          | --- | --- | --- |
          | Linux | `$XDG_CACHE_HOME/melder` or `~/.cache/melder` | `$XDG_DATA_HOME/melder` or `~/.local/share/melder` |
          | macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
          | Windows | `%LOCALAPPDATA%\\melder\\Cache` | `%LOCALAPPDATA%\\melder\\Data` |

        - A home is one absolute path that moves both, to `cache` and `data` under it. It comes from the program
          (`AetherConfiguration.with_melder_home`), or else from the variable `MELDER_HOME`. An empty variable counts as
          not set.
        - A relative `MELDER_HOME` is no error until somebody asks for a folder. So `import melder` goes on without its
          caches, and the first world raises.
        - Where a user has no home folder, as in some containers, the folders lie under the root of the file system.
          Usually nobody can write there, so it's the same as any folder that can't be written.

    Threading:
        The three paths are replaced together, as one tuple, so a reader never sees the cache of one home beside the
        data of another. `open_cache_folder` may run in several threads and processes at once.

    Lifecycle / Cleanup:
        It holds paths and nothing else, so it has nothing to end and no `cleanup()`. The Aether owns one, and lends it
        to its Crystallizer and its Spellbooks. The loader that runs at import makes one of its own, because there is no
        Aether yet.

    Registration:
        MELDER KERNEL - guarded. `Aether().storage_folders` hands it out; it's never bound as a spell.

    Subsystem Context:
        The bottom of everything that touches the disk. `asset_cache`, `CachingSystem` and `CrystallizerCache` keep
        their own saving, loading and limits, and only ask this class where.

    System Context:
        It uses nothing else of Melder but the version number, so code that runs while `melder` is imported can use it.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Where Melder stores things. Read Aether().storage_folders.data_folder (checkpoints and
        formations, by profile) and .cache_folder (safe to delete at any time). MELDER_HOME or
        AetherConfiguration.with_melder_home(path) moves both.
    """

    HOME_VARIABLE: ClassVar[str] = "MELDER_HOME"
    VERSION_PREFIX: ClassVar[str] = "melder-"

    __slots__ = ("_home", "_paths")

    def __init__(self, home: Optional[Union[str, Path]] = None) -> None:
        """
        Work out the folders for one home.

        Args:
            home:
                An absolute path that the program has named, or None for `MELDER_HOME` and then the usual folders of the
                system. The variables of the system are read here, and not again later.
        """
        self._home: Optional[Path] = None
        # The root of all caches, the folder of what people saved, and a wrong MELDER_HOME in the place of both.
        self._paths: Tuple[Path, Path, Optional[str]] = (Path(), Path(), None)
        self.use_home(home)

    def use_home(self, home: Optional[Union[str, Path]]) -> None:
        """
        Move both folders to another home.

        Contract:
            - Moves no file. What lies under the old home stays there, and isn't found any more.
            - The Aether calls this when a program installs its configuration, and refuses it while a world exists.

        Args:
            home:
                An absolute path, or None to go back to `MELDER_HOME` and then the usual folders.
        """
        self._home = None if home is None else Path(home)
        named: Union[str, Path] = os.environ.get(self.HOME_VARIABLE, "") if home is None else home
        if not named:
            cache, data = self._usual_folders()
            self._paths = (cache, data, None)
        elif home is None and not os.path.isabs(named):
            self._paths = (Path(), Path(), str(named))
        else:
            self._paths = (Path(named) / "cache", Path(named) / "data", None)

    @property
    def home(self) -> Optional[Path]:
        """
        Return the home that the program has named.

        Returns:
            Optional[Path]: That path, or None when `MELDER_HOME` or the system decides.
        """
        return self._home

    @property
    def cache_folder(self) -> Path:
        """
        Return the folder for what Melder can make again.

        Contract:
            - It belongs to this version of Melder and this installed copy, and doesn't have to exist yet.
            - Whoever writes into it calls `open_cache_folder` first.

        Returns:
            Path: An absolute path.

        Raises:
            ValueError: If `MELDER_HOME` holds a relative path.
        """
        self.check()
        return self._paths[0] / "{0}{1}".format(self.VERSION_PREFIX, __version__) / self._name_of_this_copy()

    @property
    def data_folder(self) -> Path:
        """
        Return the folder for what people save, with a folder for each profile in it.

        Returns:
            Path: An absolute path. The folder doesn't have to exist yet.

        Raises:
            ValueError: If `MELDER_HOME` holds a relative path.
        """
        self.check()
        return self._paths[1]

    def check(self) -> None:
        """
        Raise when `MELDER_HOME` can't be used.

        Purpose:
            The Aether asks this before its first world, so a wrong variable shows at the start, and not at the first
            save hours later.

        Raises:
            ValueError: If `MELDER_HOME` holds a relative path, and the program has named no home itself.
        """
        wrong = self._paths[2]
        if wrong is not None:
            raise ValueError(
                "{0} has to hold an absolute path, and it holds {1!r}. Set it to the folder in which Melder keeps its "
                "caches and your checkpoints, or unset it to use the usual folders of this system.".format(
                    self.HOME_VARIABLE, wrong,
                )
            )

    def open_cache_folder(self) -> Path:
        """
        Make the cache folder of this version when it's missing, and then delete those of older versions.

        Contract:
            - A version that has its folder already deletes nothing. So an older program that still runs keeps the cache
              that it has made again.
            - Only a folder whose name is `melder-` and a version number goes, and only when that version is older. A
              newer version's folder, and anything that isn't Melder's, stays.
            - Several processes may do this at once, and none of them fails. What can't be deleted, for example because
              an older program has a file open, is left for the next new version.
            - A folder that can't be made is no error here. It's a cache: whoever writes into it meets the same error,
              and goes on without it.

        Returns:
            Path: `cache_folder`, whether it could be made or not.

        Raises:
            ValueError: If `MELDER_HOME` holds a relative path.
        """
        folder = self.cache_folder
        is_first_start = not folder.parent.is_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if is_first_start:
                self._delete_older_versions(folder.parent)
        except OSError:
            return folder
        return folder

    @classmethod
    def _delete_older_versions(cls, own: Path) -> None:
        """
        Delete the cache folders of versions that are older than this one.

        Args:
            own: The folder of this version. The others lie beside it.

        Raises:
            OSError: If the folder around them can't be listed. A folder that can't be deleted raises nothing.
        """
        this_version = cls._version_in(own.name)
        if this_version is None:
            # A version that isn't made of numbers alone can't be compared, so it deletes nothing.
            return
        with os.scandir(own.parent) as entries:
            for entry in entries:
                version = cls._version_in(entry.name)
                if version is not None and version < this_version and entry.is_dir(follow_symlinks=False):
                    shutil.rmtree(entry.path, ignore_errors=True)

    @classmethod
    def _version_in(cls, folder_name: str) -> Optional[Tuple[int, ...]]:
        """
        Read the version out of a folder's name.

        Args:
            folder_name: A name, such as `melder-0.2.8354`.

        Returns:
            Optional[Tuple[int, ...]]: The numbers of the version, or None when it's no folder of a version.
        """
        numbers = folder_name.removeprefix(cls.VERSION_PREFIX).split(".")
        if not folder_name.startswith(cls.VERSION_PREFIX) or not all(number.isdecimal() for number in numbers):
            return None
        return tuple(int(number) for number in numbers)

    @staticmethod
    def _name_of_this_copy() -> str:
        """
        Name the installed copy of Melder that this code belongs to.

        Returns:
            str: Eight characters that depend only on the folder of the package. The path itself stays out, because it
            can hold the name of a person.
        """
        package = Path(__file__).resolve().parents[2]
        return hashlib.sha256(os.path.normcase(package).encode("utf-8", "surrogateescape")).hexdigest()[:8]

    @staticmethod
    def _usual_folders() -> Tuple[Path, Path]:
        """
        Return the folders that programs use on this system.

        Contract:
            - A variable of the system counts only when it holds an absolute path, as the XDG rules ask.
            - A user without a home folder gets the root of the file system in its place.

        Returns:
            Tuple[Path, Path]: The root of all caches, and the folder of what people saved.
        """
        user = os.path.expanduser("~")
        if not os.path.isabs(user):
            user = os.path.abspath(os.sep)

        def folder(variable: str, *otherwise: str) -> str:
            """Return what the variable holds, or the usual place under the user's home."""
            named = os.environ.get(variable, "")
            return named if os.path.isabs(named) else os.path.join(user, *otherwise)

        if sys.platform == "win32":
            local = folder("LOCALAPPDATA", "AppData", "Local")
            return Path(local, "melder", "Cache"), Path(local, "melder", "Data")
        elif sys.platform == "darwin":
            library = Path(user, "Library")
            return library / "Caches" / "melder", library / "Application Support" / "melder"
        else:
            cache, data = folder("XDG_CACHE_HOME", ".cache"), folder("XDG_DATA_HOME", ".local", "share")
            return Path(cache, "melder"), Path(data, "melder")
