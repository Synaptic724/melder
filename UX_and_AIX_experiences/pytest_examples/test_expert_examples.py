"""
Runs every expert example as a pytest row (same harness law as the
other tiers). Run on 3.14t:

    pytest UX_and_AIX_experiences/pytest_examples -v
"""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

import melder

EXAMPLES = sorted(
    (Path(__file__).parent.parent / "04_expert").glob("[0-9]*.py")
)


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(
        "ux_expert_example_" + path.stem, path
    )
    module = importlib.util.module_from_spec(spec)
    # Import law (run 3): register BEFORE exec - lessons may look
    # themselves up via sys.modules[__name__].
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.stem for p in EXAMPLES])
def test_expert_example_runs_green(path, capsys):
    module = _load(path)
    module.main()
    out = capsys.readouterr().out
    assert out.strip(), "examples narrate - silence means something broke"


@pytest.mark.parametrize("number", ["24", "27", "38"])
def test_a_lesson_that_loads_its_world_ended_with_a_refusal_as_a_script(number: str, tmp_path: Path) -> None:
    """
    Purpose:
        A person runs a lesson as a script. Its classes are in the file
        that was started then, and the load refused those (GitHub #515).
        Imported, as above, the same lessons went through.

    Contract:
        - Lessons 24, 27 and 38 save a world and load it back. Each ends
          without an error, and says that the world is back.
        - The process has a Melder folder of its own.

    Args:
        number: The number of the lesson.
        tmp_path: The folder that pytest makes for this test.
    """
    lesson = next(path for path in EXAMPLES if path.name.startswith(number))
    surroundings = dict(
        os.environ, MELDER_HOME=str(tmp_path), PYTHONPATH=str(Path(melder.__file__).resolve().parents[1]),
        PYTHONIOENCODING="utf-8",
    )
    ended = subprocess.run(
        [sys.executable, "-B", str(lesson)], cwd=tmp_path, env=surroundings, timeout=120, capture_output=True,
        text=True, encoding="utf-8",
    )
    assert ended.returncode == 0, ended.stderr
    said = {
        "24": "status: complete",
        "27": "load_checkpoint -> status: complete",
        "38": "Restore rebuilt named scopes with fresh IDs",
    }
    assert said[number] in ended.stdout
