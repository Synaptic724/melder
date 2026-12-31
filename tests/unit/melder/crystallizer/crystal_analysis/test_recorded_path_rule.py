"""
Unit: which recorded paths Melder opens - only those under the running program's user source roots.

The rule is checked by text alone, then each reader of recorded paths (the drift preflight, the impact drift view and
the user-module rebuild) is run with every file-system look recorded, so that a refused path is shown untouched.
"""
import hashlib
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Dict, List

import pytest

from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_analysis.impact_engine import ImpactEngine
from melder.crystallizer.crystal_analysis.physical_source_cache import PhysicalSourceCache
from melder.crystallizer.crystal_analysis.preflight.persistence_analyzer import PersistenceAnalyzer
from melder.crystallizer.crystal_analysis.preflight.source_drift_strategy import SourceDriftStrategy
from melder.crystallizer.crystal_analysis.recorded_path_rule import RecordedPathRule
from melder.crystallizer.crystal_loader_system.user_world_rebuild import rebuild_absent_user_modules
from melder.crystallizer.crystallizer import Crystallizer
from tests._codegen_system_support import reset_runtime_singletons

SHARE_SPELLINGS: List[str] = [
    "//some-host/share/a.py",
    "//some-host/share",
    "//some-host/share/../share/a.py",
    "\\\\some-host\\share\\a.py",
    "\\\\?\\UNC\\some-host\\share\\a.py",
    "\\\\.\\pipe\\name",
    "\\/some-host/share/a.py",
]
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="backslash spellings are Windows paths")


def _portable(spelling: str) -> bool:
    """Whether a share spelling names a share on every platform (forward slashes) or only on Windows."""
    return spelling.startswith("//") or sys.platform == "win32"


@pytest.fixture(autouse=True)
def clear_physical_source_cache() -> Iterator[None]:
    """Keep the shared stat cache out of the recorded looks."""
    PhysicalSourceCache._clear_for_tests()
    yield
    PhysicalSourceCache._clear_for_tests()


@pytest.fixture()
def roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    Give the running program one source root: `<tmp>/project`.

    Returns:
        Path: The root, created.
    """
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setattr(RecordedPathRule, "of_this_process", classmethod(lambda cls: cls((project,))))
    return project


@pytest.fixture()
def looked(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """
    Record every existence check, stat and read that reaches the file system through `Path`, and keep share paths
    from touching the network.

    Returns:
        List[str]: The paths looked at, as text.
    """
    seen: List[str] = []
    real_exists, real_stat, real_read = Path.exists, Path.stat, Path.read_text

    def exists(self: Path, *args: Any, **kwargs: Any) -> bool:
        seen.append(str(self))
        if RecordedPathRule.is_network(str(self)):
            return False
        return real_exists(self, *args, **kwargs)

    def stat(self: Path, *args: Any, **kwargs: Any) -> Any:
        seen.append(str(self))
        if RecordedPathRule.is_network(str(self)):
            raise FileNotFoundError(str(self))
        return real_stat(self, *args, **kwargs)

    def read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        seen.append(str(self))
        if RecordedPathRule.is_network(str(self)):
            raise FileNotFoundError(str(self))
        return real_read(self, *args, **kwargs)

    monkeypatch.setattr(Path, "exists", exists)
    monkeypatch.setattr(Path, "stat", stat)
    monkeypatch.setattr(Path, "read_text", read_text)
    return seen


def _sha(text: str) -> str:
    """The bind-time fingerprint of a source text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _record(path: str, sealed: str = "VALUE = 1\n") -> Dict[str, object]:
    """A custody payload that names one module at one path."""
    return {"module_targets": ["mod"], "module_to_path": {"mod": path},
            "physical_module_fingerprints": {"mod": _sha(sealed)}}


