# Checkpoints: record a world and build it again

Read this when a running program's wiring must be saved, or rebuilt after it is gone.

Level: beginner to expert.

Surface: `md.Crystallizer()`, `md.CrystallizerConfigurationBuilder`, `create_checkpoint()`, `describe_checkpoint()`,
`flush_checkpoint()`, `list_cached_checkpoint_ids()`, `reload_cached_checkpoint()`, `load_checkpoint()`

The Crystallizer records how dynamic worlds are built: frames, Spellbooks, conduits and binds, never the state of
your objects. A checkpoint is a sealed copy of that record.

## Beginner: switch recording on and take a checkpoint

```python
"""Goal: record a dynamic world from the start and take a checkpoint of it."""

import tempfile
from pathlib import Path

import melder as md


class Ledger:
    """Recorded by its code, not by what it holds at run time."""


def main() -> None:
    """Recorder first, then the world, then the checkpoint."""
    with tempfile.TemporaryDirectory() as home:
        aether = md.Aether()
        policy = aether.create_configuration().with_defaults().with_melder_home(Path(home).resolve())
        aether.activate(policy.activate())  # where checkpoints go; set it before the first frame
        # Switch the recorder on before you build anything. Like Aether, it wants an activated configuration.
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())

        # A recorded world: configuration finalized and frame dynamic, both before the first bind.
        configuration = md.SpellbookConfiguration("world").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="world", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        book.bind(spell=Ledger, existence="unique", binding_name="ledger")
        conduit = book.conjure(name="world-root")
        checkpoint_id = crystallizer.create_checkpoint(description="after setup")
        assert crystallizer.list_checkpoint_ids() == [checkpoint_id]
        counts = crystallizer.describe_checkpoint(checkpoint_id)["captured_counts"]
        assert isinstance(counts, dict) and counts["conduit"] == 1 and counts["spell_crystal"] == 1
        assert crystallizer.create_checkpoint() != checkpoint_id  # every call is a new, whole copy
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: put checkpoints on disk and manage them

```python
"""Goal: write checkpoints to files, drop and rewrite them, and see the cap."""

import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """The record lives in memory until flushed; a cap bounds memory and disk."""
    with tempfile.TemporaryDirectory() as home:
        aether = md.Aether()
        policy = aether.create_configuration().with_defaults().with_melder_home(Path(home).resolve())
        aether.activate(policy.activate())
        # max_persistence_crystals (default 100) caps the checkpoints in memory and on disk: oldest out first.
        settings = md.CrystallizerConfiguration().with_defaults().with_max_persistence_crystals(2).activate()
        crystallizer = md.Crystallizer()
        crystallizer.activate(settings)
        first, second, third = (crystallizer.create_checkpoint(description=name) for name in ("a", "b", "c"))
        assert crystallizer.list_checkpoint_ids() == [second, third]
        try:
            crystallizer.describe_checkpoint(first)
        except KeyError as error:
            assert "No checkpoint with id" in str(error)
        else:
            raise AssertionError("expected a refusal")
        # flush_checkpoint() writes what isn't on disk yet; with an id it writes that one again.
        assert crystallizer.list_cached_checkpoint_ids() == []
        assert sorted(crystallizer.flush_checkpoint()) == sorted([second, third])
        assert crystallizer.flush_checkpoint() == []
        assert len(list(Path(home).rglob("*.json.gz"))) == 2
        crystallizer.delete_cached_checkpoint(third)  # deletes the file only
        assert third in crystallizer.list_checkpoint_ids()
        try:
            crystallizer.reload_cached_checkpoint(third)
        except KeyError as error:
            assert "Flush the checkpoint first" in str(error)
        else:
            raise AssertionError("expected a refusal")
        assert crystallizer.flush_checkpoint(third) == [third]
        # reload_cached_checkpoint() reads a file back into memory. It builds nothing.
        assert crystallizer.reload_cached_checkpoint(third)["checkpoint_id"] == third
        assert crystallizer.verify_checkpoint_chain()["restorable"]  # the newest is there; a load checks more
        crystallizer.deactivate()


if __name__ == "__main__":
    main()
```

## Advanced: build the world again

```python
"""Goal: load a checkpoint over nothing that is still there, and read the report."""

import tempfile
from pathlib import Path

