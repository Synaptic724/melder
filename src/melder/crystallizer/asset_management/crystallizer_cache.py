import gzip
import json
import os
import sys
import threading
import zlib
from pathlib import Path
from typing import ClassVar, Dict, Iterator, List, Optional

from melder.utilities.custom_exceptions.storage_folder_error import StorageFolderError
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.storage.rename_when_free import rename_when_free
from melder.utilities.storage.storage_folders import StorageFolders


class CrystallizerCache(Cleanable):
    """
    Local filesystem custody for checkpoint cached-items and formations.

    Purpose:
        Provide the built-in disk layer beneath `AssetManagementSystem`:
        checkpoint cached-items store as profile-scoped JSON files, packed with
        gzip, while user-named formations store as plain JSON beneath each
        profile's `__formations__` directory. The optional external mesh is a separate, user-configured
        durability layer and does not change these local file contracts.

    Contract:
        - Everything lies in the data folder that `StorageFolders` names, in a
          folder for each profile, and never inside the installed package
          (0.2.8354, GitHub #488). Programs that share a profile share its
          folder and its limit.
        - A checkpoint is `<id>.json.gz` (0.2.8356, GitHub #512). It holds a whole
          world, and packed it takes about a tenth of the space. The plain
          `<id>.json` that an older version has written is read, listed, counted
          and deleted like a packed one, and nobody converts it.
        - Writes are ATOMIC (a tmp file of the writer's own + os.replace): a
          reader never sees a torn cached-item; re-storing an id overwrites its
          previous item, and of two writers of one name the last one wins.
        - A write that the system refuses raises `StorageFolderError`, which
          names the folder and `MELDER_HOME`.
        - Payloads are JSON round-trip safe by construction
          (`to_cached_item` emits plain values; `from_cached_item`
          normalizes list/tuple shapes back).
        - Checkpoint retention is FIFO by file name, a ULID that begins
          with the time (0.2.8353, GitHub #508).
          Formations are name-addressed and remain until explicitly deleted.

    Threading:
        One instance RLock serializes storage operations.

    Lifecycle / Cleanup:
        Owned by exactly one `AssetManagementSystem`, not by the persistence
        record. It borrows the Aether's `StorageFolders`. Cleanup releases the
        in-memory state only; cached checkpoints and formation files
        deliberately survive for later reload.

    Registration:
        MELDER KERNEL - guarded (internal manifest). Owned by
        `AssetManagementSystem`, not the record; Melder constructs it and users never hold or
        bind it. access=internal.

    Subsystem Context:
        The built-in disk layer of BYTES AT REST, beneath `AssetManagementSystem`: checkpoint
        cached-items are packed, profile-scoped JSON files and formations live under each profile's
        `__formations__` directory. The optional external mesh is a separate durability layer
        and does not change these local file contracts.

    System Context:
        Crystallizer layer (position 2). Everything lies in the user's data folder, one for all
        versions and environments, and writes are ATOMIC (tmp + os.replace), so a reader never
        sees a torn cached-item. Checkpoint retention is FIFO by the time in the
        file name while name-addressed formations survive until explicitly deleted - a
        profile's cache folder IS its portable form.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Local filesystem custody for checkpoint cached-items and formations.
        Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """


    # Windows refuses to rename onto a file that another program is reading or writing at that moment. Two programs
    # that save one formation at the same time meet that, so the rename is tried again for up to 3 seconds there. Until
    # 0.2.8369 it was 0.3 seconds, and on a busy machine a program can be paused for longer than that while it has the
    # file (GitHub #540).
    RENAME_ATTEMPTS: ClassVar[int] = 25 if sys.platform == "win32" else 1
    RENAME_DELAY_SECONDS: ClassVar[float] = 0.01
    # The two endings that a checkpoint file can have. The packed one is written, and looked for first.
    PACKED_ENDING: ClassVar[str] = ".json.gz"
    PLAIN_ENDING: ClassVar[str] = ".json"
    # gzip's fastest level. The slower ones save little here, and a save waits for them.
    PACKING_LEVEL: ClassVar[int] = 1

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_storage_folders",
    ]

    def __init__(self, storage_folders: Optional[StorageFolders] = None) -> None:
        """
        Initialize the cache surface.

        Contract:
            Reads and writes nothing. Cache directories are resolved or created
            lazily by storage operations, so a home that a program sets after
            this still counts.

        Args:
            storage_folders:
                The Aether's, which says where everything lies. Borrowed. None
                makes one that follows `MELDER_HOME` and the system.

        Returns:
            None.
        """
        super().__init__()
        self._lock: threading.RLock = threading.RLock()
        self._storage_folders: StorageFolders = (
            storage_folders if storage_folders is not None else StorageFolders()
        )

    def cleanup(self) -> None:
        """
        Release owned fields and mark the cache cleaned.

        Contract:
            - Idempotent and terminal for this cache object.
            - Deletes no filesystem entry; cleanup is reference teardown, not
              cache eviction. Explicit delete/retention verbs own file removal.
            - Lets go of the borrowed folders, and deletes the synchronization
              lock after operations are quiescent.

        Threading:
            Must not race with a storage operation.

        Lifecycle / Cleanup:
            Invoked by the owning asset system before that system releases its
            borrowed persistence-record reference.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        del self._storage_folders
        del self._lock

    def resolve_cache_root_path(self) -> Path:
        """
        Return the folder that holds a folder for each profile.

        Contract:
            - `StorageFolders.data_folder`, for both installed and
              source-checkout runs. Asked at every operation.
            - The one place that tests replace to send the files elsewhere.

        Returns:
            Path: An absolute path. The folder doesn't have to exist yet.

        Raises:
            ValueError: If `MELDER_HOME` holds a relative path.
        """
        return self._storage_folders.data_folder

    def _write_whole(self, folder: Path, file_name: str, content: bytes) -> Path:
        """
        Write one file, so that a reader sees the old one or the new one, and never half of it.

        Contract:
            - Caller holds `self._lock`. Makes the folder when it's missing.
            - Writes a file of this process and thread first, and then renames it.
              So two programs that save one name at the same moment don't write
              into one unfinished file. The last rename wins, and on Windows it
              waits a moment for the other one (`rename_when_free`).
            - A refused write leaves the old file as it was, and removes the
              unfinished one. When even that is refused, the unfinished file stays:
              it ends in `.tmp`, and nobody reads it.

        Args:
            folder: Where the file goes.
            file_name: Its name, with the ending.
            content: What it holds.

        Returns:
            Path: The finished file.

        Raises:
            StorageFolderError: If the system refuses the folder, the file or the rename.
        """
        finished = folder / file_name
        unfinished = folder / "{0}.{1}.{2}.tmp".format(file_name, os.getpid(), threading.get_ident())
        try:
            folder.mkdir(parents=True, exist_ok=True)
            unfinished.write_bytes(content)
            rename_when_free(
                unfinished, finished, attempts=self.RENAME_ATTEMPTS, delay_seconds=self.RENAME_DELAY_SECONDS
            )
        except OSError as error:
            try:
                unfinished.unlink(missing_ok=True)
            except OSError:
                pass
            raise StorageFolderError(
                "Melder can't save {0!r} in {1}: {2}. Make that folder writable, or set {3} to an absolute path "
                "that is.".format(finished.name, folder, error, StorageFolders.HOME_VARIABLE)
            ) from error
        return finished

    def store_cached_item(
            self,
            checkpoint_id: str,
            cached_item: Dict[str, object],
    ) -> None:
        """
        Store one checkpoint cached-item into the crystallizer cache.

        Contract:
            - Atomic (`_write_whole`): a concurrent reader sees the previous
              item or the new one, never a torn file.
            - Re-storing an id overwrites its previous cached-item.
            - Writes `<id>.json.gz`. The keys keep their order, because a load
              builds the units of a whole checkpoint in it (0.2.8356, GitHub #512).
            - Reads the item and changes nothing in it.

        Args:
            checkpoint_id:
                ULID identity of the sealed checkpoint.
            cached_item:
                Payload produced by `PersistenceCrystal.to_cached_item()` or
                `to_item_for_writing()`.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the cache has been cleaned.
            ValueError:
                If `checkpoint_id` is empty.
            StorageFolderError:
                If the system refuses to write it.
        """
        self.check_cleaned()
        if not checkpoint_id:
            raise ValueError(
                "store_cached_item requires a non-empty checkpoint_id."
            )
        content = gzip.compress(json.dumps(cached_item).encode("utf-8"), self.PACKING_LEVEL)
        with self._lock:
            # Profile-scoped layout (owner ruling): checkpoints live
            # under their profile's folder inside the cache root -
            # "make a profile name and put checkpoints under it".
            profile_name = str(cached_item.get("profile_name", "default"))
            self._write_whole(
                self.resolve_cache_root_path() / profile_name, checkpoint_id + self.PACKED_ENDING, content
            )

    def _checkpoint_files(self, folder: Path) -> Dict[str, List[Path]]:
        """
        Find the checkpoint files of one folder, packed and plain.

        Contract:
            - Caller holds `self._lock`. Opens no file, and leaves out unfinished
              ones and everything in folders below.
            - An id can have both files, when somebody has written the checkpoint of
              an older version again. They count as one.

        Args:
            folder: A profile's folder, or the root itself for the oldest layout.

        Returns:
            Dict[str, List[Path]]: The files by checkpoint id, the packed one first.
        """
        found: Dict[str, List[Path]] = {}
        for ending in (self.PACKED_ENDING, self.PLAIN_ENDING):
            for path in folder.glob("*" + ending):
                found.setdefault(path.name.removesuffix(ending), []).append(path)
        return found

    def _candidate_files(self, root: Path, checkpoint_id: str) -> Iterator[Path]:
        """
        Name the files in which one checkpoint can lie, in the order in which they count.

        Contract:
            - Profile-scoped layout: search the profile folders (the id is a ULID,
              unique across profiles; the flat legacy path is also checked for
              pre-layout caches). A packed file comes before a plain one.
            - A file that it names can be gone by the time somebody opens it.

        Args:
            root: The folder that holds the profile folders.
            checkpoint_id: The checkpoint that is wanted.

        Yields:
            Path: One file that is there, or was a moment ago.
        """
        for ending in (self.PACKED_ENDING, self.PLAIN_ENDING):
            yield from root.glob("*/" + checkpoint_id + ending)
        for ending in (self.PACKED_ENDING, self.PLAIN_ENDING):
            legacy_path = root / (checkpoint_id + ending)
            if legacy_path.exists():
                yield legacy_path

    def enforce_cache_retention(
            self,
            profile_name: str,
            max_cached_items: int,
    ) -> List[str]:
        """
        FIFO-cap one profile's cached checkpoint files.

        Purpose:
            Owner ruling: without a DB emitter, cached files follow the
            same checkpoint limit as the ledger - durability beyond the
            cap is the user's explicit opt-in through the external mesh.
            The oldest files go first, and a file's name says how old it
            is: it's a ULID, which begins with the time (owner ruling
            2026-12-28, 0.2.8353, GitHub #508).

        Contract:
            - Looks at the names in the folder on every call, and keeps no
              list of its own: other processes save into the same folder,
              and people copy files into it and delete them.
            - Opens no file. One that nobody can read is as old as its name
              says, and can't stop this call.
            - Counts checkpoints and not files: packed and plain ones together, and
              an id that has both once (0.2.8356, GitHub #512).
            - Of two checkpoints from one millisecond, either goes first.
            - A file that another process has deleted meanwhile is no error. One
              that the system won't delete now stays for the next call: Windows
              refuses that while another program reads the file (0.2.8354).
            - From 2026-07-12 to 0.2.8352, this went by the recorded
              `checkpoint_number`. Every process counts that from 1 again, so
              in a folder full of higher numbers a new process lost its first
              checkpoints as soon as it had saved them.

        Args:
            profile_name:
                Profile whose cache directory is capped.
            max_cached_items:
                Retention bound (the crystallizer's
                max_persistence_crystals).

        Returns:
            List[str]:
                Checkpoint ids whose cached files are gone now (empty when
                under the cap).

        Raises:
            RuntimeError:
                If the cache has been cleaned.
            ValueError:
                If `max_cached_items` is not positive.
        """
        self.check_cleaned()
        if max_cached_items < 1:
            raise ValueError(
                "enforce_cache_retention requires a positive "
                "max_cached_items; received {0}.".format(max_cached_items)
            )
        with self._lock:
            profile_directory = self.resolve_cache_root_path() / profile_name
            if not profile_directory.is_dir():
                return []

            files = self._checkpoint_files(profile_directory)
            removed: List[str] = []
            for oldest in sorted(files)[:-max_cached_items]:
                try:
                    for path in files[oldest]:
                        path.unlink(missing_ok=True)
                except PermissionError:
                    continue
                removed.append(oldest)
            return removed

    def load_cached_item(self, checkpoint_id: str) -> Dict[str, object]:
        """
        Load one checkpoint cached-item from the crystallizer cache.

        Contract:
            - A file that another program deletes between the search and the read
              counts as one that isn't there.
            - Reads the packed file, and the plain one of an older version.

        Args:
            checkpoint_id:
                ULID identity of a previously stored checkpoint.

        Returns:
            Dict[str, object]:
                The cached-item payload, ready for
                `PersistenceCrystal.from_cached_item`.

        Raises:
            RuntimeError:
                If the cache has been cleaned.
            KeyError:
                If no cached item exists for `checkpoint_id`.
            ValueError:
                If its file is damaged. The error names the file.
        """
        self.check_cleaned()
        with self._lock:
            root = self.resolve_cache_root_path()
            if root.is_dir():
                for candidate in self._candidate_files(root, checkpoint_id):
                    try:
                        content = candidate.read_bytes()
                    except FileNotFoundError:
                        continue
                    return self._unpacked(candidate, content)
            raise KeyError(
                "No cached checkpoint item for id {0!r} under {1}. Flush "
                "the checkpoint first (flush_checkpoint) or check "
                "list_cached_item_ids().".format(checkpoint_id, str(root))
            )

    def _unpacked(self, path: Path, content: bytes) -> Dict[str, object]:
        """
        Turn the content of a checkpoint file back into its cached item.

        Args:
            path: Where it came from. Its ending says whether it's packed.
            content: What was read.

        Returns:
            Dict[str, object]: The cached item, not checked any further.

        Raises:
            ValueError: If the file is damaged. Packed files bring several kinds of
                errors with them, and this names the file for all of them.
        """
        try:
            text = gzip.decompress(content) if path.name.endswith(self.PACKED_ENDING) else content
            return json.loads(text)
        except (gzip.BadGzipFile, zlib.error, EOFError, ValueError) as error:
            raise ValueError(
                "The checkpoint file {0} is damaged and can't be read: {1}. Put a copy of it back, or delete it. A "
                "start then takes the checkpoint before it.".format(path, error)
            ) from error

    def delete_cached_item(self, checkpoint_id: str) -> str:
        """
        Evict one checkpoint cached-item from the crystallizer cache.

        Purpose:
            Single-item delete (asset CRUD completion, 2026-07-11): the
            FIFO retention pass trims by age only; this verb removes one
            specific cached checkpoint by id (a corrupt or unwanted
            snapshot) without touching its neighbours.

        Contract:
            - Mirrors load_cached_item's resolution exactly: the
              profile-scoped layout is searched first, then the flat
              legacy path, so every readable item is deletable. An id that has a
              packed and a plain file loses both.
            - The unlink is a plain file removal; the sealed ledger
              crystal (when still live) is untouched - cache eviction
              never rewrites in-process truth.

        Args:
            checkpoint_id:
                ULID identity of a previously stored checkpoint.

        Returns:
            str: The deleted file's path (teach-grade evidence).

        Raises:
            RuntimeError: If the cache has been cleaned.
            KeyError: If no cached item exists for `checkpoint_id`.
        """
        self.check_cleaned()
        with self._lock:
            root = self.resolve_cache_root_path()
            files = list(self._candidate_files(root, checkpoint_id)) if root.is_dir() else []
            for path in files:
                path.unlink()
            if files:
                return str(files[0])
            raise KeyError(
                "No cached checkpoint item for id {0!r} under {1}; "
                "nothing was deleted. Check list_cached_item_ids().".format(
                    checkpoint_id, str(root)
                )
            )

    def list_cached_item_ids(self) -> List[str]:
        """
        Return every checkpoint id present in the cache directory.

        Returns:
            List[str]:
                Sorted cached checkpoint ids (empty when nothing was
                flushed or the cache directory does not exist yet).

        Raises:
            RuntimeError:
                If the cache has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            root = self.resolve_cache_root_path()
            if not root.is_dir():
                return []
            # Profile folders + the flat legacy layout both count.
            found = set(self._checkpoint_files(root))
            for entry in root.iterdir():
                if entry.is_dir():
                    found.update(self._checkpoint_files(entry))
            return sorted(found)

    def store_formation(
            self,
            profile_name: str,
            formation_name: str,
            formation_payload: Dict[str, object],
    ) -> str:
        """
        Store one user formation as its named JSON file.

        Contract:
            - Path: <cache root>/{profile}/__formations__/{name}.json
              (atomic, `_write_whole`; re-storing a name overwrites - the
              user owns their formation names, also when another program that
              shares the profile has saved it).
            - The name must be filesystem-safe: letters, digits,
              underscore, hyphen.

        Args:
            profile_name:
                Owning profile.
            formation_name:
                The user's name for this formation.
            formation_payload:
                JSON-safe formation record ({"formation_name",
                "profile_name", "scope", "created_at", "description",
                "payloads"}).

        Returns:
            str: Absolute path of the written formation file.

        Raises:
            RuntimeError: If the cache has been cleaned.
            ValueError: If either name is empty or the formation name is
                not filesystem-safe.
            StorageFolderError: If the system refuses to write it.
        """
        self.check_cleaned()
        if not profile_name or not formation_name:
            raise ValueError(
                "store_formation requires non-empty profile and "
                "formation names."
            )
        if not all(
                ch.isalnum() or ch in "_-" for ch in formation_name
        ):
            raise ValueError(
                "Formation name {0!r} is not filesystem-safe; use "
                "letters, digits, underscore, or hyphen.".format(
                    formation_name
                )
            )
        with self._lock:
            formation_directory = (
                self.resolve_cache_root_path()
                / profile_name
                / "__formations__"
            )
            return str(self._write_whole(
                formation_directory,
                "{0}.json".format(formation_name),
                json.dumps(formation_payload, sort_keys=True).encode("utf-8"),
            ))

    def load_formation(
            self,
            profile_name: str,
            formation_name: str,
    ) -> Dict[str, object]:
        """
        Load one stored user formation by profile and name.

        Args:
            profile_name:
                Owning profile.
            formation_name:
                The formation's user-defined name.

        Returns:
            Dict[str, object]: The stored formation record.

        Raises:
            RuntimeError: If the cache has been cleaned.
            KeyError: If no formation exists under the pair.
        """
        self.check_cleaned()
        with self._lock:
            formation_path = (
                self.resolve_cache_root_path()
                / profile_name
                / "__formations__"
                / "{0}.json".format(formation_name)
            )
            if not formation_path.exists():
                raise KeyError(
                    "No formation named {0!r} for profile {1!r} ({2}). "
                    "Check list_formation_names.".format(
                        formation_name, profile_name, str(formation_path)
                    )
                )
            return json.loads(formation_path.read_text(encoding="utf-8"))

    def delete_formation(
            self,
            profile_name: str,
            formation_name: str,
    ) -> str:
        """
        Delete one stored formation file from the local cache.

        Purpose:
            The missing local D of the formation CRUD square (asset CRUD
            completion, 2026-07-11): formations are name-keyed, so no
            FIFO retention pass ever removes them - this verb is the
            only local delete lane.

        Contract:
            - Path form mirrors store/load exactly:
              <cache root>/{profile}/__formations__/{name}.json.
            - Local file removal only; any remote copy is the asset
              system's delete lane (strict, per the retention law).

        Args:
            profile_name:
                Owning profile.
            formation_name:
                The user-chosen formation name to delete.

        Returns:
            str: The deleted file's path (teach-grade evidence).

        Raises:
            RuntimeError: If the cache has been cleaned.
            KeyError: If the formation file does not exist.
        """
        self.check_cleaned()
        with self._lock:
            formation_path = (
                self.resolve_cache_root_path()
                / profile_name
                / "__formations__"
                / "{0}.json".format(formation_name)
            )
            if not formation_path.exists():
                raise KeyError(
                    "No stored formation {0!r} for profile {1!r} at {2}; "
                    "nothing was deleted. Check list_formation_names.".format(
                        formation_name, profile_name, str(formation_path)
                    )
                )
            formation_path.unlink()
            return str(formation_path)

    def list_formation_names(self, profile_name: str) -> List[str]:
        """
        Return one profile's stored formation names.

        Args:
            profile_name:
                Owning profile.

        Returns:
            List[str]: Sorted formation names (empty when none saved).

        Raises:
            RuntimeError: If the cache has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            formation_directory = (
                self.resolve_cache_root_path()
                / profile_name
                / "__formations__"
            )
            if not formation_directory.is_dir():
                return []
            return sorted(
                entry.stem for entry in formation_directory.glob("*.json")
            )

    def list_cached_item_ids_for_profile(
            self,
            profile_name: str,
    ) -> List[str]:
        """
        Return one profile's cached checkpoint ids in lexical ULID order.

        Args:
            profile_name:
                Profile whose cache folder is listed.

        Returns:
            List[str]:
                Lexically sorted cached ids; empty when the profile has no
                cached checkpoints. This is time-ordered at ULID timestamp
                granularity, but random tails do not prove exact order for
                checkpoints minted in the same millisecond.

        Raises:
            RuntimeError:
                If the cache has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            profile_directory = self.resolve_cache_root_path() / profile_name
            if not profile_directory.is_dir():
                return []
            return sorted(self._checkpoint_files(profile_directory))

