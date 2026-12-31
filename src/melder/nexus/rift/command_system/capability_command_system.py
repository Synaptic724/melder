from typing import TYPE_CHECKING, Optional, Tuple, Union

from melder.nexus.rift.command_system.command_system import CommandSystem

if TYPE_CHECKING:
    from melder.mutation_research.mutation_research import MutationResearch


class CapabilityCommandSystem(CommandSystem):
    """
    Internal

    Capability-room command surface.

    Purpose:
        Own the broad manual-runtime command surface for
        `CapabilityRiftSpace`.

    Contract:
        - Inherits shared command infrastructure plus truly shared public
          helpers from `CommandSystem`.
        - Owns topology mutation, cluster, direct `meld(...)`, and reuse-only
          `meld_existing_spell(...)` command methods explicitly.
        - Represents the broad manual-runtime posture between static and later
          slimmer codegen command surfaces.
        - Its research reads answer only for versions that a linked world
          holds (#428): see `CommandSystem`.

    Registration:
        MELDER KERNEL - guarded. Built by `CapabilityRiftSpace` through the
        room's command-system factory seam.

    Subsystem Context:
        The broad manual posture of the command family. It owns the commands
        that deliberately do not exist on the static surface: conduit
        discovery, link and contract topology helpers, topology mutation, and
        both direct `meld(...)` and reuse-only `meld_existing_spell(...)`.

    System Context:
        Owning `meld(...)` is the line that separates this posture from static,
        because direct meld CONSTRUCTS. Static keeps only the reuse form, which
        observes an instance that already exists; capability adds the form that
        brings one into being, and with it the responsibility for lifetime and
        existence semantics.
        Topology mutation is the second half of the same widening: this room can
        link, unlink, and rewire relationships that other conduits are actively
        resolving through. Lower Melder frame truth still adjudicates - a
        capability room cannot mutate topology on an automatic-mode frame, and
        the frame's refusal is final regardless of what the room advertises.
        It carries the twenty-one research READS but none of the preview,
        synthesis, or group-organization verbs, because those take or produce
        code and belong to the codegen posture.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Capability-room command surface. Melder kernel machinery: read it to
        understand the runtime, do not drive it directly.
    """

    _CAPABILITY_COMMAND_METHOD_NAMES: Tuple[str, ...] = (
        "get_conduit_cloud",
        "get_conduit_by_id",
        "get_conduit_by_name",
        "list_conduit_ids",
        "list_conduit_names",
        "count_conduits",
        "has_conduit_id",
        "has_conduit_name",
        "find_conduit_id_by_name",
        "get_links",
        "create_lesser_conduit",
        "create_cluster",
        "delete_cluster",
        "join_cluster",
        "leave_cluster",
        "list_clusters",
        "link",
        "sever_link",
        "get_lesser_conduit",
        "get_initiated_conduit",
        "get_provider_conduit",
        "get_initiated_conduits",
        "get_provider_conduits",
        "get_contracted_conduits",
        "get_spell_in_contracts",
        "get_spells_in_contract_by_conduit",
        "get_spells_in_contract_by_conduit_name",
        "meld",
        "meld_existing_spell",
        # Research reads (capability rooms carry the reads ONLY)
        "research_walk",
        "research_history",
        "research_heads",
        "research_residency",
        "research_diff",
        "research_campaign_view",
        "research_recent",
        "research_source",
        "research_impact",
        "research_module_graph",
        "research_source_drift",
        "research_module",
        "research_part",
        "research_parts",
        "research_part_diff",
        "research_group_view",
        "research_group_diff",
        "research_group_impact",
        "research_group_footprint",
        "research_group_drift",
        "research_group_history",
    )

    def get_links(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[object, ...]:
        """
        Return the current peer links for one conduit.

        Args:
            conduit_id:
                Conduit id whose peer links should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[object, ...]: Linked conduit objects.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_links",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return tuple(conduit.get_links())

    def get_conduit_cloud(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the live conduit cloud for one hosted frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit-cloud object for the resolved frame.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_conduit_cloud",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._assert_raw_runtime_object_access_allowed("get_conduit_cloud")
            self._assert_frame_command_enabled(resolved_frame_name)
            frame = self._aether._get_existing_frame(resolved_frame_name)
            return frame._conduit_cloud

    def get_conduit_by_id(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one live conduit object by id, including lesser-conduit fallback.

        Args:
            conduit_id:
                Conduit id to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit object.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_conduit_by_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            return self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )

    def get_conduit_by_name(
            self,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one ACL-authorized root or lesser conduit by its published name.

        Contract:
            Resolves the published identity through the existing ID access gates.
            New IDs require explicit projection refresh; same-ID named reuse reads
            current metadata. Returns a borrowed reference without extending lifetime.

        Args:
            conduit_name:
                Conduit name to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit object.

        Raises:
            ValueError: Name/identity is unavailable, changed or denied by command ACLs.
            RuntimeError: The selected scope was cleaned during the borrowed lookup.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_conduit_by_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            return self._get_conduit_by_name_locked(
                conduit_name,
                frame_name=resolved_frame_name,
            )

    def list_conduit_ids(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Return the command-enabled published conduit ids for one frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[str, ...]: Published command-enabled conduit ids.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_conduit_ids",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return tuple(record.conduit_id for record in conduit_records)

    def list_conduit_names(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Return the command-enabled published conduit names for one frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[str, ...]: Published command-enabled conduit names.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_conduit_names",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return tuple(
                record.payload.conduit_name
                for record in conduit_records
                if record.payload.conduit_name is not None
            )

    def count_conduits(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> int:
        """
        Return the number of command-enabled published conduits for one frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            int: Number of published command-enabled conduits.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="count_conduits",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return len(conduit_records)

    def has_conduit_id(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> bool:
        """
        Return whether one published command-enabled conduit id exists.

        Args:
            conduit_id:
                Conduit id to check.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            bool: True when the conduit id is published and command-enabled.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="has_conduit_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return any(record.conduit_id == conduit_id for record in conduit_records)

    def has_conduit_name(
            self,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> bool:
        """
        Return whether one published command-enabled conduit name exists.

        Args:
            conduit_name:
                Conduit name to check.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            bool: True when the conduit name is published and command-enabled.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="has_conduit_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return any(
                record.payload.conduit_name == conduit_name
                for record in conduit_records
            )

    def find_conduit_id_by_name(
            self,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Optional[str]:
        """
        Return the published command-enabled conduit id for one conduit name.

        Args:
            conduit_name:
                Conduit name to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Optional[str]: Matching conduit id, or None when missing.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="find_conduit_id_by_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._assert_frame_command_enabled(resolved_frame_name)
            try:
                conduit_id = self._get_required_published_conduit_id_by_name(
                    conduit_name,
                    frame_name=resolved_frame_name,
                )
            except ValueError as exc:
                if "was not found" in str(exc):
                    return None
                raise
            compiled_access_surface = self._get_required_compiled_access_surface(
                resolved_frame_name
            )
            if compiled_access_surface.allows_command_conduit(conduit_id):
                return conduit_id
            return None

    def create_lesser_conduit(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
            name: Optional[str] = None,
    ) -> object:
        """
        Create one lesser conduit beneath an existing conduit.

        Purpose:
            Provide the capability-room manual runtime seam for lesser-conduit
            creation without forcing callers to fetch a conduit first and then
            call into it directly.

        Contract:
            Preserves parent ACL admission and ordinary lesser capabilities.
            Publication does not refresh projections inside this admitted command;
            explicitly refresh afterward to authorize a newly allocated ID.

        Args:
            conduit_id:
                Conduit id that should own the new lesser conduit.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.
            name:
                Optional exact creation-only scope name, unique across active named
                roots and lessers in this frame. Cleanup retires it before reuse.

        Returns:
            object: Newly created lesser conduit object.

        Raises:
            ValueError: Parent access is denied or the supplied name is empty/taken.
            TypeError: A supplied name is not a string.
            RuntimeError: Parent lifecycle no longer permits creation.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="create_lesser_conduit",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.create_lesser_conduit(name=name)

    def create_cluster(
            self,
            conduit_id: str,
            cluster_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> None:
        """
        Create one cluster through an existing conduit.

        Args:
            conduit_id:
                Conduit id that should issue the cluster creation request.
            cluster_name:
                Cluster name to create.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="create_cluster",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            conduit_cloud = self._aether.get_conduit_cloud(resolved_frame_name)
            conduit_cloud.create_cluster(cluster_name)

    def delete_cluster(
            self,
            conduit_id: str,
            cluster_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> None:
        """
        Delete one cluster through an existing conduit.

        Args:
            conduit_id:
                Conduit id that should issue the cluster deletion request.
            cluster_name:
                Cluster name to delete.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="delete_cluster",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            conduit_cloud = self._aether.get_conduit_cloud(resolved_frame_name)
            conduit_cloud.delete_cluster(cluster_name)

    def join_cluster(
            self,
            conduit_id: str,
            cluster_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> None:
        """
        Join one conduit to one cluster through the capability command surface.

        Args:
            conduit_id:
                Conduit id that should join the cluster.
            cluster_name:
                Cluster name to join.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="join_cluster",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            conduit_cloud = self._aether.get_conduit_cloud(resolved_frame_name)
            conduit_cloud.add_conduit_to_cluster(conduit, cluster_name)

    def leave_cluster(
            self,
            conduit_id: str,
            cluster_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> None:
        """
        Remove one conduit from one cluster through the capability command surface.

        Args:
            conduit_id:
                Conduit id that should leave the cluster.
            cluster_name:
                Cluster name to leave.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="leave_cluster",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            conduit_cloud = self._aether.get_conduit_cloud(resolved_frame_name)
            conduit_cloud.remove_conduit_from_cluster(conduit, cluster_name)

    def list_clusters(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Return the cluster names visible from one conduit.

        Args:
            conduit_id:
                Conduit id whose cluster membership view should be queried.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[str, ...]: Cluster names visible from the conduit.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_clusters",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            conduit_cloud = self._aether.get_conduit_cloud(resolved_frame_name)
            return tuple(conduit_cloud.get_clusters_for_conduit(conduit_id))

    def link(
            self,
            source_conduit_id: str,
            target_conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> bool:
        """
        Link two conduits through the capability command surface.

        Args:
            source_conduit_id:
                Conduit id that should initiate the link.
            target_conduit_id:
                Target conduit id.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            bool: True when the link succeeds.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="link",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            source_conduit = self._get_conduit_by_id_locked(
                source_conduit_id,
                frame_name=resolved_frame_name,
            )
            target_conduit = self._get_conduit_by_id_locked(
                target_conduit_id,
                frame_name=resolved_frame_name,
            )
            return source_conduit.link(target_conduit)

    def get_lesser_conduit(
            self,
            parent_conduit_id: str,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one lesser conduit linked beneath a parent conduit.

        Args:
            parent_conduit_id:
                Parent conduit id that owns the lesser lineage.
            conduit_id:
                Lesser conduit id to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Matching lesser conduit object, or None when missing.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_lesser_conduit",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                parent_conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_lesser_conduit(conduit_id)

    def get_initiated_conduit(
            self,
            conduit_id: str,
            peer_conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one outbound linked conduit from a source conduit.

        Args:
            conduit_id:
                Source conduit id whose outbound link set should be queried.
            peer_conduit_id:
                Peer conduit id to resolve from the source conduit's initiated
                links.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Matching outbound linked conduit object.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_initiated_conduit",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_initiated_conduit(peer_conduit_id)

    def get_provider_conduit(
            self,
            conduit_id: str,
            peer_conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one inbound provider conduit for a source conduit.

        Args:
            conduit_id:
                Source conduit id whose inbound provider link set should be
                queried.
            peer_conduit_id:
                Peer conduit id to resolve from the source conduit's provider
                links.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Matching inbound provider conduit object.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_provider_conduit",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_provider_conduit(peer_conduit_id)

    def get_initiated_conduits(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[object, ...]:
        """
        Return the outbound linked conduits for one conduit.

        Args:
            conduit_id:
                Source conduit id whose outbound links should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[object, ...]: Outbound linked conduit objects.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_initiated_conduits",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return tuple(conduit.get_initiated_conduits())

    def get_provider_conduits(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[object, ...]:
        """
        Return the inbound provider conduits for one conduit.

        Args:
            conduit_id:
                Source conduit id whose inbound provider links should be
                returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[object, ...]: Inbound provider conduit objects.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_provider_conduits",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return tuple(conduit.get_provider_conduits())

    def get_contracted_conduits(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the contracted peer conduits for one conduit.

        Args:
            conduit_id:
                Source conduit id whose contracted peers should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime contracted conduit collection.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_contracted_conduits",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_contracted_conduits()

    def get_spell_in_contracts(
            self,
            conduit_id: str,
            spell_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one contracted spell lookup result from a conduit.

        Args:
            conduit_id:
                Source conduit id whose contract view should be queried.
            spell_id:
                Current spell id to resolve inside the conduit's contract set.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime spell-in-contract lookup result.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spell_in_contracts",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_spell_in_contracts(spell_id)

    def get_spells_in_contract_by_conduit(
            self,
            conduit_id: str,
            peer_conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return contracted spell data keyed by peer conduit id.

        Args:
            conduit_id:
                Source conduit id whose contract table should be queried.
            peer_conduit_id:
                Peer conduit id whose contract spell data should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime contract spell payload for the peer conduit.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spells_in_contract_by_conduit",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_spells_in_contract_by_conduit(peer_conduit_id)

    def get_spells_in_contract_by_conduit_name(
            self,
            conduit_id: str,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return contracted spell data keyed by peer conduit name.

        Args:
            conduit_id:
                Source conduit id whose contract table should be queried.
            conduit_name:
                Peer conduit name whose contract spell data should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime contract spell payload for the peer name.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spells_in_contract_by_conduit_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_spells_in_contract_by_conduit_name(conduit_name)

    def sever_link(
            self,
            source_conduit_id: str,
            target_conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> bool:
        """
        Sever one conduit link through the capability command surface.

        Args:
            source_conduit_id:
                Conduit id that owns the link to sever.
            target_conduit_id:
                Target conduit id.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            bool: True when the link is removed.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="sever_link",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            source_conduit = self._get_conduit_by_id_locked(
                source_conduit_id,
                frame_name=resolved_frame_name,
            )
            target_conduit = self._get_conduit_by_id_locked(
                target_conduit_id,
                frame_name=resolved_frame_name,
            )
            return source_conduit.sever_link(target_conduit)

    def meld(
            self,
            conduit_id: str,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[object] = None,
            spellframe: Optional[object] = None,
            binding_name: Optional[str] = None,
            frame_name: Optional[str] = None,
            override: Optional[Union[dict, list, tuple]] = None,
    ) -> object:
        """
        Resolve and activate one spell through a command-selected conduit.

        Args:
            conduit_id:
                Conduit id that should perform the meld.
            spell_name:
                Optional logical spell name key.
            spell:
                Optional spell id string or spell object.
            spellframe:
                Optional spellframe / protocol / frame key.
            binding_name:
                Optional binding name for resolution.
            frame_name:
                Optional hosted frame name. When omitted, the room default
                frame is used.
            override:
                Optional per-call override payload forwarded to the conduit.

        Returns:
            object: Activated runtime object returned by the conduit meld path.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="meld",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            if isinstance(spell, str):
                return conduit.meld(
                    spell_id=spell,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    override=override,
                )
            if spell is not None:
                return conduit.meld(
                    spell,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    override=override,
                )
            return conduit.meld(
                spell_name,
                spellframe=spellframe,
                binding_name=binding_name,
                override=override,
            )

    def meld_existing_spell(
            self,
            conduit_id: str,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[object] = None,
            spellframe: Optional[object] = None,
            binding_name: Optional[str] = None,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one already-live spell runtime object through a selected conduit.

        Args:
            conduit_id:
                Conduit id that should perform the reuse-only resolution.
            spell_name:
                Optional logical spell name key.
            spell:
                Optional spell id string or spell object.
            spellframe:
                Optional spellframe / protocol / frame key.
            binding_name:
                Optional binding name for resolution.
            frame_name:
                Optional hosted frame name. When omitted, the room default
                frame is used.

        Returns:
            object: Already-live runtime object returned by the conduit.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="meld_existing_spell",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.meld_existing_spell(
                spell_name=spell_name,
                spell=spell,
                spellframe=spellframe,
                binding_name=binding_name,
            )

    # ------------------------------------------------------------------
    # Research surface (MutationResearch) - READ ONLY in this room
    # ------------------------------------------------------------------

    def _require_live_mutation_research(self) -> MutationResearch:
        """
        Return the Aether-hosted MutationResearch root, when it is live.

        Contract:
            - Non-constructing peek (the command path never births MR).
            - Teach-grade refusal when research is absent or inactive.

        Returns:
            MutationResearch: The live, activated root.

        Raises:
            RuntimeError: If the root does not exist, is cleaned, or is
                not activated.
        """
        research = self._aether._mutation_research
        if research is None or research.cleaned or not research.activated:
            raise RuntimeError(
                "MutationResearch is not active in this world; activate the "
                "root (configuration + activate) before using research "
                "commands."
            )
        return research

    def research_walk(self, lane: str = "default") -> object:
        """
        Return one research lane's line of versions (read-only).

        Only versions that a linked world holds are listed (#428).

        Args:
            lane: Lane name or id; the default lane when omitted.

        Returns:
            object: Ordered node payloads (detached).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_walk",
                frame_name=None,
        ), self._lock:
            return self._room_research_walk(self._require_live_mutation_research(), lane)

    def research_history(self, spell_id: str) -> object:
        """
        Return everything the research record knows about one identity.

        Only a version that a linked world holds is answered, and others are left out (#428).

        Args:
            spell_id: Binding-signature SHA256 to report on.

        Returns:
            object: History payload (detached).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_history",
                frame_name=None,
        ), self._lock:
            return self._room_research_history(self._require_live_mutation_research(), spell_id)

    def research_heads(self) -> object:
        """
        Return the tip identity of every open research lane.

        Contract:
            - Each tip is the newest version recorded on its lane that a linked
              world holds (#428) - the last such one registered there - and
              not the version the spell's SpellIndex has active. After a notch
              back to an older version, the tip still names the newer one;
              `research_residency(spell_id)` says which version is active
              (GitHub #339).
            - Open lanes only; a lane with none that is held, an empty one
              included, maps to None.

        Returns:
            object: lane name -> tip spell id mapping (detached).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_heads",
                frame_name=None,
        ), self._lock:
            return self._room_research_heads(self._require_live_mutation_research())

    def research_residency(self, spell_id: str) -> object:
        """
        Return the query-time residency join for one identity.

        Where the version lives is read from the linked worlds that hold it (#428).

        Args:
            spell_id: Binding-signature SHA256 to locate.

        Returns:
            object: Residency payload (detached).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_residency",
                frame_name=None,
        ), self._lock:
            return self._room_research_residency(self._require_live_mutation_research(), spell_id)

    def research_diff(
            self,
            left_spell_id: str,
            right_spell_id: str,
            *,
            strategy: str = "structural",
    ) -> object:
        """
        Return a derived diff between two research identities (read-only).

        Both versions must be held by a linked world (#428).

        Args:
            left_spell_id: Left version identity.
            right_spell_id: Right version identity.
            strategy: Registered diff strategy name.

        Returns:
            object: Detached diff verdict.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_diff",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_diff(research, left_spell_id, right_spell_id, strategy)

    def research_campaign_view(self, campaign: str) -> object:
        """
        Return everything the record knows about one research campaign.

        Only versions that a linked world holds are listed (#428).

        Args:
            campaign: Campaign stamp to gather.

        Returns:
            object: Campaign payload (detached).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_campaign_view",
                frame_name=None,
        ), self._lock:
            return self._room_research_campaign_view(self._require_live_mutation_research(), campaign)

    # ------------------------------------------------------------------
    # Foresight reads (MutationResearch) - source / impact / graph /
    # drift. Capability rooms carry the READS only; the candidate preview
    # takes code and stays codegen-room-only.
    # ------------------------------------------------------------------

    def research_source(
            self,
            spell_id: str,
            *,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return the code of one spell's module world (or one module of it).

        Only a version that a linked world holds is read (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to read.
            module_name: Optional single module to return.

        Returns:
            object: Per-module source rows (recorded-first, live-disk
                fallback, honest text_unavailable).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_source",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(
                research, spell_id, lambda version: research.source_view(version, module_name=module_name),
            )

    def research_impact(
            self,
            *,
            spell_id: Optional[str] = None,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return one blast radius joined with research residency.

        Only versions that a linked world holds are counted and can be at the centre (#428).

        Args:
            spell_id: Optional spell SHA256 at the blast center.
            module_name: Optional canonical module name at the blast center.

        Returns:
            object: Radius payload plus the per-spell `research` join
                (declared/lane/campaign rows).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_impact",
                frame_name=None,
        ), self._lock:
            return self._room_research_impact(self._require_live_mutation_research(), spell_id, module_name)

    def research_module_graph(self, spell_id: str) -> object:
        """
        Return one spell's module world as a walkable graph payload.

        Only a version that a linked world holds is read (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to walk.

        Returns:
            object: Modules, dependency edges, local reverse edges,
                export surfaces, fingerprints, paths, and load order.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_module_graph",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(research, spell_id, research.module_graph_view)

    def research_source_drift(self) -> object:
        """
        Return the full recorded-vs-disk drift report with radii.

        Only the modules of versions that a linked world holds are reported (#428).

        Returns:
            object: Drift statuses per sealed module plus blast radii for
                every module that is not unchanged.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_source_drift",
                frame_name=None,
        ), self._lock:
            return self._room_research_source_drift(self._require_live_mutation_research())

    def research_module(
            self,
            spell_id: str,
            module_name: str,
    ) -> object:
        """
        Return the full crystal dossier for one module of one version.

        Only a version that a linked world holds is read (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world carries it.
            module_name: Module to gather.

        Returns:
            object: Source (labeled synthetic/user/live_disk), fingerprint,
                path, deps, local importers, export surface, drift.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_module",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(
                research, spell_id, lambda version: research.module_view(version, module_name),
            )

    def research_part(
            self,
            spell_id: str,
            part_name: str,
            *,
            kind: Optional[str] = None,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return one named top-level function/class's text from a version.

        Only a version that a linked world holds is searched (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to search.
            part_name: Top-level part name.
            kind: Optional "function" or "class" filter.
            module_name: Optional single module to search.

        Returns:
            object: Part text + span + carrying module, or an honest miss.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_part",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_part(research, spell_id, part_name, kind, module_name)

    def research_part_diff(
            self,
            left_spell_id: str,
            right_spell_id: str,
            part_name: str,
            *,
            kind: Optional[str] = None,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Unified text diff of one named part between two versions + radius.

        Both versions must be held by a linked world (#428).

        Args:
            left_spell_id: Left version identity.
            right_spell_id: Right version identity.
            part_name: Top-level part name to compare.
            kind: Optional "function" or "class" filter.
            module_name: Optional single module to search on both sides.

        Returns:
            object: Per-side found flags/modules/kinds, unified diff of the
                part text (recorded material only), and the carrying
                module's residency-joined blast radius.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_part_diff",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_part_diff(research, left_spell_id, right_spell_id, part_name, kind, module_name)

    def research_parts(
            self,
            spell_id: str,
            *,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return every top-level class/function of a version, with code.

        Only a version that a linked world holds is listed (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to inventory.
            module_name: Optional single module to inventory.

        Returns:
            object: Per-module part rows (name/kind/span/text) with
                per-module honesty (text_unavailable / parse_error).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_parts",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(
                research, spell_id, lambda version: research.parts_view(version, module_name=module_name),
            )

    def research_group_view(self, group_id: str) -> object:
        """
        Return one composition's roster with residence and drift truth.

        Only the members that a linked world holds are listed and counted (#428).

        Args:
            group_id: Composition identity to gather.

        Returns:
            object: Roster + per-member lane joins + behind drift flags.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_view",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_view(self._require_live_mutation_research(), group_id)

    def research_group_diff(
            self,
            left_group_id: str,
            right_group_id: str,
            *,
            strategy: str = "members",
    ) -> object:
        """
        Return a derived diff between two recorded compositions.

        Only the members that a linked world holds are compared (#428).

        Args:
            left_group_id: Left composition identity.
            right_group_id: Right composition identity.
            strategy: Registered grouped strategy ("members" default:
                added/removed members + lane-evidenced version moves).

        Returns:
            object: Detached grouped-diff verdict.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_diff",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_group_diff(research, left_group_id, right_group_id, strategy)

    def research_group_impact(self, group_id: str) -> object:
        """
        Return one composition's union blast radius with closure math.

        Only the members and versions that a linked world holds are counted (#428).

        Args:
            group_id: Composition identity at the blast center.

        Returns:
            object: Union radius, internal/outbound split, closure
                fraction, affected compositions, residency join.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_impact",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_impact(self._require_live_mutation_research(), group_id)

    def research_group_footprint(self, group_id: str) -> object:
        """
        Return one composition's physical shadow (module footprint).

        Only the modules of members that a linked world holds are listed (#428).

        Args:
            group_id: Composition identity to shadow.

        Returns:
            object: Union of member module worlds, per-module member map,
                shared modules, honest unknown-custody members.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_footprint",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_footprint(self._require_live_mutation_research(), group_id)

    def research_group_drift(self, group_id: str) -> object:
        """
        Return recorded-vs-disk drift filtered to one composition.

        Only the modules of members that a linked world holds are reported (#428).

        Args:
            group_id: Composition identity to check.

        Returns:
            object: Footprint-narrowed drift statuses, radii, and counts.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_drift",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_drift(self._require_live_mutation_research(), group_id)

    def research_group_history(
            self,
            group_id: str,
            *,
            campaign: Optional[str] = None,
    ) -> object:
        """
        Return the journal story of one subsystem area.

        Members and events of versions that no linked world holds are left out (#428).

        Args:
            group_id: Composition identity to gather around.
            campaign: Optional campaign stamp - narrow the area's story
                to one effort (the WHERE x WHEN join).

        Returns:
            object: Subsystem-lane, member, and member-lane events in
                journal order, campaign stamps intact.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_history",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_history(self._require_live_mutation_research(), group_id, campaign)

    def research_recent(self, *, limit: int = 50) -> object:
        """
        Return the newest journal events across the whole record.

        Only events of versions that a linked world holds are listed (#428).

        Purpose:
            The cold-landing read: "what happened here lately" in one
            call, before choosing where to work.

        Args:
            limit: Bound on the number of newest entries.

        Returns:
            object: Newest journal entries in journal order, with the
                total entry count and next sequence.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_recent",
                frame_name=None,
        ), self._lock:
            return self._room_research_recent(self._require_live_mutation_research(), limit)

    def _list_supported_command_methods_tuple(self) -> Tuple[str, ...]:
        """
        Return the capability room's command list without any gate or
        room-policy filtering.

        Contract:
            - The shared command names, then the capability-owned method names,
              then the DevOps commands `devops_list_incidents` and
              `devops_validate_pending` (GitHub #380), then the two help commands
              `describe_commands` and `describe_command` (GitHub #339), in
              stable presentation order.
            - The single source of truth for this room's list:
              `list_supported_command_methods()` returns it inside its gate and
              `run_command` dispatches only these names.

        Returns:
            Tuple[str, ...]: The capability room's command-method names.
        """
        return (
            self._SHARED_COMMAND_METHOD_NAMES
            + self._CAPABILITY_COMMAND_METHOD_NAMES
            + self._DEVOPS_COMMAND_METHOD_NAMES
            + self._HELP_COMMAND_METHOD_NAMES
        )

    def list_supported_command_methods(self) -> Tuple[str, ...]:
        """
        Return the public command methods supported by capability rooms.

        Returns:
            Tuple[str, ...]: Shared command names plus capability-owned method
            names, then `devops_list_incidents` and `devops_validate_pending`,
            then the two help commands, in stable presentation order
            (`_list_supported_command_methods_tuple()`).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_supported_command_methods",
                frame_name=None,
        ):
            return self._list_supported_command_methods_tuple()
