import threading
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.system_state import SystemState


@pytest.fixture
def registry():
    registry = DevopsInformationRegistry("test_frame")
    yield registry
    registry.cleanup()


@pytest.fixture
def mock_frame():
    frame = MagicMock()
    frame_configuration = MagicMock()
    frame_configuration.disable_conduit_cluster = False
    frame_configuration.disable_all_transactions_after_conjure = False
    frame_configuration.system_state = SystemState.dynamic
    frame.frame_configuration = frame_configuration
    return frame


@pytest.fixture
def conduit_cloud(mock_frame, registry):
    """
    Provide a fresh Cloud and separate frame-owned root stores.

    Returns:
        tuple[ConduitCloud, dict[str, Conduit], dict[str, str]]:
            The cloud plus root id/name registries; Cloud borrows only root ids for clusters.
    """
    root_conduits: dict[str, Conduit] = {}
    conduit_ids_by_name: dict[str, str] = {}
    cloud = ConduitCloud(
        "test_frame",
        mock_frame,
        root_conduits,
        registry,
    )
    yield cloud, root_conduits, conduit_ids_by_name
    cloud.cleanup()


@pytest.fixture
def mock_conduit():
    """
    Provide a mock root conduit with stable id and name.

    Returns:
        MagicMock: Conduit double for lookup tests.
    """
    conduit = MagicMock()
    conduit.id = "conduit-1"
    conduit._id = "conduit-1"
    conduit.name = "test_conduit"
    conduit._name = "test_conduit"
    conduit.__dynamic_environment__ = True
    conduit._conduit_state = ConduitState.normal
    conduit._spellbook = None
    return conduit


def test_init(conduit_cloud) -> None:
    """
    Verify initialization separates empty named discovery from borrowed root state.
    """
    cloud, root_conduits, conduit_ids_by_name = conduit_cloud

    assert cloud._name == "test_frame"
    assert cloud._conduits is root_conduits
    assert cloud.count_conduits() == 0
    assert conduit_ids_by_name == {}
    assert isinstance(cloud._lock, type(threading.RLock()))
    assert cloud._id is not None
    assert not cloud._cleaned


def test_get_conduit_success(conduit_cloud, mock_conduit) -> None:
    """
    Verify explicit lifecycle publication makes the same reference discoverable.
    """
    cloud, root_conduits, conduit_ids_by_name = conduit_cloud
    root_conduits["conduit-1"] = mock_conduit
    conduit_ids_by_name["test_conduit"] = "conduit-1"

    cloud._register_named_conduit(mock_conduit)

    result = cloud.get_conduit("test_conduit")

    assert result is mock_conduit
    assert cloud.get_conduit_by_name("test_conduit") is mock_conduit
    assert cloud.get_conduit_by_id("conduit-1") is mock_conduit


def test_get_conduit_not_found_raises(conduit_cloud) -> None:
    """
    Verify missing conduit lookups fail fast.
    """
    cloud, _, _ = conduit_cloud

    with pytest.raises(ValueError, match="not found"):
        cloud.get_conduit("missing")

    with pytest.raises(ValueError, match="not found"):
        cloud.get_conduit_by_id("missing")


