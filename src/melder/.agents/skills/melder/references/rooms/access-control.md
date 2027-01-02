# Room access control

Read this when you limit what a rift's room may see and do on a frame, pause or drain a room, or give it a frame.

Level: beginner to expert.

Surface: `md.Nexus()`: `get_frame_acl_builder()`, `get_current_frame_acl_configuration()`, `disable_rift_gate()`,
`enable_rift_gate()`, `set_rift_gate_entry_mode()`, `close_and_wait_rift()`, `count_active_rift_threads()`; the
builder's `begin_view_change()`, `begin_command_change()`, `begin_codegen_change()`, `use_profile()`,
`commit_change()`, `discard_change()`; `md.Rift.create_nexus_frame()`, `md.NexusFrameMode`

A frame has three rule sets that every room on it reads: view (what the frame viewer shows), command (what the
room's commands may touch) and codegen (what code run in the room may do). One builder per frame edits them, and a
commit reaches open rooms at once. Each rift also has a gate, and can ask Nexus for frames of its own.

## Beginner: Narrow what a room sees and does

```python
"""Change one rule family at a time and watch the open room follow each commit."""

import melder as md


class Store:
    """The spell the room looks at."""


def main() -> None:
    """Deny and allow one thing in each rule family of the frame "shop"."""
    book = md.Spellbook(aetheric_frame="shop",
                        configuration=md.SpellbookConfiguration("shop").with_defaults().finalize())
    # A room may link only a frame that opted in with rift_enabled=True and that Nexus allows by name.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                rift_enabled=True, ai_native=True)
    book.bind(spell=Store, existence="unique", permissions="create")
    root = book.conjure(name="shop-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration().with_rift_creation_enabled(True)
    nexus.activate(settings.with_allowed_target_frame_names(["shop"]))
    rift = nexus.create_rift(configuration=nexus.create_rift_configuration().with_space_type("codegen"), rift_name="w")
    rift.mark_active()
    rift.create_frame_link("shop")
    viewer, commands = rift.space.frame_viewer, rift.space.command_system
    rules = nexus.get_frame_acl_builder("shop")  # one builder per frame: these are the frame's rules

    # VIEW: what the frame viewer shows.
    assert len(viewer.list_visible_target_ids(frame_name="shop", source_kind="spell")) == 1
    rules.begin_view_change().set_spell_operation("visible", allow=False).commit_change()
    assert viewer.list_visible_target_ids(frame_name="shop", source_kind="spell") == []

    # COMMAND: what the room's commands may touch.
    assert commands.get_conduit_by_name("shop-root", frame_name="shop") is root
    rules.begin_command_change().deny_conduit_enable().commit_change()
    try:
        commands.get_conduit_by_name("shop-root", frame_name="shop")
        raise AssertionError("the command rules must refuse the conduit")
    except ValueError as refused:
        assert "disabled" in str(refused)

    # CODEGEN: what code run in the room may do. The default profile, "safe", allows no imports.
    code = "import json\nresult = 1\n"
    assert not commands.execute_codegen(code, frame_name="shop")["accepted"]
    rules.begin_codegen_change().use_profile("permissive").commit_change()
    assert commands.execute_codegen(code, frame_name="shop")["accepted"]
    rules.begin_codegen_change().deny_import_module_roots("json").commit_change()  # a rule over the profile
    assert not commands.execute_codegen(code, frame_name="shop")["accepted"]

    rift.cleanup()
    root.cleanup()
    nexus.deactivate()  # never nexus.cleanup() in a running program: no Spellbook can be built after it


if __name__ == "__main__":
    main()
```

## Intermediate: Profiles, drafts and refused changes

```python
"""Pick a profile per family, and see which changes the rules refuse."""

import melder as md


class Tool:
    """A spell for the room to look at."""


def main() -> None:
    """Move between profiles, then try changes that are refused."""
    book = md.Spellbook(aetheric_frame="lab",
                        configuration=md.SpellbookConfiguration("lab").with_defaults().finalize())
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                rift_enabled=True, ai_native=True)
    book.bind(spell=Tool, existence="unique", permissions="create")
    root = book.conjure(name="lab-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration().with_rift_creation_enabled(True)
    nexus.activate(settings.with_allowed_target_frame_names(["lab"]))
    rift = nexus.create_rift(configuration=nexus.create_rift_configuration().with_space_type("codegen"), rift_name="a")
    rift.mark_active()
    rift.create_frame_link("lab")
    viewer, commands = rift.space.frame_viewer, rift.space.command_system
    rules = nexus.get_frame_acl_builder("lab")

    # Profiles: safe (default), hybrid, permissive, and full_access for codegen. Hidden sections are named.
    report = viewer.describe_missing_surface(frame_name="lab")
    assert any("instance_members" in names for names in report["hidden_spell_sections_by_source_id"].values())
    rules.begin_view_change().use_profile("permissive").commit_change()
    report = viewer.describe_missing_surface(frame_name="lab")
    assert not any(report["hidden_spell_sections_by_source_id"].values())
    rules.begin_codegen_change().use_profile("hybrid").commit_change()
    assert commands.execute_codegen("import math\nresult = 1\n", frame_name="lab")["accepted"]
    assert not commands.execute_codegen("import os\nresult = 1\n", frame_name="lab")["accepted"]

    # Rooms read only the set named "default".
    try:
        rules.begin_view_change(contract_name="analyst")
    except KeyError as unknown:
        assert "There is: default" in str(unknown)

    # A refused commit keeps its draft open: discard it, or the frame takes no other change.
    safe_draft = rules.begin_codegen_change().use_profile("safe").enable_imports()
    try:
        safe_draft.commit_change()
    except ValueError as refused:
        assert "Safe profile cannot allow" in str(refused)  # switch profile instead
    assert rules.change_active
    try:
        rules.begin_view_change()  # one draft per frame at a time
    except RuntimeError as busy:
        assert "active change" in str(busy)
    rules.discard_change()

    # A command draft that denies spells is refused at commit: deny the conduit or the frame instead.
    spell_draft = rules.begin_command_change().deny_spell_enable()
    try:
        spell_draft.commit_change()
    except ValueError as refused:
        assert "does not enable spell access" in str(refused)
    spell_draft.discard_change()

    rift.cleanup()
    root.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

- `safe` view hides class and callable profiles, instance members and dynamic access; `hybrid` hides the last two.
- Command: `safe` reads attributes, `hybrid` also invokes methods, `permissive` also writes attributes.
- Codegen: `safe` has no imports and no `open`; `hybrid` allows some standard modules (not `os`) but no `open`;
  `permissive` allows `os` and `open`.

## Advanced: Pause, drain and end a room at its gate

```python
"""Hold a room's calls at its gate, then drain the room and remove it."""

import threading

import melder as md


def main() -> None:
    """Show both entry modes, then a drain that times out and one that finishes."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration().with_rift_creation_enabled(True))
    rift = nexus.create_rift(configuration=nexus.create_rift_configuration().with_space_type("static"), rift_name="g")
    rift.mark_active()
    rift_id, viewer = rift.id, rift.space.frame_viewer

    # "wait" (the default): a call at a disabled gate blocks until someone enables it.
    nexus.disable_rift_gate(rift_id)
    waiting = threading.Thread(target=viewer.list_nexus_frame_names, daemon=True)
    waiting.start()
    waiting.join(timeout=0.3)
    assert waiting.is_alive()
    nexus.enable_rift_gate(rift_id)
    waiting.join(timeout=5.0)
    assert not waiting.is_alive()

    # "raise": the caller is refused at once instead.
    nexus.set_rift_gate_entry_mode(rift_id, "raise")
    nexus.disable_rift_gate(rift_id)
    try:
        viewer.list_nexus_frame_names()
    except RuntimeError as refused:
        assert "disabled" in str(refused)
    nexus.enable_rift_gate(rift_id)
    nexus.disable_rift_gate("no-such-rift")  # unknown ids are ignored without an error

    inside, leave = threading.Event(), threading.Event()

    def long_work() -> None:
        """Stay inside the room until told to leave."""
        inside.set()
        leave.wait(timeout=10.0)

    # A thread that runs one of the room's methods is inside the room.
    rift.space.workstation.bind_method("work", long_work, weak_ref=False)
    rift.space.workstation.set_target("work", store="methods")
    busy = threading.Thread(target=rift.space.workstation.call_target, daemon=True)
    busy.start()
    assert inside.wait(timeout=5.0) and nexus.count_active_rift_threads(rift_id) == 1

    # Draining is final: newcomers are refused from then on, even when the wait times out.
    try:
        nexus.close_and_wait_rift(rift_id, timeout=0.2)
    except RuntimeError as timed_out:  # RiftGateDrainTimeoutError
        assert "Timeout" in str(timed_out)
    nexus.enable_rift_gate(rift_id)  # does not reopen a closed gate
    try:
        viewer.list_nexus_frame_names()
    except RuntimeError as closed:
        assert "closed" in str(closed)
    leave.set()
    busy.join(timeout=5.0)
    nexus.close_and_wait_rift(rift_id, timeout=5.0)  # now it drains
    nexus.remove_rift(rift_id)  # remove_rift drains the same way before it removes
    assert not nexus.has_rift(rift_id)
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Expert: Give a room a frame of its own

```python
"""Give a room a frame of its own, see the limits, and end the frame yourself."""

import melder as md


class Note:
    """A spell bound into the room's frame."""


def main() -> None:
    """Create, use, cap and end a Nexus frame in indexed mode."""
    nexus = md.Nexus()
    settings = nexus.create_configuration().with_rift_creation_enabled(True)
    settings.with_nexus_frame_mode(md.NexusFrameMode.indexed).with_max_nexus_frame_count(1)
    nexus.activate(settings)
    room = nexus.create_rift(configuration=nexus.create_rift_configuration().with_space_type("codegen"),
                             rift_name="author")
    room.mark_active()

    root = room.create_nexus_frame(frame_name="drafts")  # a dynamic, rift-enabled frame and its root
    room.create_frame_link("drafts")  # creating a frame does not link it
    note_id = root.bind(spell=Note, existence="unique", permissions="create")
    assert isinstance(root.meld(spell_id=note_id), Note)
    try:
        room.create_nexus_frame(frame_name="drafts")  # create never adopts an existing frame
    except ValueError as exists:
        assert "already exists" in str(exists)
    try:
        room.create_nexus_frame(frame_name="scratch")
    except ValueError as full:
        assert "cap" in str(full)

    nexus.remove_rift(room.id)
    assert md.Aether().list_frame_names() == ("drafts",)  # indexed frames outlive their rooms
    md.Aether().find_frame("drafts").cleanup()
    assert md.Aether().list_frame_names() == ()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

- Default mode `single`: one shared frame `aetheric_frame_system` (`create_nexus_frame()` takes no other name),
  gone with the last rift unless made `immutable=True`. `one_per_workspace`: a private frame per rift.

## Rules and errors

- `ValueError` from `create_frame_link`: Nexus does not allow the frame, or it is not `rift_enabled`.
- `ValueError` `... is disabled in frame ...`: the command rules refuse the call.
- `ValueError` from `commit_change`: a refused change (an unknown operation name too); the draft stays open, so
  `discard_change()`. `RuntimeError`: a second draft. `KeyError`: an unknown set name.
- `RuntimeError` `RiftGate entry is disabled` (mode `raise`) or `RiftGate is closed` (drained).
- End rooms with `rift.cleanup()` and switch Nexus off with `deactivate()`. Don't call `md.Nexus().cleanup()` in a
  running program: no Spellbook can be built after it.

## Next

- [Nexus and rifts](../rooms/nexus-and-rifts.md): opening rooms.
- [Attach your frame](../rooms/attach-your-frame.md): what a frame needs before a room can link it.
- [Rift rooms](../rooms/rift-rooms.md): the three room kinds.
- [Frame viewer](../introspection/frame-viewer.md): reading what a room can see.
- [Codegen room](../codegen/codegen-room.md): running code under these rules.
