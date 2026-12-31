"""
The loader for Melder's own built files, which runs while `melder` is imported (0.2.8354, GitHub #488 and #506).

Its bundles are only there for speed. So nothing about them may ever stop an import.
"""
import gc
import warnings
from pathlib import Path
from typing import List

import pytest

from melder.utilities.caching_system.asset_cache import cache_path_for, hydrate
from melder.utilities.storage.storage_folders import StorageFolders


@pytest.fixture()
def manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Stand for the committed file that a bundle is made from, with a home of its own for the bundle."""
    monkeypatch.setenv("MELDER_HOME", str(tmp_path / "home"))
    path = tmp_path / "manifest.py"
    path.write_text("ENTRIES = 1\n", encoding="utf-8")
    return path


def _load(manifest: Path, built: List[str], payload: object = "the payload") -> object:
    """
    Load the asset once, and note whether it had to be built.

    Args:
        manifest: The file that it's made from.
        built: Gets one entry for each time that it was built.
        payload: What building gives.

    Returns:
        object: What the loader handed out.
    """
    def build() -> object:
        """Build it, which the bundle is there to avoid."""
        built.append("built")
        return payload

    return hydrate("some_asset", str(manifest), build)


@pytest.mark.parametrize("asset_name", ["bind_guard", "agent_documentation"])
def test_a_bundle_lies_in_the_cache_folder_and_never_beside_its_source(asset_name: str, tmp_path: Path) -> None:
    """A bundle is made by one interpreter and read by the same one, so it can't be shipped with the package."""
    path = Path(cache_path_for(asset_name, StorageFolders(tmp_path)))

    assert path.name == "{0}.meldercache".format(asset_name)
    assert path.parent.parent == StorageFolders(tmp_path).cache_folder
    assert "_build_assets" not in path.parts


def test_the_second_load_reads_the_bundle(manifest: Path) -> None:
    """The first load builds and saves. The next one builds nothing."""
    built: List[str] = []

    assert [_load(manifest, built), _load(manifest, built)] == ["the payload", "the payload"]
    assert built == ["built"]


def test_a_changed_manifest_or_a_broken_bundle_is_built_again(manifest: Path) -> None:
    """The committed file is the truth. A bundle of an older one, or one that nobody can read, is made anew."""
    built: List[str] = []
    _load(manifest, built)
    manifest.write_text("ENTRIES = 200\n", encoding="utf-8")

    assert _load(manifest, built, payload="the new one") == "the new one"
    Path(cache_path_for("some_asset", StorageFolders())).write_bytes(b"broken")
    assert _load(manifest, built, payload="the new one") == "the new one"
    assert _load(manifest, built) == "the new one", "it was saved again"
    assert len(built) == 3


@pytest.mark.parametrize("home", ["somewhere/relative", "a_file"])
def test_a_home_that_cannot_be_used_only_costs_the_cache(
        home: str,
        manifest: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A wrong variable and a folder that can't be made both mean: build it every time, and say nothing."""
    monkeypatch.chdir(manifest.parent)
    (manifest.parent / "a_file").write_text("x", encoding="utf-8")
    monkeypatch.setenv("MELDER_HOME", home if home == "somewhere/relative" else str(manifest.parent / home))
    built: List[str] = []

    assert [_load(manifest, built), _load(manifest, built)] == ["the payload", "the payload"]

    assert len(built) == 2
    assert sorted(path.name for path in manifest.parent.iterdir()) == ["a_file", "manifest.py"]


def test_a_loaded_bundle_was_left_open(manifest: Path) -> None:
    """Python closed it at some later time, and said so in a ResourceWarning (GitHub #506)."""
    built: List[str] = []
    _load(manifest, built)

    with warnings.catch_warnings(record=True) as complaints:
        warnings.simplefilter("always", ResourceWarning)
        _load(manifest, built)
        gc.collect()

    assert complaints == []
    assert built == ["built"]
