# The Nexus and its rifts

Read this when an agent or a tool needs its own doorway into a running Melder program.

Level: beginner to advanced.

Surface: `md.Nexus()`, `create_configuration()`, `activate()`, `deactivate()`, `create_rift_configuration()`,
`create_rift()`, `get_rift_by_name()`, `remove_rift()`, `md.Rift`, `md.NexusConfiguration`, `md.RiftConfiguration`

The Nexus keeps the rifts of the process. Each rift owns one room (its `space`) with the tools that room's kind
allows, and can be linked to frames that consent.

## Beginner: switch the Nexus on and open a rift

```python
"""Goal: switch the Nexus on and open two rifts, each with its own room."""

import melder as md


def main() -> None:
    """Activate, open, close."""
    nexus = md.Nexus()  # one per process
    assert md.Aether().nexus is nexus
    assert not nexus.is_configured and not nexus.is_activated

    # create_configuration() only builds, defaults already applied. activate() installs it, seals it and turns
    # the Nexus on - unlike Aether, you don't activate the configuration yourself.
    config = nexus.create_configuration()
    nexus.activate(config)
    assert nexus.is_configured and nexus.is_activated and config.frozen

    # Without a rift configuration you get the default room: static, which reads and reuses only.
    reader = nexus.create_rift(rift_name="reader")
    assert reader.space.space_kind == "static"

    # Choose the room with a rift configuration: "static", "capability" or "codegen".
    rift_config = nexus.create_rift_configuration()
    rift_config.with_space_type("capability")
    rift_config.with_space_name("bench")
    worker = nexus.create_rift(configuration=rift_config, rift_name="worker")
    assert worker.space.space_kind == "capability" and worker.space.space_name == "bench"
    assert worker.space.owner_rift_id == worker.id
    assert worker.is_registered and worker.is_active  # both true as soon as it exists

    worker.cleanup()  # ends the rift: its room, its name and its registration
    reader.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Intermediate: find rifts, end them, switch the Nexus off

```python
"""Goal: look rifts up, end them, and see what switching the Nexus off does not stop."""

import melder as md


def main() -> None:
    """One configuration, one rift; registry lookups; the two off switches."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration())

    rift_config = nexus.create_rift_configuration()
    rift_config.with_space_type("capability")
    ops = nexus.create_rift(configuration=rift_config, rift_name="ops")
    try:
        nexus.create_rift(configuration=rift_config, rift_name="ops-2")
    except ValueError as error:
        assert "already been consumed" in str(error)
    else:
        raise AssertionError("expected a refusal")
    try:
        nexus.create_rift(rift_name="ops")
    except ValueError as error:
        assert "already exists" in str(error)
    else:
        raise AssertionError("expected a refusal")

    other = nexus.create_rift()  # unnamed rifts are named for you
    assert other.rift_name is not None and other.rift_name.startswith("nexus_rift_")
    assert nexus.get_rift_by_name("ops") is ops
    assert nexus.has_rift(ops.id) and set(nexus.list_rift_ids()) == {ops.id, other.id}

    # is_active is a label that nothing checks: an inactive rift's room still answers.
    ops.mark_inactive()
    assert ops.space.command_system.list_supported_command_methods()

    # deactivate() stops new rifts, new frame links and registry calls. Rooms that exist keep working, their
    # linked frames included, until their rift ends.
    nexus.deactivate()
    assert nexus.is_configured and not nexus.is_activated
    assert ops.space.command_system.list_supported_command_methods()
    for registry_call in (nexus.create_rift, nexus.list_rift_ids):
        try:
            registry_call()
        except RuntimeError as error:
            assert "disabled" in str(error)
        else:
            raise AssertionError("expected a refusal")

    ops.cleanup()  # ending a rift works with the Nexus off; nexus.remove_rift() needs it on
    nexus.activate()  # the installed configuration is still there
    nexus.remove_rift(other.id)
    assert nexus.list_rift_ids() == []
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Advanced: what the Nexus allows

```python
"""Goal: gate rift creation and access with the Nexus configuration."""

import uuid

import melder as md


def main() -> None:
    """A creation token, a rift cap, creation off and direct access off."""
    nexus = md.Nexus()
    token = uuid.uuid4().hex  # a secret of your program: never log it
    config = nexus.create_configuration()
    config.with_creation_token_required(True).with_creation_token(token)
    config.with_max_active_rift_count(1)  # 0, the default, means no limit
    nexus.activate(config)
    try:
        nexus.create_rift()
    except ValueError as error:
        assert "creation token" in str(error)
    else:
        raise AssertionError("expected a refusal")
    first = nexus.create_rift(creation_token=token)
    try:
        nexus.create_rift(creation_token=token)
    except ValueError as error:
        assert "cap has been reached" in str(error)
    else:
        raise AssertionError("expected a refusal")
    first.cleanup()

    # A live Nexus reads its policy at every check, so it takes a new one only while it is off.
    try:
        nexus.configure(nexus.create_configuration())
    except RuntimeError as error:
        assert "while it is active" in str(error)
    else:
        raise AssertionError("expected a refusal")
    nexus.deactivate()

    closed = nexus.create_configuration()
    closed.with_direct_rift_access(False)
    nexus.activate(closed)
    hidden = nexus.create_rift(rift_name="hidden")
    try:
        nexus.get_rift(hidden.id)
    except ValueError as error:
        assert "access is disabled" in str(error)
    else:
        raise AssertionError("expected a refusal")
    assert nexus.has_rift(hidden.id)  # whether it exists is still visible
    hidden.cleanup()
    nexus.deactivate()

    nexus.activate(nexus.create_configuration().with_rift_creation_enabled(False))
    try:
        nexus.create_rift()
    except ValueError as error:
        assert "creation is disabled" in str(error)
    else:
        raise AssertionError("expected a refusal")
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError` "Nexus is not configured" or "Nexus is disabled": activate it first.
- `RuntimeError` from `configure()` or `activate(new_config)` while it is on: `deactivate()` first.
- `ValueError`: a used rift configuration, a name taken, a missing or wrong token, the rift cap reached, creation or
  direct access switched off, an unknown rift id or name.
- To take access away, end the rift (`rift.cleanup()` or `nexus.remove_rift(id)`). `mark_inactive()` and
  `deactivate()` leave open rooms working, their linked frames included.
- Ending a rift waits for the threads inside it. If they don't leave in time, `cleanup()` raises `RuntimeError`,
  the rift stays registered and closed to new calls, and you call it again.
- Linking a rift to a frame needs the frame's `rift_enabled` and the Nexus's allow-list, which holds only
  `"default"` at first.

## Next

- [Attach your frame](../rooms/attach-your-frame.md): link a rift to your frame.
- [Rift rooms](../rooms/rift-rooms.md): what each room kind may do.
- [Named scopes](../rooms/named-scopes.md): watch named lesser scopes through a rift.
- [Access control](../rooms/access-control.md): what a linked room may see and do.
