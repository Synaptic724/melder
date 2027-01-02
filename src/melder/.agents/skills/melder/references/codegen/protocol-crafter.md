# Protocol crafter

Read this when you want a `typing.Protocol` for classes you already have, or a tool to keep an interfaces file.

Level: beginner to advanced.

Surface: `md.ProtocolCrafter()`: `craft_protocol_code()`, `craft_protocol_module_code_from_source_file()`,
`write_protocol_module_from_source_file()`, `craft_joined_protocol_module_code()`, `write_joined_protocol_module()`,
`add_protocol_to_interface_file()`, `remove_protocol_from_interface_file()`, `cleanup()`

`md.ProtocolCrafter` writes Protocol code from a class. The `craft_` methods return text; the `write_`, `add_` and
`remove_` methods change files on disk.

## Beginner: Write a protocol module and use it

```python
"""Generate a Protocol from a source file, write it, and bind the class under it."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Write irepo.py beside the source and bind through it."""
    source_text = '''from typing import List


class Repo:
    """A store of names."""

    name: str = "repo"

    def __init__(self) -> None:
        """Start empty."""
        self.items: List[str] = []
        self._closed = False

    def add(self, item: str) -> None:
        """Add one item."""
        self.items.append(item)

    def fresh(self) -> "Repo":
        """Make another."""
        return Repo()

    def _verify(self) -> None:
        """Private."""

    def cleanup(self) -> None:
        """Drop the items. Safe to call twice."""
        self.items.clear()
'''
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder, "name_repo.py")
        source.write_text(source_text, encoding="utf-8")
        crafter = md.ProtocolCrafter()
        written = crafter.write_protocol_module_from_source_file(source, "Repo", folder)
        assert written.name == "irepo.py"  # "I" + class name; an existing file is overwritten
        text = written.read_text(encoding="utf-8")
        assert "items: List[str]" in text and "-> 'IRepo'" in text  # the class's own name becomes the protocol
        assert "_verify" not in text and "_closed" not in text  # public members, and cleanup

        sys.path.insert(0, folder)
        interfaces = importlib.import_module("irepo")
        repo_module = importlib.import_module("name_repo")
        assert isinstance(repo_module.Repo(), interfaces.IRepo)  # runtime_checkable
        book = md.Spellbook()
        book.bind(spell=repo_module.Repo, spellframe=interfaces.IRepo, existence="unique")
        conduit = book.conjure()
        assert type(conduit.meld(interfaces.IRepo)) is repo_module.Repo
        conduit.cleanup()
        crafter.cleanup()
        crafter.cleanup()  # safe twice
        try:
            crafter.craft_protocol_code(repo_module.Repo)
        except RuntimeError as ended:
            print(ended)
        sys.path.remove(folder)


if __name__ == "__main__":
    main()
```

## Intermediate: The shared surface of several classes

```python
"""Craft text without writing, and extract what several classes have in common."""

import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Join two classes, then look at a subclass."""
    stores = '''class FileStore:
    """Stores on disk."""

    def save(self, key: str) -> None:
        """Write it."""

    def close(self) -> None:
        """Release."""


class MemoryStore:
    """Stores in memory."""

    def save(self, key: str) -> None:
        """Keep it."""

    def close(self) -> None:
        """Release."""

    def clear(self) -> None:
        """Only memory can do this."""


class CachedStore(MemoryStore):
    """Adds a flush."""

    def flush(self) -> None:
        """Push out."""
'''
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder, "stores.py")
        source.write_text(stores, encoding="utf-8")
        crafter = md.ProtocolCrafter()
        shared = crafter.craft_joined_protocol_module_code(
            [(source, "FileStore"), (source, "MemoryStore")], "IStore")
        assert "class IStore(Protocol):" in shared
        assert "def save" in shared and "def close" in shared and "def clear" not in shared

        cached = crafter.craft_protocol_module_code_from_source_file(source, "CachedStore")
        assert "def flush" in cached and "def save" not in cached  # one class body: inherited members are left out
        for bad in (lambda: crafter.craft_protocol_module_code_from_source_file(source, "Missing"),
                    lambda: crafter.craft_joined_protocol_module_code([(source, "FileStore")], "IOne")):
            try:
                bad()
            except ValueError as refusal:  # an unknown class, or fewer than two classes
                print(refusal)
        assert sorted(path.name for path in Path(folder).iterdir()) == ["stores.py"]  # craft_ writes nothing
        crafter.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Reflect a live object, and keep an interfaces file

```python
"""Reflect a live object, and keep an interfaces file that holds protocols only."""

import tempfile
from pathlib import Path

import melder as md


class Closing:
    """Something that closes."""

    def close(self) -> None:
        """Release."""


class Session(Closing):
    """One session."""

    def __init__(self) -> None:
        """Open."""
        self.token = "t"
        self._secret = "s"

    @staticmethod
    def kind() -> str:
        """Name the kind."""
        return "session"


def main() -> None:
    """Reflect, append and remove."""
    crafter = md.ProtocolCrafter()
    block = crafter.craft_protocol_code(Session())
    # Reflection is a quick look: it writes no imports, and you check the members it took before you paste it.
    assert "class ISession" in block and "token: str" in block and "def kind() -> str:" in block
    assert "def close" not in block  # inherited members need include_inheritance=True
    assert "def close" in crafter.craft_protocol_code(Session, include_inheritance=True)

    with tempfile.TemporaryDirectory() as folder:
        interfaces = Path(folder, "interfaces.py")
        interfaces.write_text("from typing import Protocol, runtime_checkable\n", encoding="utf-8")
        closing = crafter.craft_protocol_code(Closing)
        crafter.add_protocol_to_interface_file(interfaces, closing)  # appended at the end
        try:
            crafter.add_protocol_to_interface_file(interfaces, closing)
        except ValueError as twice:
            assert "already exists" in str(twice)
        updated = crafter.remove_protocol_from_interface_file(interfaces, "IClosing")
        assert "class IClosing" not in updated
        try:
            crafter.remove_protocol_from_interface_file(interfaces, "IClosing")
        except ValueError as gone:
            print(gone)
    crafter.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Keep an interfaces file to protocols only: `remove_protocol_from_interface_file` removes everything from the
  protocol up to the next line that starts with `class ` or `@runtime_checkable`.
- Use the source-file form for real modules: it writes the imports and keeps decorators. From reflection, check the
  private members and `@staticmethod`/`@classmethod` by hand before you paste it.
- `ValueError`: a missing file or class, fewer than two classes to join, a protocol already in the file, empty code,
  or a name that is not in the file. `TypeError`: `None` as a target. `RuntimeError`: use after `cleanup()`.

## Next

- [Codegen room](../codegen/codegen-room.md): writing and keeping code from a room.
- [Synthetic modules](../persistence/synthetic-modules.md): modules made from source at runtime.
- [Diffs and recorded code](../research/diffs-and-recorded-code.md): reading classes that were bound.
