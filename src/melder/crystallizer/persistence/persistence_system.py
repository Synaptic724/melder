

import threading
from typing import Dict, List, Optional

from melder.crystallizer.persistence.persistence_crystal import PersistenceCrystal
from melder.crystallizer.crystals.spell_crystal import SpellCrystal
from melder.crystallizer.persistence.persistence_profile import PersistenceProfile
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder


class PersistenceSystem(Cleanable):
    """
    The crystallizer's RECORD: profiles and the checkpoint ledger.

    Purpose:
        The boring ledger (V3 ledger law): profiles (live recording
        surfaces; guaranteed "default" + named, ONE active selection that
        emissions route to) sit PARALLEL to the checkpoint ledger (N
        PersistenceCrystal snapshots, each holding the whole world that its
        profile had recorded at that moment). The ledger owns
        IN-PROCESS truth only - disk and DB custody (cache files, formation
        files, the ExternalPersistenceManager seam) live in
        AssetManagementSystem, which reads feedstock from this record and
        feeds reloads back through its insert sink.

    Contract:
        - "default" always exists; it can be cleared but never deleted.
        - Exactly one profile is ACTIVE; `record(...)` (the sink entry the
          Crystallizer emit path calls) targets it; creating a profile
          activates it by default; deleting the active falls back to
          "default".
        - `create_checkpoint` seals the profile's whole record into a new
          PersistenceCrystal (detached plain data) and appends it to the
          ledger, so each checkpoint can be loaded alone (0.2.8356, GitHub
          #512). What hasn't changed since the checkpoint before is shared
          between the two, and not copied.
        - The record never executes a load or constructs a restore engine.
          It detaches a value-only checkpoint for the loader, and the chain
          of parts for one that an older version has saved. The loader's
          admission pipeline owns folded preflight and runtime replay.

    Threading:
        One instance RLock serializes registry mutation, active selection,
        and checkpoint sealing. Profiles serialize their own content ops.

    Lifecycle / Cleanup:
        Owned by exactly one `Crystallizer`. Borrowing subsystems are cleaned
        first by that root. This record then cleans every profile, followed by
        every ledger crystal, and deletes its lock last. It never cleans the
        asset or loader systems that borrowed it.

    Registration:
        MELDER KERNEL - guarded (internal manifest). The record ledger
        `Crystallizer` constructs and owns; users talk to `Crystallizer` facades only
        and never hold or bind this object. access=internal.

    Subsystem Context:
        THE RECORD - one of the three same-rank children `Crystallizer` owns
        (`PersistenceSystem` the record, `AssetManagementSystem` the bytes-at-rest,
        `CrystalLoaderSystem` the unfold). It owns the named profiles plus the checkpoint
        ledger and is the insert sink; `AssetManagementSystem` reads its feedstock and
        feeds cache/remote reloads back through that sink. EDGE LAW: the record calls
        nobody and constructs no engines - borrowers clean before it.

    System Context:
        Crystallizer layer of the boot order (Aether|AetherUtilitySystem -> Crystallizer
        -> MutationResearch -> Nexus -> AethericFrame -> Spellbook -> Conduit|Ward).
        Passive and in-process only: structural units PUSH twins into the Crystallizer
        emit path, which routes to `record(...)` on the active profile; a crystallizer-off
        world stays byte-identical (the R-A covenant). It holds plain values only
        (callables appear as presence flags), so the ledger can be cached and restored
        without live references.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The crystallizer's RECORD: profiles and the checkpoint ledger. Melder
        kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    DEFAULT_PROFILE_NAME: str = "default"

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_profiles_by_name",
        "_active_profile_name",
        "_checkpoint_crystals_by_id",
        "_max_persistence_crystals",
    ]

    def __init__(self) -> None:
        """
        Initialize the subsystem with the guaranteed default profile.

        Contract:
            - The default profile exists immediately and is the initial
              active profile; the emit path may record without setup.
            - The checkpoint ledger starts empty. Disk custody (the
              crystallizer cache) is AssetManagementSystem's, not the
              record's (S1-S3 decomposition).

        Returns:
            None.

        Threading:
            Construction is single-threaded; the instance lock guards all
            later registry, selection, and sealing operations.

        Lifecycle / Cleanup:
            The default profile and all future ledger crystals are owned by
            this system. The cache and external mesh are not constructed here.
        """
        super().__init__()
        self._lock: threading.RLock = threading.RLock()
        self._profiles_by_name: Dict[str, PersistenceProfile] = {
            PersistenceSystem.DEFAULT_PROFILE_NAME: PersistenceProfile(
                PersistenceSystem.DEFAULT_PROFILE_NAME
            ),
        }
        self._active_profile_name: str = PersistenceSystem.DEFAULT_PROFILE_NAME
        self._checkpoint_crystals_by_id: Dict[str, PersistenceCrystal] = {}
        # Retention cap for the checkpoint ledger; Crystallizer.activate()
        # overrides this from CrystallizerConfiguration.max_persistence_crystals.
        # The asset system reads it live (max_persistence_crystals property)
        # so cache-file retention follows the same cap.
        self._max_persistence_crystals: int = 100

    def cleanup(self) -> None:
        """
        Clean profiles, then ledger crystals (lock last).

        Contract:
            - Idempotent and terminal; later record reads and writes reject.
            - Cleans all profile-owned twins before cleaning sealed ledger
              crystals, then deletes registry fields and the lock.
            - Does not touch cache files, formation files, remote storage, or
              either subsystem that borrowed this record.

        Threading:
            Serialized by the record lock. Borrowers must already be quiescent
            under the root's cleanup order.

        Lifecycle / Cleanup:
            Called by `Crystallizer.cleanup()` after loader and asset teardown.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            for profile in self._profiles_by_name.values():
                if not profile.cleaned:
                    profile.cleanup()
            self._profiles_by_name.clear()
            for crystal in self._checkpoint_crystals_by_id.values():
                if not crystal.cleaned:
                    crystal.cleanup()
            self._checkpoint_crystals_by_id.clear()
        del self._profiles_by_name
        del self._active_profile_name
        del self._checkpoint_crystals_by_id
        del self._max_persistence_crystals
        del self._lock

    @property
    def default_profile(self) -> PersistenceProfile:
        """
        Return the guaranteed default profile.

        Returns:
            PersistenceProfile:
                The "default" profile (never absent while live).

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._profiles_by_name[PersistenceSystem.DEFAULT_PROFILE_NAME]

    @property
    def active_profile(self) -> PersistenceProfile:
        """
        Return the currently active profile (the emission target).

        Returns:
            PersistenceProfile:
                The profile all `record(...)` calls currently route to.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._profiles_by_name[self._active_profile_name]

    @property
    def active_profile_name(self) -> str:
        """
        Return the name of the currently active profile.

        Returns:
            str:
                Active profile name ("default" unless switched).

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._active_profile_name

    def set_active_profile(self, profile_name: str) -> PersistenceProfile:
        """
        Switch the active emission target to one existing profile.

        Args:
            profile_name:
                Name of an existing profile to activate.

        Returns:
            PersistenceProfile:
                The newly active profile.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        with self._lock:
            profile = self._require_profile(profile_name)
            self._active_profile_name = profile_name
            return profile

    def record(self, twin: Cleanable, profile_name: Optional[str] = None) -> None:
        """
        Record one emitted twin into a profile (the active profile by default).

        Args:
            twin:
                One twin from the persistence crystal family (SpellCrystal is
                the L3 spell node).
            profile_name:
                Target profile; None routes to the active profile. A named
                target lets a profile-scoped seal record its own policy twin
                into that profile instead of leaking it into the active one
                (BUG-158).

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If `profile_name` names no existing profile.
            TypeError:
                If the twin type is unsupported (raised by the profile).
        """
        self.check_cleaned()
        with self._lock:
            profile = (
                self._require_profile(profile_name)
                if profile_name is not None
                else self._profiles_by_name[self._active_profile_name]
            )
        profile.record(twin)

    def record_spell_crystal(self, crystal: SpellCrystal, active: bool) -> None:
        """
        Record one custody crystal into the ACTIVE profile's locations.

        Args:
            crystal:
                The custody crystal to record.
            active:
                Active or inactive location.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.record_spell_crystal(crystal, active=active)

    def record_spell_activity(self, custody_key: str, active: bool) -> None:
        """
        Mirror one runtime park/promote flip into the ACTIVE profile.

        Args:
            custody_key:
                The flipped crystal's record key (the spell id, or
                "<spell_id>@<frame>" under per-frame ids, 0.2.8214).
            active:
                True = promoted; False = parked.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.record_spell_activity(custody_key, active=active)

    def remove_spell_crystal(self, custody_key: str) -> None:
        """
        Evict one spell's custody from the ACTIVE profile.

        Args:
            custody_key:
                The removed crystal's record key (the spell id, or
                "<spell_id>@<frame>" under per-frame ids, 0.2.8214).

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_spell_crystal(custody_key)

    def remove_conduit_crystal(self, conduit_id: str) -> None:
        """Retire one conduit twin from the active profile through its record owner.

        Contract:
            The profile owns the removal; no Book or runtime object is touched.
        Args:
            conduit_id: Record-local identity of the retired scope.
        Returns:
            None.
        Raises:
            RuntimeError: The subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_conduit_crystal(conduit_id)

    def remove_spellbook_subtree(self, spellbook_id: str) -> None:
        """
        Evict one spellbook's record subtree from the ACTIVE profile.

        Args:
            spellbook_id:
                The dead spellbook's identity.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_spellbook_subtree(spellbook_id)

    def remove_cluster_crystal(self, cluster_id: str) -> None:
        """
        Evict one deleted cluster's twin from the ACTIVE profile.

        Args:
            cluster_id:
                The deleted cluster's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_cluster_crystal(cluster_id)

    def remove_contract_crystal(self, contract_id: str) -> None:
        """
        Evict one severed contract's twin from the ACTIVE profile.

        Args:
            contract_id:
                The severed contract's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_contract_crystal(contract_id)

    def remove_spell_index_crystal(self, index_id: str) -> None:
        """
        Evict one destroyed index's twin from the ACTIVE profile.

        Args:
            index_id:
                The destroyed index's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_spell_index_crystal(index_id)

    def remove_frame_crystal(self, frame_name: str) -> None:
        """
        Evict one dead frame's twin (+ leftover book subtrees) from the
        ACTIVE profile.

        Args:
            frame_name:
                The dead frame's canonical name.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.remove_frame_crystal(frame_name)

    def record_nexus_state(self, state: RecordedUnitState) -> None:
        """
        Flip the ACTIVE profile's recorded Nexus lifecycle switch.

        Args:
            state:
                The new recorded state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.record_nexus_state(state)

    def record_mutation_research_state(self, state: RecordedUnitState) -> None:
        """
        Flip the ACTIVE profile's recorded MutationResearch switch.

        Args:
            state:
                The new recorded state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        self.active_profile.record_mutation_research_state(state)

    def get_spell_crystal(
            self,
            spell_id: str,
            frame_name: Optional[str] = None,
    ) -> SpellCrystal:
        """
        Return the ACTIVE profile's custody crystal for one spell.

        Args:
            spell_id:
                The spell's SHA256 identity, or a full custody key.
            frame_name:
                Optional frame whose copy is wanted (see
                `PersistenceProfile.get_spell_crystal`, 0.2.8214).

        Returns:
            SpellCrystal:
                The currently recorded crystal.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If the active profile records no crystal that answers.
        """
        self.check_cleaned()
        return self.active_profile.get_spell_crystal(spell_id, frame_name=frame_name)

    def describe_mutation_research_record(self) -> Optional[Dict[str, object]]:
        """
        Return the ACTIVE profile's recorded MutationResearch twin payload.

        Returns:
            Optional[Dict[str, object]]:
                The recorded twin's `describe()` payload, or None when the
                active profile has never recorded the MR twin.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        return self.active_profile.describe_mutation_research_record()

    def describe_spell_crystals(self) -> Dict[str, Dict[str, object]]:
        """
        Return the ACTIVE profile's custody surface as detached payloads.

        Purpose:
            The impact-engine read seam (S3): active-profile passthrough
            to `PersistenceProfile.describe_spell_crystals`.

        Returns:
            Dict[str, Dict[str, object]]:
                custody key (the spell id, or "<spell_id>@<frame>" under
                per-frame ids) -> crystal describe() payload + "custody_state".

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        return self.active_profile.describe_spell_crystals()

    def capture_index_graft(self, index_id: str) -> Dict[str, object]:
        """
        Capture one index's graft record from the ACTIVE profile.

        Args:
            index_id:
                The recorded index identity.

        Returns:
            Dict[str, object]: The versioned graft record (see
            PersistenceProfile.capture_index_graft).

        Raises:
            RuntimeError: If the subsystem has been cleaned.
            KeyError: If no index twin is recorded under `index_id`.
        """
        self.check_cleaned()
        return self.active_profile.capture_index_graft(index_id)

    def get_profile(self, profile_name: str) -> PersistenceProfile:
        """
        Return one profile by name.

        Args:
            profile_name:
                Name of an existing profile.

        Returns:
            PersistenceProfile:
                The named profile.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        with self._lock:
            return self._require_profile(profile_name)

    def create_profile(
            self,
            profile_name: str,
            activate: bool = True,
    ) -> PersistenceProfile:
        """
        Create one new, empty named profile and (by default) activate it.

        Args:
            profile_name:
                New profile name; must not collide with an existing profile.
            activate:
                When True (default), the new profile becomes the active
                emission target immediately.

        Returns:
            PersistenceProfile:
                The newly created profile.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            ValueError:
                If `profile_name` is empty or already exists.
        """
        self.check_cleaned()
        if not profile_name:
            raise ValueError("create_profile requires a non-empty profile_name.")
        with self._lock:
            if profile_name in self._profiles_by_name:
                raise ValueError(
                    "Persistence profile {0!r} already exists; profile names "
                    "are unique. Use get_profile, set_active_profile, or "
                    "clear_profile instead.".format(profile_name)
                )
            profile = PersistenceProfile(profile_name)
            self._profiles_by_name[profile_name] = profile
            if activate:
                self._active_profile_name = profile_name
            return profile

    def clear_profile(self, profile_name: str) -> None:
        """
        Reset one profile's recorded content to empty.

        Purpose:
            The generalized clear_bootstrap. Also resets the profile's
            counters (its next checkpoint is number 1, and holds only what was
            recorded since); ledger crystals already sealed from it remain in
            the ledger untouched.

        Args:
            profile_name:
                Name of an existing profile to clear.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        with self._lock:
            self._require_profile(profile_name).clear()

    def delete_profile(self, profile_name: str) -> None:
        """
        Delete one NAMED profile ("default" is never deletable).

        Contract:
            - Deleting the active profile falls the selection back to
              "default".
            - Ledger crystals sealed from the deleted profile remain in the
              ledger (history survives its source).

        Args:
            profile_name:
                Name of the named profile to delete.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            ValueError:
                If asked to delete the default profile.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        if profile_name == PersistenceSystem.DEFAULT_PROFILE_NAME:
            raise ValueError(
                "The default profile is the guaranteed slot and cannot be "
                "deleted; use clear_profile('default') to reset it."
            )
        with self._lock:
            profile = self._profiles_by_name.pop(profile_name, None)
            if profile is None:
                raise KeyError(
                    "No persistence profile named {0!r}. Known profiles: "
                    "{1}.".format(
                        profile_name, sorted(self._profiles_by_name.keys())
                    )
                )
            if self._active_profile_name == profile_name:
                self._active_profile_name = (
                    PersistenceSystem.DEFAULT_PROFILE_NAME
                )
            profile.cleanup()

    def list_profile_names(self) -> List[str]:
        """
        Return the names of all live profiles.

        Returns:
            List[str]:
                Sorted, detached profile-name list.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return sorted(self._profiles_by_name.keys())

    # NOTE (S3 decomposition): the cache lanes (flush_checkpoint_to_cache,
    # reload_checkpoint_from_cache, list_cached_checkpoint_ids,
    # reload_profile_from_cache) moved to AssetManagementSystem - the record
    # now exposes FEEDSTOCK (items_for_writing) and the INSERT SINK
    # (insert_cached_items) and never touches disk itself.

    def items_for_writing(
            self,
            checkpoint_id: Optional[str] = None,
    ) -> List[Dict[str, object]]:
        """
        Return cached-item forms for one or every ledger crystal, with the shared payloads in them.

        Purpose:
            Flush feedstock for the asset system: each payload already
            carries `checkpoint_id` and `profile_name`, so the shipping
            side needs exactly one pull per flush (cache write AND remote
            upload reuse the same payloads).

        Contract:
            - Copies no payload, so it holds the record's lock only for a moment,
              however big the worlds are (0.2.8356, GitHub #512). Until 0.2.8355
              this was `cached_item_forms`, and copied them.
            - Only for code that turns the items into text. Whoever hands one to
              user code copies it first (`PersistenceCrystal.to_item_for_writing`).

        Args:
            checkpoint_id:
                One ledger ULID, or None for EVERY ledger crystal.

        Returns:
            List[Dict[str, object]]:
                One item for each checkpoint, in the ledger's order.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If `checkpoint_id` names no ledger crystal.
        """
        self.check_cleaned()
        with self._lock:
            if checkpoint_id is not None:
                targets = [self._require_checkpoint(checkpoint_id)]
            else:
                targets = list(self._checkpoint_crystals_by_id.values())
            return [crystal.to_item_for_writing() for crystal in targets]

    @property
    def max_persistence_crystals(self) -> int:
        """
        Return the live checkpoint-retention cap.

        Purpose:
            The asset system reads this per flush so cache-file FIFO
            retention follows the SAME cap as the ledger (owner ruling:
            without a DB emitter the cache follows the checkpoint limit;
            durability beyond it is the user's DB opt-in - "its on them").

        Returns:
            int: The current retention cap.

        Raises:
            RuntimeError: If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._max_persistence_crystals

    def capture_formation_record(
            self,
            formation_name: str,
            conduit_id: Optional[str] = None,
            frame_name: Optional[str] = None,
            profile_name: Optional[str] = None,
            description: str = "",
    ) -> Dict[str, object]:
        """
        Capture one user-named formation RECORD (owner feature; record
        side of the old save_formation - storage moved to the assets).

        Purpose:
            "If they like a conduit formation... just reload that
            conduit": capture the LIVE slice (conduit scope includes its
            spellbook; frame scope includes the frame subtree) from the
            targeted profile and assemble the storable record. The asset
            system persists it (`AssetManagementSystem.store_formation`).

        Args:
            formation_name:
                The user's name for this formation (filesystem-safe).
            conduit_id:
                Conduit-scope anchor (exactly one scope required).
            frame_name:
                Frame-scope anchor.
            profile_name:
                Profile to capture from; None means the active profile.
            description:
                Optional user note stored on the formation record.

        Returns:
            Dict[str, object]: The assembled formation record.

        Raises:
            RuntimeError: If the subsystem has been cleaned.
            ValueError: If the scope arguments are wrong.
            KeyError: If the profile or the anchor twin does not exist.
        """
        self.check_cleaned()
        with self._lock:
            resolved_name = (
                profile_name
                if profile_name is not None
                else self._active_profile_name
            )
            if resolved_name not in self._profiles_by_name:
                raise KeyError(
                    "No profile named {0!r}.".format(resolved_name)
                )
            payloads = self._profiles_by_name[
                resolved_name
            ].capture_formation_slice(
                conduit_id=conduit_id, frame_name=frame_name
            )
        # Record versioning (owner ruling 2026-07-12): every durable
        # artifact carries the schema stamp; readers gate on the major.
        from melder.crystallizer.persistence.record_version import (
            RecordVersion,
        )

        from melder.crystallizer.persistence.save_manifest import SaveManifest

        return SaveManifest.stamp(RecordVersion.stamp({
            "formation_name": formation_name,
            "profile_name": resolved_name,
            "scope": (
                {"conduit_id": conduit_id}
                if conduit_id is not None
                else {"frame_name": frame_name}
            ),
            "created_at": IDBuilder.create_id(),
            "description": description,
            "payloads": payloads,
        }))

    # NOTE (S3 decomposition): load_formation_record and list_formations
    # moved to AssetManagementSystem (formation FILES are bytes at rest);
    # the engine leg below consumes a record the asset system loaded.

    # NOTE (S4 decomposition): restore_formation_record (the formation
    # engine leg, incl. the canonical-kind-order synthetic window minting)
    # moved to LoadAdmission.plan_formation_load (formerly BootMediator;
    # renamed 2026-07-11) + CrystalLoaderSystem.
    # The ledger captures formation records; it never replays them.

    def cached_item_form(self, checkpoint_id: str) -> Dict[str, object]:
        """
        Return one ledger crystal's cached-item form, as a copy.

        Purpose:
            Whoever looks into a checkpoint, such as the preflight analysis,
            gets an item of its own. This verb hands it out without exposing
            the ledger or the payloads that checkpoints share.

        Args:
            checkpoint_id:
                One ledger ULID.

        Returns:
            Dict[str, object]:
                The crystal's to_cached_item payload (detached).

        Raises:
            RuntimeError: If the subsystem has been cleaned.
            KeyError: If `checkpoint_id` names no ledger crystal.
        """
        self.check_cleaned()
        with self._lock:
            return self._require_checkpoint(checkpoint_id).to_cached_item()

    def insert_cached_items(
            self,
            cached_items: List[Dict[str, object]],
    ) -> Dict[str, object]:
        """
        Insert cached-item payloads into the ledger (insert-if-absent).

        Purpose:
            The generic import sink: downloads from the external manager
            (or any cached-item source) land here with the same reload
            semantics as the cache lanes.

        Contract:
            - Insert-if-absent per item; re-running is idempotent.
            - Retention dropout does NOT run here (importing history must
              not evict newer crystals).

        Args:
            cached_items:
                JSON-safe to_cached_item payloads, any order.

        Returns:
            Dict[str, object]:
                {"inserted": [ids], "skipped_existing": [ids]}.

        Raises:
            RuntimeError: If the subsystem has been cleaned.
            KeyError/ValueError: If an item violates the crystal codec.
        """
        self.check_cleaned()
        inserted: List[str] = []
        skipped_existing: List[str] = []
        with self._lock:
            for cached_item in cached_items:
                checkpoint_id = str(cached_item["checkpoint_id"])
                if checkpoint_id in self._checkpoint_crystals_by_id:
                    skipped_existing.append(checkpoint_id)
                    continue
                crystal = PersistenceCrystal.from_cached_item(cached_item)
                self._checkpoint_crystals_by_id[crystal.id] = crystal
                inserted.append(crystal.id)
        return {"inserted": inserted, "skipped_existing": skipped_existing}

    def set_checkpoint_retention(self, max_crystals: int) -> None:
        """
        Install the checkpoint-ledger retention cap.

        Purpose:
            Configuration hand-off point: Crystallizer.activate() pushes
            the frozen `max_persistence_crystals` knob down here so the
            ledger enforces it at every seal.

        Args:
            max_crystals:
                Positive maximum ledger size.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            ValueError:
                If `max_crystals` is a bool, not an int, or not positive.
        """
        self.check_cleaned()
        if (
                isinstance(max_crystals, bool)
                or not isinstance(max_crystals, int)
                or max_crystals <= 0
        ):
            raise ValueError(
                "set_checkpoint_retention requires a positive int "
                "(got {0!r}).".format(max_crystals)
            )
        with self._lock:
            self._max_persistence_crystals = max_crystals

    def create_checkpoint(
            self,
            profile_name: Optional[str] = None,
            description: Optional[str] = None,
    ) -> str:
        """
        Seal one profile's whole record into a new PersistenceCrystal.

        Purpose:
            The checkpoint mechanic: capture everything that the profile holds
            now (detached plain data), mint the time-ordered ULID identity,
            append the crystal to the ledger, and count it.

        Contract:
            - Whole: each checkpoint holds the whole world, so a load needs no
              other one, whatever happens to those before it (0.2.8356, GitHub
              #512). Until 0.2.8355, each held only what had changed since the
              one before.
            - What hasn't changed since the checkpoint before is shared, and not
              copied (`PersistenceProfile.capture_whole`).
            - When nothing has changed, it seals all the same: a second
              checkpoint of the same world.

        Args:
            profile_name:
                Profile to checkpoint; None means the active profile.
            description:
                Optional caller note stored on the crystal.

        Returns:
            str:
                The new checkpoint's ULID id.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If `profile_name` names no existing profile.
        """
        self.check_cleaned()
        with self._lock:
            resolved_name = (
                profile_name
                if profile_name is not None
                else self._active_profile_name
            )
            profile = self._require_profile(resolved_name)
            world = profile.capture_whole()
            crystal = PersistenceCrystal(
                checkpoint_id=IDBuilder.create_id(),
                profile_name=resolved_name,
                checkpoint_number=profile.checkpoint_count + 1,
                description=description,
                captured_payloads=world,
            )
            self._checkpoint_crystals_by_id[crystal.id] = crystal
            profile.count_checkpoint()
            # FIFO dropout: dict insertion order IS creation order (exact
            # even when several crystals mint within one millisecond, where
            # ULID randomness is not lexicographically ordered); the ledger
            # stays a rolling most-recent window.
            while (
                    len(self._checkpoint_crystals_by_id)
                    > self._max_persistence_crystals
            ):
                oldest_id = next(iter(self._checkpoint_crystals_by_id))
                oldest = self._checkpoint_crystals_by_id.pop(oldest_id)
                if not oldest.cleaned:
                    oldest.cleanup()
            return crystal.id

    def describe_checkpoint(self, checkpoint_id: str) -> Dict[str, object]:
        """
        Return one ledger crystal's detached metadata summary.

        Args:
            checkpoint_id:
                ULID identity returned by `create_checkpoint`.

        Returns:
            Dict[str, object]:
                Checkpoint metadata (time, checkpoint number, whether it holds
                the whole world, capture counts, custody status). A part that an
                older version has saved also names its line and its window.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        self.check_cleaned()
        with self._lock:
            return self._require_checkpoint(checkpoint_id).describe()

    def describe(self) -> Dict[str, object]:
        """
        Return the whole record's one-shot operational summary.

        Returns:
            Dict[str, object]:
                Active profile name, all profile names, per-profile twin
                counts (each profile's describe), and ledger size. Disk
                truth (cached checkpoint count) is the asset system's;
                the Crystallizer facade enriches its record description
                with it so the facade payload stays complete.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return {
                "active_profile_name": self._active_profile_name,
                "profile_names": sorted(self._profiles_by_name.keys()),
                "profiles": {
                    name: profile.describe()
                    for name, profile in self._profiles_by_name.items()
                },
                "ledger_checkpoint_count": len(
                    self._checkpoint_crystals_by_id
                ),
            }

    def checkpoint_replay_data(self, checkpoint_id: str) -> Dict[str, object]:
        """
        Return one ledger checkpoint's detached replay inputs.

        Args:
            checkpoint_id:
                ULID identity returned by `create_checkpoint`.

        Returns:
            Dict[str, object]:
                {"journal": the units in replay order, "payloads": captured
                final states by kind and key} - fully detached.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        self.check_cleaned()
        with self._lock:
            return self._require_checkpoint(checkpoint_id).replay_data()

    def list_checkpoint_ids(self) -> List[str]:
        """
        Return all ledger checkpoint ids in creation order.

        Contract:
            - Insertion order IS creation order (exact even for crystals
              minted within one millisecond, where ULID randomness is not
              lexicographically ordered); ULIDs remain time-sortable across
              millisecond boundaries.

        Returns:
            List[str]:
                Creation-ordered, detached checkpoint-id list.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return list(self._checkpoint_crystals_by_id.keys())

    # NOTE (S4 decomposition): load_checkpoint's engine seat moved to
    # CrystalLoaderSystem (crystal_loader_system/) - the ledger now hands
    # out the DETACHED chain below and never constructs engines.

    def detach_profile_chain(self, checkpoint_id: str) -> Dict[str, object]:
        """
        Assemble what a load of one checkpoint needs, detached (loader feedstock).

        Purpose:
            A whole checkpoint is enough by itself (0.2.8356, GitHub #512). For a
            part that an older version has saved, resolve its chain - every part
            of the same profile and the same line of saves up to and including
            the target, in creation order. Either is fully DETACHED under the
            subsystem lock so the loader's engine can run OUTSIDE it (replay
            re-enters the emit path, which must be free to record the rebuilt
            world).

        Contract:
            - What another run or another program saved under the same profile
              stays out (0.2.8354, GitHub #510). Until 0.2.8353, only the
              numbers counted, which every run begins at 1, so a load mixed
              several worlds.
            - Parts of Melder 0.2.8353 and older carry no line. Those of a
              profile count as one, as they did then. Whole checkpoints carry
              none either, and are never part of a chain.

        Args:
            checkpoint_id:
                ULID identity of the target checkpoint.

        Returns:
            Dict[str, object]:
                {"profile_name": str, "checkpoint_ids": [ULIDs in
                creation order], "chain": [detached replay_data windows],
                "manifests": [each one's manifest, or None]}. One of each for
                a whole checkpoint.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        self.check_cleaned()
        with self._lock:
            target = self._require_checkpoint(checkpoint_id)
            profile_name = target.profile_name
            chain_crystals = [target] if target.whole else [
                crystal
                for crystal in self._line_of(target)
                if crystal.checkpoint_number <= target.checkpoint_number
            ]
            return {
                "profile_name": profile_name,
                "checkpoint_ids": [
                    crystal.id for crystal in chain_crystals
                ],
                "chain": [
                    crystal.replay_data() for crystal in chain_crystals
                ],
                # What made each one (#625), for the load's check.
                "manifests": [
                    crystal.manifest for crystal in chain_crystals
                ],
            }

    def verify_checkpoint_chain(
            self,
            profile_name: Optional[str] = None,
    ) -> Dict[str, object]:
        """
        Report whether the profile's newest checkpoint can be loaded (read-only).

        Purpose:
            Name the newest checkpoint, and say whether the ledger holds
            everything that a load of it needs. A whole checkpoint needs nothing
            else (0.2.8356, GitHub #512). For the parts that an older version
            has saved, this is the chain-integrity verb: before anyone folds a
            chain (the restore engine trusts its shape), answer whether the
            retained ledger run is contiguous - in checkpoint numbers AND in
            journal windows - how much prefix history retention dropped, and
            whether the run can still be folded back to the true world
            (restorable).

        Contract:
            - Read-only: never mutates the ledger or any profile.
            - Names the newest checkpoint in `last_checkpoint_id`. When that one is
              whole, the verdict is "intact", and the counts are about it alone.
            - When it's a part, looks at the line that it belongs to. What other
              runs have saved under the same profile neither helps nor breaks it
              (0.2.8354, GitHub #510).
            - Verdicts on a line: "intact" (contiguous from checkpoint 1 with the
              baseline retained), "truncated_prefix" (contiguous run whose
              head was dropped by retention), "broken" (number gap, duplicate
              number, or non-contiguous windows). A profile without any
              checkpoint in the ledger reports "empty".
            - Restorability (BUG-159): only an "intact" chain is `restorable`.
              Once retention drops the prefix, the evicted baseline may have
              carried live state that no surviving incremental supersedes, and
              this read-only verb cannot prove otherwise from structure alone;
              folding a truncated/broken/empty chain is NOT guaranteed to
              reconstruct the true world, so `restorable` is False. Callers
              must gate any fold on `restorable`, never on structural
              contiguity alone.
            - Empty seal windows (first == last + 1) are legal markers and
              never break the verdict; they are listed for visibility.

        Args:
            profile_name:
                Profile to audit; None means the active profile.

        Returns:
            Dict[str, object]:
                {"profile_name", "ledger_count", "first_checkpoint_number",
                 "last_checkpoint_number", "last_checkpoint_id",
                 "dropped_prefix_count", "breaks": [evidence rows],
                 "empty_windows": [ids], "restorable": bool, "verdict"} -
                fully detached. The counts and numbers are those of the line, or
                of the one whole checkpoint.

        Raises:
            RuntimeError:
                If the subsystem has been cleaned.
            KeyError:
                If `profile_name` names no existing profile.
        """
        self.check_cleaned()
        with self._lock:
            resolved_name = (
                profile_name
                if profile_name is not None
                else self._active_profile_name
            )
            self._require_profile(resolved_name)
            run = self._newest_line(resolved_name)
            report: Dict[str, object] = {
                "profile_name": resolved_name,
                "ledger_count": len(run),
                "first_checkpoint_number": run[0].checkpoint_number if run else None,
                "last_checkpoint_number": run[-1].checkpoint_number if run else None,
                "last_checkpoint_id": run[-1].id if run else None,
                "dropped_prefix_count": 0,
                "breaks": [],
                "empty_windows": [],
                "restorable": False,
                "verdict": "empty",
            }
            if run and run[-1].whole:
                report["restorable"] = True
                report["verdict"] = "intact"
            elif run:
                report.update(PersistenceSystem._judge_line(run))
            return report

    @staticmethod
    def _judge_line(run: List[PersistenceCrystal]) -> Dict[str, object]:
        """
        Judge whether the retained parts of one line can still be folded into their world.

        Contract:
            - Looks at numbers and windows only, never at payloads.
            - Fails closed: only a line that is complete from its first part on is
              restorable.

        Args:
            run:
                The parts of one line that the ledger holds, in the order of their
                numbers. At least one.

        Returns:
            Dict[str, object]:
                {"dropped_prefix_count", "breaks", "empty_windows",
                 "restorable", "verdict"}, for the report of
                `verify_checkpoint_chain`.
        """
        breaks: List[Dict[str, object]] = []
        empty_windows: List[str] = []
        previous: Optional[PersistenceCrystal] = None
        for crystal in run:
            first_sequence, last_sequence = crystal.sequence_range
            if first_sequence == last_sequence + 1:
                empty_windows.append(crystal.id)
            elif first_sequence > last_sequence + 1:
                breaks.append({
                    "checkpoint_id": crystal.id,
                    "kind": "inverted_window",
                    "detail": "sequence_range {0} is not a legal "
                              "window".format(list(crystal.sequence_range)),
                })
            if previous is not None:
                breaks.extend(PersistenceSystem._breaks_between(previous, crystal))
            previous = crystal
        dropped_prefix = run[0].checkpoint_number - 1
        # Until 0.2.8353, a fully dropped-out profile restarted numbering at
        # 1 while the journal sequence kept climbing: in such a record, the
        # first retained window's start position betrays the lost prefix
        # even when the numbers look pristine.
        prefix_history_lost = (
            dropped_prefix > 0 or run[0].sequence_range[0] > 1
        )
        if breaks:
            verdict = "broken"
        elif prefix_history_lost:
            verdict = "truncated_prefix"
        else:
            verdict = "intact"
        return {
            "dropped_prefix_count": dropped_prefix,
            "breaks": breaks,
            "empty_windows": empty_windows,
            # BUG-159 (Critical): a fold only reconstructs the true world when
            # the whole baseline chain survives. A truncated_prefix run is
            # structurally contiguous, but its dropped baseline may have held
            # live state no surviving incremental re-captures - and this verb
            # sees only structure, never payloads, so it cannot prove the loss
            # away. Fail closed: certify restorable ONLY for a fully intact
            # chain; retention truncation, breaks, and emptiness are all
            # unrestorable.
            "restorable": verdict == "intact",
            "verdict": verdict,
        }

    @staticmethod
    def _breaks_between(
            previous: PersistenceCrystal,
            crystal: PersistenceCrystal,
    ) -> List[Dict[str, object]]:
        """
        Name what is wrong between two parts that follow each other in one line.

        Args:
            previous:
                The part before.
            crystal:
                The part after it.

        Returns:
            List[Dict[str, object]]:
                Evidence rows ({"checkpoint_id", "kind", "detail"}) for a repeated
                number, a gap between the numbers, and a window that doesn't begin
                where the one before ended. Empty when the two fit.
        """
        breaks: List[Dict[str, object]] = []
        if crystal.checkpoint_number == previous.checkpoint_number:
            breaks.append({
                "checkpoint_id": crystal.id,
                "kind": "duplicate_checkpoint_number",
                "detail": "number {0} already held by {1}".format(
                    crystal.checkpoint_number, previous.id
                ),
            })
        elif crystal.checkpoint_number != previous.checkpoint_number + 1:
            breaks.append({
                "checkpoint_id": crystal.id,
                "kind": "checkpoint_number_gap",
                "detail": "number jumps {0} -> {1}".format(
                    previous.checkpoint_number,
                    crystal.checkpoint_number,
                ),
            })
        if crystal.sequence_range[0] != previous.sequence_range[1] + 1:
            breaks.append({
                "checkpoint_id": crystal.id,
                "kind": "window_discontinuity",
                "detail": "window starts at {0}; previous "
                          "window ended at {1}".format(
                              crystal.sequence_range[0],
                              previous.sequence_range[1],
                          ),
            })
        return breaks

    def _newest_line(self, profile_name: str) -> List[PersistenceCrystal]:
        """
        Return what the ledger holds of the profile's newest checkpoint and those that it needs.

        Contract:
            - Caller holds `self._lock`.
            - A whole checkpoint alone (0.2.8356, GitHub #512), or for a part, its
              line.
            - The newest is the one that was made last, by the time that it
              carries, and then by its number. The order in which checkpoints came
              into memory says nothing: a restart reads older ones from a database
              after the newer ones from the folder (GitHub #511).

        Args:
            profile_name:
                Profile whose newest line is wanted.

        Returns:
            List[PersistenceCrystal]:
                In the order of their numbers, so the newest checkpoint is the last
                one. Empty when the profile has none.
        """
        retained = [
            crystal
            for crystal in self._checkpoint_crystals_by_id.values()
            if not crystal.cleaned and crystal.profile_name == profile_name
        ]
        if not retained:
            return []
        newest = max(retained, key=lambda crystal: (crystal.created_at, crystal.checkpoint_number))
        return [newest] if newest.whole else self._line_of(newest)

    def _line_of(self, part: PersistenceCrystal) -> List[PersistenceCrystal]:
        """
        Return the retained parts of one part's line of saves.

        Contract:
            - Caller holds `self._lock`.
            - A whole checkpoint never belongs to a line. It carries no `line_id`,
              and neither do the parts of Melder 0.2.8353 and older, so the two have
              to be told apart (0.2.8356, GitHub #512).

        Args:
            part:
                A checkpoint that an older version has saved.

        Returns:
            List[PersistenceCrystal]:
                All parts of the same profile and line, itself among them, in the
                order of their numbers.
        """
        line = [
            crystal
            for crystal in self._checkpoint_crystals_by_id.values()
            if not crystal.cleaned
            and not crystal.whole
            and crystal.profile_name == part.profile_name
            and crystal.line_id == part.line_id
        ]
        line.sort(key=lambda crystal: crystal.checkpoint_number)
        return line

    def _require_profile(self, profile_name: str) -> PersistenceProfile:
        """
        Return one profile or raise the standard self-correcting KeyError.

        Contract:
            - Caller holds `self._lock`.

        Args:
            profile_name:
                Profile name to resolve.

        Returns:
            PersistenceProfile:
                The resolved profile.

        Raises:
            KeyError:
                If no profile exists under `profile_name`.
        """
        profile = self._profiles_by_name.get(profile_name)
        if profile is None:
            raise KeyError(
                "No persistence profile named {0!r}. Known profiles: "
                "{1}.".format(
                    profile_name, sorted(self._profiles_by_name.keys())
                )
            )
        return profile

    def _require_checkpoint(self, checkpoint_id: str) -> PersistenceCrystal:
        """
        Return one ledger crystal or raise the self-correcting KeyError.

        Contract:
            - Caller holds `self._lock`.

        Args:
            checkpoint_id:
                Checkpoint id to resolve.

        Returns:
            PersistenceCrystal:
                The resolved ledger crystal.

        Raises:
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        crystal = self._checkpoint_crystals_by_id.get(checkpoint_id)
        if crystal is None:
            raise KeyError(
                "No checkpoint with id {0!r}. Known checkpoint ids: "
                "{1}.".format(
                    checkpoint_id, sorted(self._checkpoint_crystals_by_id.keys())
                )
            )
        return crystal
