"""
Unit tests for distribution provenance (finishing slice 1): the
site-package harvest verb and the result channel it feeds.

Since 0.2.8365 the verb asks `InstalledPackages`, as the spell_id does (GitHub #523).
"""
import importlib.metadata
from pathlib import Path
from typing import Callable, Iterable, Iterator, List

import pytest

from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.crystallizer.crystal_analysis.crystal_analysis_result import (
    CrystalAnalysisResult,
)
from melder.crystallizer.crystal_analysis.custody.site_package_custody_strategy import (
    SitePackageCustodyStrategy,
)
from tests._made_up_packages_support import MadeUpSite


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpSite]:
    """Two packages that are both installed under `cloudy`, as Google's are under `google`."""
    made_up = MadeUpSite(tmp_path, monkeypatch)
    made_up.install("cloudy-api-core", "2.0", {"cloudy/api_core/__init__.py": "class Core:\n    pass\n"})
    made_up.install("cloudy-storage", "3.5", {"cloudy/storage/__init__.py": "class Client:\n    pass\n"})
    yield made_up
    made_up.end()


@pytest.mark.parametrize("module, package, version", [
    ("cloudy.api_core", "cloudy-api-core", "2.0"),
    ("cloudy.storage", "cloudy-storage", "3.5"),
])
def test_a_module_names_its_own_package_and_not_the_first_one_under_that_name(
        site: MadeUpSite, module: str, package: str, version: str,
) -> None:
    """Until 0.2.8364, both modules named `cloudy-api-core`, the first of the two in the alphabet (GitHub #523)."""
    site.load(module)
    strategy = SitePackageCustodyStrategy((site.folder.resolve(),))

    payload = strategy.harvest_provenance(module_name=module, module_path=None)

    assert payload == {
        "distribution_name": package, "distribution_version": version, "all_distributions": [package],
        "top_level": "cloudy",
    }
    strategy.cleanup()


def test_a_module_that_is_not_loaded_names_its_own_package_too(site: MadeUpSite) -> None:
    """A bind loads no module any more (GitHub #537), so the record hands over the file that it has found."""
    strategy = SitePackageCustodyStrategy((site.folder.resolve(),))

    payload = strategy.harvest_provenance(
        module_name="cloudy.storage", module_path=(site.folder / "cloudy" / "storage" / "__init__.py").resolve(),
    )

    assert payload is not None
    assert (payload["distribution_name"], payload["distribution_version"]) == ("cloudy-storage", "3.5")
    strategy.cleanup()


def test_two_modules_under_one_first_name_keep_their_answers_apart(site: MadeUpSite) -> None:
    """What was found for the first one isn't given to the second one, in either order, and not when asked again."""
    for module in ("cloudy.api_core", "cloudy.storage"):
        site.load(module)
    strategy = SitePackageCustodyStrategy((site.folder.resolve(),))
    asked = ["cloudy.storage", "cloudy.api_core", "cloudy.storage", "cloudy.api_core"]

    payloads = [strategy.harvest_provenance(module_name=module, module_path=None) for module in asked]

    assert [payload["distribution_name"] for payload in payloads if payload is not None] == [
        "cloudy-storage", "cloudy-api-core", "cloudy-storage", "cloudy-api-core",
    ]
    strategy.cleanup()


def test_a_payload_that_its_reader_changes_never_changes_the_next_one(site: MadeUpSite) -> None:
    """Each harvest returns a new dict with a new list in it."""
    site.load("cloudy.storage")
    strategy = SitePackageCustodyStrategy((site.folder.resolve(),))
    first = strategy.harvest_provenance(module_name="cloudy.storage", module_path=None)
    assert first is not None
    names = first["all_distributions"]
    assert isinstance(names, list)
    names.append("written by the reader")
    first["distribution_name"] = "written by the reader"

    second = strategy.harvest_provenance(module_name="cloudy.storage", module_path=None)

    assert second is not None
    assert second["distribution_name"] == "cloudy-storage"
    assert second["all_distributions"] == ["cloudy-storage"]
    strategy.cleanup()


