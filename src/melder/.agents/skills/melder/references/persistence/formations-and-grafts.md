# Formations and grafts

Read this when you save, copy or move one conduit, frame or spell instead of a whole world, or ask what a change
would touch.

Level: beginner to advanced.

Surface: `md.Crystallizer()`: `save_formation()`, `list_formations()`, `analyze_formation()`, `restore_formation()`,
`delete_formation()`, `capture_index_graft()`, `graft_index()`, `store_index_graft_external()`,
`fetch_index_graft_external()`, `list_index_grafts_external()`, `analyze_impact()`, `analyze_checkpoint()`,
`configure_external_persistence_manager()`; `md.ExternalPersistenceManagerConfiguration`, `md.SpellIdCollisionError`

The Crystallizer records the wiring of dynamic frames. A formation is a named slice of that record saved to a file:
one conduit with its Spellbook, or a whole frame. A graft is one spell index, all its versions, captured as plain
JSON values and bound into another Book. Loading either builds new objects from your classes: the contents of the
old objects are never recorded.

## Beginner: Save a conduit under a name and load it back

```python
"""Save one conduit as a formation, end it, and load it back beside the running program."""

import tempfile

import melder as md


class Catalog:
    """A spell; a load builds a new object, never the old contents."""


def main() -> None:
    """Save, list, check and restore one formation."""
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        configuration = md.SpellbookConfiguration("shop").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="shop", configuration=configuration)
        # Only a dynamic conduit is recorded, and the posture must be set before the first bind.
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        book.bind(spell=Catalog, existence="unique")
        conduit = book.conjure(name="shop-root")
        catalog = conduit.meld(Catalog)

        assert crystallizer.save_formation("catalog", conduit_id=conduit.id).endswith("catalog.json")
        assert crystallizer.list_formations() == ["catalog"]
        assert crystallizer.analyze_formation("catalog")["counts"]["blocker"] == 0  # a preflight: builds nothing

        try:
            crystallizer.restore_formation("catalog")  # a load never builds over something that is there
        except RuntimeError as refused:
            assert "already exists" in str(refused)
        conduit.cleanup()
        assert crystallizer.restore_formation("catalog")["status"] == "complete"
        restored = md.Aether().get_conduit_by_name("shop-root", "shop")
        assert restored.meld(Catalog) is not catalog
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Whole frames, taken names, deleting and asking first

```python
"""Save a frame, meet the refusals of a load, ask what a change reaches, and delete formations."""

import tempfile

import melder as md


class Catalog:
    """A spell to record."""


class Squatter:
    """A spell of a conduit that takes the saved conduit's name."""


def main() -> None:
    """Restore a conduit and a frame formation, and delete them."""
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        configuration = md.SpellbookConfiguration("shop").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="shop", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        spell_id = book.bind(spell=Catalog, existence="unique")
        conduit = book.conjure(name="shop-root")
        crystallizer.save_formation("piece", conduit_id=conduit.id)  # exactly one scope per formation
        crystallizer.save_formation("whole", frame_name="shop")

        # Read-only questions about the record: what a spell or a module reaches, and is a checkpoint loadable.
        assert spell_id in crystallizer.analyze_impact(spell_id=spell_id)["affected_spells"]
        assert crystallizer.analyze_impact(module_name="no.such.module")["unknown_module"]
        assert crystallizer.analyze_checkpoint(crystallizer.create_checkpoint())["verdict"] == "clean"
        conduit.cleanup()

        # A taken conduit name refuses the load; skip_existing builds the saved conduit without its name.
        other = md.Spellbook(aetheric_frame="shop",
                             configuration=md.SpellbookConfiguration("shop").with_defaults().finalize())
        other.bind(spell=Squatter, existence="unique")
        other.conjure(name="shop-root")
        try:
            crystallizer.restore_formation("piece")
        except RuntimeError as refused:
            assert "'shop-root' already exists" in str(refused)
        report = crystallizer.restore_formation("piece", skip_existing=True)
        assert any(row["reason"] == "conduit_name_taken_built_unnamed" for row in report["shortfalls"])

        # A frame formation loads only where no frame of its name exists.
        try:
            crystallizer.restore_formation("whole", skip_existing=True)
        except RuntimeError as refused:
            assert "The frame 'shop' already exists" in str(refused)
        md.Aether().find_frame("shop").cleanup()
        assert crystallizer.restore_formation("whole")["status"] == "complete"

        assert not crystallizer.delete_formation("piece")["remote_deleted"]
        try:
            crystallizer.delete_formation("piece")
        except KeyError as gone:
            assert "nothing was deleted" in str(gone)
        try:  # a remote delete needs a delete handler, but the local file goes first, even when this raises
            crystallizer.delete_formation("whole", include_remote=True)
        except RuntimeError as refused:
            assert "ExternalPersistenceManager" in str(refused)
        assert crystallizer.list_formations() == []
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Graft one spell index, through your own storage

