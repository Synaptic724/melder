# Rift rooms: what each kind may do

Read this when you give an agent or a tool a room and must choose what it may do there.

Level: beginner to expert.

Surface: `rift.space`, `command_system`, `list_supported_command_methods()`, `run_command()`, `describe_command()`,
`tool_definitions()`, `register_action_pre_hook()`, `memory_system`, `md.RiftSpaceType`, `md.MutationResearch`

A rift has exactly one room, and the room's kind, chosen when the rift is made, decides which commands it has.

## Beginner: pick a room kind

```python
"""Goal: open one room of each kind and compare what each can do."""

import melder as md


def open_rift(nexus: md.Nexus, kind: str) -> md.Rift:
    """Open a rift whose room is of this kind."""
    config = nexus.create_rift_configuration()
    config.with_space_type(kind)
    return nexus.create_rift(configuration=config, rift_name=kind)


def main() -> None:
    """Compare static, capability and codegen rooms."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration())
    rifts = [open_rift(nexus, kind.value) for kind in md.RiftSpaceType]  # static, capability, codegen
    commands = {rift.space.space_kind: set(rift.space.command_system.list_supported_command_methods())
                for rift in rifts}

    # Each room kind has its own commands: a room simply lacks the ones that are not its kind's.
    assert "meld_existing_spell" in commands["static"]  # reuse what exists...
    assert not {"meld", "link", "create_lesser_conduit"} & commands["static"]  # ...nothing that creates or rewires
    assert {"meld", "link", "create_lesser_conduit"} <= commands["capability"]
    # A codegen room writes code instead of melding: validate it, run it, keep it.
    assert {"validate_codegen", "execute_codegen", "materialize_codegen"} <= commands["codegen"]
    assert "meld" not in commands["codegen"]

    # One room per rift, for its whole life: there is no command that changes its kind.
    room = rifts[0].space
    assert rifts[0].space is room
    try:
        nexus.create_rift_configuration().with_space_type("admin")
    except ValueError as error:
        assert "Expected one of" in str(error)
    else:
        raise AssertionError("expected a refusal")
    for rift in rifts:
        rift.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Intermediate: work in a room on a linked frame

```python
"""Goal: act through rooms on a linked frame, and call their commands by name."""

import melder as md


class Ledger:
    """A shared ledger."""


def open_rift(nexus: md.Nexus, kind: str) -> md.Rift:
    """Open a rift of one kind and link it to the shop frame."""
    config = nexus.create_rift_configuration()
    config.with_space_type(kind)
    rift = nexus.create_rift(configuration=config, rift_name=kind)
    rift.create_frame_link("shop")  # a room acts only on frames it is linked to
    return rift


def main() -> None:
    """Create through a capability room, reuse through a static one, then call by name."""
    book = md.Spellbook(aetheric_frame="shop")
    book.bind(spell=Ledger, existence="unique")
    book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    root = book.conjure(name="shop-root")
    nexus = md.Nexus()
    config = nexus.create_configuration()
    config.with_allowed_target_frame_names(["shop"])
    nexus.activate(config)
    reader, worker = open_rift(nexus, "static"), open_rift(nexus, "capability")
    read, work = reader.space.command_system, worker.space.command_system

    # Everything bound on the conduit, built or not.
    assert len(read.describe_spells_in_conduit(root.id)) == 1

    # A command names the conduit by id, and the frame.
    try:
        read.meld_existing_spell(root.id, "Ledger", frame_name="shop")
    except ValueError as error:
        assert "is not live" in str(error)  # nothing has been built yet, and this command builds nothing
    else:
        raise AssertionError("expected a refusal")
    ledger = work.meld(root.id, "Ledger", frame_name="shop")
    assert ledger is root.meld(Ledger)
    assert read.meld_existing_spell(root.id, "Ledger", frame_name="shop") is ledger

    # For a harness: describe, call by name, and get a wrong call back as data instead of a traceback.
    assert "conduit_id" in str(read.describe_command("meld_existing_spell")["signature"])
    absent = read.run_command("meld", {"conduit_id": root.id})
    assert isinstance(absent, dict) and absent["reason"] == "command_not_supported"
    wrong = read.run_command("meld_existing_spell", {"spell": "Ledger"})
    assert isinstance(wrong, dict) and wrong["reason"] == "command_arguments_invalid"
    assert "conduit_id" in wrong["missing_arguments"]
    tools = read.tool_definitions()  # JSON-ready: name, description, input_schema
    assert {tool["name"] for tool in tools} == set(read.list_supported_command_methods())

    reader.cleanup()
    worker.cleanup()
    nexus.deactivate()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: gate and record what a room does

