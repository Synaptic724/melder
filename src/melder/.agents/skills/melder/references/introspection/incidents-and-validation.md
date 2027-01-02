# Incidents and validation

Read this when a change to a live world may have broken something, or a meld says that an incident is open.

Level: beginner to advanced.

Surface: `Conduit.validate_resolution()`, `get_resolution_state()`, `md.SpellbookValidationError`, `md.Nexus`,
`Rift.create_frame_link()`, and a room's `command_system.devops_list_incidents()` / `devops_validate_pending()`

In a dynamic world a change (notch, late bind, cleanup, transfer) can leave a class broken or not fully checked.
`validate_resolution()` checks it now. What Melder recorded about it is read through a Nexus room.

## Beginner: check a world after a change

```python
"""Goal: switch in a version that cannot be built, find it with validate_resolution(), and switch back."""

from typing import Protocol

import melder as md


class Pricing(Protocol):
    """The frame every price version is bound under."""


class PriceV1:
    """The working version."""


class PriceV2:
    """Broken: it asks for a price, which is itself."""

    def __init__(self, price: Pricing) -> None:
        """Keep it."""
        self.price = price


def main() -> None:
    """Notch the broken version unchecked, check the world, notch back, check again."""
    book = md.Spellbook()
    first = book.bind(spell=PriceV1, spellframe=Pricing, existence="unique")
    conduit = book.conjure(dynamic=True, name="root")
    active = conduit.get_spell_by_spell_id(first)
    assert active is not None
    index = active.spell_index
    second = conduit.bind_inactive(spell=PriceV2, spell_index=index, spellframe=Pricing, existence="unique")
    # validate=False switches without checking; by default the notch itself would raise here.
    conduit.notch_spell(spell_index=index, spell_id=second, validate=False)
    try:
        conduit.validate_resolution()  # checks every class that a change marked
        raise AssertionError("expected SpellbookValidationError")
    except md.SpellbookValidationError as error:
        assert [spell.spell_name for spell in error.broken_spells] == ["PriceV2"]
        assert "SELF_DEPENDENCY" in str(error)  # each line names the fault and what to change
    conduit.notch_spell(spell_index=index, spell_id=first)  # undo the change
    assert conduit.validate_resolution() is not None  # all pass: returns the conduit's resolution state
    assert isinstance(conduit.meld(spellframe=Pricing), PriceV1)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

- It checks what changes marked and what was refused before, not untouched healthy classes, and it waits for an
  open bind window or notch. An automatic world cannot change, so nothing is checked and no incidents are recorded.
- `get_resolution_state()` reads the last findings without checking. It does not hold a class's own constructor
  faults, so a clean state does not prove that nothing is broken.

## Intermediate: read the incidents and fix the cause

```python
"""Goal: read the incidents recorded for a broken version in a Nexus room, fix the code, and see them resolve."""

from typing import Protocol

import melder as md


class Pricing(Protocol):
    """The frame every price version is bound under."""


class PriceV1:
    """The working version."""


class PriceV2:
    """Broken: it asks for a price, which is itself."""

    def __init__(self, price: Pricing) -> None:
        """Keep it."""
        self.price = price


class PriceV3:
    """The fix."""


class Till:
    """Built on the price."""

    def __init__(self, price: Pricing) -> None:
        """Keep the price."""
        self.price = price


def main() -> None:
    """Break the price, read what was recorded, fix it, and watch the records end."""
    book = md.Spellbook()
    # A room may only look into a frame that says rift_enabled, and it must say so before conjure.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                rift_enabled=True)
    first = book.bind(spell=PriceV1, spellframe=Pricing, existence="unique")
    book.bind(spell=Till, existence="many")
    conduit = book.conjure(dynamic=True, name="root")
    # Open a capability room onto the "default" frame, where this book lives.
    nexus = md.Nexus()
    nexus_configuration = nexus.create_configuration()
    nexus_configuration.with_rift_creation_enabled(True)
    nexus.activate(nexus_configuration)
    rift_configuration = nexus.create_rift_configuration()
    rift_configuration.with_space_type("capability")  # codegen rooms serve the same commands
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops")
    rift.mark_active()
    rift.create_frame_link("default")
    room = rift.space.command_system

    active = conduit.get_spell_by_spell_id(first)
    assert active is not None
    index = active.spell_index
    second = conduit.bind_inactive(spell=PriceV2, spell_index=index, spellframe=Pricing, existence="unique")
    conduit.notch_spell(spell_index=index, spell_id=second, validate=False)
    [owed] = room.devops_list_incidents(conduit.id)
    assert (owed.kind, owed.status) == ("validation_required", "open")
    try:
        room.devops_validate_pending(conduit.id)  # runs every owed check now, building nothing
        raise AssertionError("expected SpellbookValidationError")
    except md.SpellbookValidationError as error:
        assert "1 of 1" in str(error)
    broken, dependent = room.devops_list_incidents(conduit.id)
    assert (broken.kind, broken.root_cause_code) == ("spell_broken", "SELF_DEPENDENCY")
    assert dependent.kind == "impacted_by_dependency"  # Till: broken only because of the price
    assert dependent.root_incident_id == broken.incident_id

    third = conduit.bind_inactive(spell=PriceV3, spell_index=index, spellframe=Pricing, existence="unique")
    conduit.notch_spell(spell_index=index, spell_id=third)  # the fix
    assert isinstance(conduit.meld(Till).price, PriceV3)
    # Building the price as Till's part closes nothing: a direct meld or validate_resolution() does.
    assert [record.status for record in room.devops_list_incidents(conduit.id)] == ["open", "open"]
    conduit.meld(spellframe=Pricing)
    broken, dependent = room.devops_list_incidents(conduit.id)
    assert (broken.resolved_by, dependent.resolved_by) == ("validated", "root_resolved")
    assert room.devops_list_incidents(conduit.id, status="open") == ()

    nexus.remove_rift(rift.id)
    conduit.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