```python
"""Capture a spell index, store and fetch it, and bind it into other Books with its parked version."""

import tempfile
from typing import Dict, List, Optional

import melder as md


class English:
    """The index's active version."""

    def greet(self) -> str:
        """Greet plainly."""
        return "hello"


class Warm:
    """A staged version of the same index."""

    def greet(self) -> str:
        """Greet warmly."""
        return "hello there"


class Own:
    """What the second host already serves at the same address."""

    def greet(self) -> str:
        """Greet briefly."""
        return "hi"


class Shelf:
    """Your storage, here dicts in memory. Owns the stored payloads."""

    def __init__(self) -> None:
        """Start empty."""
        self.units: Dict[str, Dict[str, dict]] = {}

    def store(self, kind: str, profile_name: str, unit_id: str, payload: dict) -> None:
        """Keep one payload under its kind and id."""
        self.units.setdefault(kind, {})[unit_id] = payload

    def fetch(self, kind: str, unit_id: str) -> Optional[dict]:
        """Return a payload, or None when it was never stored."""
        return self.units.get(kind, {}).get(unit_id)

    def list_units(self, kind: str, profile_name: str) -> List[str]:
        """Return the ids of one kind."""
        return list(self.units.get(kind, {}))

    def cleanup(self) -> None:
        """Drop everything; safe to call twice."""
        self.units.clear()


def dynamic_book(frame: str) -> md.Spellbook:
    """Return a Book on a dynamic, recorded frame; the caller cleans up the conduit it conjures."""
    configuration = md.SpellbookConfiguration(frame).with_defaults().finalize()
    book = md.Spellbook(aetheric_frame=frame, configuration=configuration)
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    return book


def main() -> None:
    """Ship one index through storage, graft it into an empty Book, then merge it into another."""
    shelf = Shelf()
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        crystallizer = md.Crystallizer()
        crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        source = dynamic_book("source")
        first = source.bind(spell=English, spellframe="greeting", binding_name="en", existence="unique")
        source_root = source.conjure(name="source-root")
        index = source.find_spell_by_spell_id(first).spell_index
        source_root.bind_inactive(spell=Warm, spell_index=index, spellframe="greeting",  # staged, not active
                                  binding_name="en", existence="unique")

        mesh = md.ExternalPersistenceManagerConfiguration()
        mesh.with_store_handler(shelf.store)
        mesh.with_fetch_handler(shelf.fetch)
        mesh.with_list_units_handler(shelf.list_units)
        crystallizer.configure_external_persistence_manager(mesh)
        crystallizer.store_index_graft_external(crystallizer.capture_index_graft(index.id))
        assert crystallizer.list_index_grafts_external() == [index.id]
        record = crystallizer.fetch_index_graft_external(index.id)

        host = dynamic_book("host")
        try:
            crystallizer.graft_index(record, host)
        except RuntimeError as refused:
            assert "has not conjured" in str(refused)
        host_root = host.conjure(name="host-root")
        try:
            crystallizer.graft_index(record, host)  # the classes are still bound in the source
        except md.SpellIdCollisionError as taken:
            assert "already registered" in str(taken)
        source_root.cleanup()

        report = crystallizer.graft_index(record, host)
        assert (report["members_bound"], report["members_parked"]) == (1, 1)
        assert host_root.meld("greeting", binding_name="en").greet() == "hello"  # the recorded selection
        try:
            crystallizer.graft_index(record, host)
        except RuntimeError as refused:
            assert "already resident" in str(refused)
        host_root.cleanup()

        # A Book that serves the address already refuses a new index: merge onto its index instead.
        other = dynamic_book("other")
        own = other.bind(spell=Own, spellframe="greeting", binding_name="en", existence="unique")
        other_root = other.conjure(name="other-root")
        try:
            crystallizer.graft_index(record, other)
        except RuntimeError as refused:
            assert "Binding signature already active" in str(refused)
        target = other.find_spell_by_spell_id(own).spell_index
        report = crystallizer.graft_index(record, other, merge_into_index=target)
        assert report["members_parked"] == 2 and other_root.meld("greeting", binding_name="en").greet() == "hi"
        other_root.cleanup()
        md.Aether().cleanup()
        shelf.cleanup()


if __name__ == "__main__":
    main()
```

- `adopt_recorded_selection=True` (merge only) also notches the recorded active version onto the target.

## Rules and errors

- `RuntimeError` `Load refused, ...`: a live frame, conduit or cluster name, class or module is in the way. The
  message names each. `skip_existing=True` helps with conduit and cluster names only.
- `KeyError`: an unknown formation, graft, checkpoint, index or conduit id (a static conduit is not recorded).
- `ValueError`: both scopes or neither, a name that is not filesystem-safe, a graft whose selected version can't be
  bound, or `analyze_impact` given both a spell and a module.
- A conduit formation carries the conduit and its Spellbook, not the frame's settings, brakes included: save
  with `frame_name=` to keep them. Loaded alone, the frame is made dynamic and the report says so with a
  `frame` shortfall. Another program can load a formation.
- `md.SpellIdCollisionError`: a graft member is still registered elsewhere in the process.
- `RuntimeError`: the Crystallizer is not activated, or a storage handler is missing.

## Next

- [Boot and restore](../persistence/boot-and-restore.md): bring a whole world back.
- [Checkpoints](../persistence/checkpoints.md): save the whole record.
- [External persistence](../persistence/external-persistence.md): the storage handlers in full.
- [Versions and notch](../runtime-change/versions-and-notch.md): what a spell index holds.
- [Research views](../research/views.md): impact and drift with the research record.
