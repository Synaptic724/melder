# Many agents

Read this when several agents write and run code at the same time, or one room has to work on several frames.

Level: beginner to advanced.

Surface: `md.Nexus`, `create_rift()`, `md.Rift.create_frame_link()`, `execute_codegen(frame_name=)`,
`with_multiple_target_frames()`, `with_max_target_frame_count()`, `space.workstation`, `space.memory_system`

Give each agent its own Rift. Rooms share the frame they target, not their benches or logs, and scripts in different
rooms run at the same time.

## Beginner: one room per agent

```python
"""Goal: two agents write and run code at the same time, each in a room of its own."""

import threading
from typing import Any, Dict, List

import melder as md


class Meter:
    """One shared object that every agent can read."""

    def __init__(self) -> None:
        """Set the reading."""
        self.reading = 7


def main() -> None:
    """Run one script per agent on its own thread."""
    frame = "factory-world"
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    book.bind(spell=Meter, existence="unique", permissions="create")
    conduit = book.conjure(name="factory-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    # Any number of rooms may target one frame: the Nexus budget counts frames, not rooms.
    rifts: Dict[str, md.Rift] = {}
    for agent in ("adder", "joiner"):
        configuration = nexus.create_rift_configuration().with_space_type("codegen")
        rifts[agent] = nexus.create_rift(configuration=configuration, rift_name=f"agent-{agent}")
        rifts[agent].create_frame_link(frame)

    jobs = {
        "adder": "root = command.get_conduit_by_name('factory-root')\nresult = root.meld('Meter').reading + 1\n",
        "joiner": "result = '-'.join(str(n) for n in range(4))\n",
    }
    answers: Dict[str, Dict[str, object]] = {}

    def run(agent: str) -> None:
        """Execute one agent's script in that agent's room."""
        answers[agent] = rifts[agent].space.command_system.execute_codegen(jobs[agent])

    threads = [threading.Thread(target=run, args=(agent,)) for agent in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert (answers["adder"]["result"], answers["joiner"]["result"]) == (8, "0-1-2-3")

    # A room's memory holds only that room's calls.
    seen: List[Any] = []  # md does not export the record's type
    watched = rifts["adder"].space.memory_system
    subscription = watched.register_memory_callback(seen.append)
    for rift in rifts.values():
        rift.space.command_system.execute_codegen("result = 1\n")
    assert [record.action_name for record in seen] == ["execute_codegen"]
    watched.unregister_memory_callback(subscription)

    for rift in rifts.values():
        rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: what runs at the same time

```python
"""Goal: see that two rooms run scripts together, and that one room runs one script at a time."""

import threading
from typing import Dict, List, Sequence

import melder as md


def enter(room: md.RiftSpace, outcomes: List[Dict[str, object]]) -> None:
    """Run the waiting script in one room and keep the payload."""
    # The script blocks until a second script reaches the same barrier.
    outcomes.append(room.command_system.execute_codegen("result = workstation.get('barrier').wait()\n"))


def meet(rooms: Sequence[md.RiftSpace], wait: float) -> List[Dict[str, object]]:
    """Run the script once per entry of `rooms`, on two threads, around one barrier."""
    barrier = threading.Barrier(2, timeout=wait)
    for room in rooms:
        room.workstation.bind_object("barrier", barrier)  # each room keeps its own handle on it
    outcomes: List[Dict[str, object]] = []
    threads = [threading.Thread(target=enter, args=(room, outcomes)) for room in rooms]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return outcomes


def main() -> None:
    """Open two rooms and run the same script in two rooms, then twice in one."""
    frame = "meeting-world"
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="meeting-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    rifts: List[md.Rift] = []
    for name in ("left", "right"):
        configuration = nexus.create_rift_configuration().with_space_type("codegen")
        rift = nexus.create_rift(configuration=configuration, rift_name=name)
        rift.create_frame_link(frame)
        rifts.append(rift)
    left, right = rifts[0].space, rifts[1].space

    # Two rooms: both scripts are inside at once, so they meet.
    together = meet([left, right], wait=10)
    assert sorted(str(answer["result"]) for answer in together) == ["0", "1"]

    # One room twice: the second script starts only after the first ends, so nobody arrives.
    alone = meet([left, left], wait=1)
    assert all(str(answer["runtime_error"]).startswith("BrokenBarrierError") for answer in alone)

    for rift in rifts:
        rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: one room, several frames