- A record is a read-only copy: `kind`, `severity`, `status`, `summary`, `root_cause_code`, `root_cause_details`,
  `root_incident_id`, `dependent_incident_ids`, `found_by`, `change_id`, `resolved_by`, `root_ids`,
  `spell_index_id`.
- A missing binding or a constructor that raises leaves no open record: meld each changed class before you
  call the world healthy.
- Kinds: `spell_broken`, `impacted_by_dependency`, `validation_required`, and after a failed transfer
  `ownership_transfer_failed` or `ownership_transfer_needs_revalidation`. Only Melder opens and resolves them.

## Advanced: cleanups, late binds, and refused commands

```python
"""Goal: incidents after cleanup_spell() and late binds, and what the room commands refuse."""

import melder as md


class Part:
    """Disposed later."""


class Machine:
    """Takes a Part."""

    def __init__(self, part: Part) -> None:
        """Keep the part."""
        self.part = part


class Loop:
    """A late bind that can never be built: it needs itself."""

    def __init__(self, other: "Loop") -> None:
        """Keep it."""
        self.other = other


class Gauge:
    """A late bind that is fine."""


def open_room(nexus: md.Nexus, kind: str) -> md.Rift:
    """Open a room onto the "default" frame. The caller removes the Rift."""
    configuration = nexus.create_rift_configuration()
    configuration.with_space_type(kind)
    rift = nexus.create_rift(configuration=configuration, rift_name=kind)
    rift.mark_active()
    rift.create_frame_link("default")
    return rift


def main() -> None:
    """Dispose a part, bind late, and ask the commands for things they refuse."""
    book = md.Spellbook()
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                rift_enabled=True)
    part = book.bind(spell=Part, existence="unique")
    book.bind(spell=Machine, existence="many")
    conduit = book.conjure(dynamic=True, name="root")
    child = conduit.create_lesser_conduit()
    nexus = md.Nexus()
    nexus_configuration = nexus.create_configuration()
    nexus_configuration.with_rift_creation_enabled(True)
    nexus.activate(nexus_configuration)
    rift = open_room(nexus, "capability")
    room = rift.space.command_system

    conduit.cleanup_spell(spell_id=part)  # whatever takes a Part now owes a check
    [owed] = room.devops_list_incidents(child.id)  # a lesser conduit lists its root's Spellbook
    assert owed.kind == "validation_required" and "Machine" in owed.summary
    assert len(room.devops_validate_pending(conduit.id)) == 1  # passes: a missing input is not broken
    try:
        conduit.bind(spell=Loop, existence="unique")  # stays bound, and broken
        raise AssertionError("expected SpellbookValidationError")
    except md.SpellbookValidationError:
        pass
    conduit.bind(spell=Gauge, existence="unique")  # passes, but its full check is still owed
    still_open = room.devops_list_incidents(conduit.id, status="open")
    assert sorted(record.kind for record in still_open) == ["spell_broken", "validation_required"]
    loop = book.registered_spell_id(Loop)
    conduit.cleanup_spell(spell_id=loop)  # disposing the broken class ends its incident
    resolved = room.devops_list_incidents(conduit.id, status="resolved")
    assert [record.resolved_by for record in resolved if record.kind == "spell_broken"] == ["removed"]

    static = open_room(nexus, "static")
    try:
        static.space.command_system.devops_list_incidents(conduit.id)
        raise AssertionError("expected RuntimeError")
    except RuntimeError as error:
        assert "no DevOps system" in str(error)
    nexus.remove_rift(static.id)
    nexus.remove_rift(rift.id)
    child.cleanup()
    conduit.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `md.SpellbookValidationError`: `validate_resolution()`, `devops_validate_pending()` (after the whole batch), or a
  notch or late bind whose class fails its check. Fix the class or the binding named under each broken spell.
- `devops_validate_pending()` runs only owed checks (`validation_required`); `spell_ids=[...]` narrows it.
- `RuntimeError`: a static room. `ValueError`: an unknown status, a conduit the room cannot reach (a cleaned one
  too), an empty spell id. `TypeError`: a status or `spell_ids` of the wrong type.
- A borrowed class that is broken in itself is recorded on the lender's Spellbook: list the lender.
- Records come open, `acknowledged`, `suppressed`, then `resolved`; no `md` call sets the middle two. A frame keeps
  the latest 256 resolved incidents.

## Next

- [Versions and notch](../runtime-change/versions-and-notch.md): the changes that most often leave a check owed.
- [Transactions](../runtime-change/transactions.md): why a check waits for other changes.
- [Rift rooms](../rooms/rift-rooms.md): the room kinds and what each may do.
