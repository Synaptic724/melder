# The frame viewer: read a running frame

Read this when an agent must see what a frame holds without touching its objects.

Level: beginner to expert.

Surface: `rift.space.frame_viewer`, `get_view_spell()`, `get_view_conduit()`, `describe_spell_brief()`,
`describe_spell_missing_sections()`, `describe_missing_surface()`, `md.FrameViewer`, `md.ViewSpell`

A room's viewer answers questions about the frames its rift is linked to. It returns descriptions, never objects.

## Beginner: list what is there

```python
"""Goal: link a capability room to a frame and read its spells and conduits."""

import melder as md


class Ledger:
    """Keeps the accounts."""


class Reporter:
    """Reads the ledger."""


class Auditor:
    """Bound later."""


def main() -> None:
    """Open a viewer on one frame."""
    book = md.Spellbook(aetheric_frame="shop")
    book.bind(spell=Ledger, existence="unique")
    book.bind(spell=Reporter, existence="many")
    # rift_enabled is the frame's consent to be read; dynamic, so we can bind after conjure too.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                rift_enabled=True)
    root = book.conjure(name="shop-root")
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration().with_allowed_target_frame_names(["shop"]))
    capability = nexus.create_rift_configuration().with_space_type("capability")  # static shows built objects only
    rift = nexus.create_rift(configuration=capability, rift_name="observer")
    viewer = rift.space.frame_viewer
    assert isinstance(viewer, md.FrameViewer) and viewer.list_frame_names() == []  # nothing linked yet
    rift.create_frame_link("shop")
    assert viewer.list_frame_names() == ["shop"] and viewer.count_spell_records() == 2
    # A per-frame view takes the frame by keyword. A spell's source_id is "spellbook_id:spell_id".
    spells = viewer.get_view_spell(frame_name="shop")
    ids = {link.display_name: link.source_id for link in spells.list_spells()}
    assert set(ids) == {"Ledger", "Reporter"}  # the binding_name, or the class name without one
    assert spells.describe_spell_identity(ids["Reporter"])["existence"] == "many"
    conduits = viewer.get_view_conduit(frame_name="shop")
    [root_link] = conduits.list_conduits()
    assert conduits.describe_conduit_brief(root_link.source_id)["is_root_conduit"]

    # Nothing is cached: a bind after the link appears in the view you already hold.
    with book.transaction("bind"):
        book.bind(spell=Auditor, existence="many")
    assert len(spells.list_spells()) == 3
    rift.cleanup()
    nexus.deactivate()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: narrow first, then describe at the size you need

```python
"""Goal: filter links cheaply, then read one spell brief, whole, or one facet."""

import melder as md


class Ledger:
    """Keeps the accounts."""


class Archive:
    """Bound by name in a group."""


def main() -> None:
    """Lists and searches return links; only describe_* reads a record."""
    book = md.Spellbook(aetheric_frame="shop")
    book.bind(spell=Ledger, existence="unique")
    book.bind(spell=Archive, existence="unique", spellframe="store", binding_name="main")
    book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    root = book.conjure(name="shop-root")
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration().with_allowed_target_frame_names(["shop"]))
    capability = nexus.create_rift_configuration().with_space_type("capability")
    rift = nexus.create_rift(configuration=capability, rift_name="survey")
    rift.create_frame_link("shop")
    viewer = rift.space.frame_viewer
    spells = viewer.get_view_spell(frame_name="shop")

    # Narrow: by name, binding, spellframe, existence, permission or text.
    [ledger] = spells.list_spells_by_spell_name("Ledger")
    assert [link.display_name for link in spells.list_spells_by_spellframe("store")] == ["main"]
    assert [link.display_name for link in spells.search_spells_contains("Led")] == ["Ledger"]
    # Describe: brief, then the whole record, its payload, or one facet.
    assert spells.describe_spell_brief(ledger.source_id)["display_name"] == "Ledger"
    record = spells.describe_spell(ledger.source_id)
    assert "binding_payload" in record["visible_sections"]
    binding = spells.describe_spell_binding(ledger.source_id)  # also: identity, origin, index, resolution,
    assert binding["binding_payload"]["kind"] == "CLASS"       # metadata, source, research, class_profile
    assert "source_preview" in binding["binding_payload"]      # the default rules show a source preview
    # The viewer itself has the same calls; there frame_name is required, by keyword.
    assert viewer.describe_spell_brief(ledger.source_id, frame_name="shop")["display_name"] == "Ledger"
    try:
        viewer.list_spells()
    except ValueError as error:
        assert "frame_name is required" in str(error)
    else:
        raise AssertionError("expected a refusal")
    rift.cleanup()
    nexus.deactivate()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: what you are not being shown

