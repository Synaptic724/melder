"""
Component: `ModuleFinder` finds what Python finds, and loads nothing on the way (GitHub #537).

Python's own search loads every package that it goes through. So both searches run in a process of their own, over the
standard library: first the one that loads nothing, and then Python's.
"""
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Dict, List

from melder.crystallizer.crystal_analysis import module_finder


def _compare(tmp_path: Path) -> Dict[str, List[str]]:
    """
    Look up every module in a package of the standard library, in a new process, without Melder and then with Python.

    Args:
        tmp_path: Where to put the program.

    Returns:
        Dict[str, List[str]]: `asked`, the names of the modules, `loaded`, what the first search has loaded, and
            `different`, the modules that Python found in another place, or that only Python found.
    """
    program = tmp_path / "compare.py"
    program.write_text(textwrap.dedent("""
        import importlib.util, json, os, pkgutil, sys, warnings

        warnings.simplefilter("ignore")
        alone = importlib.util.spec_from_file_location("module_finder", sys.argv[1])
        module_finder = importlib.util.module_from_spec(alone)
        alone.loader.exec_module(module_finder)
        library = os.path.dirname(os.__file__)
        left_out = {"test", "idlelib", "turtledemo", "site-packages", "ensurepip"}

        def below(folder, prefix):
            for found in pkgutil.iter_modules([folder], prefix):
                if found.name in left_out:
                    continue
                if prefix:
                    names.append(found.name)
                if found.ispkg:
                    below(os.path.join(folder, found.name.rpartition(".")[2]), found.name + ".")

        def place(spec):
            return None if spec is None else [spec.origin, list(spec.submodule_search_locations or ())]

        names = []
        below(library, "")
        before = set(sys.modules)
        here = {name: place(module_finder.ModuleFinder.find(name)) for name in names}
        loaded = sorted(set(sys.modules) - before)
        different = []
        for name in names:
            try:
                python = place(importlib.util.find_spec(name))
            except ImportError:
                continue  # Its package can't be loaded on this system, such as `curses` on Windows.
            if python != here[name]:
                different.append(f"{name}: {here[name]}, and Python: {python}")
        print(json.dumps({"asked": names, "loaded": loaded, "different": different}))
    """), encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-S", "-E", str(program), str(module_finder.__file__)],
        capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60, check=False,
    )
    assert ran.returncode == 0, ran.stderr
    told: Dict[str, List[str]] = json.loads(ran.stdout)
    return told


def test_it_finds_every_module_of_the_standard_library_where_python_finds_it(tmp_path: Path) -> None:
    """Several hundred modules, down to four levels deep. Nothing is loaded until Python looks for them itself."""
    told = _compare(tmp_path)

    assert len(told["asked"]) > 200 and "xml.dom.minidom" in told["asked"]
    assert told["loaded"] == []
    assert told["different"] == []
