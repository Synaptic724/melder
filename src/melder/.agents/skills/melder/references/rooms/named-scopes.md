# Named scopes

Read this when each job gets its own child scope that code and rooms have to find by name.

Level: beginner to expert.

Surface: `create_lesser_conduit(name=)`, `get_conduit_cloud()`, `get_conduit_by_name()`, `find_conduit_id_by_name()`,
`cleanup()`, `md.Crystallizer.create_checkpoint()`, `load_checkpoint()`

A named lesser conduit is an ordinary scope with a name that is unique in its frame. The name is the handle to it.

## Beginner: name a scope and find it

```python
"""Goal: give a job its own named child scope and find it again by name."""

import melder as md


class Notebook:
    """State that each scope keeps for itself."""


def main() -> None:
    """Create nested named scopes and look them up."""
    book = md.Spellbook()
    book.bind(spell=Notebook, existence="unique_per_conduit")
    root = book.conjure(name="owner")
    job = root.create_lesser_conduit(name="job-42")
    step = job.create_lesser_conduit(name="job-42-step-1")  # scopes nest

    # Any conduit of the frame finds a name through the frame's conduit cloud.
    cloud = root.get_conduit_cloud()
    assert cloud.get_conduit_by_name("job-42") is job
    assert cloud.get_conduit_by_name("job-42-step-1") is step
    assert step.meld(Notebook) is not job.meld(Notebook)  # one per scope

    # A name is taken across the whole frame, the root's name included.
    try:
        job.create_lesser_conduit(name="owner")
    except ValueError as error:
        assert "already exists" in str(error)
    else:
        raise AssertionError("a taken name must be refused")

    step.cleanup()
    job.cleanup()
    try:
        cloud.get_conduit_by_name("job-42")  # cleanup released the name
    except ValueError as error:
        assert "not found" in str(error)
    else:
        raise AssertionError("a released name must not resolve")
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: names through a room

```python
"""Goal: let agents create and find named scopes through rooms."""

import melder as md


class Notebook:
    """State that each scope keeps for itself."""


def open_room(nexus: md.Nexus, kind: str) -> md.Rift:
    """Open one room of this kind on the jobs frame; the caller cleans it."""
    configuration = nexus.create_rift_configuration().with_space_type(kind)
    rift = nexus.create_rift(configuration=configuration, rift_name=kind)
    rift.create_frame_link("jobs")
    return rift


def main() -> None:
    """Use a capability, a codegen and a static room on the same frame."""
    book = md.Spellbook(aetheric_frame="jobs")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    book.bind(spell=Notebook, existence="unique_per_conduit", permissions="create")
    root = book.conjure(name="job-owner")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names(["jobs"])
    nexus.activate(settings)
    rifts = [open_room(nexus, kind) for kind in ("capability", "codegen", "static")]
    maker, coder, reader = (rift.space.command_system for rift in rifts)

    # A capability room creates scopes. Rooms are live: a new scope is found at once.
    job = maker.create_lesser_conduit(root.id, name="job-1")
    assert maker.get_conduit_by_name("job-1") is job
    assert maker.find_conduit_id_by_name("job-1") == job.id
    assert maker.find_conduit_id_by_name("job-9") is None  # the id lookup answers None
    own = root.create_lesser_conduit(name="job-2")  # made in code, seen by the room
    assert sorted(maker.list_conduit_names()) == ["job-1", "job-2", "job-owner"]
    assert coder.get_conduit_by_name("job-2") is own  # a codegen room finds scopes too
    try:
        maker.get_conduit_by_name("job-9")  # the object lookup raises
    except ValueError as error:
        assert "was not found in frame 'jobs'" in str(error)
    else:
        raise AssertionError("an unknown name must raise")
    try:
        reader.get_conduit_by_name("job-1")  # a static room does not have this verb
    except AttributeError as error:
        assert "does not expose" in str(error)
    else:
        raise AssertionError("static rooms must not look scopes up")

    for rift in rifts:
        rift.cleanup()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: rebuild the names from a checkpoint

```python
"""Goal: record a world's named scopes and rebuild them from a checkpoint."""

import melder as md


class Notebook:
    """Job state; a checkpoint records the structure, not this."""

    def __init__(self) -> None:
        """Start empty."""
        self.notes: list = []


def main() -> None:
    """Checkpoint two jobs' worth of history, retire the world and load it again."""
    recorder = md.Crystallizer()
    recorder.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    configuration = md.SpellbookConfiguration("records").with_defaults().finalize()
    book = md.Spellbook(aetheric_frame="records", configuration=configuration)
    # Dynamic BEFORE the first bind: an earlier bind is not recorded.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Notebook, existence="unique_per_conduit", permissions="create")
    root = book.conjure(name="owner")
    root.create_lesser_conduit(name="job-41").cleanup()  # ended before the checkpoint
    job = root.create_lesser_conduit(name="job-42")
    job.meld(Notebook).notes.append("not saved")
    old_id = job.id
    checkpoint = recorder.create_checkpoint()

    # A load never builds over something that is there.
    try:
        recorder.load_checkpoint(checkpoint)
    except RuntimeError as error:
        assert "Load refused" in str(error)
    else:
        raise AssertionError("a load over a live world must be refused")
    root.cleanup()
    md.Aether().find_frame("records").cleanup()  # the frame outlives its last root

    report = recorder.load_checkpoint(checkpoint)
    assert report["status"] == "complete"
    cloud = md.Aether().get_conduit_cloud("records")
    restored = cloud.get_conduit_by_name("job-42")
    assert restored.id != old_id and report["identity_map"][old_id] == restored.id  # new ids
    assert restored.meld("Notebook").notes == []  # objects are built again, empty
    try:
        cloud.get_conduit_by_name("job-41")  # ended scopes stay ended
    except ValueError as error:
        assert "not found" in str(error)
    else:
        raise AssertionError("an ended scope must not come back")
    cloud.get_conduit_by_name("owner").cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- A name must be a nonempty string (`ValueError`, `TypeError`) and free in the frame (`ValueError`); it is given at
  creation and released by `cleanup()`.
- Looking up a missing name raises `ValueError`; `find_conduit_id_by_name` returns None instead.
- After `cleanup()` drop every reference to that scope and to its children, and use none of them again: the scope
  is pooled and handed to a later caller.
- Capability rooms have create and lookup commands, codegen rooms only the lookups, static rooms neither.
- A load rebuilds names with new ids (`report["identity_map"]`), including unnamed parents of named scopes, and not
  your objects' contents. It raises `RuntimeError` while the frame exists.
- Make the frame dynamic with `configure_aether_frame()` before the first bind: an earlier bind is not recorded.

## Next

- [Rift rooms](../rooms/rift-rooms.md): the three room kinds.
- [Attach your frame](../rooms/attach-your-frame.md): link a room to your world.
- [Checkpoints](../persistence/checkpoints.md): checkpoints and loads in full.
- [Boot and restore](../persistence/boot-and-restore.md): load in a new process.
