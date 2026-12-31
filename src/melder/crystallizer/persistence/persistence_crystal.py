

from copy import deepcopy
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, cast

from melder.utilities.general_base.cleanable import Cleanable
from melder.crystallizer.persistence.record_version import RecordVersion
from melder.crystallizer.persistence.save_manifest import SaveManifest


class PersistenceCrystal(Cleanable):
    """
    One sealed checkpoint: the whole recorded world of one profile at one moment.

    Purpose:
        Hold everything that a profile's record held when it was sealed, as
        fully detached plain-value payloads. A PersistenceCrystal
        maps to persistence the way a SpellCrystal maps to a spell: it is a
        manifest-style artifact that can be turned into a cached item and
        saved, and the in-memory instance can be wiped once cached because
        `from_cached_item` rehydrates it completely.

    Contract:
        - Plain data from birth: no live twin references, no locks, no
          callables. Immune to later replace-on-emit cleanup by construction.
        - Whole (0.2.8356, GitHub #512): every unit that was recorded at that
          moment is in it with its complete state, and nothing that had been
          removed. So a load needs no other checkpoint.
        - Shared payloads: what hasn't changed between two checkpoints of one
          run is the same object in both. Nobody changes a payload. Whoever
          reads a checkpoint gets a copy, and only the code that writes it out
          sees the shared ones (`to_item_for_writing`).
        - A part (`whole` is False) comes only from a file or a database that
          Melder 0.2.8355 or older has written. It holds the units journaled
          since the checkpoint before it, and that journal window. Composing a
          world from parts = fold the chain 1..K of its line of saves, later
          payloads winning per (kind, key). `line_id` names that line: one run
          of one program under one profile. Checkpoints that another run
          saved under the same profile aren't part of it (0.2.8354, GitHub #510).
          A part stays one, and keeps its record version, when it's written out
          again.
        - Immutable after construction.

    Threading:
        Immutable-after-init; safe to share across threads without locking.

    Lifecycle / Cleanup:
        Owned by exactly one `PersistenceSystem` ledger entry. Cleanup wipes
        only the in-memory artifact and is terminal for that instance; a stored
        cached item can construct an equivalent new instance through
        `from_cached_item()`. The payloads are plain values with nothing to end:
        cleanup lets go of them, and every other checkpoint that shares them
        stays whole.

    Registration:
        MELDER KERNEL - guarded (internal manifest). A sealed snapshot
        artifact `PersistenceSystem` mints and its ledger owns; not user-held and not a
        bind target. access=internal.

    Subsystem Context:
        The checkpoint artifact of THE RECORD: one sealed, fully-detached snapshot of a
        profile's whole record, held in `PersistenceSystem`'s ledger. `to_cached_item()` /
        `from_cached_item()` round-trip it through `AssetManagementSystem`'s cache. Only the
        parts of an older version need a fold of the chain 1..K (later payloads winning per
        (kind, key)) to compose a world at checkpoint K.

    System Context:
        Crystallizer layer of the boot order (position 2, after
        Aether|AetherUtilitySystem). Being plain-data-from-birth (no live twins, locks, or
        callables) is what lets a checkpoint survive replace-on-emit cleanup and cross the
        cache/DB boundary; it is the durable unit the loader's admission pipeline folds and
        replays on restore.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. One sealed checkpoint: the whole recorded world of a profile at one moment.
        Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_profile_name",
        "_checkpoint_number",
        "_line_id",
        "_created_at",
        "_description",
        "_journal_segment",
        "_captured_payloads",
        "_sequence_range",
        "_record_version",
        "_manifest",
    ]

    def __init__(
            self,
            checkpoint_id: str,
            profile_name: str,
            checkpoint_number: int,
            description: Optional[str],
            captured_payloads: Dict[str, Dict[str, Dict[str, object]]],
            journal_segment: Optional[List[Tuple[int, str, str]]] = None,
            sequence_range: Optional[Tuple[int, int]] = None,
            created_at: Optional[str] = None,
            line_id: Optional[str] = None,
            record_version: Optional[str] = None,
            manifest: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Initialize one sealed checkpoint from a profile's captured record.

        Contract:
            Takes the payloads over without a copy, because checkpoints share
            them (0.2.8356, GitHub #512), and stores no profile or twin
            reference. Without a journal window it's a whole checkpoint; with
            one, a part that an older version has saved. A missing `created_at`
            mints an ISO-8601 UTC timestamp; rehydration preserves the recorded
            timestamp supplied by the cached item.

        Args:
            checkpoint_id:
                ULID identity (time-ordered) minted by the persistence system.
            profile_name:
                Profile this checkpoint was cut from.
            checkpoint_number:
                How many checkpoints its run had sealed under this profile, with
                this one (1-based).
            description:
                Optional caller note.
            captured_payloads:
                Twin payloads by kind -> key -> payload, in the order in which a
                load builds them. Nobody may change them afterwards.
            journal_segment:
                Only for a part: the (sequence, kind, key) journal entries inside
                its capture window, in emission order. None for a whole checkpoint.
            sequence_range:
                Only for a part: (first_sequence, last_sequence) of its window.
            created_at:
                ISO-8601 creation stamp; None mints now (UTC). Supplied only
                by `from_cached_item` rehydration.
            line_id:
                Only for a part: the line of saves that it belongs to. None for one
                that Melder 0.2.8353 or older has saved: those of a profile count as
                one line, in the order of their numbers, as they did then.
            record_version:
                The version that wrote it. None for one that is sealed now.
            manifest:
                What made it (`SaveManifest`), as a cached item holds it. A seal made now,
                with no record_version, gets the current one; None for an item saved before 6.6.0.

        Returns:
            None.

        Raises:
            ValueError:
                If `checkpoint_id` / `profile_name` is empty,
                `checkpoint_number` < 1, only one of `journal_segment` and
                `sequence_range` is given, the record version says that it holds
                something else, or the journal segment is not
                strictly increasing and within its declared window.
        """
        super().__init__()
        if not checkpoint_id:
            raise ValueError("PersistenceCrystal requires a non-empty checkpoint_id.")
        if not profile_name:
            raise ValueError("PersistenceCrystal requires a non-empty profile_name.")
        if checkpoint_number < 1:
            raise ValueError(
                "checkpoint_number is 1-based; got {0}.".format(checkpoint_number)
            )
        if (journal_segment is None) != (sequence_range is None):
            raise ValueError(
                "A checkpoint of an older version has a journal_segment and a "
                "sequence_range, and a whole one has neither; got only one of them."
            )
        self._record_version: str = (
            record_version if record_version is not None else RecordVersion.CURRENT
        )
        # Whoever reads it later goes by the version, so the two have to agree.
        if RecordVersion.holds_whole_world(
                {RecordVersion.KEY: self._record_version}
        ) != (journal_segment is None):
            raise ValueError(
                "A checkpoint holds the whole world from record version {0}.0.0 on, and before "
                "that a journal window; record version {1} came {2} a journal_segment.".format(
                    RecordVersion.WHOLE_CHECKPOINT_MAJOR,
                    self._record_version,
                    "without" if journal_segment is None else "with",
                )
            )
        # What made it (#625): a seal made now says what runs now, and a reloaded one keeps what it came with.
        self._manifest: Optional[Dict[str, str]] = (
            SaveManifest.current() if record_version is None
            else (None if manifest is None else dict(manifest))
        )
        self._id: str = checkpoint_id
        self._profile_name: str = profile_name
        self._checkpoint_number: int = checkpoint_number
        self._line_id: Optional[str] = line_id
        self._created_at: str = (
            created_at
            if created_at is not None
            else datetime.now(timezone.utc).isoformat()
        )
        self._description: Optional[str] = description
        # Taken over, not copied. The profile makes a payload as a copy of its
        # own (`capture_whole`), and `from_cached_item` copies what it reads, so
        # sealed history survives caller-side mutation of nested values.
        self._captured_payloads: Dict[str, Dict[str, Dict[str, object]]] = captured_payloads
        self._journal_segment: Optional[List[Tuple[int, str, str]]] = None
        self._sequence_range: Optional[Tuple[int, int]] = None
        if journal_segment is not None and sequence_range is not None:
            self._sequence_range = (int(sequence_range[0]), int(sequence_range[1]))
            self._journal_segment = PersistenceCrystal._checked_journal(
                journal_segment, self._sequence_range
            )

    def cleanup(self) -> None:
        """
        Wipe the in-memory snapshot and mark it cleaned.

        Contract:
            - Idempotent and terminal; deletes all metadata and replay data.
            - Lets go of the payloads and changes none of them, because other
              checkpoints and the profile may share them (0.2.8356, GitHub #512).
            - Does not delete a cached item or remote copy and does not mutate
              the source profile from which this checkpoint was captured.
            - Recovery means constructing a new instance through
              `from_cached_item()`; the cleaned object is never revived.

        Threading:
            The object is immutable while live, but cleanup must not race with
            a reader because it removes the carried fields.

        Lifecycle / Cleanup:
            Normally called by ledger retention, profile-system teardown, or
            replacement of an inserted cached checkpoint.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        del self._id
        del self._profile_name
        del self._checkpoint_number
        del self._line_id
        del self._created_at
        del self._description
        del self._journal_segment
        del self._captured_payloads
        del self._sequence_range
        del self._record_version
        del self._manifest

    @staticmethod
    def _checked_journal(
            journal_segment: List[Tuple[int, str, str]],
            sequence_range: Tuple[int, int],
    ) -> List[Tuple[int, str, str]]:
        """
        Return a part's journal entries as plain tuples, or refuse them.

        Contract:
            Journal integrity (BUG-164): a non-empty capture window must
            carry strictly increasing, unique journal sequences that all
            fall inside the declared range. Rehydrating a reordered,
            duplicated, or out-of-range journal (an imported cached item is
            untrusted) would otherwise replay the wrong chronology while the
            chain verifier still called the run intact. Empty-window markers
            (no entries) are exempt: their inverted range carries no order.

        Args:
            journal_segment:
                The (sequence, kind, key) entries as they were read.
            sequence_range:
                (first_sequence, last_sequence) that the part declares.

        Returns:
            List[Tuple[int, str, str]]: The same entries, normalized.

        Raises:
            ValueError:
                If a sequence repeats, goes backward, or lies outside the window.
        """
        entries = [
            (int(sequence), str(kind), str(key))
            for sequence, kind, key in journal_segment
        ]
        first_sequence, last_sequence = sequence_range
        previous_sequence: Optional[int] = None
        for sequence, _kind, _key in entries:
            if (
                    previous_sequence is not None
                    and sequence <= previous_sequence
            ):
                raise ValueError(
                    "journal_segment sequences must be strictly "
                    "increasing; got {0} after {1}.".format(
                        sequence, previous_sequence
                    )
                )
            if sequence < first_sequence or sequence > last_sequence:
                raise ValueError(
                    "journal_segment sequence {0} falls outside the "
                    "declared window [{1}, {2}].".format(
                        sequence, first_sequence, last_sequence
                    )
                )
            previous_sequence = sequence
        return entries

    @property
    def whole(self) -> bool:
        """
        Return whether this checkpoint holds the whole world.

        Contract:
            - True for every checkpoint that 0.2.8356 or newer has sealed: a load
              needs no other one (GitHub #512). False for a part, which an older
              version has saved: a load also needs those before it in its line.

        Returns:
            bool:
                True when it can be loaded alone.
        """
        self.check_cleaned()
        return self._journal_segment is None

    @property
    def id(self) -> str:
        """
        Return the checkpoint's ULID identity (lexicographic = chronological).

        Contract:
            - ULID, so lexicographic order IS chronological, down to the
              millisecond.

        Returns:
            str:
                ULID checkpoint id.
        """
        self.check_cleaned()
        return self._id

    @property
    def profile_name(self) -> str:
        """
        Return the profile this checkpoint was cut from.

        Contract:
            - The source profile. A part composes only with others from the same
              profile and the same line of saves.

        Returns:
            str:
                Source profile name.
        """
        self.check_cleaned()
        return self._profile_name

    @property
    def checkpoint_number(self) -> int:
        """
        Return how many checkpoints its run had sealed under this profile, with this one (1-based).

        Contract:
            - Counted by the profile that sealed it, so no two checkpoints of a
              run share one, and the count goes on when older ones have dropped
              out. Two runs that save under one profile both begin with 1. For a
              part, a run is its line of saves.

        Returns:
            int:
                Position of this checkpoint in its run.
        """
        self.check_cleaned()
        return self._checkpoint_number

    @property
    def line_id(self) -> Optional[str]:
        """
        Return the id of the line of saves that this part belongs to.

        Contract:
            - None for a whole checkpoint, which needs no line (0.2.8356, GitHub
              #512), and for a part that Melder 0.2.8353 or older has saved.

        Returns:
            Optional[str]:
                A ULID, or None.
        """
        self.check_cleaned()
        return self._line_id

    @property
    def created_at(self) -> str:
        """
        Return the ISO-8601 UTC creation stamp.

        Contract:
            - A rehydrated crystal preserves the ORIGINAL stamp
              (`from_cached_item` passes it through, never re-mints).

        Returns:
            str:
                Creation time.
        """
        self.check_cleaned()
        return self._created_at

    @property
    def manifest(self) -> Optional[Dict[str, str]]:
        """
        Return what made this checkpoint (`SaveManifest`), as a copy.

        Returns:
            Optional[Dict[str, str]]:
                The manifest, or None for a checkpoint saved before 6.6.0.
        """
        self.check_cleaned()
        return None if self._manifest is None else dict(self._manifest)

    @property
    def description(self) -> Optional[str]:
        """
        Return the caller note recorded at seal time.

        Contract:
            - Optional caller note; None when unlabeled. Free text, never parsed.

        Returns:
            Optional[str]:
                Description, or None.
        """
        self.check_cleaned()
        return self._description

    @property
    def sequence_range(self) -> Tuple[int, int]:
        """
        Return the (first, last) journal-sequence window that a part captured.

        Contract:
            - (first, last) window; the journal-integrity guard requires every
              entry strictly increasing and inside it (empty-window markers exempt).

        Returns:
            Tuple[int, int]:
                Capture window bounds.

        Raises:
            RuntimeError:
                For a whole checkpoint, which has no window (0.2.8356, GitHub
                #512). `whole` tells the two apart.
        """
        self.check_cleaned()
        if self._sequence_range is None:
            raise RuntimeError(
                "Checkpoint {0!r} holds the whole world, so it has no journal window. "
                "Ask `whole` first.".format(self._id)
            )
        return self._sequence_range

    def describe(self) -> Dict[str, object]:
        """
        Return the checkpoint's detached metadata summary (ledger view).

        Contract:
            Exposes identity and per-kind counts only, and whether it holds the
            whole world. A part also names its line, its capture bounds and how
            many journal entries it has; a whole checkpoint has none of them
            (0.2.8356, GitHub #512). Twin payload bodies remain behind
            `replay_data()` or `to_cached_item()`.

        Returns:
            Dict[str, object]:
                Metadata + per-kind capture counts; twin_custody is
                "captured" (this seal holds real detached payloads).
        """
        self.check_cleaned()
        description: Dict[str, object] = {
            "checkpoint_id": self._id,
            "profile_name": self._profile_name,
            "checkpoint_number": self._checkpoint_number,
            "created_at": self._created_at,
            "description": self._description,
            "whole": self.whole,
            "captured_counts": {
                kind: len(by_key)
                for kind, by_key in self._captured_payloads.items()
            },
            "twin_custody": "captured",
        }
        if self._journal_segment is not None and self._sequence_range is not None:
            description["line_id"] = self._line_id
            description["sequence_range"] = list(self._sequence_range)
            description["journal_entry_count"] = len(self._journal_segment)
        return description

    def replay_data(self) -> Dict[str, object]:
        """
        Return the checkpoint's detached replay inputs.

        Purpose:
            The restore engine's read surface: the ordered journal plus the
            captured payloads (each identity's state). describe() carries
            counts only; this carries the substance.

        Contract:
            - A whole checkpoint keeps no journal. This makes one that names each
              unit once, in the order in which a load builds them.
            - A part answers with its journal window: what happened, in sequence.

        Returns:
            Dict[str, object]:
                {"journal": [[sequence, kind, key], ...] in replay order,
                 "payloads": {kind: {key: payload}}} - fully detached.

        Raises:
            RuntimeError:
                If the crystal has been cleaned (wiped).
        """
        self.check_cleaned()
        if self._journal_segment is not None:
            entries = self._journal_segment
        else:
            units = [(kind, key) for kind, by_key in self._captured_payloads.items() for key in by_key]
            entries = [(number, kind, key) for number, (kind, key) in enumerate(units, start=1)]
        return {
            "journal": [
                [sequence, kind, key]
                for sequence, kind, key in entries
            ],
            "payloads": deepcopy(self._captured_payloads),
        }

    def to_cached_item(self) -> Dict[str, object]:
        """
        Return the checkpoint's complete cached-item form.

        Purpose:
            The serialization mapping (the SpellCrystal "bytecode" analogy):
            everything needed to rehydrate this crystal via
            `from_cached_item`, as one plain-value payload.

        Returns:
            Dict[str, object]:
                Full detached payload (metadata + captured twin payloads, and a
                part's journal segment).
        """
        item = self.to_item_for_writing()
        item["captured_payloads"] = deepcopy(self._captured_payloads)
        return item

    def to_item_for_writing(self) -> Dict[str, object]:
        """
        Return the cached-item form with the shared payloads in it, without a copy.

        Purpose:
            A checkpoint holds a whole world, and a copy of it costs more than
            writing it (0.2.8356, GitHub #512). So the code that turns it into
            text gets the payloads themselves.

        Contract:
            - Only for code that reads it and hands it to nobody. Whoever changes a
              payload in it changes every checkpoint that shares it. Everybody
              else takes `to_cached_item`.
            - Stays valid after this crystal's cleanup, which only lets go of the
              payloads.
            - Carries the record version that wrote the checkpoint first: the
              current one, or its own when it was read from an older file. So
              storing it again converts nothing.

        Returns:
            Dict[str, object]:
                Metadata, the shared payloads, and a part's line and journal.

        Raises:
            RuntimeError:
                If the crystal has been cleaned (wiped).
        """
        self.check_cleaned()
        item: Dict[str, object] = {
            # Record versioning (owner ruling 2026-07-12): the stamp rides
            # every cached item; from_cached_item gates on the major.
            RecordVersion.KEY: self._record_version,
            "checkpoint_id": self._id,
            "profile_name": self._profile_name,
            "checkpoint_number": self._checkpoint_number,
            "created_at": self._created_at,
            "description": self._description,
        }
        if self._line_id is not None:
            item["line_id"] = self._line_id
        if self._journal_segment is not None and self._sequence_range is not None:
            item["sequence_range"] = list(self._sequence_range)
            item["journal_segment"] = [
                [sequence, kind, key]
                for sequence, kind, key in self._journal_segment
            ]
        if self._manifest is not None:
            item[SaveManifest.KEY] = dict(self._manifest)
        item["captured_payloads"] = self._captured_payloads
        return item

    @classmethod
    def from_cached_item(cls, cached_item: Dict[str, object]) -> "PersistenceCrystal":
        """
        Rehydrate one PersistenceCrystal from its cached-item form.

        Contract:
            - Copies the payloads: a database handler may keep the item that it
              has handed out, and change it.
            - The version that wrote the item says what it holds: the whole world
              from major 6 on, and a part before (0.2.8356, GitHub #512). A part
              has to carry its journal window.

        Args:
            cached_item:
                Payload previously produced by `to_cached_item`, by this version
                or by an older one that it still reads.

        Returns:
            PersistenceCrystal:
                Live snapshot artifact equivalent to the sealed original.

        Raises:
            KeyError:
                If required cached-item fields are missing.
            ValueError:
                If field values violate the construction contract.
        """
        # Read gate (record versioning): a cached item written by a NEWER
        # major refuses here - its shape is undefined for this code.
        RecordVersion.check_readable(
            dict(cached_item),
            "cached checkpoint {0!r}".format(
                cached_item.get("checkpoint_id")
            ),
        )
        journal: Optional[List[Tuple[int, str, str]]] = None
        sequence_range: Optional[Tuple[int, int]] = None
        if not RecordVersion.holds_whole_world(cached_item):
            journal = [
                (int(entry[0]), str(entry[1]), str(entry[2]))
                for entry in cached_item["journal_segment"]
            ]
            bounds = cached_item["sequence_range"]
            sequence_range = (int(bounds[0]), int(bounds[1]))
        # Absent in records before 5.2, which Melder 0.2.8353 and older wrote,
        # and in whole checkpoints.
        line_id = cached_item.get("line_id")
        return cls(
            checkpoint_id=str(cached_item["checkpoint_id"]),
            profile_name=str(cached_item["profile_name"]),
            checkpoint_number=int(cached_item["checkpoint_number"]),
            description=cached_item["description"],
            captured_payloads=deepcopy(cached_item["captured_payloads"]),
            journal_segment=journal,
            sequence_range=sequence_range,
            created_at=str(cached_item["created_at"]),
            line_id=None if line_id is None else str(line_id),
            record_version=RecordVersion.of(cached_item),
            manifest=cast(Optional[Dict[str, str]], cached_item.get(SaveManifest.KEY)),
        )
