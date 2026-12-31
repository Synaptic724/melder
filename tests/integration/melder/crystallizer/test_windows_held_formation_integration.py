"""
Windows only: a formation is saved while another program has its file open (GitHub #540).

Windows refuses to put a new file in the place of one that somebody has open, such as a second program that saves or
reads it, or a virus scanner. A save tries again, and until then it gave up after 0.28 seconds. On a busy machine, a
program can be paused for longer than that while it has the file.

Nothing is made up here: the file is held with Python's `open()`, and Windows itself refuses. When the file is let go
depends on the number of refusals, and not on the time.
"""
import json
import sys
from pathlib import Path
from typing import Iterator, List

import pytest

from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.utilities.custom_exceptions.storage_folder_error import StorageFolderError
from melder.utilities.storage import rename_when_free as rename_module
from melder.utilities.storage.storage_folders import StorageFolders

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows only: no other system refuses such a rename."),
]


class HeldFormation:
    """
    A saved formation whose file is held open, and a clock that counts the pauses of a save without waiting.

    Contract:
        - `pauses` has how long the save wanted to wait before each further try.
        - The file is let go after `lets_go_after` pauses, and at the end of the test.
    """

    def __init__(self, home: Path, lets_go_after: int) -> None:
        """
        Save the formation once, and open its file.

        Args:
            home: The folder that stands for the home of everything Melder stores.
            lets_go_after: After how many refusals the file is closed.
        """
        self.cache: CrystallizerCache = CrystallizerCache(StorageFolders(home))
        self.cache.store_formation("default", "nightly", {"turn": 0})
        self.file: Path = home / "data" / "default" / "__formations__" / "nightly.json"
        self.pauses: List[float] = []
        self._lets_go_after: int = lets_go_after
        self._handle = self.file.open("rb")

    def cleanup(self) -> None:
        """Let the file go, also when it's gone already, and end the cache."""
        self._handle.close()
        self.cache.cleanup()

    def sleep(self, seconds: float) -> None:
        """
        Stand in for `time.sleep` in a save: count the pause, and let the file go when it's time.

        Args:
            seconds: How long the save wants to wait.
        """
        self.pauses.append(seconds)
        if len(self.pauses) == self._lets_go_after:
            self._handle.close()


@pytest.fixture
def held(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[HeldFormation]:
    """Hold a formation for the number of refusals that the test asks for, and let go of everything afterward."""
    formation = HeldFormation(tmp_path, lets_go_after=request.param)
    monkeypatch.setattr(rename_module.time, "sleep", formation.sleep)
    yield formation
    formation.cleanup()


@pytest.mark.parametrize("held", [1, 8, 20], indirect=True)
def test_a_save_gave_up_while_another_program_had_the_file_for_a_moment(held: HeldFormation) -> None:
    """It takes the old one's place as soon as the file is free. Until 0.2.8369, the eighth refusal was final."""
    held.cache.store_formation("default", "nightly", {"turn": 1})

    assert json.loads(held.file.read_text(encoding="utf-8"))["turn"] == 1
    assert [path.name for path in held.file.parent.iterdir()] == ["nightly.json"], "no unfinished file is left"


@pytest.mark.parametrize("held", [10_000], indirect=True)
def test_a_save_that_stays_refused_raises_after_three_seconds(held: HeldFormation) -> None:
    """The error names the folder and the way out. The old formation is whole, and no unfinished file is left."""
    with pytest.raises(StorageFolderError, match="MELDER_HOME") as refused:
        held.cache.store_formation("default", "nightly", {"turn": 1})

    assert sum(held.pauses) == pytest.approx(3.0)
    assert str(held.file.parent) in str(refused.value)
    assert json.loads(held.file.read_text(encoding="utf-8"))["turn"] == 0
    assert [path.name for path in held.file.parent.iterdir()] == ["nightly.json"]
