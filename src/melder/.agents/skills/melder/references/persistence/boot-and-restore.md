# Boot and restore

Read this when a program must get its world back after a restart, or you are booting a new pod.

Level: beginner to advanced.

Surface: `md.CrystallizerBootstrap`, `with_profile()`, `bootstrap()`, `md.Crystallizer`, `create_checkpoint()`,
`flush_checkpoint()`, `describe_checkpoint()`, `list_checkpoint_ids()`, `list_cached_checkpoint_ids()`,
`reload_cached_checkpoint()`, `load_checkpoint()`, `md.Aether`, `find_frame()`, `get_conduit_by_name()`,
`md.AetherConfigurationBuilder().with_melder_home()`

The Crystallizer records the wiring of dynamic frames: Spellbooks, bindings, conduits. A checkpoint written to disk
lets the next start rebuild that world, and `md.CrystallizerBootstrap` does the whole start in one call.

## Beginner: Start a program that gets its world back

```python
"""Start a program that gets its world back after a restart: boot first, build only on a first start."""

import tempfile
from typing import List

import melder as md


class Names:
    """The names this program gives its frame and its profile."""

    FRAME = "orders"
    PROFILE = "orders-service"  # one profile per program: all programs of a user share "default"


class Ledger:
    """Application state. A restore makes a new one: object contents are never recorded."""

    def __init__(self) -> None:
        """Start with no entries."""
        self.entries: List[str] = []


def build_world() -> None:
    """Build a recorded world and write its first checkpoint to disk."""
    configuration = md.SpellbookConfiguration(Names.FRAME).with_defaults().finalize()
    book = md.Spellbook(aetheric_frame=Names.FRAME, configuration=configuration)
    # Only a dynamic frame is recorded. Set the posture before the first bind: it does not reach back.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Ledger, existence="unique")
    book.conjure(name="orders-root")
    crystallizer = md.Crystallizer()  # the bootstrap activated it already
    checkpoint_id = crystallizer.create_checkpoint()  # in memory only
    crystallizer.flush_checkpoint(checkpoint_id)  # on disk: this is what the next start reads


def start(home: str) -> str:
    """Boot the profile, and build the world only when there is nothing to restore."""
    # Keeps this example's files in `home`. Without it, MELDER_HOME or the system's data folder is used.
    md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
    # Boot before the program builds anything: a load never builds over something that is there.
    report = md.CrystallizerBootstrap().with_profile(Names.PROFILE).bootstrap()
    if report["restored_checkpoint_id"] is None:  # a first start boots an empty world, not an error
        build_world()
        return "built"
    assert report["restore_report"]["status"] == "complete"
    return "restored"


def main() -> None:
    """Start twice, as a program that is restarted would."""
    with tempfile.TemporaryDirectory() as home:
        assert start(home) == "built"
        md.Aether().cleanup()  # stands in for the process ending
        print("first start built the world; now the process 'restarts'")

        assert start(home) == "restored"
        conduit = md.Aether().get_conduit_by_name("orders-root", Names.FRAME)
        assert conduit.meld(Ledger).entries == []  # the wiring is back, the contents are not
        print("restored:", conduit)
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

- `restored_checkpoint_id` None means a first start. Otherwise the world is already there, and building it again
  fails with `RuntimeError` (`Cannot modify frame configuration after it is frozen`).
- The boot's order is fixed: activate the Crystallizer, attach an external manager, read the profile's newest
  checkpoint (folder or database), check it, load it.

## Intermediate: Take and load checkpoints by hand

```python
"""Take, write, reload and load a checkpoint, and clear what a load refuses to build over."""

import tempfile

import melder as md


class Stock:
    """A spell to record."""


