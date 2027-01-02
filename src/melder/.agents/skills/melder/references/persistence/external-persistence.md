# External persistence

Read this when checkpoints must outlive the machine's disk, in your own database or object store.

Level: beginner to advanced.

Surface: `md.ExternalPersistenceManagerConfiguration`, `with_store_handler()`, `with_fetch_handler()`,
`with_list_units_handler()`, `with_delete_handler()`, `with_upload_on_flush()`, `with_strict_uploads()`,
`md.Crystallizer().configure_external_persistence_manager()`, `describe_external_persistence_manager()`,
`describe_external_interface()`, `reload_profile_from_external()`, `apply_external_retention()`,
`md.CrystallizerBootstrap().with_external_persistence_manager()`

Melder never talks to your database: it calls functions that you give it. A checkpoint is written to the local
folder first and then sent, and a machine with an empty folder boots from what your functions return.

## Beginner: Write to your database and boot from it

```python
"""A pod writes to your database; a new pod with an empty disk boots its world from there."""

import json
import tempfile
from typing import Dict, List, Optional, Tuple

import melder as md


class MeshStore:
    """Stands in for your database: one table keyed by (kind, unit_id). It owns its rows."""

    def __init__(self) -> None:
        """Start with an empty table."""
        self.rows: Dict[Tuple[str, str], Tuple[str, str]] = {}

    def store(self, kind: str, profile_name: str, unit_id: str, payload: Dict[str, object]) -> None:
        """Keep one unit. The payload is plain JSON data."""
        self.rows[(kind, unit_id)] = (profile_name, json.dumps(payload))  # a resend replaces the row

    def fetch(self, kind: str, unit_id: str) -> Optional[Dict[str, object]]:
        """Return one unit, or None when you don't have it."""
        row = self.rows.get((kind, unit_id))
        return None if row is None else json.loads(row[1])

    def list_units(self, kind: str, profile_name: str) -> List[str]:
        """Return the ids of this kind and this profile, and no others."""
        return [unit for (k, unit), (owner, _) in self.rows.items() if k == kind and owner == profile_name]

    def cleanup(self) -> None:
        """Drop the rows. Safe to call twice."""
        self.rows.clear()


class Ledger:
    """A spell to record."""


def boot(store: MeshStore, home: str) -> Dict[str, object]:
    """Boot the profile "orders" with this store attached, files under `home`."""
    md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
    # A new configuration for every boot: the manager takes ownership of it.
    mesh = md.ExternalPersistenceManagerConfiguration()
    mesh.with_store_handler(store.store).with_fetch_handler(store.fetch).with_list_units_handler(store.list_units)
    return md.CrystallizerBootstrap().with_profile("orders").with_external_persistence_manager(mesh).bootstrap()


def main() -> None:
    """Record on one disk, boot on another."""
    store = MeshStore()
    with tempfile.TemporaryDirectory() as first_disk, tempfile.TemporaryDirectory() as second_disk:
        assert boot(store, first_disk)["restored_checkpoint_id"] is None
        configuration = md.SpellbookConfiguration("orders").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="orders", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        book.bind(spell=Ledger, existence="unique")
        book.conjure(name="orders-root")
        checkpoint_id = md.Crystallizer().create_checkpoint()
        md.Crystallizer().flush_checkpoint(checkpoint_id)  # the local folder first, then your store
        assert ("checkpoint", checkpoint_id) in store.rows
        md.Aether().cleanup()  # the pod is gone

        report = boot(store, second_disk)  # an empty folder: the newest checkpoint comes from the store
        assert report["restored_checkpoint_id"] == checkpoint_id
        assert report["remote_reload"]["inserted"] == [checkpoint_id]
        assert md.Crystallizer().list_cached_checkpoint_ids() == [checkpoint_id]  # kept on this disk now
        assert md.Aether().get_conduit_by_name("orders-root", "orders").meld(Ledger) is not None
        print("booted from the database:", checkpoint_id)
        md.Aether().cleanup()
    store.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: A database that fails, and a function that is missing

```python
"""Writes are lenient and counted unless strict; a read without its function refuses instead of answering."""

import tempfile
from typing import Dict, List

import melder as md


class FlakyStore:
    """A store that can be switched off. It owns its rows."""

    def __init__(self) -> None:
        """Start up and empty."""
        self.rows: List[str] = []
        self.down = False

    def store(self, kind: str, profile_name: str, unit_id: str, payload: Dict[str, object]) -> None:
        """Keep one id, or fail while the database is down."""
        if self.down:
            raise OSError("database is down")
        self.rows.append(unit_id)

    def cleanup(self) -> None:
        """Drop the rows. Safe to call twice."""
        self.rows.clear()