```python
"""Goal: one room works in two worlds, and every call says which one it means."""

import melder as md


class Invoice:
    """Billing's own class."""


class Product:
    """Catalog's own class. A class is registered once, so each world binds its own."""


def open_world(frame: str, spell: type) -> md.Conduit:
    """Conjure one frame that codegen rooms may target; the caller cleans the conduit."""
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    book.bind(spell=spell, existence="unique", permissions="create")
    return book.conjure(name=f"{frame}-root")


def main() -> None:
    """Link two frames to one room and drive both."""
    billing = open_world("billing", Invoice)
    catalog = open_world("catalog", Product)
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names(["billing", "catalog"])
    # A Nexus targets one frame unless you raise BOTH of these. The count spans all rooms.
    settings.with_multiple_target_frames(True)
    settings.with_max_target_frame_count(2)
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="two-worlds")
    rift.create_frame_link("billing")
    rift.create_frame_link("catalog")
    assert sorted(rift.list_assigned_frame_names()) == ["billing", "catalog"]
    commands = rift.space.command_system

    # With two frames there is no default, and Melder will not pick one for you.
    try:
        commands.execute_codegen("result = 1\n")
    except ValueError as error:
        assert str(error) == "Rift has no default runtime frame."
    else:
        raise AssertionError("two frames must not have a default")

    # The frame of the run does not pass down: `command` calls inside the script need it too.
    inner = commands.execute_codegen("result = command.list_conduit_names()\n", frame_name="billing")
    assert inner["runtime_error"] == "ValueError: Rift has no default runtime frame."
    named = commands.execute_codegen(
        "result = command.list_conduit_names(frame_name='billing')\n", frame_name="billing",
    )
    assert named["result"] == ("billing-root",)

    # `frame_name` picks whose codegen rules the code runs under. What the code can reach is another matter:
    # each `command` call is checked against the command rules of the frame that the call names.
    across = commands.execute_codegen(
        "result = command.list_conduit_names(frame_name='catalog')\n", frame_name="billing",
    )
    assert across["result"] == ("catalog-root",)

    # An explicit frame_name is not checked against the room's links: the script still runs.
    loose = nexus.create_rift(
        configuration=nexus.create_rift_configuration().with_space_type("codegen"), rift_name="unlinked",
    )
    ran = loose.space.command_system.execute_codegen("result = 1\n", frame_name="billing")
    assert ran["accepted"] is True  # accepted does not mean "linked"
    reach = loose.space.command_system.execute_codegen(
        "result = command.list_conduit_names(frame_name='billing')\n", frame_name="billing",
    )
    assert reach["runtime_error"] == "ValueError: Projection set for frame 'billing' was not found."

    loose.cleanup()
    rift.cleanup()
    billing.cleanup()
    catalog.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- One room runs one script at a time: parallel work needs one room per agent.
- Rift names are unique: a second `create_rift(rift_name=...)` with the same name raises `ValueError`.
- A shared frame means shared objects: guard your own mutable state.
- Frame budget: the defaults allow one target frame. A second one raises `ValueError` ("Multiple target frames are
  disabled.") until `with_multiple_target_frames(True)`; past the cap it raises "Nexus target-frame cap has been
  reached.". Both count distinct frames across every Rift of the Nexus.
- With several frames, pass `frame_name=` to `validate_codegen`, `execute_codegen` and `materialize_codegen`, and to
  each `command` call inside a script.
- A room with no linked frame raises `ValueError` without `frame_name`; with one it runs under the default rules, and
  `command` calls for that frame fail. Link the frame before you trust a result.
- End every Rift with `rift.cleanup()` before you clean up the worlds it looks into.

## Next

- [Codegen room](../codegen/codegen-room.md): payloads, refusals and the default rules.
- [Attach your frame](../rooms/attach-your-frame.md): what a frame needs before a room can link it.
- [Workstation](../rooms/workstation.md): what a room's bench can hold.
- [Rift rooms](../rooms/rift-rooms.md): the other room kinds.
