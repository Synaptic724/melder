# Foresight and composing

Read this when you want to know what a code change would do before you run it, or to build a version out of two others.

Level: beginner to advanced.

Surface: `md.Crystallizer`, `md.MutationResearch`, `research_impact()`, `research_preview()`, `research_synthesize()`,
`research_stage_ancestry()`, `research_clear_staged_ancestry()`, `bind_inactive()`, `notch_spell()`

A codegen room can preview a candidate and compose recorded versions. Neither runs, binds or records anything. Both
need the record, which must be on before you build the world you ask about.

## Beginner: preview a candidate

```python
"""Goal: ask what a replacement would change, without running, binding or recording anything."""

import melder as md


class PriceRule:
    """The version an agent proposes to replace."""

    def apply(self, amount: int) -> int:
        """Price an amount."""
        return amount * 10


def main() -> None:
    """Record one version, then preview a candidate against it."""
    frame = "foresight-world"
    candidate_source = "class PriceRule:\n    def apply(self, amount):\n        return amount * 25\n"
    # Custody and research FIRST: a bind made while they are off is never recorded.
    md.Crystallizer().activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    research = md.MutationResearch()
    research_configuration = research.create_configuration()
    research_configuration.with_defaults().activate()
    research.activate(research_configuration)
    # Finalize the configuration and make the frame dynamic BEFORE the first bind.
    book = md.Spellbook(aetheric_frame=frame, configuration=md.SpellbookConfiguration(frame).with_defaults().finalize())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    spell_id = book.bind(spell=PriceRule, existence="unique", permissions="create")
    conduit = book.conjure(name="foresight-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="foresight")
    rift.create_frame_link(frame)
    commands = rift.space.command_system

    # What does the current version touch? `spell_id` is keyword-only.
    assert spell_id in commands.research_impact(spell_id=spell_id)["affected_spells"]

    heads = commands.research_heads()
    preview = commands.research_preview(candidate_source, against_spell_id=spell_id, frame_name=frame)
    assert preview["parse_error"] is None
    assert preview["defines"] == {"classes": ["PriceRule"], "functions": []}
    assert sorted(preview["diff"]) == ["parts", "source", "structural"]  # against the version it replaces
    assert spell_id in preview["impact"]["affected_spells"]  # what replacing it would reach
    assert preview["validation"]["accepted"] is True  # the room's permission verdict
    # Read-only: the record did not move and the live object did not change.
    assert commands.research_heads() == heads
    assert conduit.meld(PriceRule).apply(4) == 40
    print("previewed, nothing changed")

    # One call answers both "would it be permitted" and "what would it pull in".
    pulling = commands.research_preview("import json\nclass PriceRule:\n    pass\n", frame_name=frame)
    assert pulling["import_roots"] == ["json"]
    assert pulling["validation"]["accepted"] is False
    # No frame_name, no verdict, even in a one-frame room.
    assert commands.research_preview(candidate_source)["validation"] is None
    # Source that does not parse still answers, with `parse_error` filled in.
    assert commands.research_preview("class PriceRule\n    pass\n")["parse_error"]["line"] == 1
    # A version that no linked world holds is out of the room's reach.
    try:
        commands.research_preview(candidate_source, against_spell_id="0" * 64)
    except ValueError as error:
        assert "is not in this room's reach" in str(error)
    else:
        raise AssertionError("an unknown version must be refused")

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: compose a version from two, and record both parents

```python
"""Goal: compose a new version from two recorded ones, record both as its parents and promote it."""

import importlib
from types import ModuleType
from typing import Any

import melder as md


class Unrelated:
    """A class that has nothing to do with the composition."""


def publish(commands: Any, module_name: str, source: str) -> ModuleType:  # md exports no command system type
    """Materialize generated source and return the imported module."""
    made = commands.materialize_codegen(source, module_name=module_name)
    assert made["materialized"] is True, made
    return importlib.import_module(module_name)