def main() -> None:
    """Fail on purpose."""
    store = FlakyStore()
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        try:
            crystallizer.configure_external_persistence_manager(md.ExternalPersistenceManagerConfiguration())
        except ValueError as refusal:  # uploading is on by default, so it needs a write function
            assert "no write lane" in str(refusal)

        mesh = md.ExternalPersistenceManagerConfiguration().with_store_handler(store.store)
        crystallizer.configure_external_persistence_manager(mesh)
        wiring = crystallizer.describe_external_persistence_manager()
        assert wiring["store_handler_present"] and not wiring["fetch_handler_present"]  # flags, never functions
        try:
            crystallizer.reload_profile_from_external("default")  # missing is not the same as empty
        except RuntimeError as missing:
            assert "no list handler" in str(missing)

        store.down = True
        first = crystallizer.create_checkpoint()
        assert crystallizer.flush_checkpoint(first) == [first]  # written locally, and no error
        assert crystallizer.describe_external_persistence_manager()["store_failure_count"] == 1
        print("the database failed: the local file is written and the failure counted")
        store.down = False
        assert crystallizer.flush_checkpoint() == [first]  # no id: sends what the store doesn't have yet
        assert store.rows == [first]

        strict = md.ExternalPersistenceManagerConfiguration().with_store_handler(store.store)
        crystallizer.configure_external_persistence_manager(strict.with_strict_uploads(True))
        store.down = True
        second = crystallizer.create_checkpoint()
        try:
            crystallizer.flush_checkpoint(second)
        except OSError:  # strict: your handler's own error comes out
            assert second in crystallizer.list_cached_checkpoint_ids()  # the local file is written first
        md.Aether().cleanup()
    store.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: A read-only pod, retention and the contract

```python
"""Trim old rows, attach a reader that never writes, and read what your functions must do."""

import tempfile
import time
from typing import Dict, List, Optional

import melder as md


class RowStore:
    """A store of checkpoint rows. It owns them."""

    def __init__(self) -> None:
        """Start empty."""
        self.rows: Dict[str, Dict[str, object]] = {}

    def store(self, kind: str, profile_name: str, unit_id: str, payload: Dict[str, object]) -> None:
        """Keep one row."""
        self.rows[unit_id] = payload

    def fetch(self, kind: str, unit_id: str) -> Optional[Dict[str, object]]:
        """Return one row."""
        return self.rows.get(unit_id)

    def list_units(self, kind: str, profile_name: str) -> List[str]:
        """Return every id; this store keeps one profile's checkpoints."""
        return list(self.rows) if kind == "checkpoint" else []

    def delete(self, kind: str, unit_id: str) -> None:
        """Remove one row."""
        del self.rows[unit_id]

    def cleanup(self) -> None:
        """Drop the rows. Safe to call twice."""
        self.rows.clear()


def main() -> None:
    """Write, trim, then only read."""
    store = RowStore()
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        writer = md.ExternalPersistenceManagerConfiguration().with_store_handler(store.store)
        writer.with_list_units_handler(store.list_units).with_delete_handler(store.delete)
        crystallizer.configure_external_persistence_manager(writer)
        first = crystallizer.create_checkpoint()
        time.sleep(0.01)  # ids from the same millisecond have no order, and retention goes by id
        second = crystallizer.create_checkpoint()
        time.sleep(0.01)
        third = crystallizer.create_checkpoint()
        crystallizer.flush_checkpoint()
        assert crystallizer.apply_external_retention(max_checkpoints=2) == [first]  # oldest go first
        assert list(store.rows) == [second, third]

        reader = md.ExternalPersistenceManagerConfiguration().with_fetch_handler(store.fetch)
        reader.with_list_units_handler(store.list_units).with_upload_on_flush(False)
        crystallizer.configure_external_persistence_manager(reader)  # replaces the writer
        try:
            reader.with_store_handler(store.store)  # the manager froze it
        except RuntimeError as frozen:
            assert "after freeze" in str(frozen)
        fourth = crystallizer.create_checkpoint()
        crystallizer.flush_checkpoint(fourth)
        assert fourth not in store.rows  # local only
        reloaded = crystallizer.reload_profile_from_external("default")
        assert reloaded["skipped_existing"] == [second, third]  # already in memory

        contract = crystallizer.describe_external_interface()  # build your functions against this
        assert contract["unit_kinds"] == ["checkpoint", "formation", "index_graft", "emission"]
        print("signatures:", sorted(contract["handler_signatures"]))
        md.Aether().cleanup()
    store.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Signatures: `store(kind, profile_name, unit_id, payload)`, `fetch(kind, unit_id) -> payload or None`,
  `list_units(kind, profile_name) -> ids`, `delete(kind, unit_id)`. One table with a `kind` column holds it all.
- Handlers run on the thread that called Melder, so they may run on several at once: make your client safe for
  that. They are never recorded, only whether each exists.
- A failed write is counted, not raised, unless `with_strict_uploads(True)`: a clean `flush_checkpoint` proves only
  the local file. A new manager sends everything once more, so key rows by `(kind, unit_id)`.
- `ValueError`: uploading (the default) with no write function. `RuntimeError`: a read or retention call whose
  function is missing, or changing a frozen configuration.
- `with_stream_emissions(True)` also sends recorded changes as they happen (kind `"emission"`), but not the spell
  records, so it is not a mirror of the world: rely on checkpoints.
- `apply_external_retention()` without a number keeps `max_persistence_crystals` (100). It drops the lowest ids, and
  ids of one millisecond have no order, so it can delete the newer of two checkpoints made then.
- `with_upload_handler`, `with_download_handler`, `with_list_handler` are the older form, for checkpoints only.

## Next

- [Boot and restore](../persistence/boot-and-restore.md): the boot itself and what a load refuses.
- [Formations and grafts](../persistence/formations-and-grafts.md): the other units that travel this way.
- [Checkpoints: record a world and build it again](../persistence/checkpoints.md): the checkpoint basics.