```python
"""Goal: tell "hidden from me" from "not there", and see what a static room leaves out."""

import melder as md


class Ledger:
    """Keeps the accounts."""


class Reporter:
    """Reads the ledger."""


def main() -> None:
    """Ask the viewer for its own blind spots."""
    book = md.Spellbook(aetheric_frame="shop")
    book.bind(spell=Ledger, existence="unique", profile="detailed")  # publish the rich sections
    book.bind(spell=Reporter, existence="many")
    book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
    root = book.conjure(name="shop-root")
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration().with_allowed_target_frame_names(["shop"]))
    capability = nexus.create_rift_configuration().with_space_type("capability")
    rift = nexus.create_rift(configuration=capability, rift_name="observer")
    rift.create_frame_link("shop")
    spells = rift.space.frame_viewer.get_view_spell(frame_name="shop")
    ids = {link.display_name: link.source_id for link in spells.list_spells()}
    # A missing section can mean "not published" or "not allowed". The reason says which.
    assert spells.describe_spell_detail(ids["Ledger"])["reason"] == "acl_restricted"
    assert spells.describe_spell_detail(ids["Reporter"])["reason"] == "payload_not_detailed"
    missing = spells.describe_spell_missing_sections(ids["Ledger"])  # names only, never contents
    assert "class_profile" in missing["hidden_sections"]
    try:
        spells.get_spell_payload_section(ids["Ledger"], "class_profile")
    except ValueError as error:
        assert "is not visible" in str(error)
    else:
        raise AssertionError("expected a refusal")
    # A static room of the same frame shows only spells with a built object; `many` never has one.
    static = nexus.create_rift(rift_name="reader")
    static.create_frame_link("shop")
    static_viewer = static.space.frame_viewer
    assert static_viewer.get_view_spell(frame_name="shop").list_spells() == []
    root.meld(Ledger)
    assert static_viewer.count_spell_records() == 1
    assert ids["Reporter"] in static_viewer.describe_missing_surface(frame_name="shop")["hidden_spell_source_ids"]
    # Asking a view about another frame is refused, not answered about the wrong one.
    try:
        rift.space.frame_viewer.get_view_frame("shop").describe_missing_surface(frame_name="billing")
    except ValueError as error:
        assert "bound to frame 'shop'" in str(error)
    else:
        raise AssertionError("expected a refusal")
    static.cleanup()
    rift.cleanup()
    nexus.deactivate()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: several frames, and asking the viewer what it offers

```python
"""Goal: compare two linked frames, and read the viewer's own guide for agents."""

import json

import melder as md


class NorthCache:
    """North's cache."""


class SouthCache:
    """South's cache."""


def main() -> None:
    """A Nexus targets one frame unless its budget is raised."""
    roots = []
    for frame, spell in (("north", NorthCache), ("south", SouthCache)):
        book = md.Spellbook(aetheric_frame=frame)
        book.bind(spell=spell, existence="unique")
        book.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, rift_enabled=True)
        roots.append(book.conjure(name=f"{frame}-root"))
    nexus = md.Nexus()
    config = nexus.create_configuration().with_allowed_target_frame_names(["north", "south"])
    nexus.activate(config.with_multiple_target_frames(True).with_max_target_frame_count(2))
    capability = nexus.create_rift_configuration().with_space_type("capability")
    rift = nexus.create_rift(configuration=capability, rift_name="both")
    rift.create_frame_link("north")
    rift.create_frame_link("south")
    viewer = rift.space.frame_viewer
    # Host-wide reads cover every linked frame.
    assert viewer.get_view_multiframe().count_spell_records() == 2
    assert viewer.list_spell_names(frame_name="south") == ["SouthCache"]
    difference = viewer.compare_frames_brief("north", "south")
    assert difference["left_only_spell_count"] == 1 and difference["right_only_spell_count"] == 1
    # For an agent that has never seen the viewer: its main calls, and the system documents to read first.
    assert "describe_host_inventory" in viewer.describe_viewer_method_surface()["default_entrypoints"]
    guide = json.loads(viewer.describe_agent_onboarding_json())
    assert "__architecture__" in guide["recommended_system_objects"]  # md.__architecture__ and friends
    rift.cleanup()
    nexus.deactivate()
    for root in roots:
        root.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `ValueError`: a facade call without `frame_name=`, a frame the rift isn't linked to, an unknown source id, a
  hidden payload section, or a `frame_name` that isn't the view's frame.
- A per-frame `get_view_*` call without a frame name raises `TypeError`; the spell and conduit ones take it by
  keyword only. Lists and searches return links with `display_name` and `source_id`.
- A static room's viewer hides every spell without a built object, `many` ones always;
  `describe_frame_brief()` still counts them. To list a conduit's bound spells, built or not, use the room's
  `command_system.describe_spells_in_conduit(conduit_id)`.
- Linking a second frame without the budget raises `ValueError` ("Multiple target frames are disabled.").

## Next

- [Attach your frame](../rooms/attach-your-frame.md): the consent and budget rules of a link.
- [System documents](../introspection/system-documents.md): the documents the viewer points to.
- [Access control](../rooms/access-control.md): show or hide sections.
- [Rift rooms](../rooms/rift-rooms.md): the commands beside the viewer.
