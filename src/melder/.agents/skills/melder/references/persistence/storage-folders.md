# Storage folders

Read this when you need Melder's files in a folder you choose (tests, containers), or need to find what it saved.

Level: beginner to advanced.

Surface: `md.Aether().storage_folders` (`home`, `data_folder`, `cache_folder`), `md.AetherConfiguration`
`.with_melder_home()`, `md.Aether().activate()`, `MELDER_HOME`, `configure_aether_frame(system_cache_root_path=...)`,
`md.Aether().crystallizer` (`flush_checkpoint()`, `save_formation()`, `create_profile()`)

Melder keeps its own files in two folders, never in its installed package. The data folder holds what you save
(checkpoints and formations). The cache folder holds what Melder can rebuild (saved build plans, its built files).

## Beginner: find the folders and move them

```python
"""Goal: see where Melder stores things, and keep this program's files in a folder of its own."""

import tempfile
from pathlib import Path

import melder as md


class Report:
    """Something to bind, so that a world saves a build plan."""


def main() -> None:
    """Move both folders before the first world, then look at them."""
    folders = md.Aether().storage_folders
    assert folders.home is None  # no home named by the program: MELDER_HOME, else the system's folders

    with tempfile.TemporaryDirectory() as home:
        # One absolute path moves both folders. Do it before the first Spellbook.
        md.Aether().activate(md.AetherConfiguration().with_defaults().with_melder_home(home).activate())
        assert folders.home == Path(home)
        assert folders.data_folder == Path(home) / "data"
        # Inside the cache: a folder per Melder version, and in it one per installed copy.
        assert folders.cache_folder.parent == Path(home) / "cache" / f"melder-{md.__version__}"

        book = md.Spellbook()
        book.bind(spell=Report, existence="unique")
        conduit = book.conjure(name="root")
        conduit.meld(Report)
        assert list(folders.cache_folder.rglob("*.meldercache"))  # the saved build plans
        conduit.cleanup()
        md.Aether().cleanup()  # ends the runtime, so nothing writes into the folder once it is gone


if __name__ == "__main__":
    main()
```

Without a home the system's usual folders are used:

| System | cache (under it `melder-<version>/<copy>`) | data |
|---|---|---|
| Linux | `$XDG_CACHE_HOME/melder` or `~/.cache/melder` | `$XDG_DATA_HOME/melder` or `~/.local/share/melder` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- `md.Aether().configure(builder...build())`, `activate(configuration.activate())` and a configuration from
  `md.Aether().create_configuration()` all name the same home: use any, before the first Spellbook.
- `MELDER_HOME=/abs/path` does the same without code. `with_melder_home()` wins over it; an empty value is unset.
- What `import melder` itself writes follows `MELDER_HOME` only: a program's home comes too late for it.

## Intermediate: what lands there and what gets deleted

```python
"""Goal: record a small world and read back its files: checkpoints, formations, plans, and what gets deleted."""

import tempfile
from pathlib import Path

import melder as md


class Report:
    """The one class of this world."""


def main() -> None:
    """Save into a folder of our own, then read the layout."""
    with tempfile.TemporaryDirectory() as home:
        md.Aether().activate(md.AetherConfiguration().with_defaults().with_melder_home(home).activate())
        folders = md.Aether().storage_folders
        older = folders.cache_folder.parents[1] / "melder-0.2.1"  # the cache of an older version
        older.mkdir(parents=True)

        crystallizer = md.Aether().crystallizer
        # Keep the 2 newest checkpoints of a profile (the default cap is 100).
        crystallizer.activate(
            md.CrystallizerConfiguration().with_defaults().with_max_persistence_crystals(2).activate())
        book = md.Spellbook()
        # With the Crystallizer on, a dynamic world settles its frame settings before the first bind.
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                    system_cache_root_path="reports")  # relative: inside the cache folder
        book.bind(spell=Report, existence="unique")
        conduit = book.conjure(dynamic=True, name="root")
        conduit.meld(Report)
        assert not older.exists()  # the first start of a new version deletes the caches of older ones
        assert list((folders.cache_folder / "reports").glob("*.meldercache"))

        saved = []
        for _ in range(3):
            saved.append(crystallizer.create_checkpoint())  # in memory only
            crystallizer.flush_checkpoint(saved[-1])  # the file is written here
        files = [path.name for path in (folders.data_folder / "default").glob("*.json.gz")]
        assert len(files) == 2 and set(files) <= {f"{checkpoint}.json.gz" for checkpoint in saved}

        crystallizer.save_formation("nightly", frame_name="default")  # formations stay until you delete them
        assert (folders.data_folder / "default" / "__formations__" / "nightly.json").is_file()
        assert crystallizer.list_formations() == ["nightly"]

        crystallizer.create_profile("staging")  # a profile is a folder of its own under the data folder
        crystallizer.flush_checkpoint(crystallizer.create_checkpoint())
        assert sorted(path.name for path in folders.data_folder.iterdir()) == ["default", "staging"]

        crystallizer.deactivate()
        conduit.cleanup()
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

- Programs that share a profile share its folder and its cap.
- Anything in the cache folder may be deleted at any time; the next save makes it again.

## Advanced: refusals, and folders nobody can write

```python
"""Goal: the ways a folder choice goes wrong, each with its exact error."""

