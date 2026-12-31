import os
from pathlib import Path
from typing import Optional, Sequence, Tuple, Union

from melder.crystallizer.crystal_analysis.crystal_analyzer import CrystalAnalyzer


class RecordedPathRule:
    """
    Which of the paths that a record names Melder may open: those under the running program's user source roots.

    Purpose:
        A saved record (a checkpoint, a formation, a graft, a custody payload) names files. Opening a path that it
        names, even only to ask whether it exists, reaches whatever the path points at: on Windows a
        `\\\\host\\share` path contacts that host with the account's credentials. Analysis and rebuild therefore open
        a recorded path only under the program's own user source roots.

    Contract:
        - `allows` works on the text alone: absolute, `..` and both separators folded, case folded where the platform
          folds it. A path that it refuses is never opened, not even with a stat.
        - A network spelling (`\\\\host\\share`, `//host/share`, `\\\\?\\UNC\\...`) is allowed only when one of the
          roots is that share.
        - The roots are the program's: `user_source_root_paths`, else the working directory. Never anything that a
          record carries.

    Threading:
        Immutable after construction; any thread may ask.

    Lifecycle / Cleanup:
        Holds only text, so it needs no cleanup.

    Registration:
        MELDER KERNEL - guarded. Made by the reads that open recorded paths; never bound as a spell.

    Subsystem Context:
        The `crystal_analysis` subsystem's guard for paths that come from records: `SourceDriftStrategy`, the
        `ImpactEngine` drift view and the user-world rebuild ask it.

    System Context:
        A record is data that a program may receive from elsewhere, while the roots are the running program's own
        choice of where its sources live.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Decides which recorded file paths may be opened.
        Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = ("_roots",)

    def __init__(self, user_source_root_paths: Optional[Sequence[Union[str, Path]]] = None) -> None:
        """
        Fold the roots that recorded paths must lie under.

        Args:
            user_source_root_paths: The program's user source roots; None or empty means the working directory, as at
                bind time (`CrystalAnalyzer.resolve_user_root_paths`).

        Returns:
            None.

        Raises:
            TypeError: If an entry is neither a str nor a Path.
        """
        given = tuple(user_source_root_paths or ())
        # A share root is kept as it is spelled. Resolving it would ask its host on Windows, and elsewhere folds
        # the two leading separators into one, so no path under it would match.
        shares = tuple(
            root for root in given
            if isinstance(root, (str, Path)) and RecordedPathRule.is_network(str(root))
        )
        others = [root for root in given if root not in shares]
        resolved = CrystalAnalyzer.resolve_user_root_paths(others) if others or not shares else ()
        self._roots: Tuple[str, ...] = tuple(
            RecordedPathRule._fold(str(root)) for root in (*shares, *resolved)
        )

    @classmethod
    def of_this_process(cls) -> RecordedPathRule:
        """
        Make the rule of the running program, over its Crystallizer's configured roots.

        Returns:
            RecordedPathRule: Over `user_source_root_paths`; over the working directory when the Crystallizer has no
            configuration.

        Raises:
            RuntimeError: If the process's Aether or Crystallizer has been cleaned.
        """
        # Imported here: Aether imports the Crystallizer, which imports this subsystem.
        from melder.aether.aether import Aether

        configuration = Aether().crystallizer.configuration
        return cls(None if configuration is None else configuration.user_source_root_paths)

    def allows(self, recorded_path: str) -> bool:
        """
        Tell whether a recorded path may be opened.

        Args:
            recorded_path: The path as the record names it.

        Returns:
            bool: True when its folded text lies at or under one of the roots.
        """
        candidate = RecordedPathRule._fold(recorded_path)
        return any(candidate == root or candidate.startswith(os.path.join(root, "")) for root in self._roots)

    @staticmethod
    def is_network(recorded_path: str) -> bool:
        """
        Tell whether a recorded path is spelled as a network share or a device: two separators first.

        Args:
            recorded_path: The path as the record names it.

        Returns:
            bool: True for `\\\\host\\...`, `//host/...` and the `\\\\?\\` and `\\\\.\\` forms.
        """
        return len(recorded_path) > 1 and recorded_path[0] in "\\/" and recorded_path[1] in "\\/"

    @staticmethod
    def _fold(path_text: str) -> str:
        """
        Make one comparable spelling of a path without touching the file system.

        Args:
            path_text: A path.

        Returns:
            str: Absolute against the working directory, `..` and separators folded, case folded where the platform
            folds it.
        """
        return os.path.normcase(os.path.normpath(os.path.abspath(path_text)))