import melder as md


class Ledger:
    """Rebuilt empty."""

    entries: tuple = ()


def main() -> None:
    """A load refuses while anything it would build exists."""
    with tempfile.TemporaryDirectory() as home:
        aether = md.Aether()
        policy = aether.create_configuration().with_defaults().with_melder_home(Path(home).resolve())
        aether.activate(policy.activate())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        configuration = md.SpellbookConfiguration("world").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="world", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        book.bind(spell=Ledger, existence="unique", binding_name="ledger")
        conduit = book.conjure(name="world-root")
        old_id, old_ledger = conduit.id, conduit.meld("Ledger", binding_name="ledger")
        old_ledger.entries = ("march",)
        checkpoint_id = crystallizer.create_checkpoint()

        try:
            crystallizer.load_checkpoint(checkpoint_id)
        except RuntimeError as error:
            assert "The frame 'world' already exists" in str(error)  # nothing was built
        else:
            raise AssertionError("expected a refusal")
        conduit.cleanup()
        frame = aether.find_frame("world")  # a frame outlives its roots: end it too
        assert frame is not None
        frame.cleanup()
        report = crystallizer.load_checkpoint(checkpoint_id)
        assert report["status"] == "complete"
        # Shortfalls name what was not applied: here, the Aether's and the recorder's own settings.
        assert {entry["kind"] for entry in report["shortfalls"]} == {"aether", "crystallizer"}
        restored = aether.get_conduit_by_name("world-root", "world")
        assert report["identity_map"][old_id] == restored.id  # new ids; map the old ones
        ledger = restored.meld("Ledger", binding_name="ledger")
        assert ledger is not old_ledger and ledger.entries == ()  # objects start fresh
        restored.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: what a checkpoint leaves out

```python
"""Goal: find the worlds that never reach the record."""

import tempfile
from pathlib import Path

import melder as md


class Early:
    """Bound before the recorder starts."""


class Calm:
    """Bound in an automatic world."""


def finalized_book(frame: str) -> md.Spellbook:
    """Return a Book whose configuration is finalized before any bind."""
    configuration = md.SpellbookConfiguration(frame).with_defaults().finalize()
    return md.Spellbook(aetheric_frame=frame, configuration=configuration)


def captured(crystallizer: md.Crystallizer) -> dict[str, int]:
    """Seal a checkpoint and return what it holds, by kind."""
    counts = crystallizer.describe_checkpoint(crystallizer.create_checkpoint())["captured_counts"]
    assert isinstance(counts, dict)
    return counts


def main() -> None:
    """Two ways a world goes missing."""
    with tempfile.TemporaryDirectory() as home:
        aether = md.Aether()
        policy = aether.create_configuration().with_defaults().with_melder_home(Path(home).resolve())
        aether.activate(policy.activate())
        early = finalized_book("early")
        early.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        early.bind(spell=Early, existence="unique")
        early_root = early.conjure(name="early-root")
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        assert "conduit" not in captured(crystallizer)  # 1. built before the recorder: not recorded
        calm = finalized_book("calm")
        calm.bind(spell=Calm, existence="unique")
        calm_root = calm.conjure(name="calm-root")
        assert "conduit" not in captured(crystallizer)  # 2. an automatic world: not recorded
        for root in (early_root, calm_root):
            root.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError`: checkpoint calls while the recorder is off; `activate()` with a configuration not yet activated;
  a dynamic `conjure()` of a Book that bound before its configuration was finalized.
- `KeyError`: an unknown checkpoint id, or a file that isn't there.
- `load_checkpoint` raises `RuntimeError` and builds nothing when a recorded frame, conduit name or bound class
  exists, or when the record doesn't hang together. The message says why.
- Start the recorder before the first Spellbook, and make each frame dynamic before its first bind: otherwise a
  checkpoint can lack binds, or refuse to load. Check `describe_checkpoint()["captured_counts"]`, and don't take
  `verify_checkpoint_chain()` for a trial load.

## Next

- [Boot and restore](../persistence/boot-and-restore.md): load at program start, in a new process.
- [External persistence](../persistence/external-persistence.md): also send checkpoints to your database.
- [Storage folders](../persistence/storage-folders.md): where the files go.
- [Frame posture](../frames/posture.md): dynamic frames.
