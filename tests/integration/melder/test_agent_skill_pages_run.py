"""
Every python block in the skill that ships with the package runs on its own, against this checkout.

A block is a whole program, so a page can't teach code that no longer works.
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

import pytest

import melder as md


def _blocks() -> List[Tuple[str, int, str]]:
    """
    Collect the python blocks of every page that ships for agents.

    Returns:
        List[Tuple[str, int, str]]: The page's path under `.agents`, the block's number in it from 1, and its code.
    """
    agents = md.__skills__.path.parent
    found = []
    for file in sorted(agents.rglob("*.md")):
        text = file.read_text(encoding="utf-8")
        for number, code in enumerate(re.findall(r"^```python\n(.*?)^```", text, re.M | re.S), 1):
            found.append((file.relative_to(agents).as_posix(), number, code))
    return found


@pytest.mark.parametrize(
    ("page", "number", "code"),
    _blocks(),
    ids=[f"{page}#{number}" for page, number, _ in _blocks()],
)
def test_a_block_of_a_page_runs_on_its_own(page: str, number: int, code: str, tmp_path: Path) -> None:
    """The block exits cleanly in a fresh interpreter that imports this checkout."""
    script = tmp_path / "block.py"
    script.write_text(code, encoding="utf-8")
    source = str(Path(md.__file__).resolve().parents[1])
    environment = dict(os.environ, PYTHONPATH=source, MELDER_HOME=str(tmp_path / "home"))

    completed = subprocess.run(
        [sys.executable, str(script)], cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=60,
    )

    assert completed.returncode == 0, f"{page}, block {number}:\n{completed.stderr[-2000:]}"