```python
"""Goal: veto a command with an action hook, and keep a record of the commands that ran."""

from typing import Any

import melder as md


class Ledger:
    """A shared ledger."""


def main() -> None:
    """Let a meld run only once it is approved."""
    book = md.Spellbook(aetheric_frame="shop")
    book.bind(spell=Ledger, existence="unique")
    book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    root = book.conjure(name="shop-root")
    nexus = md.Nexus()
    config = nexus.create_configuration()
    config.with_allowed_target_frame_names(["shop"])
    nexus.activate(config)
    rift_config = nexus.create_rift_configuration()
    rift_config.with_space_type("capability")
    rift = nexus.create_rift(configuration=rift_config, rift_name="ops")
    rift.create_frame_link("shop")
    room = rift.space
    ran: list[str] = []
    approved: list[str] = []

    def record(memory: Any) -> None:
        """Keep the name of every command that ran."""
        ran.append(memory.action_name)

    def require_approval() -> None:
        """Stop a meld that nobody approved."""
        if "meld" not in approved:
            raise PermissionError("meld needs approval")

    room.memory_system.register_memory_callback(record)
    # Categories are "command", "viewer" and "codegen". A pre hook that raises stops the command.
    hook = room.register_action_pre_hook("command", "meld", require_approval)
    try:
        room.command_system.meld(root.id, "Ledger", frame_name="shop")
    except PermissionError:
        print("stopped before it ran")
    else:
        raise AssertionError("expected a refusal")
    approved.append("meld")
    room.command_system.meld(root.id, "Ledger", frame_name="shop")
    assert ran == ["meld"]  # the stopped call left no record
    room.unregister_action_hook(hook)  # by id only; an unknown id does nothing

    rift.cleanup()
    nexus.deactivate()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: research commands by room kind

```python
"""Goal: see which research commands each room has, and when they answer."""

import melder as md


def main() -> None:
    """Static has none, capability reads the research record, codegen writes it too."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration())
    rooms = {}
    for kind in ("static", "capability", "codegen"):
        config = nexus.create_rift_configuration()
        config.with_space_type(kind)
        rooms[kind] = nexus.create_rift(configuration=config, rift_name=kind)
    research = {kind: {name for name in rift.space.command_system.list_supported_command_methods()
                       if name.startswith("research_")} for kind, rift in rooms.items()}
    assert research["static"] == set()
    assert research["capability"] and research["capability"] < research["codegen"]
    writes = research["codegen"] - research["capability"]
    assert {"research_create_lane", "research_archive", "research_set_campaign", "research_preview"} <= writes

    # A command can be present and still refuse: research answers only while MutationResearch is on.
    capability = rooms["capability"].space.command_system
    try:
        capability.research_heads()
    except RuntimeError as error:
        assert "MutationResearch is not active" in str(error)
    else:
        raise AssertionError("expected a refusal")
    lab = md.MutationResearch()
    lab_config = lab.create_configuration()
    lab_config.with_defaults().activate()
    lab.activate(lab_config)
    assert isinstance(capability.research_heads(), dict)
    # Switching research on gives a capability room no write commands.
    refused = capability.run_command("research_create_lane", {"name": "x"})
    assert isinstance(refused, dict) and refused["reason"] == "command_not_supported"

    for rift in rooms.values():
        rift.cleanup()
    nexus.deactivate()
    lab.deactivate()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Calling a command the room lacks raises `AttributeError`; `run_command()` answers `accepted: False` instead.
- A command on a frame the rift isn't linked to raises `ValueError` ("Projection set for frame ... was not found");
  a conduit id the room may not use raises `ValueError` ("Command access to conduit ... is disabled").
- `meld_existing_spell` on something not built yet raises `ValueError` ("is not live"); for a `many` spell it
  raises `RuntimeError`.
- `describe_spells_in_conduit(conduit_id)` lists every bound spell; `describe_spell_status_by_id` answers for
  one that is not built.
- Memory records cover commands that succeed, `describe_command` and `list_supported_command_methods` included;
  a failed or stopped command leaves no record.
- Unknown hook category or room kind: `ValueError`. Research commands while research is off: `RuntimeError`.

## Next

- [Nexus and rifts](../rooms/nexus-and-rifts.md): open and end rifts.
- [Workstation](../rooms/workstation.md): keep results between commands.
- [Frame viewer](../introspection/frame-viewer.md): what a room can read.
- [Codegen room](../codegen/codegen-room.md): writing code in a room.
- [Access control](../rooms/access-control.md): narrow what a linked room may touch.
