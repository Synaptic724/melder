"""
Find a module without loading it (GitHub #537).

Python's `importlib.util.find_spec("shop.heavy.draw")` loads `shop.heavy`, to learn where its modules lie. So whoever
only wants to know where a module is runs code with it.
"""

import importlib.util
import pkgutil
import sys
import types
from importlib.machinery import ModuleSpec, PathFinder
from typing import Iterable, List, Optional


class ModuleFinder:
    """
    Say where a module lies, and load nothing.

    Purpose:
        The Crystallizer records which modules a class needs, also those that its program imports late or never, such as
        under `if TYPE_CHECKING:`. For `from shop.heavy import draw` it has to know whether `draw` is a module of its
        own. Until 0.2.8365 it asked Python's `find_spec`, which loaded `shop.heavy`. So a bind ran code that nobody
        had asked for: a script ended the program, and a module that another thread was loading held up the bind.

    Contract:
        - `find(name)` gives the spec that an import of that name would use, or None when there is no such module.
        - Neither the module nor one of its packages is loaded, and `sys.modules` stays as it is. An import hook of
          somebody else is asked as Python asks it, and can do what it likes.
        - A package that is loaded says itself where its modules lie, by its `__path__`, because it can have changed
          that. One that isn't loaded is found first, from the top down, and its modules lie where Python would look
          when it loads it.
        - So a module that only comes into being when another one is loaded, such as `six.moves`, isn't found before.

    Threading / Concurrency:
        No state and no lock. It doesn't wait for a module that another thread is loading.

    Lifecycle / Cleanup:
        Never made into an object. It holds nothing.

    Registration:
        MELDER KERNEL - guarded. Static methods that the crystal analysis calls; never bound as a spell.

    Subsystem Context:
        The one place in the `crystal_analysis` subsystem that asks the import system about a name.
        `FromImportStatementStrategy` asks whether an imported name is a module, `CrystalAnalyzer` where a module lies
        that isn't loaded, and `HydrationStrategy` whether the module of a saved class is there.

    System Context:
        A bind and the check before a load only look at the modules of a program. They load none that the program hasn't
        loaded.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Find a module as an import would, and load nothing. Melder kernel machinery: read it to
        understand the runtime, do not drive it directly.
    """

    __slots__ = ()

    @staticmethod
    def find(name: str) -> Optional[ModuleSpec]:
        """
        Find a module as an import would, and load nothing.

        Contract:
            For a loaded module, it's the spec that this one was loaded with. Otherwise the answer is worked out anew at
            each call. Python remembers what is in a folder until the folder changes.

        Args:
            name: The full name of the module, such as `shop.heavy.draw`.

        Returns:
            Optional[ModuleSpec]: Where it lies and how it's loaded. None when it isn't there, when a loaded module has
                no spec, such as the file that was started, or when an import of it would fail: a hook doesn't allow it,
                or a folder can't be read.
        """
        try:
            package = name.rpartition(".")[0]
            if not package or name in sys.modules:
                return importlib.util.find_spec(name)
            places = ModuleFinder._places_of(package)
            return None if places is None else ModuleFinder._find_in_package(name, places)
        except (ImportError, OSError, ValueError):
            return None

    @staticmethod
    def _places_of(package: str) -> Optional[Iterable[str]]:
        """
        Return the folders that a package looks for its modules in.

        Contract:
            Reads the `__path__` of a loaded package from its own names, and doesn't call a `__getattr__` that it has.

        Args:
            package: The package's full name.

        Returns:
            Optional[Iterable[str]]: Folders and zip files. None when there is no such module, or when it isn't a
                package.
        """
        loaded = sys.modules.get(package)
        if isinstance(loaded, types.ModuleType):
            return loaded.__dict__.get("__path__")
        found = ModuleFinder.find(package)
        return None if found is None else found.submodule_search_locations

    @staticmethod
    def _find_in_package(name: str, places: Iterable[str]) -> Optional[ModuleSpec]:
        """
        Ask every import hook for a module of a package, in Python's order.

        Contract:
            Python's own finder for folders isn't asked, but replaced by `_find_in_places`. For a folder without
            `__init__.py`, it looks for the parent in `sys.modules`, which isn't there. A hook that builds on it fails
            with a `KeyError` then, and the next one is asked. So is the next one after a hook for old versions of
            Python, which has no `find_spec`.

        Args:
            name: The full name of the module.
            places: Where the modules of its package lie.

        Returns:
            Optional[ModuleSpec]: The answer of the first hook that knows it, or None.
        """
        for hook in sys.meta_path:
            find_spec = ModuleFinder._find_in_places if hook is PathFinder else getattr(hook, "find_spec", None)
            if find_spec is None:
                continue
            try:
                found = find_spec(name, places)
            except KeyError:
                continue
            if found is not None:
                return found
        return None

    @staticmethod
    def _find_in_places(name: str, places: Iterable[str]) -> Optional[ModuleSpec]:
        """
        Look for a module in folders and zip files, as Python's own finder does.

        Contract:
            The first place that has it counts. When none has it, but some have a folder of that name without
            `__init__.py`, all these folders together are the package.

        Args:
            name: The full name of the module.
            places: Folders and zip files, in the order in which to look.

        Returns:
            Optional[ModuleSpec]: The module, or a package without a file of its own, or None.
        """
        folders: List[str] = []
        for place in places:
            finder = pkgutil.get_importer(place)
            found = None if finder is None else finder.find_spec(name)
            if found is None:
                continue
            if found.loader is not None:
                return found
            folders.extend(found.submodule_search_locations or ())
        if not folders:
            return None
        package = ModuleSpec(name, None, is_package=True)
        package.submodule_search_locations = folders
        return package