def main() -> None:
    """Compose, keep the result, promote it, then see where a forgotten stamp lands."""
    frame = "workshop-world"
    base_source = "def header():\n    return 'old'\n\n\nclass Report:\n    def render(self):\n        return header()\n"
    donor_source = (
        "def header():\n    return 'new'\n\n\ndef footer():\n    return 'end'\n\n\n"
        "class Layout:\n    def rows(self):\n        return 2\n"
    )
    md.Crystallizer().activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    research = md.MutationResearch()
    research_configuration = research.create_configuration()
    research_configuration.with_defaults().activate()
    research.activate(research_configuration)
    book = md.Spellbook(aetheric_frame=frame, configuration=md.SpellbookConfiguration(frame).with_defaults().finalize())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="workshop-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="workshop")
    rift.create_frame_link(frame)
    commands = rift.space.command_system

    # Two module worlds, written by the room and bound like any class.
    base = publish(commands, "report_base", base_source)
    donor = publish(commands, "report_donor", donor_source)
    base_id = book.bind(spell=base.Report, existence="unique", permissions="create")
    donor_id = book.bind(spell=donor.Layout, existence="unique", permissions="create")

    # Parts are TOP-LEVEL functions and classes of a version's module. A method is not a part.
    try:
        commands.research_synthesize(base_id, donor_id, take_functions=["rows"])
    except ValueError as error:
        assert "Available donor parts of that kind: ['footer', 'header']" in str(error)
    else:
        raise AssertionError("a method is not a part")

    candidate = commands.research_synthesize(base_id, donor_id, take_functions=["header", "footer"])
    actions = {row["name"]: row["action"] for row in candidate["selections"]}
    assert actions == {"header": "replaced", "footer": "added"}
    assert conduit.meld("Report").render() == "old"  # a candidate is text, not a version

    # Keep it. Stage the parents just before the bind that creates the version.
    commands.research_stage_ancestry([base_id, donor_id])
    composed = publish(commands, "report_composed", candidate["composed_source"])
    index = conduit.get_spell_by_spell_id(base_id).spell_index
    new_id = conduit.bind_inactive(spell=composed.Report, spell_index=index, existence="unique", permissions="create")
    assert commands.research_history(new_id)["node"]["parent_spell_ids"] == [base_id, donor_id]
    conduit.notch_spell(spell_index=index, spell_id=new_id)
    assert conduit.meld("Report").render() == "new"
    print("the composed version is live")

    # The stamp is ambient: the NEXT new version takes it, whatever that version is.
    commands.research_stage_ancestry([base_id, donor_id])
    stray_id = book.bind(spell=Unrelated, existence="unique", permissions="create")
    assert commands.research_history(stray_id)["node"]["parent_spell_ids"] == [base_id, donor_id]
    # Drop a composition? Clear the stamp.
    commands.research_stage_ancestry([base_id, donor_id])
    commands.research_clear_staged_ancestry()
    assert research.staged_ancestry is None

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Order: activate `md.Crystallizer` and `md.MutationResearch`, finalize the `SpellbookConfiguration`, set the frame
  posture, then bind. With the Crystallizer on, `conjure(dynamic=True)` after binds on an unfinalized configuration
  raises `RuntimeError`.
- Research commands raise `RuntimeError` while `md.MutationResearch` is not active.
- A version that no linked world holds raises `ValueError` ("not in this room's reach").
- `research_preview` and `research_synthesize` exist only in codegen rooms.
- `research_synthesize` needs `take_functions` or `take_classes`, else `ValueError`; an unknown name raises
  `ValueError` that lists the donor's parts. `stage_ancestry=True` stages the two parents in the same call.
- `research_stage_ancestry` takes a non-empty list of recorded versions (`ValueError` otherwise). It is used once, by
  the next new version; a version already recorded does not use it.
- A materialized module is never replaced: give each composed version a new module name.

## Next

- [Diffs and recorded code](../research/diffs-and-recorded-code.md): compare two versions and read their source.
- [Compositions and impact](../research/compositions-and-impact.md): what a change reaches.
- [Versions and notch](../runtime-change/versions-and-notch.md): stage, promote and roll back a version.
- [Synthetic modules](../persistence/synthetic-modules.md): the modules the room writes.
- [Codegen room](../codegen/codegen-room.md): validate and run code.
