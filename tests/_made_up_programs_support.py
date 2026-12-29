"""
Shared helper for tests about modules that a program imports late, or never (GitHub #537).

The modules are made up. Each one leaves a mark beside its file when its code runs. So a test sees what has run, also
when the module failed, or isn't in `sys.modules` any more.
"""
import importlib
import sys
from pathlib import Path
from types import ModuleType
from typing import ClassVar, Dict, List, Set

import pytest


class MadeUpProgram:
    """
    The modules of one program, in a folder of its own.

    Contract:
        - Python finds its modules, and the folder is the working directory. So the Crystallizer takes them for the
          user's own.
        - `ran()` names the modules whose code has run so far.
        - `forget()` takes them out of `sys.modules`, as in a new process. The fixture calls it at the end, and its
          `monkeypatch` undoes the rest.
    """

    MARK: ClassVar[str] = "open(__file__ + '.ran', 'w').close()\n"

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Make the folder, and go into it.

        Args:
            folder: Where to make it.
            monkeypatch: Undoes the changes to the search path and the working directory.
        """
        self.folder: Path = folder / "program"
        self.folder.mkdir()
        self._first_names: Set[str] = set()
        monkeypatch.syspath_prepend(str(self.folder))
        monkeypatch.chdir(self.folder)

    def write(self, files: Dict[str, str]) -> None:
        """
        Add modules, or write them anew.

        Args:
            files: The path of each file in the folder, and its text.
        """
        for path, text in files.items():
            file = self.folder / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(self.MARK + text, encoding="utf-8")
            self._first_names.add(path.split("/")[0].removesuffix(".py"))
        importlib.invalidate_caches()

    def load(self, module: str) -> ModuleType:
        """
        Import a module, as the program would.

        Args:
            module: Its name.

        Returns:
            ModuleType: The module.
        """
        return importlib.import_module(module)

    def modules(self) -> List[str]:
        """
        Name every module that was written.

        Returns:
            List[str]: The names, in alphabetical order.
        """
        return sorted(self._name_of(file) for file in self.folder.rglob("*.py"))

    def ran(self) -> List[str]:
        """
        Name the modules whose code has run.

        Returns:
            List[str]: The names, in alphabetical order.
        """
        return sorted(self._name_of(mark.with_suffix("")) for mark in self.folder.rglob("*.ran"))

    def forget(self) -> None:
        """Take its modules out of `sys.modules`, and take their marks away."""
        for name in [name for name in sys.modules if name.partition(".")[0] in self._first_names]:
            del sys.modules[name]
        for mark in list(self.folder.rglob("*.ran")):
            mark.unlink()

    def _name_of(self, file: Path) -> str:
        """
        Return the name of the module in a file.

        Args:
            file: The file, in this folder.

        Returns:
            str: Such as `shop.heavy`, and `shop` for `shop/__init__.py`.
        """
        parts = file.relative_to(self.folder).with_suffix("").parts
        return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
