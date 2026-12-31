"""
What made one saved artifact (GitHub #625).

Every artifact that Melder saves for a later load, a checkpoint, a formation record and an index graft record, carries
a manifest: the Python and Melder versions that made it, its record format and the day. A load and a graft refuse a
save from another Python feature version before anything is built: every spell id holds the interpreter's feature
version, and a saved world can't be moved to another one. Any release of the same series loads.
"""

import platform
import sys
from datetime import datetime, timezone
from typing import ClassVar, Dict, Mapping, Optional, Tuple

from melder.__version__ import __version__
from melder.crystallizer.persistence.record_version import RecordVersion


class SaveManifest:
    """
    The manifest of a saved artifact, and the check a load makes of it (GitHub #625).

    Purpose:
        Say what made a checkpoint, formation record or index graft record, and refuse one that this runtime can't
        rebuild because another Python feature version saved it.

    Guidance:
        Producers call `current()` or `stamp()` where they make a new save, and keep the manifest of a save that they
        only read and write again. Readers call `check_python()` before they build anything.

    Contract:
        - The manifest holds four values: "python" (the full version), "melder", "record_version" and "made_on" (the
          day, UTC).
        - An artifact without one, saved before 6.6.0, is read as before; the caller says so in its report.
        - A difference in the Python patch release or the Melder version refuses nothing and is not reported.
        - Static-only surface; never constructed.

    Threading:
        Stateless class operations over caller-owned values; safe from any thread.

    Lifecycle / Cleanup:
        None. This class owns no runtime state or external resource.

    Registration:
        MELDER KERNEL - guarded (internal manifest). A static-only helper of the record: never constructed, never
        user-held, never a bind target. access=internal.

    Subsystem Context:
        Beside `RecordVersion`, which gates the record's shape: `PersistenceCrystal`, `PersistenceSystem` and
        `PersistenceProfile` stamp new saves, and `LoadAdmission` and `GraftRunner` check them before a load or graft.

    System Context:
        Crystallizer layer of the boot order (position 2, after Aether|AetherUtilitySystem). The check keeps a load
        from building a world whose spell ids would all be new and whose saved histories would name none of them.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The manifest of a saved artifact and its load-time check. Melder kernel machinery: read it
        to understand the runtime, do not drive it directly.
    """

    KEY: ClassVar[str] = "manifest"

    @staticmethod
    def current() -> Dict[str, str]:
        """
        Build the manifest of a save made now.

        Returns:
            Dict[str, str]: "python", "melder", "record_version" and "made_on" (ISO-8601 date, UTC).
        """
        return {
            "python": platform.python_version(),
            "melder": __version__,
            "record_version": RecordVersion.CURRENT,
            "made_on": datetime.now(timezone.utc).date().isoformat(),
        }

    @staticmethod
    def stamp(payload: Dict[str, object]) -> Dict[str, object]:
        """
        Put the manifest of a save made now on one outgoing artifact.

        Contract:
            Mutates and returns the same dictionary. Use only while making a new save.

        Args:
            payload:
                The outgoing artifact.

        Returns:
            Dict[str, object]: The same artifact, with its manifest.
        """
        payload[SaveManifest.KEY] = SaveManifest.current()
        return payload

    @staticmethod
    def python_series(version_text: str) -> Tuple[int, int]:
        """
        Return the feature version of a Python version text, such as (3, 14) for "3.14.2".

        Args:
            version_text:
                A version as `platform.python_version()` writes it, pre-releases included.

        Returns:
            Tuple[int, int]: (major, minor).

        Raises:
            ValueError: When the text doesn't start with two numbers.
        """
        parts = version_text.split(".")
        return int(parts[0]), int(parts[1])

    @staticmethod
    def check_python(manifest: Optional[Mapping[str, object]], artifact_label: str) -> bool:
        """
        Refuse an artifact that another Python feature version saved; say whether it names a version.

        Args:
            manifest:
                The artifact's manifest, or None when it has none.
            artifact_label:
                What the artifact is, for the error, such as "checkpoint '01J...'".

        Returns:
            bool: False when there is no manifest, True when it names this feature version.

        Raises:
            RuntimeError: When another feature version saved it. The error names both and says how to go on.
        """
        if manifest is None:
            return False
        saved = str(manifest.get("python"))
        if SaveManifest.python_series(saved) == sys.version_info[:2]:
            return True
        series = "{0}.{1}".format(*SaveManifest.python_series(saved))
        raise RuntimeError(
            "{0} was saved under Python {1} (Melder {2}), and this is Python {3}. A saved world can't be moved to "
            "another Python version. Load it with Python {4}, or record the world again under this Python in a new "
            "profile. Nothing was built.".format(
                artifact_label, saved, manifest.get("melder"), platform.python_version(), series,
            )
        )
