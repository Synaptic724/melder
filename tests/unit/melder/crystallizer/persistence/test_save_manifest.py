"""
Unit: `SaveManifest` says what made a saved artifact and refuses one from another Python feature version (GitHub #625).
"""

import platform
import sys
from datetime import date

import pytest

from melder.__version__ import __version__
from melder.crystallizer.persistence.record_version import RecordVersion
from melder.crystallizer.persistence.save_manifest import SaveManifest

SERIES: str = "{0}.{1}".format(*sys.version_info[:2])
# A pre-release of the series after the running one, so that it is another series on every Python the tests run on.
NEXT_PRE_RELEASE: str = "{0}.{1}.0b2".format(sys.version_info[0], sys.version_info[1] + 1)


def test_a_manifest_names_what_runs_now() -> None:
    """The four values are the running Python and Melder, the record format and the day."""
    manifest = SaveManifest.current()

    assert manifest["python"] == platform.python_version()
    assert manifest["melder"] == __version__
    assert manifest["record_version"] == RecordVersion.CURRENT
    assert date.fromisoformat(manifest["made_on"]) <= date.today().replace(year=date.today().year + 1)
    assert set(manifest) == {"python", "melder", "record_version", "made_on"}


def test_stamp_puts_a_manifest_on_the_artifact() -> None:
    """The artifact that is passed in gets the key and is returned."""
    artifact = {"formation_name": "saved"}

    stamped = SaveManifest.stamp(artifact)

    assert stamped is artifact
    assert artifact[SaveManifest.KEY]["python"] == platform.python_version()


@pytest.mark.parametrize(
    "version_text, series", [("3.14.2", (3, 14)), ("3.15.0b2", (3, 15)), ("3.14", (3, 14))],
)
def test_python_series_is_the_first_two_numbers(version_text: str, series: tuple) -> None:
    """Patch releases and pre-releases belong to their series."""
    assert SaveManifest.python_series(version_text) == series


def test_python_series_refuses_a_text_without_two_numbers() -> None:
    """A manifest whose version can't be read is an error, not a guess."""
    with pytest.raises((ValueError, IndexError)):
        SaveManifest.python_series("3")


def test_an_artifact_without_a_manifest_is_read_and_said_to_name_none() -> None:
    """Saves from before 6.6.0 load; the caller reports that they name no Python."""
    assert SaveManifest.check_python(None, "formation 'old'") is False


@pytest.mark.parametrize("release", ["0", "99"])
def test_any_release_of_the_running_series_is_accepted(release: str) -> None:
    """The last number doesn't matter."""
    manifest = {"python": f"{SERIES}.{release}", "melder": "0.2.1"}

    assert SaveManifest.check_python(manifest, "formation 'mine'") is True


@pytest.mark.parametrize("saved", ["3.13.7", NEXT_PRE_RELEASE, "2.7.18"])
def test_another_series_is_refused_and_both_are_named(saved: str) -> None:
    """The error names what saved the artifact and what runs, and says nothing was built."""
    manifest = {"python": saved, "melder": "0.2.9"}

    with pytest.raises(RuntimeError) as refused:
        SaveManifest.check_python(manifest, "checkpoint '01X'")

    message = str(refused.value)
    assert message.startswith("checkpoint '01X' was saved under Python " + saved)
    assert platform.python_version() in message
    assert "Melder 0.2.9" in message
    assert "Nothing was built." in message
