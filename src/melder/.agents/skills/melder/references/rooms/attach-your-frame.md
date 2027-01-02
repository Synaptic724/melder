# Attach your frame

Read this when a Rift has to look into, or act on, a frame you built.

Level: beginner to advanced.

Surface: `md.Spellbook.configure_aether_frame()`, `md.Nexus`, `with_allowed_target_frame_names()`,
`with_denied_target_frame_names()`, `create_rift()`, `md.Rift.create_frame_link()`, `list_assigned_frame_names()`

A room sees a frame only when both sides agree: the frame opts in with its posture, and the Nexus allows its name.
Both are checked when the room links the frame.

## Beginner: link a room to your frame

```python
"""Goal: let a capability room look into a frame you built, and use it through the room."""

import melder as md


class Ledger:
    """What the frame holds."""


def main() -> None:
    """Opt the frame in, name it to the Nexus, then link a room."""
    # 1. The frame opts in to being seen. Set the posture BEFORE conjure, which freezes it.
    book = md.Spellbook(aetheric_frame="observed")
    book.bind(spell=Ledger, existence="unique", permissions="create")
    book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    conduit = book.conjure(name="observed-root")  # conjure publishes the frame to the Nexus

    # 2. The Nexus says which frames it may reach. The default allow list is ("default",).
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names(["observed"])
    nexus.activate(settings)

    # 3. Open a room and link it.
    configuration = nexus.create_rift_configuration().with_space_type("capability")
    rift = nexus.create_rift(configuration=configuration, rift_name="observer")
    rift.create_frame_link("observed")
    rift.create_frame_link("observed")  # linking again changes nothing
    assert rift.list_assigned_frame_names() == ("observed",)

    # Work through the room. With one linked frame, `frame_name` may be left out.
    root = rift.space.command_system.get_conduit_by_name("observed-root")
    assert root.meld("Ledger") is conduit.meld("Ledger")
    print("the room reaches the live world")

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: read each refusal

```python
"""Goal: read every refusal at the link, and know which side said no."""

import melder as md


def make_frame(frame: str, *, rift_enabled: bool) -> md.Conduit:
    """Conjure an empty frame with or without the opt-in; the caller cleans the conduit."""
    book = md.Spellbook(aetheric_frame=frame)
    if rift_enabled:
        book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    return book.conjure(name=f"{frame}-root")


def refused(rift: md.Rift, frame: str, expected: str) -> None:
    """Assert that linking the frame raises ValueError carrying the expected text."""
    try:
        rift.create_frame_link(frame)
    except ValueError as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f"{frame} was linked")


def main() -> None:
    """Try frames that each fail one check."""
    conduits = [make_frame(name, rift_enabled=True) for name in ("visible", "banned", "unlisted")]
    conduits.append(make_frame("closed", rift_enabled=False))
    # Declared but never conjured: nothing is published to link to.
    declared = md.Spellbook(aetheric_frame="declared")
    declared.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)

    nexus = md.Nexus()
    try:
        nexus.create_rift(rift_name="early")  # a Rift needs an activated Nexus
    except RuntimeError as error:
        assert str(error) == "Nexus is not configured."
    else:
        raise AssertionError("an inactive Nexus must refuse")
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names(["visible", "closed", "banned", "declared", "missing"])
    settings.with_denied_target_frame_names(["banned"])  # deny is checked first and wins
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("capability")
    rift = nexus.create_rift(configuration=configuration, rift_name="auditor")

    # The observer's side says no: the Nexus policy.
    refused(rift, "banned", "is denied by Nexus policy")
    refused(rift, "unlisted", "is not allowed by Nexus policy")
    # The frame's side says no: its posture, or it is not there.
    refused(rift, "closed", "AR requires rift_enabled")
    refused(rift, "missing", "does not exist")
    refused(rift, "declared", "has no descriptor")
    rift.create_frame_link("visible")
    assert rift.list_assigned_frame_names() == ("visible",)

    # The opt-in cannot be added later: conjure froze the posture.
    closed = md.Spellbook(aetheric_frame="closed")
    try:
        closed.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    except RuntimeError as error:
        assert "after it is frozen" in str(error)
    else:
        raise AssertionError("a conjured frame's posture must not change")

    closed.cleanup()
    declared.cleanup()
    rift.cleanup()
    for conduit in conduits:
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: the codegen bar, and the frame budget

```python
"""Goal: meet the higher bar of codegen rooms, and see how the Nexus counts the frames its rooms target."""

import melder as md


def make_frame(frame: str, *, ai_native: bool) -> md.Conduit:
    """Conjure a rift-enabled frame, dynamic and AI-native if asked; the caller cleans the conduit."""
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic" if ai_native else None, disposal=None, disposal_method_names=None,
        rift_enabled=True, ai_native=ai_native,
    )
    return book.conjure(name=f"{frame}-root")


def open_room(nexus: md.Nexus, kind: str, name: str) -> md.Rift:
    """Open one room of the given kind; the caller cleans it."""
    configuration = nexus.create_rift_configuration().with_space_type(kind)
    return nexus.create_rift(configuration=configuration, rift_name=name)


def main() -> None:
    """Link codegen and capability rooms to a static and an AI-native frame."""
    plain = make_frame("plain", ai_native=False)
    workshop = make_frame("workshop", ai_native=True)
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names(["plain", "workshop"])
    nexus.activate(settings)

    # A codegen room writes code, so its frame must be dynamic and ai_native as well.
    maker = open_room(nexus, "codegen", "maker")
    try:
        maker.create_frame_link("plain")
    except ValueError as error:
        assert "Codegen AR requires ai_native_enabled" in str(error)
    else:
        raise AssertionError("codegen needs ai_native")
    maker.create_frame_link("workshop")

    # By default all rooms of a Nexus together target ONE frame.
    observer = open_room(nexus, "capability", "observer")
    try:
        observer.create_frame_link("plain")
    except ValueError as error:
        assert str(error) == "Multiple target frames are disabled."
    else:
        raise AssertionError("a second target frame must be refused")
    observer.create_frame_link("workshop")  # a frame already targeted costs nothing more

    # Ending the last room on a frame frees its place in the budget.
    maker.cleanup()
    observer.cleanup()
    later = open_room(nexus, "capability", "later")
    later.create_frame_link("plain")
    assert later.list_assigned_frame_names() == ("plain",)
    print("the budget followed the rooms")

    later.cleanup()
    workshop.cleanup()
    plain.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Order: posture, `conjure`, Nexus allow list, `activate`, `create_rift`, `create_frame_link`.
- A refused link raises `ValueError`, and the message names the check that refused. A frame named `default` is on the
  default allow list.
- `ai_native=True` needs `system_state="dynamic"`, else `conjure` raises `ValueError`.
- `create_rift` raises `ValueError` for a name in use and when `with_rift_creation_enabled(False)` is set (creation is
  on by default). The default room kind is `static`.
- To target more than one frame set `with_multiple_target_frames(True)` and `with_max_target_frame_count(n)`.
- `rift.cleanup()` ends the room. Clean up rooms before the worlds they look into.

## Next

- [Nexus and rifts](../rooms/nexus-and-rifts.md): the objects behind rooms.
- [Rift rooms](../rooms/rift-rooms.md): what each room kind can do.
- [Access control](../rooms/access-control.md): what a linked room may see and use.
- [Posture](../frames/posture.md): the frame settings a link reads.
- [Codegen room](../codegen/codegen-room.md): write code into a linked frame.
- [Many agents](../codegen/many-agents.md): several rooms, several frames.
