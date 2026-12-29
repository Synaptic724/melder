"""
Shared helper for tests about installed packages: a folder that Python takes for site-packages (wave 4 of #497).

The packages in it are made up. Each has its modules, and a `.dist-info` folder that lists them, as pip writes it.
"""
import importlib
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Set

import pytest

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


class MadeUpSite:
    """
    A site-packages folder of its own for one test.

    Contract:
        - Its packages can be imported, and `importlib.metadata` finds them beside the real ones.
        - A `SpellCodeDigest` takes what is in it for installed code.
        - `end()` forgets every module of its packages, also one that another module has imported. The fixture's
          `monkeypatch` undoes the rest.
    """

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Make the folder, and put it in front of Python's search path.

        Args:
            folder: Where to make it.
            monkeypatch: Undoes the changes to the search path and to the digest.
        """
        self.folder: Path = folder / "site-packages"
        self.folder.mkdir()
        self._first_names: Set[str] = set()
        monkeypatch.syspath_prepend(str(self.folder))
        real = SpellCodeDigest._discover_site_roots()
        root = str(self.folder.resolve()) + ("\\" if sys.platform == "win32" else "/")
        monkeypatch.setattr(SpellCodeDigest, "_discover_site_roots", staticmethod(lambda: (root, *real)))

    def install(self, name: str, version: str, files: Dict[str, str], listed: bool = True) -> None:
        """
        Install a package, or another version of it.

        Args:
            name: Its install name.
            version: Its version.
            files: The path of each file in the folder, and its text.
            listed: False leaves out the list of its files, as some other installers do.
        """
        for old in self.folder.glob(f"{name.replace('-', '_')}-*.dist-info"):
            shutil.rmtree(old)
        info = self.folder / f"{name.replace('-', '_')}-{version}.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8")
        for path, text in files.items():
            (self.folder / path).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / path).write_text(text, encoding="utf-8")
            self._first_names.add(path.split("/")[0].removesuffix(".py"))
        if listed:
            rows = [f"{info.name}/METADATA,,", *(f"{path},sha256=made-up,1" for path in files), f"{info.name}/RECORD,,"]
            (info / "RECORD").write_text("\n".join(rows) + "\n", encoding="utf-8")
        else:
            (info / "top_level.txt").write_text("\n".join({path.split("/")[0] for path in files}) + "\n",
                                                encoding="utf-8")
        importlib.invalidate_caches()

    def add_loose(self, name: str) -> None:
        """
        Put an empty module into the folder that no package lists, like somebody who copies one there by hand.

        Args:
            name: Its name.
        """
        (self.folder / f"{name}.py").write_text("", encoding="utf-8")
        self._first_names.add(name)
        importlib.invalidate_caches()

    def load(self, module: str) -> Any:
        """
        Import a module, as a program would.

        Args:
            module: Its name.

        Returns:
            Any: The module.
        """
        return importlib.import_module(module)

    def reload(self, module: str) -> Any:
        """
        Load a module again, as a program does after an upgrade.

        Args:
            module: The name of a module that has been imported.

        Returns:
            Any: The same module object, with what is in its file now.
        """
        return importlib.reload(sys.modules[module])

    def end(self) -> None:
        """Forget every module that was imported from the folder, whoever has imported it."""
        for module in [name for name in sys.modules if name.partition(".")[0] in self._first_names]:
            del sys.modules[module]
        self._first_names.clear()
