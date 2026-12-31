"""
S3 impact-engine unit suite: reverse-index closure, honest unknowns,
custody-state flagging, and fingerprint drift over real temp files.
"""

import hashlib
from pathlib import Path

import pytest

from melder.crystallizer.crystal_analysis.impact_engine import ImpactEngine
from melder.crystallizer.crystal_analysis.recorded_path_rule import (
    RecordedPathRule,
)


@pytest.fixture(autouse=True)
def program_roots(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """
    The running program keeps its sources in the test's directory, so drift reads the scratch files.

    Args:
        monkeypatch: Stands in for the program's configured roots.
        tmp_path: The test's own directory.

    Returns:
        None.
    """
    monkeypatch.setattr(RecordedPathRule, "of_this_process", classmethod(lambda cls: cls((tmp_path,))))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _crystal(
        *,
        spell_id,
        root_module,
        modules,
        dependencies,
        spellbook_id="book-1",
        custody_state="active",
        fingerprints=None,
        paths=None,
):
    return {
        "id": spell_id,
        "root_module_name": root_module,
        "spellbook_id": spellbook_id,
        "custody_state": custody_state,
        "module_targets": list(modules),
        "module_to_direct_dependencies": dict(dependencies),
        "physical_module_fingerprints": dict(fingerprints or {}),
        "module_to_path": dict(paths or {}),
    }


def _two_spell_world():
    """
    Two spells: alpha's root imports shared.core; beta's root imports
    shared.core THROUGH an intermediate. Changing shared.core must reach
    both; changing beta's intermediate must reach only beta.
    """
    return {
        "sha-alpha": _crystal(
            spell_id="sha-alpha",
            root_module="userland.alpha",
            modules=["userland.alpha", "shared.core"],
            dependencies={"userland.alpha": ["shared.core"]},
        ),
        "sha-beta": _crystal(
            spell_id="sha-beta",
            root_module="userland.beta",
            modules=["userland.beta", "userland.mid", "shared.core"],
            dependencies={
                "userland.beta": ["userland.mid"],
                "userland.mid": ["shared.core"],
            },
            spellbook_id="book-2",
            custody_state="inactive",
        ),
    }


def test_blast_radius_walks_reverse_imports_transitively():
    """
    Contract: the closure follows recorded reverse import edges - a leaf
    change reaches every transitive importer and every carrying spell,
    with spellbook edges and custody states riding the answer.
    """
    engine = ImpactEngine(_two_spell_world())
    try:
        radius = engine.blast_radius_of_module("shared.core")
        assert radius["unknown_module"] is False
        assert radius["affected_modules"] == [
            "shared.core", "userland.alpha", "userland.beta",
            "userland.mid",
        ]
        assert radius["affected_spells"] == ["sha-alpha", "sha-beta"]
        assert radius["affected_spellbooks"] == ["book-1", "book-2"]
        assert radius["custody_states"]["sha-beta"] == "inactive"

        narrow = engine.blast_radius_of_module("userland.mid")
        assert narrow["affected_spells"] == ["sha-beta"]
        assert "userland.alpha" not in narrow["affected_modules"]
    finally:
        engine.cleanup()


def test_unknown_inputs_answer_honestly():
    """
    Contract: unknown modules and spells return empty radii with the
    unknown marker - "nothing recorded depends on it" is an answer, not
    an error.
    """
    engine = ImpactEngine(_two_spell_world())
    try:
        unknown = engine.blast_radius_of_module("never.recorded")
        assert unknown["unknown_module"] is True
        assert unknown["affected_modules"] == []
        assert unknown["affected_spells"] == []

        ghost = engine.blast_radius_of_spell("sha-ghost")
        assert ghost["unknown_spell"] is True
        assert ghost["root_module"] is None
    finally:
        engine.cleanup()


def test_spell_radius_is_its_root_module_radius():
    """
    Contract: a spell change IS its root module changing - the spell view
    carries the module radius plus the spell identity row.
    """
    engine = ImpactEngine(_two_spell_world())
    try:
        radius = engine.blast_radius_of_spell("sha-beta")
        assert radius["unknown_spell"] is False
        assert radius["root_module"] == "userland.beta"
        # Nothing imports beta's root, so the radius is beta alone.
        assert radius["affected_spells"] == ["sha-beta"]
    finally:
        engine.cleanup()


def test_source_drift_classifies_and_carries_radii(tmp_path):
    """
    Contract: sealed fingerprints re-hash from disk with the CRLF-safe
    text read - unchanged files report quietly, edited files report
    "drifted" WITH their blast radius, deleted files report "absent".
    """
    unchanged_file = tmp_path / "steady.py"
    unchanged_file.write_text("VALUE = 1\n", encoding="utf-8")
    drifted_file = tmp_path / "edited.py"
    drifted_file.write_text("VALUE = 2\n", encoding="utf-8")

    custody = {
        "sha-alpha": _crystal(
            spell_id="sha-alpha",
            root_module="steady",
            modules=["steady", "edited", "gone"],
            dependencies={"steady": ["edited", "gone"]},
            fingerprints={
                "steady": _sha("VALUE = 1\n"),
                "edited": _sha("VALUE = ORIGINAL\n"),
                "gone": _sha("VALUE = 3\n"),
            },
            paths={
                "steady": str(unchanged_file),
                "edited": str(drifted_file),
                "gone": str(tmp_path / "gone.py"),
            },
        ),
    }
    engine = ImpactEngine(custody)
    try:
        drift = engine.describe_source_drift()
        assert drift["statuses"] == {
            "steady": "unchanged", "edited": "drifted", "gone": "absent",
        }
        assert drift["counts"]["unchanged"] == 1
        assert drift["counts"]["drifted"] == 1
        assert drift["counts"]["absent"] == 1
        assert "steady" not in drift["radii"]
        # The drifted leaf's radius climbs to its importer's spell.
        assert drift["radii"]["edited"]["affected_spells"] == ["sha-alpha"]
        assert "steady" in drift["radii"]["edited"]["affected_modules"]

        report = engine.describe()
        assert report["custody_count"] == 1
        assert report["drift"]["counts"]["drifted"] == 1
    finally:
        engine.cleanup()
def test_source_drift_stat_guard_serves_unchanged_files_without_reads(
        tmp_path, monkeypatch,
):
    """
    Purpose:
        IO-economy law (2026-07-19): a second drift pass over an
        unchanged world serves every verdict from the stat guard with
        ZERO file reads - and the verdicts are identical.
    Contract:
        With read_text poisoned after the priming pass, the second pass
        still answers; statuses match the first pass exactly.
    """
    from melder.crystallizer.crystal_analysis.physical_source_cache import (
        PhysicalSourceCache,
    )

    PhysicalSourceCache._clear_for_tests()
    steady = tmp_path / "steady.py"
    steady.write_text("VALUE = 1\n", encoding="utf-8")
    custody = {
        "sha-alpha": _crystal(
            spell_id="sha-alpha",
            root_module="steady",
            modules=["steady"],
            dependencies={"steady": []},
            fingerprints={"steady": _sha("VALUE = 1\n")},
            paths={"steady": str(steady)},
        ),
    }
    engine = ImpactEngine(custody)
    try:
        first = engine.describe_source_drift()
        assert first["statuses"] == {"steady": "unchanged"}

        def _explode(*args, **kwargs):
            raise AssertionError(
                "stat-guarded drift must not re-read unchanged files"
            )

        monkeypatch.setattr(Path, "read_text", _explode)
        second = engine.describe_source_drift()
        assert second["statuses"] == first["statuses"]
    finally:
        monkeypatch.undo()
        engine.cleanup()
        PhysicalSourceCache._clear_for_tests()


def test_source_drift_still_detects_tamper_through_the_cache(tmp_path):
    """
    Purpose:
        The cache must never mask truth: an edit AFTER a primed pass is
        detected on the next pass (the stat guard misses and re-hashes).
    Contract:
        unchanged -> drifted across the two passes.
    """
    from melder.crystallizer.crystal_analysis.physical_source_cache import (
        PhysicalSourceCache,
    )

    PhysicalSourceCache._clear_for_tests()
    mutable = tmp_path / "mutable.py"
    mutable.write_text("VALUE = 1\n", encoding="utf-8")
    custody = {
        "sha-alpha": _crystal(
            spell_id="sha-alpha",
            root_module="mutable",
            modules=["mutable"],
            dependencies={"mutable": []},
            fingerprints={"mutable": _sha("VALUE = 1\n")},
            paths={"mutable": str(mutable)},
        ),
    }
    engine = ImpactEngine(custody)
    try:
        assert engine.describe_source_drift()["statuses"] == {
            "mutable": "unchanged",
        }
        mutable.write_text("VALUE = 1\nTAMPERED = True\n", encoding="utf-8")
        assert engine.describe_source_drift()["statuses"] == {
            "mutable": "drifted",
        }
    finally:
        engine.cleanup()
        PhysicalSourceCache._clear_for_tests()


def test_spell_radius_answers_a_spell_id_through_frame_scoped_keys():
    """
    Contract (0.2.8214): a record kept under per-frame ids keys custody "<spell_id>@<frame>"; the spell radius still
    answers the bare spell id (first matching key in sorted order) and lists every frame's copy, while an unknown
    id still answers unknown_spell.
    """
    world = {
        "sha-alpha@tenant_a": _crystal(
            spell_id="sha-alpha",
            root_module="userland.alpha",
            modules=["userland.alpha"],
            dependencies={},
        ),
        "sha-alpha@tenant_b": _crystal(
            spell_id="sha-alpha",
            root_module="userland.alpha",
            modules=["userland.alpha"],
            dependencies={},
            spellbook_id="book-2",
        ),
    }
    engine = ImpactEngine(world)
    try:
        radius = engine.blast_radius_of_spell("sha-alpha")
        assert radius["unknown_spell"] is False
        assert radius["spell"] == "sha-alpha"
        assert radius["root_module"] == "userland.alpha"
        assert radius["affected_spells"] == ["sha-alpha@tenant_a", "sha-alpha@tenant_b"]
        assert radius["affected_spellbooks"] == ["book-1", "book-2"]
        assert engine.blast_radius_of_spell("sha-missing")["unknown_spell"] is True
    finally:
        engine.cleanup()