def main() -> None:
    """Take one checkpoint through every verb."""
    frame = "stock"
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        configuration = md.SpellbookConfiguration(frame).with_defaults().finalize()
        book = md.Spellbook(aetheric_frame=frame, configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        book.bind(spell=Stock, existence="unique")
        conduit = book.conjure(name="stock-root")
        old_conduit_id = conduit.id

        first = crystallizer.create_checkpoint()
        second = crystallizer.create_checkpoint()  # a new id every time: nothing is overwritten
        assert crystallizer.list_checkpoint_ids() == [first, second]  # memory, in creation order
        assert crystallizer.describe_checkpoint(second)["whole"]  # it loads without the earlier ones

        assert crystallizer.list_cached_checkpoint_ids() == []  # nothing is on disk yet
        try:
            crystallizer.reload_cached_checkpoint(second)  # reads the folder only
        except KeyError:
            print("not flushed, so not on disk")
        crystallizer.flush_checkpoint(second)
        assert crystallizer.list_cached_checkpoint_ids() == [second]

        try:
            crystallizer.load_checkpoint(second)
            raise AssertionError("a load never builds over something that is there")
        except RuntimeError as refusal:
            assert "The frame 'stock' already exists" in str(refusal)
            print(refusal)

        conduit.permanent_cleanup()  # ending the root is not enough: its frame stays
        md.Aether().find_frame(frame).cleanup()
        report = crystallizer.load_checkpoint(second)
        assert report["status"] == "complete"
        restored = md.Aether().get_conduit_by_name("stock-root", frame)
        # Rebuilt objects get new ids; identity_map maps each recorded id to the new one.
        assert report["identity_map"][old_conduit_id] == restored.id
        # What was not rebuilt is listed, never dropped. These two are settings that this process already
        # holds, so they are normal. Read every other row: it names something that is missing.
        assert {row["kind"] for row in report["shortfalls"]} == {"aether", "crystallizer"}
        print("loaded again; built:", report["built_counts"])
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

- `create_checkpoint` is memory; `flush_checkpoint` writes. Automatic checkpoints (every
  `checkpoint_interval_minutes`, default 60, while changes are recorded) reach disk only with
  `auto_flush_checkpoints` (default False). For a boot, pass a configuration:
  `with_crystallizer_configuration(md.CrystallizerConfiguration().with_defaults().with_auto_flush_checkpoints(True))`.

## Advanced: Deploys, and another program on your profile

```python
"""A boot takes your program's new code, but refuses a missing class, another program and a second boot."""

import subprocess
import sys
import tempfile
from pathlib import Path

import melder as md


def run(home: str, file_name: str, class_name: str, version: int) -> str:
    """Write one version of a program and run it; return what it says."""
    program_source = """
import sys
import melder as md


class {class_name}:
    '''The spell this version of the program binds.'''

    def version(self) -> int:
        '''Say which code runs.'''
        return {version}


md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(sys.argv[1]).build())
try:
    report = md.CrystallizerBootstrap().with_profile("shop").bootstrap()
except RuntimeError as refusal:
    sys.stdout.write(str(refusal))
else:
    if report["restored_checkpoint_id"] is None:
        configuration = md.SpellbookConfiguration("shop").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="shop", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        book.bind(spell={class_name}, existence="unique")
        book.conjure(name="shop-root")
        md.Crystallizer().flush_checkpoint(md.Crystallizer().create_checkpoint())
    conduit = md.Aether().get_conduit_by_name("shop-root", "shop")
    sys.stdout.write("version " + str(conduit.meld({class_name}).version()))
    md.Aether().cleanup()
"""
    program = Path(home, file_name)
    program.write_text(program_source.format(class_name=class_name, version=version), encoding="utf-8")
    result = subprocess.run([sys.executable, str(program), home], capture_output=True, text=True,
                            timeout=60, check=True)
    return result.stdout


def main() -> None:
    """Deploy twice, then break it, then run another program."""
    with tempfile.TemporaryDirectory() as home:
        assert run(home, "app.py", "Invoice", 1) == "version 1"
        # Same program name, edited method: the boot binds the class the program has now.
        assert run(home, "app.py", "Invoice", 2) == "version 2"
        renamed = run(home, "app.py", "Bill", 3)
        assert "has no 'Invoice'" in renamed and "nothing was built" in renamed
        print(renamed)
        # Another file is another program: it can't load what `app` saved under the same profile.
        assert "was saved by the program" in run(home, "other.py", "Invoice", 1)

        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        boot = md.CrystallizerBootstrap().with_profile("reports")
        boot.bootstrap()
        try:
            boot.bootstrap()  # single use: make a new object for another boot
        except RuntimeError as consumed:
            assert "single-use" in str(consumed)
        try:
            md.CrystallizerBootstrap().with_profile("reports").bootstrap()  # the first boot activated it
        except RuntimeError as active:
            assert "while it is active" in str(active)
        print("one boot per object and per process")
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

- Your code files stay the source of truth. Keep the names: a renamed or removed class stops the boot until you
  define it again or boot under a new profile.
- The newest checkpoint of a profile wins, whoever saved it. Give each program its own `with_profile` name.
- A program is known by its file name (`shop` for `shop.py`, in any folder; a package started with `-m` by
  its folder's name). `report["restore_report"]` is what `load_checkpoint` returns.

## Rules and errors

- `RuntimeError` `Load refused, because something that it brings is there already`: a recorded frame (even an empty
  one), conduit or cluster name exists, a recorded class is bound, an agent-written module is loaded with other
  code, or the checkpoint holds a Nexus or MutationResearch while yours is active. The message says how to clear each.
- `RuntimeError` `admission refused the load`: the recorded world can't be rebuilt here, such as a missing class or
  another program's world. Nothing is built.
- `RuntimeError` `Cannot reconfigure Crystallizer while it is active`: boot before your program activates it.
- `RuntimeError` `Crystallizer is not activated`: checkpoint verbs need an activated Crystallizer.
- `KeyError`: `reload_cached_checkpoint` of an id that is not in the folder, or an unknown checkpoint id.
- `ValueError`: a damaged checkpoint file. The message names it: put a copy back, or delete it, and the next start
  takes the one before. Also `with_profile("")`.
- A load that fails halfway takes back what it built.
- `with_pull_remote(False)` boots from the folder alone, `with_formation_reload(False)` skips formations, and
  `with_preflight_gate` does nothing.

## Next

- [External persistence](../persistence/external-persistence.md): keep checkpoints in your database and boot an
  empty machine from it.
- [Checkpoints: record a world and build it again](../persistence/checkpoints.md): the checkpoint basics.
- [Research sets and lanes](../research/sets-and-lanes.md): several profiles, separate records in one process.
- [Storage folders](../persistence/storage-folders.md): where the files lie.
