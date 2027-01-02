# Synthetic modules

Read this when you turn source text into an importable module, or need to read recorded source back.

Level: beginner to expert.

Surface: `md.Rift`, `materialize_codegen()`, `Conduit.bind()`, `meld()`, `allow_materialize_module_roots()`,
`research_source()`, `research_source_drift()`, `md.Crystallizer`, `md.MutationResearch`

A synthetic module is a real module with no file: its source lives in memory and plain `import` finds it. A codegen
room makes one; you bind its classes and meld them like any others.

## Beginner: make a module and meld from it

```python
"""Goal: turn source text into a module, bind its class and meld real objects from it."""

import importlib
from typing import Tuple

import melder as md


def open_room() -> Tuple[md.Conduit, md.Rift]:
    """Conjure an AI-native frame and open one codegen room on it; the caller cleans both."""
    frame = "build-world"
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="build-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="builder")
    rift.create_frame_link(frame)
    return conduit, rift


def main() -> None:
    """Materialize a module, bind its class and use it."""
    source = (
        "class Counter:\n"
        "    def __init__(self):\n"
        "        self.total = 0\n"
        "\n"
        "    def add(self, items):\n"
        "        self.total += len(items)\n"
        "        return self.total\n"
    )
    conduit, rift = open_room()
    # The source is checked against the frame's codegen rules, then published for `import`.
    made = rift.space.command_system.materialize_codegen(source, module_name="generated_counter")
    assert made["materialized"] is True
    assert made["export_names"] == ["Counter"]
    assert made["module_file"] == "synthetic://generated_counter.py"
    module = importlib.import_module("generated_counter")

    # A dynamic world takes new binds after conjure. "many": a separate object at every meld.
    conduit.bind(spell=module.Counter, existence="many", permissions="create")
    first, second = conduit.meld("Counter"), conduit.meld("Counter")
    assert first.add(["a", "b"]) == 2 and second.total == 0
    print("a generated class is an ordinary class:", first.total)

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: what is refused, and what a failure leaves behind

```python
"""Goal: see which names and sources are refused, and that a failed module leaves nothing behind."""

import importlib
import sys

import melder as md


def main() -> None:
    """Try every refusal against one codegen room."""
    frame = "refusal-world"
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="refusal-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="refusals")
    rift.create_frame_link(frame)
    commands = rift.space.command_system

    # A dotted name makes its parent packages too.
    assert commands.materialize_codegen("VALUE = 1\n", module_name="agent_tools.v1")["materialized"] is True
    assert importlib.import_module("agent_tools").v1.VALUE == 1
    # A live module is never replaced: a new version needs a new name.
    again = commands.materialize_codegen("VALUE = 2\n", module_name="agent_tools.v1")
    assert again["materialized"] is False and "already loaded" in again["refusal"]
    # Names that belong to others are refused: the standard library, installed packages, melder.
    for taken in ("graphlib", "melder.extra"):
        assert commands.materialize_codegen("VALUE = 1\n", module_name=taken)["materialized"] is False, taken
    try:
        commands.materialize_codegen("VALUE = 1\n", module_name="not-a-name")
    except ValueError as error:
        assert "dotted-identifier" in str(error)
    else:
        raise AssertionError("a bad module name must raise")

    # Source the rules refuse is never published; the verdict comes back under `validation`.
    blocked = commands.materialize_codegen("import socket\n", module_name="generated_net")
    assert blocked["materialized"] is False
    assert blocked["validation"]["validation_issues"] == ("Import statements are not allowed in this codegen mode.",)

    # A module that fails while loading raises to you and leaves nothing, so the name stays free.
    try:
        commands.materialize_codegen("VALUE = 1 / 0\n", module_name="generated_rate")
    except ZeroDivisionError:
        assert "generated_rate" not in sys.modules
    else:
        raise AssertionError("the module's own error must reach the caller")
    assert commands.materialize_codegen("VALUE = 5\n", module_name="generated_rate")["materialized"] is True

    # A frame can fence generated modules into roots of its own.
    change = nexus.get_frame_acl_builder(frame).begin_codegen_change(reason="agent namespace")
    change.allow_materialize_module_roots("agent_plugins")
    change.commit_change()
    outside = commands.materialize_codegen("VALUE = 1\n", module_name="elsewhere")
    assert "outside this frame's generation namespace (agent_plugins)" in outside["refusal"]
    assert commands.materialize_codegen("VALUE = 1\n", module_name="agent_plugins.rates")["materialized"] is True

    rift.cleanup()
    assert importlib.import_module("generated_rate").VALUE == 5  # the module outlives its room
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: read the source back from the record

```python
"""Goal: read a generated class's source back out of the record, and see why it cannot drift."""

import importlib

import melder as md


def main() -> None:
    """Record a bind of a generated class, then read its source through the room."""
    frame = "record-world"
    source = "class Unit:\n    def describe(self):\n        return 'unit'\n"
    # Turn custody and research on before the bind, or there is no record to read.
    md.Crystallizer().activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    research = md.MutationResearch()
    research_configuration = research.create_configuration()
    research_configuration.with_defaults().activate()
    research.activate(research_configuration)
    book = md.Spellbook(aetheric_frame=frame, configuration=md.SpellbookConfiguration(frame).with_defaults().finalize())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="record-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="reader")
    rift.create_frame_link(frame)
    commands = rift.space.command_system

    commands.materialize_codegen(source, module_name="recorded_unit")
    unit = importlib.import_module("recorded_unit").Unit
    unit_id = conduit.bind(spell=unit, existence="unique", permissions="create")

    view = commands.research_source(unit_id)
    row = view["modules"][view["root_module"]]
    assert (view["root_module"], row["kind"], row["origin"]) == ("recorded_unit", "synthetic", "recorded")
    assert row["source"] == source  # the record holds the exact text
    # No file can disagree with it, so `drifted` is None and the drift report leaves it out.
    assert row["drifted"] is None
    assert "recorded_unit" not in commands.research_source_drift()["drift"]["statuses"]

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `materialize_codegen` is a codegen-room verb. It returns `materialized`, `module_name`, `source_sha256`,
  `module_file`, `export_names` and `validation`; a refused name adds `refusal`.
- Refused names: already loaded; under `melder`; a standard-library or installed import name; outside the frame's
  allowed roots, or under a denied one (`deny_materialize_module_roots()`). A non-identifier name raises `ValueError`.
- An error while the module loads is raised as it is (here `ZeroDivisionError`).
- Module code runs with the room's filtered builtins: no `open`, `getattr` and the rest.
- No `md` verb unloads a materialized module; it stays until the process ends.
- A spell_id covers the module name as well as the code: the same source under a new name is a new spell.

## Next

- [Codegen room](../codegen/codegen-room.md): the rules that source is checked against.
- [Foresight and composing](../codegen/foresight-and-composing.md): compose versions out of generated modules.
- [Diffs and recorded code](../research/diffs-and-recorded-code.md): more reads of recorded source.
- [Checkpoints](../persistence/checkpoints.md): keep the record beyond this process.
- [Versions and notch](../runtime-change/versions-and-notch.md): replace a bound class with a new version.
