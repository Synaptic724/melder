"""Pytest configuration for Melder tests."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

# No test writes into the folders of the person who runs it (0.2.8354, GitHub #488). Every process of a run has a home
# of its own, and the programs that a test starts inherit it. It has to be set here, at the top, because the import of
# melder reads it, and a conftest further down imports melder.
os.environ["MELDER_HOME"] = os.path.realpath(tempfile.mkdtemp(prefix="melder_tests_"))
# It goes when the process ends. Windows may still hold a file of a program that a test left behind.
atexit.register(shutil.rmtree, os.environ["MELDER_HOME"], ignore_errors=True)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_PATH = PROJECT_ROOT / "src"

if SRC_PATH.exists():
    src_as_str = str(SRC_PATH)
    if src_as_str not in sys.path:
        sys.path.insert(0, src_as_str)

# The tests tree is a NAMESPACE package (no __init__.py anywhere), so
# `import tests.mocks...` and the tests/_*_support modules resolve only
# when the project root is importable. `python -m pytest` gets this for
# free via the cwd; a bare `pytest` invocation does not - insert the root
# explicitly so both invocations behave identically.
PROJECT_ROOT_AS_STR = str(PROJECT_ROOT)
if PROJECT_ROOT_AS_STR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_AS_STR)
