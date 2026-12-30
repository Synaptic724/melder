import hashlib
import logging
import marshal
import os
import sys
import threading
from pathlib import Path
from types import MappingProxyType
from typing import Any, ClassVar, KeysView, Mapping, Optional, Union

from melder.__version__ import __version__
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder
from melder.utilities.helpers.init_helpers import InitHelpers
from melder.utilities.logger.safe_logger import SafeLogger
from melder.utilities.storage.rename_when_free import rename_when_free


class CachingSystem(Cleanable):
    """
    Conduit-scoped cache persistence utility.

    Registration:
        MELDER KERNEL - guarded. The runtime owns cache-file lifecycle; a user
        does not register one, they get the behaviour through the conduit that
        owns it.

    Subsystem Context:
        One of two members of `utilities/caching_system/`, and one of the two
        utilities here that touch DISK. Everything else in `utilities/` is
        in-memory machinery - locks, counters, weak containers, helpers - which
        makes this directory the odd one out and worth knowing about before you
        assume a utility is side-effect free.

        The sibling is `asset_cache`, which caches BUILD ASSETS: a
        process-lifetime, read-mostly bundle hydrated from a committed manifest,
        with no lock, no logger and no lifecycle. This class is the per-conduit
        instance cache with all three. Both write `.meldercache` into the cache
        folder that `StorageFolders` names, and both stamp
        `sys.implementation.cache_tag`; confusing which one owns a given bundle
        is a category error.

    System Context:
        Scoped to one rooted conduit. It keeps the decoded cache dictionary in
        memory after first load, so repeated reads do not re-hit the file, and
        the Spellbook drives its storage operations. Distinct from the
        crystallizer's persistence record: that captures a recorded WORLD for
        restore, this is a per-conduit payload cache. Confusing the two would be
        a category error - one is durability, the other is speed.

    Purpose:
        Own one rooted-conduit cache file, keep the decoded cache dictionary in
        memory after first load, and provide the small storage operations the
        Spellbook/runtime cache lane needs.

    Contract:
        - One instance represents one cache file for one
          `(frame_name, conduit_name)` pair.
        - The files of all pairs lie in one folder, and it holds at most
          `MAX_SAVED_PLANS` of them (0.2.8354, GitHub #509). A save that adds a
          file to a full folder deletes the one that was saved longest ago, and
          never its own. A save of a file that is there already looks at nothing.
          One folder for each frame, as until 0.2.8353, would make that look five
          times slower.
        - The in-memory cache dictionary is loaded once during construction.
        - The in-memory store keeps every spell payload as NESTED-MARSHAL
          BYTES (`spell_id` -> `marshal.dumps(payload)`), never as decoded
          containers. Rationale (measured, 2026-07-02 gauntlet 2x2): the
          free-threaded GC scans the full tracked heap per collection, and a
          decoded bundle retained for the process lifetime fattened every
          pass (~13% warm wall regression). `bytes` values are GC-untracked,
          so the resident cache costs collections nothing.
        - `upsert_spell_payload(...)` serializes immediately;
          `get_spell_payload(...)` returns a FRESH decode per call (caller
          mutations are never persisted); `remove_spell_payload(...)` mutates
          only the in-memory dict.
        - `emit()` writes the current in-memory dict to disk and returns True,
          or returns False when the operating system refuses the save (a
          read-only folder, a full disk, or on Windows a rename onto a bundle
          another handle holds open). A save is best-effort, like the bundle
          itself: a refused save is logged (WARNING the first time for this
          bundle, DEBUG after), removes its own temp file, never touches the
          bundle on disk and keeps every staged payload in memory for the
          next save; it never raises OSError. Each writer saves through its
          own temp file, `<bundle>.<pid>.<thread id>.tmp`, so two
          processes sharing a frame and conduit name never share one.
        - The persisted cache format is one `marshal`-serialized top-level
          dict: `version`, `melder_version`, `python`, `frame_name`, `conduit_name`,
          `spell_payloads` (spell_id -> nested payload bytes) and, since
          generation 15, `structural_payloads` (spell_id -> nested payload
          bytes of the structural snapshot rows: phase 3-4 results, key,
          world stamp and replayability, one per owned spell). Executor
          payloads may contain `CodeType` objects, which is why the encoding
          is `marshal` rather than JSON.
        - The two maps are independent tiers keyed by spell id: an executor
          payload exists only for payload-eligible spells, a structural
          payload for every owned spell that could be snapshotted, and
          neither tier reads the other. `upsert_structural_payload` reports
          whether the stored bytes changed so an unchanged world does not
          force a file rewrite; `transfer_spell_payload_to` moves executor
          bytes and DROPS the source's structural payload (the receiving
          Book captures its own on its next conjure).
        - Since generation 19 the envelope also carries `world_stamp`: the
          structural tier's world stamp (the sorted pool and borrowed ids,
          each with its spell's binding hash since generation 23 and with what
          its parameters mean since generation 28, and the
          posture) recorded by `set_world_stamp` when the executor payloads were
          last staged. The executor tier admits a full hit only when the live
          world carries the same stamp; "" (an empty store, or a bundle
          written without the field) never matches, so the rule fails closed.
        - Since generation 29 the file ends with a checksum: the SHA-256 digest
          (`CHECKSUM_SIZE` bytes) of everything before it. A load compares it
          before it decodes anything.
        - Integrity is regeneration-based: a corrupt or version-mismatched
          bundle is treated as a cold cache, not repaired. A bundle that is
          damaged inside, cut short or empty doesn't match its checksum, and
          counts as corrupt (0.2.8363, GitHub #484).
        - Persisted plans require the exact installed Melder release as well as
          the cache-format generation and Python interpreter tag. A missing or
          different release stamp makes the whole bundle cold before any spell
          payload is exposed. Release checking occurs only during cache loading;
          ordinary meld and payload lookups perform no additional version work.

    Threading / Concurrency:
        - Uses one instance `RLock` to serialize load, mutation, and emit work.
        - Does not rely on OS-level file locks as the primary coordination
          mechanism inside one process.
        - On Windows (`RETRY_REFUSED_RENAME`) a rename refused with
          PermissionError is retried under that lock, up to
          `REPLACE_ATTEMPTS` attempts with a short growing sleep (about
          100 ms in all), so this instance's other calls may wait that long.

    Lifecycle / Cleanup:
        - Owns the in-memory cache dictionary and logger wrapper.
        - Remembers whether a refused save was already logged
          (`_refused_save_logged`); cleanup deletes it with the other owned
          slots.
        - Does not automatically delete cache files during cleanup. The limit is
          kept by the saves, and the folders of older versions of Melder are
          deleted by `StorageFolders`.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Per-conduit on-disk payload cache (one .meldercache marshal bundle per
        frame_name/conduit_name, at most 100 in a folder); upsert/get/remove_spell_payload plus
        emit() to write.
        Melder-owned and guarded - the owning conduit gives you this behaviour, you do not
        construct or bind it. Distinct from the crystallizer's restore record.
    """

    # Version 15: the envelope gains a top-level `structural_payloads` map
    # (spell_id -> nested-marshal bytes of the structural snapshot rows:
    # phase 3-4 results, per-spell key, world stamp, replayability) beside
    # `spell_payloads` (2026-09-26, structural snapshot capture). Version-14
    # bundles carry no structural tier and cold-reset once.
    # Version 14: many_only and generalized manifests (version 4) carry no
    # override section and conjure no longer fits the Phase-9 override
    # targeting or site-graph sections; override melds compile one plan per key
    # set from the no-overrides rows (2026-09-26). Version-13 bundles hold
    # version-3 manifests that the family validators reject.
    # Version 13: each member of a collection parameter gets its own compiler
    # path, so many-existence dependencies below different members are built
    # once per member instead of once per collection (2026-09-26). Version-12
    # bundles carry plans that hand one such object to every member.
    # Version 12: a non-full-hit conjure rebuilds the whole bundle from its own
    # compile and drops ids that are no longer live (2026-09-26). Earlier
    # bundles can hold a consumer plan naming a provider spell id from an older
    # world, which fails hydration on the next full hit, so they cold-reset.
    # Version 11: a typed parameter with no registered provider compiles as an
    # UNRESOLVED_INPUT socket instead of failing conjure, and every executor
    # family routes constructor failures through the helper that raises
    # UnresolvedInputError (2026-09-26). Version-10 bundles carry executors
    # emitted with the old except blocks and must be rebuilt.
    # Version 10: creation executors hold a per-slot build guard instead of the
    # store lock across construction, and registration goes through the
    # self-locking store methods (deadlock fix, 2026-09-25). Version-9 bundles
    # carry executors emitted with the old locking and must be rebuilt.
    # Version 9: require the canonical Melder release in the cache envelope.
    # The separate generation also makes older readers reject these bundles
    # rather than ignoring the release field during a package downgrade.
    # Version 8: ordinary Python parameter defaults classify as PLAIN. Older
    # plans may inject providers despite those defaults, even when their bind
    # SHA still matches, so they must be rebuilt under the new precedence.
    # Version 7: phase-10 family selection is root-visible (the phase-8
    # existence analysis filters the shared pool walk down to the root's
    # occurrence graph) and shared-provider SpellContract payloads resolve by
    # distinct-payload aggregation with fail-fast on conflict. Version-6
    # bundles may carry family selections and payload routing contaminated by
    # unrelated spellbook members or canonical-edge luck.
    # Version 6: zero-provider required collection sockets now inject []
    # (owner policy 2026-07-06): the analyzer publishes empty-collection
    # dependency entries, solo declines collection-bearing models, and all
    # emitters render/assign [] for zero-key collection params. Version-5
    # bundles predate those occurrence rows and emitted bodies.
    # Version 5: the many_only-local row producers (override step rows,
    # no-overrides manifest rows, no-overrides signature rows) also emit
    # `collection_param_names`; version-4 bundles written before that fix
    # hold many_only manifests whose rows lack the field and fail the
    # stricter hydrate, so they must invalidate wholesale.
    # Version 4: step rows carry `collection_param_names` (phase-3 socket
    # truth propagated through phases 9-11) so emitters wrap one-member
    # collection sockets in a list; older payloads lack the field and their
    # emission semantics scalar-unwrapped single-member collections.
    # Version 3 stored spell payloads as nested-marshal BYTES per spell
    # (GC-untracked resident cache; see class contract). Version 2 carried
    # decoded manifest-package dicts; version 1 carried legacy executor
    # shapes. Older bundles are treated as cold cache and regenerated.
    # Version 16 retires executors emitted before the many registration
    # trim (2026-10-01): they still call the public `add_many_creations`
    # and stay correct, but pay the old keyword call per creation.
    # Version 17 retires site plans emitted before lazy `instance_results`
    # (2026-10-03): they still run correctly, but allocate and fill the
    # dict on every warm creation of a dict-mode root.
    # Version 18 retires bundles captured before address-key matching
    # (2026-10-03): their structural rows may hold an unresolved input
    # for a parameter the key matcher now resolves.
    # Version 19 retires bundles without the executor-tier world stamp
    # (2026-10-03): the executor full hit now requires the envelope's
    # `world_stamp` to equal the live world, so a bundle that cannot carry
    # one is cold rather than admitted as a stamp-less full hit.
    # Version 20 retires bundles captured before annotation-kind matching
    # (2026-10-04): their structural rows were resolved by the name matcher,
    # which read a string category named like a class as that class's
    # provider set; the kind matcher resolves such sockets differently.
    # Version 21 retires bundles written before the managed lease codegen
    # (0.2.8245, `Existence.managed_spell_quantity`): plans gained the leasing
    # and fresh managed sites, the doors the "managed" route rows and the
    # generalized manifest its route key. Rows of other spells did not change
    # and a release change already cold-starts every bundle (version 9); the
    # bump is the explicit retirement the owner asked for whenever codegen
    # changes (2026-10-16, landed with 0.2.8248).
    # Version 22 retires bundles written while a managed spell's settings were
    # part of its spell_id (0.2.8242-0.2.8253): the settings left the
    # fingerprint (0.2.8254, owner ruling 2026-10-17), so every managed spell
    # has a new spell_id and the ids those bundles were keyed by are gone. A
    # release change already cold-starts every bundle (version 9); the bump
    # records why, as the owner asked ("you gotta notch the version for the
    # cache because this is a bug").
    # Version 23 retires bundles keyed by the spell_id before it became the
    # SHA256 of the registered object's code alone (S1 of
    # EPIC-2026-10-18-spell_identity_is_the_code): the bind call left it and
    # became the binding manifest, whose hash the structural key (payload
    # format 2) and the world stamp now carry beside each spell_id (S2), so a
    # binding changed under one spell_id misses both tiers. Every spell_id
    # moved, and a release change already cold-starts every bundle (version 9);
    # the bump records why.
    # Version 24 retires bundles written by worlds that could hold a SpellIndex
    # whose versions are bound at different addresses
    # (STORY-2026-10-17-notch_moves_signature_by_incoming_key_only): every
    # version of an index is now bound the way its first version was, so a
    # notch never moves an index's address. A release change already
    # cold-starts every bundle (version 9); the bump is the owner's call
    # (2026-10-25: "notch the cache version and invalidate all the records").
    # Version 25 retires bundles written before the creation stores filed
    # objects by store key (STORY-2026-10-25-creations_store_slots_by_binding):
    # the emitted plans, doors, solo templates and specializer read and publish
    # a slot by `Spell.store_key` (`<spell_id>:<binding_hash>`) and a slotted
    # site without disposal methods publishes through `Creations.register_slot`.
    # A release change already cold-starts every bundle (version 9); the bump
    # is the owner's rule that a codegen change bumps the cache.
    # Version 26 retires bundles whose structural rows were resolved while a
    # class lookup reached a spell bound under a spellframe or a binding name
    # (EPIC-2026-11-07-spellframe_hides_the_concrete_class): a class
    # annotation, `list[Class]` and `SpellMap(spell=Class)` now reach only a
    # spell bound bare - no spellframe, the default binding - so a replayed
    # phase 3 row could hold a match the rule refuses. A release change already
    # cold-starts every bundle (version 9); the bump records why, as versions
    # 18 and 20 did for the earlier matching-rule changes (the owner's point
    # 11, chat 2026-11-07).
    # Version 27 retires bundles captured before HIDDEN_PROVIDER
    # (TASK-2026-11-07-spellframe_ambiguity_validation_check part (a), patch
    # hidden_provider_2026_11_07): their structural rows replay a valid verdict
    # for a consumer whose class lookup misses a class bound only under a
    # spellframe or a binding name, which Phase 4 now refuses, and their socket
    # rows lack the hidden-candidate fields (payload format 3). A release change
    # already cold-starts every bundle (version 9); the bump records why, as
    # versions 18, 20 and 26 did for the earlier matching-rule changes.
    # Version 28 retires bundles whose world stamp didn't know what a parameter
    # means (0.2.8361, GitHub #464). When a name in a constructor meant another
    # class at the next start, or a `SpellMap` named or handed over something
    # else, the plans from before were used, and gave the old object. The stamp
    # holds what every parameter asks for now, for both tiers, the structural
    # key no longer holds the types (payload format 4), and a row holds a
    # reference to every value of an `override`. A release change already
    # cold-starts every bundle (version 9); the bump records why.
    # Version 29 retires bundles without a checksum at their end (0.2.8363,
    # GitHub #484). A file that was damaged inside could still be decoded, and
    # then `conjure` or the first meld raised. A release change already
    # cold-starts every bundle (version 9); the bump records why.
    # Version 30 retires bundles compiled while a class annotation went by the
    # class's name alone (GitHub #408): their structural rows replay a provider
    # of another class of the same name. A release change already cold-starts
    # every bundle (version 9); the bump records why.
    CACHE_VERSION_HISTORY: ClassVar[Mapping[int, str]] = MappingProxyType({
        1: "legacy_executor_payloads",
        2: "decoded_manifest_package_payloads",
        3: "nested_marshal_spell_payload_bytes",
        4: "generalized_collection_param_names",
        5: "many_only_collection_param_names",
        6: "zero_provider_required_collections",
        7: "root_visible_family_selection",
        8: "ordinary_defaults_are_plain",
        9: "exact_melder_release_compatibility",
        10: "creation_slot_build_guards",
        11: "unresolved_input_sockets",
        12: "complete_bundle_restage",
        13: "collection_member_paths",
        14: "override_site_plan_lanes",
        15: "structural_snapshot_rows",
        16: "many_registration_per_key_methods",
        17: "lazy_instance_results",
        18: "annotation_address_matching",
        19: "executor_world_stamp",
        20: "annotation_kind_matching",
        21: "managed_spell_lease_codegen",
        22: "managed_settings_leave_spell_id",
        23: "binding_manifest_keys",
        24: "spell_index_keeps_its_binding",
        25: "creation_store_slots_by_binding",
        26: "class_lookup_bare_spells",
        27: "class_lookup_hidden_providers",
        28: "world_stamp_parameter_meanings",
        29: "checksum_at_the_end",
        30: "class_lookup_by_identity",
    })
    CURRENT_VERSION: ClassVar[int] = max(CACHE_VERSION_HISTORY)
    # The bytes that a SHA-256 digest takes at the end of the file.
    CHECKSUM_SIZE: ClassVar[int] = hashlib.sha256().digest_size

    # Structural payloads are value-addressed: marshal format 2 carries no
    # back-references, so equal values always give equal bytes (see
    # `upsert_structural_payload`). Executor payloads keep the default format.
    STRUCTURAL_MARSHAL_VERSION: ClassVar[int] = 2
    BUNDLE_SUFFIX: ClassVar[str] = ".meldercache"
    # Until 0.2.8353 nothing deleted a plan: a program that builds a world for
    # each customer had a folder that grew for ever. Checkpoints keep 100, too
    # (owner decision 2026-12-28, GitHub #509).
    MAX_SAVED_PLANS: ClassVar[int] = 100
    # Windows refuses a rename onto a file another handle holds open without
    # FILE_SHARE_DELETE - an on-access scanner or an indexer reading the bundle
    # just written - with PermissionError [WinError 5]; such a holder usually
    # lets go within milliseconds, so the save retries the rename there. POSIX
    # renames never refuse for sharing, so elsewhere a refusal (a read-only
    # folder) is final at once. Class-level so a test can set them.
    RETRY_REFUSED_RENAME: ClassVar[bool] = sys.platform == "win32"
    REPLACE_ATTEMPTS: ClassVar[int] = 5
    REPLACE_RETRY_DELAY_SECONDS: ClassVar[float] = 0.01

    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_lock",
        "_frame_name",
        "_conduit_name",
        "_cache_root_path",
        "_bundle_path",
        "_cache_data",
        "_refused_save_logged",
        "_logger",
        "_owns_logger",
    ]

    def __init__(
            self,
            *,
            frame_name: str,
            conduit_name: str,
            cache_root_path: Path,
            logger: Optional[Union[logging.Logger, Any]] = None,
    ) -> None:
        """
        Build one conduit-scoped cache utility.

        Args:
            frame_name:
                Owning Aether frame name.
            conduit_name:
                Root conduit name used for the conduit-local cache folder.
            cache_root_path:
                Absolute path of the folder that holds the plans of all worlds.
            logger:
                Optional explicit logger surface. When omitted, the hosted
                channel-logger path is used. A SafeLogger is borrowed: its
                owner ends it. Any other logger gets a wrapper of this
                utility's own.

        Contract:
            - Derives the bundle path as
              `<cache_root>/<frame_name>__<conduit_name>.meldercache` and LOADS the
              cache from disk during construction; a corrupt or version-
              mismatched bundle, or one of another pair of names, is treated as
              a cold cache, not an error. A character that a file name may not
              have stands there as `%` and its number, so any name has a file.
            - Starts with no refused save logged, so the first refused save of
              this bundle logs at WARNING.

        Returns:
            None.
        """
        super().__init__()
        self._id: str = IDBuilder.create_id()
        self._lock: threading.RLock = threading.RLock()
        self._frame_name: str = frame_name
        self._conduit_name: str = conduit_name
        self._cache_root_path: Path = cache_root_path
        self._bundle_path: Path = cache_root_path / "{0}__{1}{2}".format(
            self._as_file_name(frame_name), self._as_file_name(conduit_name), self.BUNDLE_SUFFIX,
        )
        # Set by the first refused save so later ones log at DEBUG: one WARNING
        # per bundle, however long a refusal (a read-only folder) lasts.
        self._refused_save_logged: bool = False
        # A SafeLogger comes from its owner - the Book hands in its own - and stays the owner's (GitHub #493).
        self._owns_logger: bool = not isinstance(logger, SafeLogger)
        if isinstance(logger, SafeLogger):
            self._logger = logger
        elif logger is not None:
            self._logger = InitHelpers.resolve_safe_logger(logger)
        else:
            self._logger = InitHelpers.resolve_channel_logger(
                self,
                groups=["cache", "lifecycle"],
                system_groups=["cache", "aether"],
                props={
                    "frame_name": frame_name,
                    "conduit_name": conduit_name,
                    "bundle_path": str(self._bundle_path),
                },
                channels="system",
            )
        self._cache_data: dict[str, Any] = self._build_empty_cache_data()
        self._load_or_initialize_from_disk()

    @staticmethod
    def _as_file_name(name: str) -> str:
        """
        Return a name in a form that every system takes in a file name.

        Contract:
            - Letters and digits of any alphabet, `-`, `_` and `.` stay. Everything
              else, `%` included, becomes `%` and its number in hexadecimal. So two
              names never get the same form, and no name leads out of the folder.

        Args:
            name: The name of a frame or a conduit.

        Returns:
            str: Its form in the file name.
        """
        return "".join(
            letter if letter.isalnum() or letter in "-_." else "%{0:02X}".format(ord(letter))
            for letter in name
        )

    @property
    def bundle_path(self) -> Path:
        """
        Return the absolute cache-file path owned by this utility.

        Returns:
            Path:
                Absolute cache bundle path.
        """
        return self._bundle_path

    @property
    def conduit_name(self) -> str:
        """
        Return the conduit name associated with this cache file.

        Returns:
            str:
                Conduit name for this cache.
        """
        return self._conduit_name

    @property
    def spell_payloads(self) -> Mapping[str, Any]:
        """
        Return a decoded snapshot of every cached spell payload.

        Contract:
            - O(n) decode per access: payloads are stored as nested-marshal
              bytes, so this property materializes a FRESH decoded dict each
              call. Intended for diagnostics/tests, not hot paths.
            - Mutating the snapshot never affects the stored cache.

        Returns:
            Mapping[str, Any]:
                Spell-id keyed decoded payload snapshot.
        """
        return MappingProxyType({
            spell_id: marshal.loads(payload_bytes)
            for spell_id, payload_bytes
            in self._cache_data["spell_payloads"].items()
        })

    @property
    def cached_spell_ids(self) -> KeysView[str]:
        """
        Return the live spell-id key view for this cache.

        Contract:
            - Returns the LIVE `dict.keys()` view, not a snapshot: it reflects
              later upserts/removes and must not be iterated while the cache is
              mutated on another thread.

        Returns:
            KeysView[str]:
                Live `dict.keys()` view over cached spell ids.
        """
        return self._cache_data["spell_payloads"].keys()

    @property
    def structural_payloads(self) -> Mapping[str, Any]:
        """
        Return a decoded snapshot of every cached structural payload.

        Contract:
            - O(n) decode per access, a FRESH decoded dict each call; for
              diagnostics and tests, not hot paths.
            - Mutating the snapshot never affects the stored cache.

        Returns:
            Mapping[str, Any]:
                Spell-id keyed decoded structural payload snapshot.
        """
        return MappingProxyType({
            spell_id: marshal.loads(payload_bytes)
            for spell_id, payload_bytes
            in self._cache_data["structural_payloads"].items()
        })

    @property
    def cached_structural_spell_ids(self) -> KeysView[str]:
        """
        Return the live spell-id key view of the structural tier.

        Contract:
            - The LIVE `dict.keys()` view over the structural payload map,
              with the same iteration caveat as `cached_spell_ids`.

        Returns:
            KeysView[str]:
                Live `dict.keys()` view over spell ids with a structural payload.
        """
        return self._cache_data["structural_payloads"].keys()

    @property
    def world_stamp(self) -> str:
        """
        Return the world stamp recorded when the executor payloads were last staged.

        Contract:
            - The structural tier's `StructuralSnapshot.world_stamp` digest of
              the world the bundle's executor payloads were compiled in, or ""
              for an empty store and for a loaded bundle written without the
              field. The executor tier compares it with the live world before
              admitting a full hit; "" never matches a live stamp.

        Returns:
            str:
                Hex digest, or "" when no staging has recorded one.
        """
        return self._cache_data["world_stamp"]

    def set_world_stamp(self, world_stamp: str) -> bool:
        """
        Record the world the executor payloads were just staged in.

        Contract:
            - Called by the conjure-end staging AFTER every live payload was
              re-staged, so the stamp on disk is never newer than the payloads
              it describes; it is the only writer of the field.
            - Reports whether the stored value CHANGED, so the caller can flag
              the conjure-end emit for a changed world even when no payload
              byte changed, and skip it for an unchanged one.
            - Serialized under the instance lock like every other mutation.

        Args:
            world_stamp:
                The live `StructuralSnapshot.world_stamp` digest.

        Returns:
            bool:
                True when the recorded stamp was replaced by a different value.
        """
        with self._lock:
            if self._cache_data["world_stamp"] == world_stamp:
                return False
            self._cache_data["world_stamp"] = world_stamp
            return True

    def cleanup(self) -> None:
        """
        Deterministically release owned runtime state.

        Contract:
            - Idempotent and double-checked under the lock; clears and deletes
              the in-memory cache and metadata slots, then cleans the logger
              LAST (best-effort) when this utility made it, lets go of it, and
              drops the lock. A borrowed logger goes on: until 0.2.8355 it was
              ended too, and the Book logged nothing more in its own teardown
              (GitHub #493).
            - Does NOT delete the cache file on disk; teardown is in-memory only.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._cache_data.clear()

            del self._cache_data
            del self._bundle_path
            del self._refused_save_logged
            del self._cache_root_path
            del self._conduit_name
            del self._frame_name
            del self._id

        if self._owns_logger:
            try:
                self._logger.cleanup()
            except Exception:
                pass
        del self._owns_logger
        del self._logger
        del self._lock

    def has_spell_payload(self, spell_id: str) -> bool:
        """
        Return whether one cached spell payload exists.

        Args:
            spell_id:
                Spell id to check.

        Returns:
            bool:
                True when the cache currently has a payload for `spell_id`.
        """
        return spell_id in self._cache_data["spell_payloads"]

    def get_spell_payload(self, spell_id: str) -> Optional[Any]:
        """
        Return one cached spell payload by spell id.

        Contract:
            - Returns a FRESH decode of the stored payload bytes per call;
              mutating the returned object never affects the stored cache.

        Args:
            spell_id:
                Spell id to resolve.

        Returns:
            Optional[Any]:
                Freshly decoded payload when present, otherwise `None`.
        """
        payload_bytes = self._cache_data["spell_payloads"].get(spell_id)
        if payload_bytes is None:
            return None
        return marshal.loads(payload_bytes)

    def upsert_spell_payload(self, spell_id: str, spell_payload: Any) -> None:
        """
        Add or replace one spell payload in memory.

        Contract:
            - Serializes the payload to nested-marshal bytes IMMEDIATELY, so
              the resident cache never holds decoded (GC-tracked) containers
              and later caller mutations of `spell_payload` are not captured.

        Args:
            spell_id:
                Spell id to add or replace.
            spell_payload:
                Marshal-safe decoded payload for this spell id.

        Returns:
            None.
        """
        payload_bytes = marshal.dumps(spell_payload)
        with self._lock:
            self._cache_data["spell_payloads"][spell_id] = payload_bytes

    def _store_serialized_payload(
            self,
            spell_id: str,
            payload_bytes: bytes,
    ) -> None:
        """
        Store one already-serialized payload without a decode round-trip.

        Contract:
            - Internal seam for payload transfer between cache utilities;
              the bytes MUST originate from another `CachingSystem` store.

        Args:
            spell_id:
                Spell id to add or replace.
            payload_bytes:
                Nested-marshal payload bytes from a sibling cache store.

        Returns:
            None.
        """
        with self._lock:
            self._cache_data["spell_payloads"][spell_id] = payload_bytes

    def remove_spell_payload(self, spell_id: str) -> bool:
        """
        Remove one spell payload from memory.

        Args:
            spell_id:
                Spell id to remove.

        Returns:
            bool:
                True when a payload existed and was removed, otherwise False.
        """
        with self._lock:
            spell_payloads = self._cache_data["spell_payloads"]
            if spell_id not in spell_payloads:
                return False
            spell_payloads.pop(spell_id)
            return True

    def has_structural_payload(self, spell_id: str) -> bool:
        """
        Return whether one structural payload exists for `spell_id`.

        Args:
            spell_id:
                Spell id to check.

        Returns:
            bool:
                True when the structural tier currently holds `spell_id`.
        """
        return spell_id in self._cache_data["structural_payloads"]

    def get_structural_payload(self, spell_id: str) -> Optional[Any]:
        """
        Return one structural payload by spell id.

        Contract:
            - A FRESH decode of the stored bytes per call; mutating the
              returned object never affects the stored cache.

        Args:
            spell_id:
                Spell id to resolve.

        Returns:
            Optional[Any]:
                Freshly decoded structural payload when present, otherwise `None`.
        """
        payload_bytes = self._cache_data["structural_payloads"].get(spell_id)
        if payload_bytes is None:
            return None
        return marshal.loads(payload_bytes)

    def upsert_structural_payload(self, spell_id: str, structural_payload: Any) -> bool:
        """
        Add or replace one structural payload in memory.

        Contract:
            - Serializes the payload to nested-marshal bytes IMMEDIATELY, like
              `upsert_spell_payload`, so the resident store never holds
              decoded containers.
            - Reports whether the stored bytes CHANGED: an identical payload
              for an id already stored is a no-op that returns False, which
              lets an unchanged world skip the conjure-end file rewrite.
            - Encodes with `STRUCTURAL_MARSHAL_VERSION` (2): that format has no
              back-references, so the bytes are a function of the VALUE alone.
              The default format flags objects by their live reference count,
              so equal payloads built from different object graphs (a cold
              pass vs a replay, or two processes) would differ byte-wise and
              defeat the change check.

        Args:
            spell_id:
                Spell id to add or replace.
            structural_payload:
                Marshal-safe decoded structural payload for this spell id.

        Returns:
            bool:
                True when the payload was added or its bytes replaced.
        """
        payload_bytes = marshal.dumps(structural_payload, CachingSystem.STRUCTURAL_MARSHAL_VERSION)
        with self._lock:
            structural_payloads = self._cache_data["structural_payloads"]
            if structural_payloads.get(spell_id) == payload_bytes:
                return False
            structural_payloads[spell_id] = payload_bytes
            return True

    def remove_structural_payload(self, spell_id: str) -> bool:
        """
        Remove one structural payload from memory.

        Args:
            spell_id:
                Spell id to remove.

        Returns:
            bool:
                True when a structural payload existed and was removed.
        """
        with self._lock:
            structural_payloads = self._cache_data["structural_payloads"]
            if spell_id not in structural_payloads:
                return False
            structural_payloads.pop(spell_id)
            return True

    def transfer_spell_payload_to(
            self,
            spell_id: str,
            target_caching_system: "CachingSystem",
    ) -> bool:
        """
        Move one cached spell payload into another cache utility.

        Purpose:
            Provide the ownership-transfer seam for cache payloads without
            forcing the caller to manually load, add, and remove across two
            cache utilities.

        Contract:
            - Favors no data loss over perfect atomicity.
            - Writes into the target in memory first.
            - Removes the source payload only after the target update succeeds.
            - Drops the source's STRUCTURAL payload for `spell_id` whether or
              not an executor payload existed: the rows describe the world
              the spell is leaving, and the receiving Book captures its own
              rows at its next conjure. Nothing structural is copied.

        Args:
            spell_id:
                Spell id to transfer.
            target_caching_system:
                Target cache utility for the transferred payload.

        Returns:
            bool:
                True when an executor payload existed and moved, otherwise False.
        """
        if target_caching_system is self:
            return False
        self.remove_structural_payload(spell_id)
        # Move the stored BYTES directly: no decode/re-encode round-trip and
        # no decoded containers created during the transfer.
        payload_bytes = self._cache_data["spell_payloads"].get(spell_id)
        if payload_bytes is None:
            return False
        target_caching_system._store_serialized_payload(
            spell_id, payload_bytes
        )
        self.remove_spell_payload(spell_id)
        return True

    def emit(self) -> bool:
        """
        Write the current in-memory cache dict to disk, best-effort.

        Purpose:
            Persist the bundle so a later conjure can skip compilation. The
            bundle is an accelerator - a missing or unreadable one only makes
            the cache cold - so a save the operating system refuses is
            reported, never raised: no meld, conjure or explicit save fails
            because a cache file could not be written.

        Contract:
            - Serializes under the instance lock and persists atomically: the
              envelope goes to this writer's temp file
              (`<bundle>.<pid>.<thread id>.tmp`), which is then
              renamed onto the bundle, so a crash or a refusal mid-write never
              leaves a torn bundle. Creates the folder if absent.
            - A save that adds a file keeps the folder at `MAX_SAVED_PLANS`:
              the plan that was saved longest ago goes.
            - On Windows a rename refused with PermissionError is retried
              (`RETRY_REFUSED_RENAME`, `REPLACE_ATTEMPTS`,
              `REPLACE_RETRY_DELAY_SECONDS`); a refusal that outlasts the
              retries, and any OSError of the folder, the temp write or the
              rename, makes the save refused.
            - A refused save removes its own temp file, leaves the bundle on
              disk as it was, keeps every staged payload in memory for the
              next save and logs the refusal: WARNING with the bundle path,
              the error and the remedies the first time for this bundle,
              DEBUG after.

        Threading / Concurrency:
            - Holds the instance lock for the whole save, retries included.

        Returns:
            bool:
                True when the bundle was written; False when the operating
                system refused the save.

        Raises:
            Exception:
                Any non-OSError exception of the serialization or the write
                propagates unchanged; none is expected.
        """
        with self._lock:
            return self._write_current_cache_to_disk_locked()

    def _build_empty_cache_data(self) -> dict[str, Any]:
        """
        Build the default in-memory cache dict for this conduit.

        Contract:
            Stamps a fresh empty store with the installed release, independent
            cache-format generation and current Python interpreter tag.

        Returns:
            dict[str, Any]:
                Empty spell-payload store with its compatibility metadata.
        """
        return {
            "version": self.CURRENT_VERSION,
            "melder_version": __version__,
            "python": sys.implementation.cache_tag,
            "frame_name": self._frame_name,
            "conduit_name": self._conduit_name,
            "spell_payloads": {},
            "structural_payloads": {},
            "world_stamp": "",
        }

    def _load_or_initialize_from_disk(self) -> None:
        """
        Load cache state from disk or initialize an empty cache dict.

        Contract:
            - Compares the checksum at the end of the file first, and decodes only
              what matches it.
            - A file that can't be read, doesn't match, or that
              `_normalize_loaded_cache_data` refuses gives one warning and an
              empty cache. It never raises for what is in the file.

        Returns:
            None.
        """
        bundle_path = self._bundle_path
        if not bundle_path.exists():
            self._cache_data = self._build_empty_cache_data()
            return

        try:
            raw_bytes = bundle_path.read_bytes()
            content = memoryview(raw_bytes)[:-self.CHECKSUM_SIZE]
            if hashlib.sha256(content).digest() != raw_bytes[-self.CHECKSUM_SIZE:]:
                raise ValueError("the file doesn't match its checksum, so it is damaged or incomplete")
            loaded_cache_data = marshal.loads(content)
            self._cache_data = self._normalize_loaded_cache_data(
                loaded_cache_data
            )
        except Exception as e:
            self._logger.warning(
                f"Failed to load cache bundle '{bundle_path}': {e}. Resetting to empty cache.",
                "_load_or_initialize_from_disk",
            )
            self._cache_data = self._build_empty_cache_data()

    def _normalize_loaded_cache_data(
            self,
            loaded_cache_data: Any,
    ) -> dict[str, Any]:
        """
        Validate and normalize one loaded cache dict.

        Contract:
            Accepts only the current format, exact installed Melder release,
            interpreter tag and pair of names. All worlds share one folder, so
            the frame's name counts, too (0.2.8354). Preserves the accepted release in the returned
            envelope so a later emit cannot drop or relabel it. The caller
            converts rejected or incomplete envelopes into a cold cache.
            `world_stamp` is optional on load ("" when absent, which never
            admits an executor full hit) but must be a str when present.

        Args:
            loaded_cache_data:
                Raw object loaded from disk.

        Returns:
            dict[str, Any]:
                Normalized cache dict.

        Raises:
            KeyError: A required envelope field is absent.
            ValueError: Format, release, interpreter, frame, conduit or payload
                metadata is incompatible with this cache utility.
            AttributeError: The persisted payload store is not a mapping.
        """
        if not isinstance(loaded_cache_data, dict):
            raise ValueError("Cache bundle is not a dict.")
        version = loaded_cache_data["version"]
        python_tag = loaded_cache_data["python"]
        conduit_name = loaded_cache_data["conduit_name"]
        spell_payloads = loaded_cache_data["spell_payloads"]

        if version != self.CURRENT_VERSION:
            raise ValueError(
                f"Unsupported cache version '{version}'."
            )
        melder_version = loaded_cache_data["melder_version"]
        if melder_version != __version__:
            raise ValueError(
                f"Cache Melder release {melder_version!r} does not match "
                f"the installed release {__version__!r}."
            )
        if python_tag != sys.implementation.cache_tag:
            raise ValueError(
                f"Cache python tag '{python_tag}' does not match runtime "
                f"'{sys.implementation.cache_tag}'."
            )
        if conduit_name != self._conduit_name:
            raise ValueError(
                "Cache conduit_name does not match the requested conduit."
            )
        if loaded_cache_data.get("frame_name", self._frame_name) != self._frame_name:
            raise ValueError(
                "Cache frame_name does not match the requested frame."
            )
        for spell_id, payload_bytes in spell_payloads.items():
            if not isinstance(payload_bytes, bytes):
                # Version-3 bundles store nested-marshal bytes per spell; a
                # decoded container here means a foreign/corrupt bundle, so
                # regenerate cold rather than adopting tracked payloads.
                raise ValueError(
                    f"Cache payload for '{spell_id}' is not nested-marshal "
                    "bytes."
                )
        # The structural tier is optional in the envelope (a current-format
        # bundle written without it is still a valid executor bundle) but,
        # when present, holds nested-marshal bytes per spell like the
        # executor tier.
        structural_payloads = loaded_cache_data.get("structural_payloads", {})
        for spell_id, payload_bytes in structural_payloads.items():
            if not isinstance(payload_bytes, bytes):
                raise ValueError(
                    f"Structural payload for '{spell_id}' is not nested-marshal "
                    "bytes."
                )
        # The executor-tier world stamp (generation 19) is optional on load so
        # a hand-written envelope still reads; an absent stamp is "", which
        # never admits a full hit, so the omission fails closed.
        world_stamp = loaded_cache_data.get("world_stamp", "")
        if not isinstance(world_stamp, str):
            raise ValueError(
                f"Cache world stamp {world_stamp!r} is not a string."
            )
        return {
            "version": version,
            "melder_version": melder_version,
            "python": python_tag,
            "frame_name": loaded_cache_data.get("frame_name", self._frame_name),
            "conduit_name": conduit_name,
            "spell_payloads": dict(spell_payloads),
            "structural_payloads": dict(structural_payloads),
            "world_stamp": world_stamp,
        }

    def _write_current_cache_to_disk_locked(self) -> bool:
        """
        Persist the current cache dict to disk.

        Contract:
            - Caller must already hold the instance lock.
            - Writes this writer's temp file and atomically replaces the final
              file with it (`_replace_bundle_locked`); only that rename changes
              the bundle on disk.
            - Persists the release stamped when this envelope was created or
              accepted; never assigns a new release to retained old payloads.
            - Ends the file with the checksum of the envelope.
            - Replaces `_cache_data` with the written envelope only after the
              rename. An OSError of the folder, the temp write or the rename
              removes the temp file this save started
              (`_discard_temp_bundle_locked`), logs the refusal
              (`_log_refused_save_locked`) and leaves `_cache_data`, with every
              staged payload, as it was.
            - Only a save that adds a file looks at the limit
              (`_delete_oldest_plans_locked`), after its rename.

        Returns:
            bool:
                True when the bundle was written; False when the operating
                system refused the save.
        """
        cache_data = {
            "version": self._cache_data["version"],
            "melder_version": self._cache_data["melder_version"],
            "python": self._cache_data.get(
                "python", sys.implementation.cache_tag
            ),
            "frame_name": self._cache_data.get("frame_name", self._frame_name),
            "conduit_name": self._cache_data["conduit_name"],
            "spell_payloads": self._cache_data["spell_payloads"],
            "structural_payloads": self._cache_data["structural_payloads"],
            "world_stamp": self._cache_data["world_stamp"],
        }
        serialized_cache_data = marshal.dumps(cache_data)
        serialized_cache_data += hashlib.sha256(serialized_cache_data).digest()
        temp_bundle_path = self._temp_bundle_path()
        # Set just before the temp write, so a refusal of the folder never
        # tries to remove a temp file this save did not start.
        temp_started = False
        adds_a_file = not self._bundle_path.exists()
        try:
            self._bundle_path.parent.mkdir(parents=True, exist_ok=True)
            temp_started = True
            temp_bundle_path.write_bytes(serialized_cache_data)
            self._replace_bundle_locked(temp_bundle_path)
        except OSError as error:
            if temp_started:
                self._discard_temp_bundle_locked(temp_bundle_path)
            self._log_refused_save_locked(error)
            return False
        self._cache_data = cache_data
        if adds_a_file:
            self._delete_oldest_plans_locked()
        return True

    def _delete_oldest_plans_locked(self) -> None:
        """
        Bring the folder back to `MAX_SAVED_PLANS` files.

        Contract:
            - Caller must already hold the instance lock.
            - The plan that was saved longest ago goes first, by the time of its
              file. The one that this instance has just saved never goes, also
              when the clock was set back.
            - The plan is saved already, so nothing here fails the save. Other
              processes save into the same folder and delete from it: a file or a
              folder that is gone meanwhile is no error. A folder that can't be
              listed, and a file that the system won't delete now, because somebody
              reads it, are left for the next save.
            - Counts only finished bundles.

        Returns:
            None.
        """
        plans: list[tuple[int, str]] = []
        try:
            with os.scandir(self._cache_root_path) as entries:
                others = [
                    entry for entry in entries
                    if entry.name.endswith(self.BUNDLE_SUFFIX) and entry.name != self._bundle_path.name
                ]
        except OSError as error:
            self._logger.debug(
                f"Could not list the build plans in '{self._cache_root_path}': {error}. The next save tries again.",
                "_delete_oldest_plans_locked",
            )
            return
        for entry in others:
            try:
                plans.append((entry.stat().st_mtime_ns, entry.path))
            except OSError:
                # Another process has deleted it, or is about to.
                continue
        for _, oldest in sorted(plans)[:max(0, len(plans) + 1 - self.MAX_SAVED_PLANS)]:
            try:
                os.unlink(oldest)
            except OSError as error:
                self._logger.debug(
                    f"Could not delete the old build plan '{oldest}': {error}. The next save tries again.",
                    "_delete_oldest_plans_locked",
                )

    def _temp_bundle_path(self) -> Path:
        """
        Return the temp file this writer saves through, beside the bundle.

        Contract:
            - `<bundle name>.<pid>.<thread id>.tmp` in the bundle's folder:
              unique per process and thread, so two processes saving one
              bundle (a frame and conduit name shared in one installed copy) never
              write into one temp file, and a refused save removes only its
              own.

        Returns:
            Path:
                This writer's temp-file path.
        """
        bundle_path = self._bundle_path
        return bundle_path.with_name(
            f"{bundle_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
        )

    def _replace_bundle_locked(self, temp_bundle_path: Path) -> None:
        """
        Rename this writer's temp file onto the bundle, retrying a sharing refusal on Windows.

        Purpose:
            Windows refuses a rename onto a file another handle holds open
            without FILE_SHARE_DELETE (an on-access scanner, an indexer, a
            reader in another process) with PermissionError [WinError 5], and
            that holder usually lets go within milliseconds.

        Contract:
            - Caller must already hold the instance lock.
            - Always attempts the rename once. While `RETRY_REFUSED_RENAME` is
              True (Windows), a PermissionError is retried up to
              `REPLACE_ATTEMPTS` attempts in all, sleeping
              `REPLACE_RETRY_DELAY_SECONDS` times the attempt number between
              them; while it is False (every other platform) the first refusal
              is final. `rename_when_free` does the work, for the checkpoints
              as well.
            - Any other OSError is final at once.

        Args:
            temp_bundle_path:
                This writer's temp file, already written.

        Returns:
            None.

        Raises:
            PermissionError:
                The rename was refused on its last attempt.
            OSError:
                Any other rename failure, on its first attempt.
        """
        rename_when_free(
            temp_bundle_path,
            self._bundle_path,
            attempts=self.REPLACE_ATTEMPTS if self.RETRY_REFUSED_RENAME else 1,
            delay_seconds=self.REPLACE_RETRY_DELAY_SECONDS,
        )

    def _discard_temp_bundle_locked(self, temp_bundle_path: Path) -> None:
        """
        Remove this writer's temp file after a refused save.

        Contract:
            - Caller must already hold the instance lock.
            - A temp file already gone is fine (`missing_ok=True`).
            - An OSError while removing it (on Windows the holder that refused
              the rename may hold the temp file too) is logged at WARNING with
              the leftover path and never raised: the file holds nothing the
              cache needs, and the next save writes a fresh one.

        Args:
            temp_bundle_path:
                This writer's temp file.

        Returns:
            None.
        """
        try:
            temp_bundle_path.unlink(missing_ok=True)
        except OSError as error:
            self._logger.warning(
                f"Could not remove the temp cache file '{temp_bundle_path}' after a refused save: "
                f"{error}. It holds nothing the cache needs and can be deleted.",
                "_discard_temp_bundle_locked",
            )

    def _log_refused_save_locked(self, error: OSError) -> None:
        """
        Log one refused save: WARNING the first time for this bundle, DEBUG after.

        Contract:
            - Caller must already hold the instance lock, which serializes
              `_refused_save_logged`.
            - The message names the bundle and the error, says that melds are
              not affected and that the cache stays in memory for the next
              save, and gives the remedies.

        Args:
            error:
                The OSError that refused the save.

        Returns:
            None.
        """
        message = (
            f"Could not save the creation-cache bundle '{self._bundle_path}': {error}. "
            "Melds are not affected and the cache stays in memory for the next save. "
            "To persist it, make the cache folder writable (on Windows, also exclude it from "
            "real-time scanning), or move it with MELDER_HOME. Or turn caching off for the frame with "
            "with_system_caching_enabled(False)."
        )
        if self._refused_save_logged:
            self._logger.debug(message, "emit")
            return
        self._refused_save_logged = True
        self._logger.warning(message + " Later refused saves of this bundle log at DEBUG.", "emit")
