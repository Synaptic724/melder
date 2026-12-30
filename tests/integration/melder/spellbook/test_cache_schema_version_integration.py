import hashlib
import logging
import marshal
import sys
from pathlib import Path

import pytest

from melder.__version__ import __version__
from melder.utilities.caching_system.caching_system import CachingSystem


EXPECTED_CACHE_VERSION_HISTORY = {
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
}


@pytest.mark.parametrize("bundle_version", tuple(EXPECTED_CACHE_VERSION_HISTORY))
def test_cache_schema_version_history_accepts_only_current_bundle(
        tmp_path: Path,
        bundle_version: int,
) -> None:
    """
    Pin every persisted cache schema generation and its invalidation boundary.

    A newly documented schema generation must be added to
    ``CachingSystem.CACHE_VERSION_HISTORY``. ``CURRENT_VERSION`` is derived
    from that mapping, so advancing the history automatically advances the
    persisted bundle version. This integration test writes every known bundle
    generation through the real marshal format and proves that only the newest
    generation survives loading; every predecessor cold-resets. Each file ends
    with the right checksum, so an older one is refused for its number.
    """
    assert dict(CachingSystem.CACHE_VERSION_HISTORY) == (
        EXPECTED_CACHE_VERSION_HISTORY
    )
    assert CachingSystem.CURRENT_VERSION == max(
        EXPECTED_CACHE_VERSION_HISTORY
    )

    frame_name = "cache-version-history"
    conduit_name = "root"
    spell_id = "a" * 64
    cache_root = tmp_path / "cache"
    bundle_path = cache_root / f"{frame_name}__{conduit_name}.meldercache"
    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    contents = marshal.dumps({
        "version": bundle_version,
        "melder_version": __version__,
        "python": sys.implementation.cache_tag,
        "frame_name": frame_name,
        "conduit_name": conduit_name,
        "spell_payloads": {
            spell_id: marshal.dumps({"bundle_version": bundle_version}),
        },
    })
    bundle_path.write_bytes(contents + hashlib.sha256(contents).digest())

    caching_system = CachingSystem(
        frame_name=frame_name,
        conduit_name=conduit_name,
        cache_root_path=cache_root,
        logger=logging.getLogger("cache-schema-version-integration"),
    )
    try:
        if bundle_version == CachingSystem.CURRENT_VERSION:
            assert caching_system.get_spell_payload(spell_id) == {
                "bundle_version": bundle_version,
            }
        else:
            assert caching_system.get_spell_payload(spell_id) is None
    finally:
        caching_system.cleanup()