def test_a_package_named_like_its_import_is_found_without_a_search_of_all_packages(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """That search took most of the first save of a class from an installed package."""
    searches: List[int] = []
    search: Callable[..., Iterable[importlib.metadata.Distribution]] = importlib.metadata.distributions

    def counted(**chosen: str) -> Iterable[importlib.metadata.Distribution]:
        """Search as usual, and write it down when it's for all of them, and not for one by its name."""
        if not chosen:
            searches.append(1)
        return search(**chosen)

    monkeypatch.setattr(importlib.metadata, "distributions", counted)
    strategy = SitePackageCustodyStrategy(tuple())

    payload = strategy.harvest_provenance(module_name="pytest", module_path=None)

    assert payload is not None
    assert payload["distribution_name"] == "pytest"
    assert searches == []
    strategy.cleanup()


def test_a_package_whose_file_list_cannot_be_read_is_recorded_as_none(site: MadeUpSite) -> None:
    """The record of a class must never break the bind that makes it."""
    site.install("unreadable", "1.0", {"unreadable/__init__.py": "class Thing:\n    pass\n"})
    (site.folder / "unreadable-1.0.dist-info" / "RECORD").write_bytes(b"\xff\xfe\x81,,\n")
    site.load("unreadable")
    strategy = SitePackageCustodyStrategy((site.folder.resolve(),))

    assert strategy.harvest_provenance(module_name="unreadable", module_path=None) is None
    strategy.cleanup()


def test_a_borrowed_lookup_goes_on_after_the_strategy_and_an_own_one_ends_with_it(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Aether's `InstalledPackages` serves every save, so no single one may end it."""
    ended: List[InstalledPackages] = []
    end = InstalledPackages.cleanup

    def noted(packages: InstalledPackages) -> None:
        """Write down who is ended, and end it."""
        ended.append(packages)
        end(packages)

    monkeypatch.setattr(InstalledPackages, "cleanup", noted)
    borrowed = InstalledPackages()
    borrower = SitePackageCustodyStrategy(tuple(), borrowed)
    borrower.cleanup()
    borrower.cleanup()
    assert ended == []
    assert borrowed.package_of("pytest").startswith("pytest==")

    alone = SitePackageCustodyStrategy(tuple())
    alone.cleanup()
    alone.cleanup()
    assert len(ended) == 1 and ended[0] is not borrowed
    borrowed.cleanup()


def test_harvest_provenance_resolves_an_installed_distribution():
    """
    Contract:
        A module provided by a real installed distribution resolves to
        {distribution_name, distribution_version, all_distributions,
        top_level} - pytest itself is the deterministic fixture (this
        suite cannot run without it installed).
    """
    strategy = SitePackageCustodyStrategy(tuple())
    payload = strategy.harvest_provenance(
        module_name="pytest", module_path=None
    )
    assert payload is not None
    assert payload["distribution_name"] == "pytest"
    assert isinstance(payload["distribution_version"], str)
    assert "pytest" in payload["all_distributions"]
    assert payload["top_level"] == "pytest"
    strategy.cleanup()


def test_harvest_provenance_uses_the_top_level_name_for_submodules():
    """
    Contract:
        A module that isn't loaded has no file to go by, so the package
        with the import's own first name is taken: a dotted submodule of
        an installed distribution resolves to the same distribution.
    """
    strategy = SitePackageCustodyStrategy(tuple())
    payload = strategy.harvest_provenance(
        module_name="pytest.somewhere.deep", module_path=None
    )
    assert payload is not None
    assert payload["distribution_name"] == "pytest"
    assert payload["top_level"] == "pytest"
    strategy.cleanup()


def test_harvest_provenance_unresolvable_is_honest_none():
    """
    Contract:
        A top-level that maps to no installed distribution (vendored
        tree, path-hacked import) returns None - never a guess, never
        an exception (provenance must not break a bind-time walk).
    """
    strategy = SitePackageCustodyStrategy(tuple())
    payload = strategy.harvest_provenance(
        module_name="zz_no_such_distribution_xyz.mod", module_path=None
    )
    assert payload is None
    strategy.cleanup()


def test_harvest_provenance_refuses_after_cleanup():
    """
    Contract:
        The verb enforces the live-object law: a cleaned strategy
        raises instead of answering from torn-down state.
    """
    strategy = SitePackageCustodyStrategy(tuple())
    strategy.cleanup()
    with pytest.raises(RuntimeError):
        strategy.harvest_provenance(module_name="pytest", module_path=None)


def test_result_channel_records_describes_and_detaches():
    """
    Contract:
        record_distribution_provenance lands the payload; the property
        and describe() both emit it under "distribution_provenance";
        emitted copies are detached (mutation never leaks back).
    """
    result = CrystalAnalysisResult()
    result.record_distribution_provenance(
        "requests",
        {"distribution_name": "requests", "distribution_version": "2.0"},
    )
    emitted = result.distribution_provenance
    assert emitted["requests"]["distribution_name"] == "requests"
    described = result.describe()
    assert described["distribution_provenance"]["requests"][
        "distribution_version"
    ] == "2.0"
    emitted["requests"]["distribution_name"] = "mutated"
    assert (
        result.distribution_provenance["requests"]["distribution_name"]
        == "requests"
    )
    result.cleanup()


# --- Walk-level contract tests: the whole chain, not unit crumbs -------

import pytest as pytest_module  # the deterministic installed-dist fixture

from melder.crystallizer.crystal_analysis.crystal_analyzer import (
    CrystalAnalyzer,
)
from melder.crystallizer.crystal_analysis.custody.binary_unknown_custody_strategy import (
    BinaryUnknownCustodyStrategy,
)


def test_walk_records_provenance_and_refold_keeps_parity(tmp_path):
    """
    Contract (the whole slice-1 chain in one walk):
        A real tmp module that imports a REAL installed site-package
        module (pytest, rooted deterministically via its actual parent
        directory - no path-text luck) walks to: (a) site_package
        classification, (b) an always-on provenance row naming the
        pytest distribution and its installed version, (c) a describe()
        payload carrying the row, and (d) analyze_payload REFOLD parity
        - the MR re-analysis seam sees byte-equal provenance with no
        live modules present.
    """
    package_dir = tmp_path / "provpkg"
    package_dir.mkdir()
    (package_dir / "__init__.py").write_text("", encoding="utf-8")
    (package_dir / "rootmod.py").write_text(
        "import pytest\n\nclass Root:\n    pass\n", encoding="utf-8"
    )
    site_root = Path(pytest_module.__file__).resolve().parent.parent
    analyzer = CrystalAnalyzer(
        user_source_root_paths=(tmp_path.resolve(),),
        site_package_root_paths=(site_root,),
    )
    try:
        result = analyzer.analyze_spell_root(
            root_module_name="provpkg.rootmod",
            root_module_obj=None,
            root_module_path=package_dir / "rootmod.py",
        )
        provenance = result.distribution_provenance
        assert "pytest" in provenance, provenance
        row = provenance["pytest"]
        assert row["distribution_name"] == "pytest"
        assert row["distribution_version"] == pytest_module.__version__
        # Refold parity: a historical payload re-derives the SAME rows.
        payload = result.describe()
        refolded = analyzer.analyze_payload(payload)
        try:
            assert refolded.distribution_provenance == provenance
        finally:
            refolded.cleanup()
        result.cleanup()
    finally:
        analyzer.cleanup()


def test_an_analysis_names_the_packages_with_the_lookup_that_it_was_given(site: MadeUpSite, tmp_path: Path) -> None:
    """The analyzer hands the lookup on to its site-package strategy, and doesn't end it."""
    site.load("cloudy.storage")
    source = tmp_path / "uses_cloudy_storage.py"
    source.write_text("import cloudy.storage\n\n\nclass Root:\n    pass\n", encoding="utf-8")
    packages = InstalledPackages()
    analyzer = CrystalAnalyzer(
        user_source_root_paths=(tmp_path.resolve(),), site_package_root_paths=(site.folder.resolve(),),
        installed_packages=packages,
    )

    result = analyzer.analyze_spell_root(
        root_module_name="uses_cloudy_storage", root_module_obj=None, root_module_path=source,
    )

    assert result.distribution_provenance["cloudy.storage"]["distribution_name"] == "cloudy-storage"
    result.cleanup()
    analyzer.cleanup()
    assert packages.package_of("cloudy.storage") == "cloudy-storage==3.5"
    packages.cleanup()


def test_binary_identity_hashes_real_bytes_and_scopes_by_extension(
        tmp_path,
):
    """
    Contract (slice 2, against real file bytes):
        A .pyd leaf yields {binary_path, binary_sha256, top_level} with
        the sha256 of the ACTUAL bytes (verified independently via
        hashlib); a .py path and a pathless module yield None (the
        honest-leaf law untouched for everything non-binary); a
        vanished file still yields its path identity with sha None
        (the path IS identity; half-answer beats silence).
    """
    import hashlib

    binary_path = tmp_path / "native_ext.pyd"
    binary_bytes = b"\x7fELFfake-native-bytes\x00\x01\x02"
    binary_path.write_bytes(binary_bytes)
    strategy = BinaryUnknownCustodyStrategy()
    payload = strategy.harvest_binary_identity(
        module_name="native_ext.sub", module_path=binary_path
    )
    assert payload is not None
    assert payload["binary_sha256"] == hashlib.sha256(
        binary_bytes
    ).hexdigest()
    assert payload["top_level"] == "native_ext"
    assert payload["binary_path"].endswith("native_ext.pyd")

    plain_py = tmp_path / "plain.py"
    plain_py.write_text("x = 1\n", encoding="utf-8")
    assert strategy.harvest_binary_identity(
        module_name="plain", module_path=plain_py
    ) is None
    assert strategy.harvest_binary_identity(
        module_name="ghost", module_path=None
    ) is None

    vanished = tmp_path / "gone.so"
    vanished.write_bytes(b"x")
    vanished.unlink()
    ghost_payload = strategy.harvest_binary_identity(
        module_name="gone", module_path=vanished
    )
    assert ghost_payload is not None
    assert ghost_payload["binary_sha256"] is None
    strategy.cleanup()