import os
import tempfile
from pathlib import Path

import melder as md


class Report:
    """The first world's class."""


class Summary:
    """The second world's class."""


def main() -> None:
    """Try a relative path, a bad variable, a late move, and an unwritable folder."""
    try:
        md.AetherConfiguration().with_defaults().with_melder_home("relative/folder")
        raise AssertionError("expected ValueError")
    except ValueError as error:
        assert "absolute" in str(error)  # a relative path would depend on where the program runs

    with tempfile.TemporaryDirectory() as home:
        os.environ["MELDER_HOME"] = "relative/folder"
        md.Aether().configure(md.AetherConfiguration().with_defaults())  # reads the variable again
        try:
            md.Spellbook()  # importing works; the first world raises
            raise AssertionError("expected ValueError")
        except ValueError as error:
            assert "MELDER_HOME" in str(error)
        os.environ["MELDER_HOME"] = home
        md.Aether().configure(md.AetherConfiguration().with_defaults())

        book = md.Spellbook()
        try:
            book.configure_aether_frame(system_state="automatic", disposal=None, disposal_method_names=None,
                                        system_cache_root_path=home)  # a frame's plan folder is relative
            raise AssertionError("expected ValueError")
        except ValueError as error:
            assert "relative" in str(error)
        # A frame may save no build plans at all.
        book.configure_aether_frame(system_state="automatic", disposal=None, disposal_method_names=None,
                                    system_caching_enabled=False)
        book.bind(spell=Report, existence="unique")
        conduit = book.conjure(name="root")
        conduit.meld(Report)
        assert not list(md.Aether().storage_folders.cache_folder.rglob("*root.meldercache"))
        conduit.cleanup()
        try:  # the frame outlives its conduits, and its files must not end up in two places
            md.Aether().configure(md.AetherConfiguration().with_defaults().with_melder_home(Path(home) / "b"))
            raise AssertionError("expected RuntimeError")
        except RuntimeError as error:
            assert "can't change while a world exists" in str(error)
        md.Aether().cleanup()

        blocked = Path(home) / "blocked"
        blocked.write_text("a file where a folder should be", encoding="utf-8")
        md.Aether().activate(md.AetherConfiguration().with_defaults().with_melder_home(blocked).activate())
        crystallizer = md.Aether().crystallizer
        crystallizer.activate(md.CrystallizerConfiguration().with_defaults().activate())
        book = md.Spellbook()
        book.bind(spell=Summary, existence="unique")
        conduit = book.conjure(name="root")
        assert isinstance(conduit.meld(Summary), Summary)  # a cache that cannot be written is skipped
        saved = crystallizer.create_checkpoint()
        try:
            crystallizer.flush_checkpoint(saved)  # a save that cannot be written raises
            raise AssertionError("expected OSError")
        except OSError as error:  # StorageFolderError, an OSError that md does not export
            assert "MELDER_HOME" in str(error)
        assert saved in crystallizer.list_checkpoint_ids()  # still in memory
        blocked.unlink()  # make it a folder that can be written: the home itself cannot move now
        assert crystallizer.flush_checkpoint(saved) == [saved]
        crystallizer.deactivate()
        conduit.cleanup()
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `ValueError`: `with_melder_home()` got a relative path; the first Spellbook when `MELDER_HOME` holds one;
  `system_cache_root_path` given an absolute path. `TypeError`: a home that is not a str, a Path or None.
- `RuntimeError`: another home (or none) configured while a world exists, even after its conduits are cleaned up.
  Name the home before the first Spellbook, or run `md.Aether().cleanup()` first.
- `OSError`: `flush_checkpoint()` or `save_formation()` could not write. Make the folder writable, then save again;
  nothing in memory is lost. An automatic checkpoint that cannot be written is logged instead of raised.
- On its own, Melder deletes nothing in the data folder but checkpoints beyond a profile's cap, oldest first.
- A checkpoint never records the home, so a world loaded elsewhere brings no paths along.
- Moving the home moves no file: what lies under the old one stays there.

## Next

- [Checkpoints](../persistence/checkpoints.md): what a checkpoint records and how to load one.
- [Boot and restore](../persistence/boot-and-restore.md): start a process from what is in the data folder.
- [Formations and grafts](../persistence/formations-and-grafts.md): save and move parts of a world.
- [External persistence](../persistence/external-persistence.md): keep checkpoints in your own database.