class TestTheRule:
    """The text-only rule."""

    def test_a_file_under_a_root_is_allowed(self, tmp_path: Path) -> None:
        """A file below the root, and the root itself."""
        rule = RecordedPathRule((tmp_path,))
        assert rule.allows(str(tmp_path / "a" / "b.py"))
        assert rule.allows(str(tmp_path))

    def test_a_sibling_that_shares_the_roots_spelling_is_refused(self, tmp_path: Path) -> None:
        """`<root>2` is not below `<root>`."""
        rule = RecordedPathRule((tmp_path / "project",))
        assert not rule.allows(str(tmp_path / "project2" / "a.py"))
        assert not rule.allows(str(tmp_path / "a.py"))

    def test_dots_that_climb_out_of_a_root_are_refused(self, tmp_path: Path) -> None:
        """`..` is folded before the path is compared."""
        rule = RecordedPathRule((tmp_path / "project",))
        assert not rule.allows(str(tmp_path / "project" / ".." / "secret.py"))
        assert rule.allows(str(tmp_path / "project" / "x" / ".." / "a.py"))

    def test_a_relative_path_is_taken_from_the_working_directory(
            self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Relative text is compared as the path it would open."""
        monkeypatch.chdir(tmp_path)
        rule = RecordedPathRule((tmp_path / "project",))
        assert rule.allows("project/a.py")
        assert not rule.allows("../project/a.py")

    def test_no_configured_root_means_the_working_directory(
            self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The same fallback as at bind time."""
        monkeypatch.chdir(tmp_path)
        rule = RecordedPathRule(None)
        assert rule.allows(str(tmp_path / "a.py"))
        assert not rule.allows(str(tmp_path.parent / "a.py"))

    @pytest.mark.parametrize("spelling", [s for s in SHARE_SPELLINGS if _portable(s)])
    def test_a_share_outside_the_roots_is_refused(self, tmp_path: Path, spelling: str) -> None:
        """Every spelling of a share or a device is refused when no root is that share."""
        assert not RecordedPathRule((tmp_path,)).allows(spelling)
        assert RecordedPathRule.is_network(spelling)

    def test_a_root_on_a_share_allows_that_share_only(self) -> None:
        """A project that lives on a share keeps working, and no other host is allowed."""
        rule = RecordedPathRule(("//some-host/share/project",))
        assert rule.allows("//some-host/share/project/pkg/a.py")
        assert not rule.allows("//other-host/share/project/a.py")
        assert not rule.allows("//some-host/share/other/a.py")

    @windows_only
    def test_case_and_slashes_do_not_matter_on_windows(self, tmp_path: Path) -> None:
        """Windows paths are compared as Windows folds them."""
        rule = RecordedPathRule((tmp_path,))
        assert rule.allows(str(tmp_path / "A.PY").upper().replace("\\", "/"))

    def test_a_root_that_is_not_a_path_is_rejected(self) -> None:
        """Roots are str or Path, as at bind time."""
        with pytest.raises(TypeError, match="str or Path"):
            RecordedPathRule((12,))

    @pytest.mark.parametrize("text", ["a.py", "/a/b.py", "C:\\a.py", "", "/", "\\"])
    def test_local_spellings_are_not_network(self, text: str) -> None:
        """One separator, a drive or a plain name is a local path."""
        assert not RecordedPathRule.is_network(text)

    def test_the_running_programs_roots_are_used(self, tmp_path: Path) -> None:
        """`of_this_process` reads the Crystallizer's configured roots."""
        reset_runtime_singletons()
        try:
            configuration = CrystallizerConfiguration().with_defaults()
            configuration.with_user_source_root_paths((tmp_path / "src",))
            configuration.activate()
            Crystallizer().activate(configuration)
            rule = RecordedPathRule.of_this_process()
            assert rule.allows(str(tmp_path / "src" / "a.py"))
            assert not rule.allows(str(tmp_path / "other" / "a.py"))
        finally:
            reset_runtime_singletons()


class TestTheDriftPreflight:
    """`SourceDriftStrategy`, which every analysis and every load runs."""

    def test_a_share_path_is_reported_and_never_looked_at(self, roots: Path, looked: List[str]) -> None:
        """The report names the share and the setting; nothing touched it."""
        findings = SourceDriftStrategy().analyze({"spell_crystal": {"s": _record("//some-host/share/a.py")}})
        [row] = findings
        assert row["severity"] == "warning"
        assert "network share" in row["detail"]
        assert "user_source_root_paths" in row["detail"]
        assert not [path for path in looked if RecordedPathRule.is_network(path)]

    def test_a_file_outside_the_roots_is_reported_and_never_read(
            self, roots: Path, tmp_path: Path, looked: List[str],
    ) -> None:
        """A local file elsewhere is not opened either."""
        outside = tmp_path / "elsewhere.py"
        outside.write_text("VALUE = 1\n", encoding="utf-8")
        [row] = SourceDriftStrategy().analyze({"spell_crystal": {"s": _record(str(outside))}})
        assert "is in a folder outside the user source roots" in row["detail"]
        assert str(outside) not in looked

    def test_a_file_under_the_roots_is_checked_as_before(self, roots: Path) -> None:
        """Unchanged is silent, edited warns, absent warns."""
        steady, edited = roots / "steady.py", roots / "edited.py"
        steady.write_text("VALUE = 1\n", encoding="utf-8")
        edited.write_text("VALUE = 2\n", encoding="utf-8")
        bundle = {"spell_crystal": {"a": _record(str(steady)), "b": _record(str(edited))}}
        bundle["spell_crystal"]["b"]["module_to_path"] = {"mod": str(edited)}
        details = [row["detail"] for row in SourceDriftStrategy().analyze(bundle)]
        assert any("user_source_drifted_since_seal" in detail for detail in details)
        assert not any("outside the user source roots" in detail for detail in details)

    def test_the_whole_analysis_leaves_a_share_untouched(self, roots: Path, looked: List[str]) -> None:
        """The default analyzer, as `analyze_formation` and `analyze_checkpoint` run it."""
        analyzer = PersistenceAnalyzer()
        try:
            report = analyzer.analyze({"spell_crystal": {"s": _record("//some-host/share/a.py")}})
        finally:
            analyzer.cleanup()
        assert any("network share" in row["detail"] for row in report["findings"])
        assert not [path for path in looked if RecordedPathRule.is_network(path)]


class TestTheImpactDriftView:
    """`ImpactEngine.describe_source_drift`, behind `analyze_impact` and the rooms' drift reads."""

    @pytest.mark.parametrize("path", ["//some-host/share/a.py", "elsewhere"])
    def test_a_refused_path_is_not_checked_and_never_looked_at(
            self, roots: Path, tmp_path: Path, looked: List[str], path: str,
    ) -> None:
        """The status says so, and the count names it."""
        named = path if path.startswith("//") else str(tmp_path / "elsewhere.py")
        engine = ImpactEngine({"s": _record(named)})
        try:
            drift = engine.describe_source_drift()
        finally:
            engine.cleanup()
        assert drift["statuses"] == {"mod": "not_checked"}
        assert drift["counts"]["not_checked"] == 1
        assert "mod" in drift["radii"]
        assert named not in looked
        assert not [seen for seen in looked if RecordedPathRule.is_network(seen)]

    def test_a_file_under_the_roots_is_unchanged_or_drifted(self, roots: Path) -> None:
        """Inside the roots the view reads as before."""
        steady = roots / "mod.py"
        steady.write_text("VALUE = 1\n", encoding="utf-8")
        engine = ImpactEngine({"s": _record(str(steady))})
        try:
            drift = engine.describe_source_drift()
        finally:
            engine.cleanup()
        assert drift["statuses"] == {"mod": "unchanged"}
        assert drift["counts"]["not_checked"] == 0


def _retained(path: str) -> Dict[str, object]:
    """A custody payload that retains one module's text, recorded at one path."""
    text = "MARKER = 'rebuilt from the record'\n"
    return {"user_module_sources": {"zz_recorded_only": {
        "module_path": path, "source_text": text, "source_sha256": _sha(text), "is_package": False,
    }}}


@pytest.fixture()
def no_leftover_module() -> Iterator[None]:
    """Take the rebuilt scratch module out again."""
    sys.modules.pop("zz_recorded_only", None)
    yield
    sys.modules.pop("zz_recorded_only", None)


class TestTheRebuild:
    """`rebuild_absent_user_modules`, which restore and graft share."""

    def _rebuild(self, path: str) -> tuple:
        """Run the rebuild and return (result, built, shortfalls)."""
        built: List[object] = []
        shortfalls: List[str] = []
        result = rebuild_absent_user_modules("sha", _retained(path), built.append, shortfalls.append)
        for module in built:
            module.cleanup()
        return result, built, shortfalls

    def test_a_share_outside_the_roots_is_neither_contacted_nor_run(
            self, roots: Path, looked: List[str], no_leftover_module: None,
    ) -> None:
        """The saved copy is not run, and the report says why and what to set."""
        result, built, shortfalls = self._rebuild("//some-host/share/zz_recorded_only.py")
        assert result is False and built == []
        assert "zz_recorded_only" not in sys.modules
        [reason] = shortfalls
        assert reason.startswith("user_module_not_rebuilt")
        assert "//some-host/share/zz_recorded_only.py" in reason
        assert "user_source_root_paths" in reason
        assert not [path for path in looked if RecordedPathRule.is_network(path)]

    def test_a_missing_local_file_is_rebuilt_as_before(
            self, roots: Path, tmp_path: Path, no_leftover_module: None,
    ) -> None:
        """A local path outside the roots with no file rebuilds from the record, as on a new machine."""
        result, built, shortfalls = self._rebuild(str(tmp_path / "gone" / "zz_recorded_only.py"))
        assert result is True and len(built) == 1
        assert shortfalls == ["user_module_rebuilt_synthetic_from_retained_source: zz_recorded_only"]

    def test_a_live_local_file_still_wins(self, roots: Path, tmp_path: Path, no_leftover_module: None) -> None:
        """A file that exists is never masked, inside the roots or not."""
        live = tmp_path / "zz_recorded_only.py"
        live.write_text("MARKER = 'live'\n", encoding="utf-8")
        result, built, shortfalls = self._rebuild(str(live))
        assert result is False and built == [] and shortfalls == []

    def test_a_share_that_is_a_root_is_looked_at(
            self, monkeypatch: pytest.MonkeyPatch, looked: List[str], no_leftover_module: None,
    ) -> None:
        """A project that lives on a configured share is asked for its file, and rebuilt when it has gone."""
        monkeypatch.setattr(
            RecordedPathRule, "of_this_process", classmethod(lambda cls: cls(("//some-host/share",))),
        )
        result, built, _shortfalls = self._rebuild("//some-host/share/zz_recorded_only.py")
        assert result is True and len(built) == 1
        assert [path for path in looked if RecordedPathRule.is_network(path)]