def test_conduit_cloud_discovery_helpers_return_registered_names_and_ids(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify name/id/count helpers agree on the explicitly published named directory.
    """
    cloud, root_conduits, conduit_ids_by_name = conduit_cloud
    root_conduits["conduit-1"] = mock_conduit
    conduit_ids_by_name["test_conduit"] = "conduit-1"

    cloud._register_named_conduit(mock_conduit)

    assert cloud.list_conduit_ids() == ("conduit-1",)
    assert cloud.list_conduit_names() == ("test_conduit",)
    assert cloud.count_conduits() == 1
    assert cloud.has_conduit_id("conduit-1") is True
    assert cloud.has_conduit_name("test_conduit") is True
    assert cloud.find_conduit_id_by_name("test_conduit") == "conduit-1"


def test_conduit_cloud_discovery_helpers_report_missing_entries(
        conduit_cloud,
) -> None:
    """
    Verify missing root-registry entries report cleanly.
    """
    cloud, _, _ = conduit_cloud

    assert cloud.count_conduits() == 0
    assert cloud.has_conduit_id("missing") is False
    assert cloud.has_conduit_name("missing") is False
    assert cloud.find_conduit_id_by_name("missing") is None


def test_list_cloud_names_reflects_published_named_directory(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify Cloud names are published independently of the root ownership maps.
    """
    cloud, root_conduits, conduit_ids_by_name = conduit_cloud
    root_conduits["conduit-1"] = mock_conduit
    conduit_ids_by_name["test_conduit"] = "conduit-1"

    cloud._register_named_conduit(mock_conduit)

    assert cloud.list_cloud_names() == ("test_conduit",)


def test_list_conduits_returns_the_named_scopes_by_identity(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify list_conduits returns the conduits behind the named directory and drops a retired name.
    """
    cloud, root_conduits, conduit_ids_by_name = conduit_cloud
    root_conduits["conduit-1"] = mock_conduit
    conduit_ids_by_name["test_conduit"] = "conduit-1"
    lesser = MagicMock()
    lesser.id = "lesser-1"
    lesser._id = "lesser-1"
    lesser.name = "group"
    lesser._name = "group"
    lesser._conduit_state = ConduitState.lesser

    assert cloud.list_conduits() == ()

    cloud._register_named_conduit(mock_conduit)
    cloud._register_named_conduit(lesser)
    listed = cloud.list_conduits()

    assert isinstance(listed, tuple)
    assert len(listed) == 2
    assert {id(conduit) for conduit in listed} == {id(mock_conduit), id(lesser)}
    assert {conduit._name for conduit in listed} == set(cloud.list_conduit_names())

    cloud._unregister_named_conduit(lesser)
    remaining = cloud.list_conduits()

    assert len(remaining) == 1
    assert remaining[0] is mock_conduit


def test_list_conduits_raises_after_cleanup(conduit_cloud) -> None:
    """
    Verify list_conduits guards against use-after-clean like every Cloud read.
    """
    cloud, _, _ = conduit_cloud
    cloud.cleanup()

    with pytest.raises(RuntimeError):
        cloud.list_conduits()


def test_frame_name_property_returns_configured_name(conduit_cloud) -> None:
    """
    Verify frame_name exposes the configured owning frame name.
    """
    cloud, _, _ = conduit_cloud

    assert cloud.frame_name == "test_frame"


def test_cluster_lifecycle_and_membership_apis(conduit_cloud, mock_conduit) -> None:
    """
    Verify cluster APIs still work on the cloud-owned cluster registry.
    """
    cloud, _, _ = conduit_cloud

    cloud.create_cluster("cluster-1")
    cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")

    assert cloud.list_cluster_names() == ("cluster-1",)
    assert cloud.get_clusters_for_conduit("conduit-1") == ["cluster-1"]

    cloud.remove_conduit_from_cluster(mock_conduit, "cluster-1")
    cloud.delete_cluster("cluster-1")

    assert cloud.list_cluster_names() == ()


def test_get_cluster_returns_created_cluster(conduit_cloud) -> None:
    """
    Verify get_cluster returns the created cluster instance.
    """
    cloud, _, _ = conduit_cloud

    cloud.create_cluster("cluster-1")

    cluster = cloud.get_cluster("cluster-1")
    assert cluster.name == "cluster-1"


def test_create_cluster_duplicate_raises(conduit_cloud) -> None:
    """
    Verify duplicate cluster creation fails fast.
    """
    cloud, _, _ = conduit_cloud

    cloud.create_cluster("cluster-1")

    with pytest.raises(ValueError, match="already exists"):
        cloud.create_cluster("cluster-1")


def test_delete_cluster_missing_raises(conduit_cloud) -> None:
    """
    Verify deleting a missing cluster fails fast.
    """
    cloud, _, _ = conduit_cloud

    with pytest.raises(ValueError, match="does not exist"):
        cloud.delete_cluster("missing")


def test_add_conduit_to_cluster_missing_cluster_raises(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify add_conduit_to_cluster raises for a missing cluster.
    """
    cloud, _, _ = conduit_cloud

    with pytest.raises(ValueError, match="does not exist"):
        cloud.add_conduit_to_cluster(mock_conduit, "missing")


def test_remove_conduit_from_cluster_missing_cluster_raises(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify remove_conduit_from_cluster raises for a missing cluster.
    """
    cloud, _, _ = conduit_cloud

    with pytest.raises(ValueError, match="does not exist"):
        cloud.remove_conduit_from_cluster(mock_conduit, "missing")


def test_add_conduit_to_cluster_rejects_non_normal_conduit(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify cluster membership rejects lesser/pooled/non-normal conduits.
    """
    cloud, _, _ = conduit_cloud
    cloud.create_cluster("cluster-1")
    mock_conduit._conduit_state = ConduitState.lesser

    with pytest.raises(RuntimeError, match="normal conduit"):
        cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")


def test_remove_conduit_from_cluster_rejects_non_normal_conduit(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify cluster removal rejects lesser/pooled/non-normal conduits.
    """
    cloud, _, _ = conduit_cloud
    cloud.create_cluster("cluster-1")
    mock_conduit._conduit_state = ConduitState.lesser

    with pytest.raises(RuntimeError, match="normal conduit"):
        cloud.remove_conduit_from_cluster(mock_conduit, "cluster-1")


def test_refresh_cluster_shares_rejects_non_normal_conduit(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify cluster share refresh rejects lesser/pooled/non-normal conduits.
    """
    cloud, _, _ = conduit_cloud
    cloud.create_cluster("cluster-1")
    mock_conduit._conduit_state = ConduitState.lesser

    with pytest.raises(RuntimeError, match="normal conduit"):
        cloud.refresh_cluster_shares_for_conduit(mock_conduit)


def test_get_clusters_for_conduit_returns_empty_when_missing(conduit_cloud) -> None:
    """
    Verify get_clusters_for_conduit returns an empty list for unknown conduits.
    """
    cloud, _, _ = conduit_cloud

    assert cloud.get_clusters_for_conduit("missing") == []


def test_get_clusters_for_conduit_answers_from_the_membership_index(conduit_cloud, registry) -> None:
    """
    get_clusters_for_conduit names clusters from the frame's DevOps conduit->cluster index (0.2.8236).

    The index edge alone decides the answer - no member set is walked, so an edge for a conduit the cluster's member
    set lacks still names the cluster - and an edge naming a cluster this cloud does not map (deleted, or another
    cloud's) names nothing.
    """
    cloud, _, _ = conduit_cloud
    cloud.create_cluster("cluster-1")
    cluster = cloud.get_cluster("cluster-1")
    registry.register_cluster_membership(cluster_id=cluster.id, conduit_id="conduit-7")
    registry.register_cluster_membership(cluster_id="unmapped-cluster", conduit_id="conduit-8")

    assert cloud.get_clusters_for_conduit("conduit-7") == ["cluster-1"]
    assert "conduit-7" not in cluster.get_members()
    assert cloud.get_clusters_for_conduit("conduit-8") == []


def test_delete_cluster_forgets_the_cluster_for_membership_lookups(conduit_cloud, mock_conduit) -> None:
    """
    A deleted cluster is named for no conduit, and its name is free for a new cluster that holds nobody.
    """
    cloud, _, _ = conduit_cloud
    cloud.create_cluster("cluster-1")
    cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")
    assert cloud.get_clusters_for_conduit("conduit-1") == ["cluster-1"]

    cloud.delete_cluster("cluster-1")
    assert cloud.get_clusters_for_conduit("conduit-1") == []

    cloud.create_cluster("cluster-1")
    assert cloud.get_clusters_for_conduit("conduit-1") == []


def test_cluster_operations_require_dynamic_mode(conduit_cloud, mock_frame) -> None:
    """
    Verify public cluster operations reject automatic posture.
    """
    cloud, _, _ = conduit_cloud
    mock_frame.frame_configuration.system_state = SystemState.automatic

    with pytest.raises(RuntimeError, match="dynamic mode"):
        cloud.create_cluster("cluster-1")


def test_cluster_operations_reject_disable_all_transactions_flag(
        conduit_cloud,
        mock_frame,
) -> None:
    """
    Verify public cluster operations reject the post-conjure transaction gate.
    """
    cloud, _, _ = conduit_cloud
    mock_frame.frame_configuration.disable_all_transactions_after_conjure = True

    with pytest.raises(RuntimeError, match="disabled after conjure"):
        cloud.create_cluster("cluster-1")


def test_cluster_operations_reject_disable_conduit_cluster_flag(
        conduit_cloud,
        mock_frame,
) -> None:
    """
    Verify public cluster operations reject the conduit-cluster disable flag.
    """
    cloud, _, _ = conduit_cloud
    mock_frame.frame_configuration.disable_conduit_cluster = True

    with pytest.raises(RuntimeError, match="disabled"):
        cloud.create_cluster("cluster-1")


def test_add_conduit_to_cluster_delegates_to_cluster(conduit_cloud, mock_conduit) -> None:
    """
    Verify add_conduit_to_cluster delegates membership and join handling.
    """
    cloud, _, _ = conduit_cloud
    cluster = MagicMock()
    cluster.handle_join.return_value = []
    cloud._conduit_clusters["cluster-1"] = cluster

    cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")

    cluster.add_member.assert_called_once_with("conduit-1")
    cluster.handle_join.assert_called_once_with(mock_conduit, link_members=True)


@pytest.mark.parametrize("callback_stage", ["membership_record", "sharing"])
def test_cluster_join_does_not_hold_cloud_lock_during_sharing(
        conduit_cloud, mock_conduit, callback_stage: str,
) -> None:
    """Allow another thread's Cloud lookup during registration or sharing callbacks.

    Contract:
        add_member may emit a recording callback, and handle_join opens the share
        transaction. Neither boundary may retain the Cloud lock and block readers.
        The observer always joins before fixture teardown, including on failure.
    """
    cloud, _, _ = conduit_cloud
    cluster = MagicMock()
    cluster.handle_join.return_value = []
    cloud._conduit_clusters["cluster-1"] = cluster
    observed = threading.Event()

    def observe_cloud() -> None:
        """Signal only after a real Cloud lookup obtains its lock and returns."""
        if cloud.has_cluster_name("cluster-1"):
            observed.set()

    observer = threading.Thread(target=observe_cloud)

    def callback_after_admission(target: object, link_members: bool = True) -> None:
        """Require the recording/sharing collaborator's observer to make progress."""
        observer.start()
        assert observed.wait(5), f"Cloud lock was held across {callback_stage}."

    if callback_stage == "membership_record":
        cluster.add_member.side_effect = callback_after_admission
    else:
        cluster.handle_join.side_effect = callback_after_admission
    try:
        cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")
    finally:
        if observer.ident is not None:
            observer.join(timeout=5)

    assert not observer.is_alive()
    assert observed.is_set()
    cluster.add_member.assert_called_once_with("conduit-1")


def test_failed_cluster_registration_releases_admission_for_retry(conduit_cloud, mock_conduit) -> None:
    """A registration that fails before publishing membership must not strand admission.

    Contract:
        The original error propagates, no sharing begins, and a later call can
        register the same conduit. This checks reservation cleanup through behavior.
    """
    cloud, _, _ = conduit_cloud
    cluster = MagicMock()
    cluster.handle_join.return_value = []
    cloud._conduit_clusters["cluster-1"] = cluster
    cluster.add_member.side_effect = RuntimeError("registration refused")

    with pytest.raises(RuntimeError, match="registration refused"):
        cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")
    cluster.handle_join.assert_not_called()

    cluster.add_member.side_effect = None
    cloud.add_conduit_to_cluster(mock_conduit, "cluster-1")

    assert cluster.add_member.call_count == 2
    cluster.handle_join.assert_called_once_with(mock_conduit, link_members=True)


def test_remove_conduit_from_cluster_delegates_to_cluster(conduit_cloud, mock_conduit) -> None:
    """
    Verify remove_conduit_from_cluster runs the cluster's ordered exit.

    Updated with 0.2.8236: the cloud used to call `remove_member` and then `handle_leave`, which popped the leaver's
    share record before the leave read it, so the leaver's roots stayed contracted to every peer. The cloud now hands
    the whole exit to `ConduitCluster.release_member` (leave first, membership record after) and calls neither step
    itself.
    """
    cloud, _, _ = conduit_cloud
    cluster = MagicMock()
    cloud._conduit_clusters["cluster-1"] = cluster

    cloud.remove_conduit_from_cluster(mock_conduit, "cluster-1")

    cluster.release_member.assert_called_once_with(mock_conduit)
    cluster.remove_member.assert_not_called()
    cluster.handle_leave.assert_not_called()


def test_refresh_cluster_shares_for_conduit_only_hits_matching_clusters(
        conduit_cloud,
        mock_conduit,
        registry,
) -> None:
    """
    Verify refresh_cluster_shares_for_conduit calls refresh only on matching clusters.

    Updated with 0.2.8236: membership is read from the frame's DevOps conduit->cluster index (the cloud names a cluster
    by its id), not from each cluster's member set, so the doubles are registered in the index instead of answering
    `get_members`.
    """
    cloud, _, _ = conduit_cloud
    matching_cluster = MagicMock()
    other_cluster = MagicMock()
    cloud._conduit_clusters["cluster-1"] = matching_cluster
    cloud._conduit_clusters["cluster-2"] = other_cluster
    cloud._cluster_names_by_id["cluster-id-1"] = "cluster-1"
    cloud._cluster_names_by_id["cluster-id-2"] = "cluster-2"
    registry.register_cluster_membership(cluster_id="cluster-id-1", conduit_id="conduit-1")
    registry.register_cluster_membership(cluster_id="cluster-id-2", conduit_id="other")

    cloud.refresh_cluster_shares_for_conduit(mock_conduit)

    matching_cluster.refresh_member_shares.assert_called_once_with(mock_conduit)
    other_cluster.refresh_member_shares.assert_not_called()


def test_cleanup_unregisters_cloud_identity_from_registry(conduit_cloud, registry) -> None:
    """
    Verify cleanup removes the cloud identity from the dev-ops registry.
    """
    cloud, _, _ = conduit_cloud
    cloud_id = cloud._id

    assert registry.get_identity(owner_kind="conduit_cloud", owner_id=cloud_id) is not None

    cloud.cleanup()

    assert registry.get_identity(owner_kind="conduit_cloud", owner_id=cloud_id) is None


def test_cleanup_cleans_owned_clusters_best_effort(conduit_cloud) -> None:
    """
    Verify cleanup attempts to clean owned clusters without propagating failures.
    """
    cloud, _, _ = conduit_cloud
    good_cluster = MagicMock()
    bad_cluster = MagicMock()
    bad_cluster._end_owned_state.side_effect = RuntimeError("boom")
    cloud._conduit_clusters["good"] = good_cluster
    cloud._conduit_clusters["bad"] = bad_cluster

    cloud.cleanup()

    good_cluster._end_owned_state.assert_called_once()
    bad_cluster._end_owned_state.assert_called_once()
    assert cloud._cleaned is True


def test_cleanup_drops_fields_but_does_not_clear_borrowed_registries(
        conduit_cloud,
        mock_conduit,
) -> None:
    """
    Verify cleanup releases the cloud surface without owning borrowed registry data.
    """
    cloud, root_conduits, conduit_ids_by_name = conduit_cloud
    root_conduits["conduit-1"] = mock_conduit
    conduit_ids_by_name["test_conduit"] = "conduit-1"

    cloud.cleanup()

    assert cloud._cleaned
    assert not hasattr(cloud, "_lock")
    assert root_conduits["conduit-1"] is mock_conduit
    assert conduit_ids_by_name["test_conduit"] == "conduit-1"


def test_cleanup_is_idempotent(conduit_cloud) -> None:
    """
    Verify repeated cleanup is safe.
    """
    cloud, _, _ = conduit_cloud
    cloud.cleanup()
    cloud.cleanup()
    assert cloud._cleaned


def test_cleanup_returns_early_when_cleaned_flips_inside_lock(conduit_cloud) -> None:
    """
    Verify cleanup returns safely if another path marks the cloud cleaned inside the lock.
    """
    cloud, root_conduits, _ = conduit_cloud
    root_conduits["x"] = MagicMock()
    original_lock = cloud._lock

    class _LockThatMarksCleaned:
        def __enter__(self_inner):
            cloud._cleaned = True
            return self_inner

        def __exit__(self_inner, exc_type, exc_value, traceback):
            return False

    try:
        cloud._lock = _LockThatMarksCleaned()
        cloud.cleanup()
    finally:
        cloud._lock = original_lock

    assert hasattr(cloud, "_conduits")


def test_context_manager(conduit_cloud) -> None:
    """
    Verify ConduitCloud supports context-manager lock ownership.
    """
    cloud, _, _ = conduit_cloud
    with cloud as entered:
        assert entered is cloud


def test_methods_raise_after_cleanup(conduit_cloud, mock_conduit) -> None:
    """
    Verify public methods guard against use-after-clean.
    """
    cloud, _, _ = conduit_cloud
    cloud.cleanup()

    with pytest.raises(RuntimeError):
        cloud.get_conduit("any")

    with pytest.raises(RuntimeError):
        cloud.list_cloud_names()

    with pytest.raises(RuntimeError):
        cloud.create_cluster("cluster-1")
