# Codegen room

Read this when an agent needs to run Python it wrote against your live objects.

Level: beginner to advanced.

Surface: `md.Spellbook`, `configure_aether_frame()`, `md.Nexus`, `create_rift()`, `md.Rift.create_frame_link()`,
`validate_codegen()`, `execute_codegen()`, `space.workstation`, `space.memory_system`, `get_frame_acl_builder()`

A codegen room runs source text against one frame. Every call is checked before anything runs, and a refusal comes back
as a payload you read, not as an exception.

## Beginner: ask, then run

```python
"""Goal: open a codegen room, ask whether code is permitted, then run it and read the verdict."""

import melder as md


class Greeter:
    """A bound class that code in the room can reach."""

    def greet(self, name: str) -> str:
        """Return a greeting."""
        return f"hello {name}"


def main() -> None:
    """Build one world, open one codegen room on it and run code there."""
    frame = "codegen-first"
    # A codegen room only targets a frame that is dynamic, rift_enabled and ai_native.
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    book.bind(spell=Greeter, existence="unique", permissions="create")
    conduit = book.conjure(name="codegen-first-root")

    # A Nexus only reaches the frames it names; the default allow list is ("default",).
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    rift = nexus.create_rift(
        configuration=nexus.create_rift_configuration().with_space_type("codegen"), rift_name="writer",
    )
    rift.create_frame_link(frame)
    commands = rift.space.command_system

    # Ask first. Nothing runs, and the answer is a value.
    assert commands.validate_codegen("result = 2 + 2\n")["accepted"] is True

    # Run it. The code hands back ONE value in `result`; what it prints comes back as `output`.
    answer = commands.execute_codegen(
        "root = command.get_conduit_by_name('codegen-first-root')\n"
        "greeting = root.meld('Greeter').greet('agent')\n"
        "print(greeting)\n"
        "result = len(greeting)\n"
    )
    assert (answer["accepted"], answer["result"], answer["output"]) == (True, 11, "hello agent\n")
    print("the room ran it:", answer["result"])

    # Code that is not allowed is REFUSED, not raised: read `reason` and `validation_issues`.
    refused = commands.execute_codegen("import os\nresult = os.getcwd()\n")
    assert refused["accepted"] is False
    assert refused["reason"] == "codegen_execution_validation_failed"
    assert refused["validation_issues"] == ("Import statements are not allowed in this codegen mode.",)
    fenced = commands.execute_codegen("from os import sep\nresult = sep\n")  # its own message
    assert fenced["validation_issues"] == ("Import-from statements are not allowed in this codegen mode.",)

    # Only a malformed REQUEST raises: empty code, or an empty frame_name.
    try:
        commands.validate_codegen("")
    except ValueError as error:
        assert str(error) == "code cannot be empty."
    else:
        raise AssertionError("empty code must raise")

    rift.cleanup()  # ends the room and takes the Rift off the Nexus
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: failures, state between runs, the room's log

```python
"""Goal: find the line that failed, keep state between runs and keep a log of what ran."""

from typing import Any, List, Tuple

import melder as md


def open_room() -> Tuple[md.Conduit, md.Rift]:
    """Conjure an AI-native frame and open one codegen room on it; the caller cleans both."""
    frame = "codegen-state"
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="codegen-state-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    rift = nexus.create_rift(
        configuration=nexus.create_rift_configuration().with_space_type("codegen"), rift_name="stateful",
    )
    rift.create_frame_link(frame)
    return conduit, rift


def main() -> None:
    """Run several scripts in one room."""
    conduit, rift = open_room()
    room = rift.space
    commands = room.command_system

    # A failure while the code runs is a payload too, with the line that raised.
    failed = commands.execute_codegen("total = 10\nshare = total / 0\n")
    assert failed["reason"] == "codegen_execution_runtime_failed"
    assert failed["runtime_error"] == "ZeroDivisionError: division by zero"
    assert (failed["runtime_error_line"], failed["runtime_error_line_text"]) == (2, "share = total / 0")

    # Every run starts with a fresh namespace. Keep things on the room's workstation, which the
    # code reaches as `workstation`. A function kept there stays callable in later runs.
    commands.execute_codegen("def double(x):\n    return x * 2\nworkstation.bind_object('double', double)\n")
    assert commands.execute_codegen("result = workstation.get('double')(21)\n")["result"] == 42
    lost = commands.execute_codegen("result = double(21)\n")
    assert lost["validation_issues"] == ("Name 'double' is not available in the codegen namespace.",)

    # Room memory: one record per codegen call, refused code included, with the full source.
    log: List[Tuple[str, bool, str]] = []

    def remember(record: Any) -> None:  # md does not export the record's type
        """Keep the action, the verdict and the source of one record."""
        log.append((record.action_name, record.metadata["accepted"], record.metadata["code"]))

    # Nothing is recorded while nobody listens, so subscribe before you act.
    subscription = room.memory_system.register_memory_callback(remember)
    commands.execute_codegen("result = 1\n")
    commands.validate_codegen("import os\n")
    assert log == [("execute_codegen", True, "result = 1\n"), ("validate_codegen", False, "import os\n")]
    room.memory_system.unregister_memory_callback(subscription)
    print("logged:", [entry[0] for entry in log])

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: what the default rules refuse, and how to widen them

```python
"""Goal: know what the default rules refuse, then widen one frame's imports on purpose."""

import melder as md


def main() -> None:
    """Probe the default rules, then change the frame's codegen rules through the Nexus."""
    frame = "codegen-rules"
    book = md.Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="codegen-rules-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names([frame])
    nexus.activate(settings)
    rift = nexus.create_rift(
        configuration=nexus.create_rift_configuration().with_space_type("codegen"), rift_name="bounded",
    )
    rift.create_frame_link(frame)
    commands = rift.space.command_system

    # Each of these is stopped before it runs, not only imports.
    for code in (
        "result = eval('1 + 1')\n",  # denied builtins: eval, exec, compile, open, getattr, vars ...
        "result = open('notes.txt')\n",
        "result = type(1)\n",  # reflection: calls of type and hasattr count too
        "result = (1).__class__\n",  # dunder attributes
        "async def run():\n    pass\n",  # async, await, global and nonlocal
        "result = codegen.execute_codegen('result = 1')\n",  # code that runs code
    ):
        assert commands.validate_codegen(code)["accepted"] is False, code

    # Only the FIRST check that refuses reports, so fix one issue and ask again.
    both = commands.validate_codegen("import os\nresult = eval('1')\n")
    assert both["validation_issues"] == ("Import statements are not allowed in this codegen mode.",)

    # Every frame starts on the "safe" profile, which will not turn imports on.
    builder = nexus.get_frame_acl_builder(frame)
    change = builder.begin_codegen_change(reason="imports on safe")
    change.enable_imports().allow_import_module_roots("json")
    try:
        change.commit_change()
    except ValueError as error:
        assert "Safe profile cannot allow 'enable_imports'" in str(error)
        change.discard_change()  # a refused draft stays open until you discard it
    else:
        raise AssertionError("the safe profile must refuse imports")

    # Switch the profile. "hybrid" imports a fixed set of stdlib modules; the open room sees it at once.
    change = builder.begin_codegen_change(reason="hybrid imports")
    change.use_profile("hybrid")
    change.commit_change()
    assert commands.execute_codegen("import json\nresult = json.dumps([1])\n")["result"] == "[1]"
    assert commands.validate_codegen("import os\n")["accepted"] is False  # not in the hybrid set

    # Narrow it to the job: once you name a root, only the named roots import.
    change = builder.begin_codegen_change(reason="json only")
    change.allow_import_module_roots("json")
    change.commit_change()
    assert commands.validate_codegen("import json\n")["accepted"] is True
    assert commands.validate_codegen("import math\n")["accepted"] is False

    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- A codegen room targets only a dynamic, `rift_enabled`, `ai_native` frame, or `create_frame_link` raises `ValueError`.
- `execute_codegen` payload: `accepted`, `frame_name`, `run_id`; `result` when assigned a value other than None;
  `output` when the code printed; `reason` and `validation_issues` when refused; `runtime_error`, `runtime_error_line`,
  `runtime_error_run_id` and `runtime_error_line_text` when it raised. `validate_codegen` returns `accepted`,
  `frame_name`, `reason` and, when refused, `validation_issues`.
- `ValueError`: empty code, an empty `frame_name`, or no `frame_name` in a room with several frames (or none).
- Checks run in order (syntax, async and global, imports, builtins, names, dunders, reflection, recursion); the first
  refusal wins. A syntax error is a refusal, not an exception.
- Default rules: no imports; `__import__`, `breakpoint`, `compile`, `dir`, `eval`, `exec`, `getattr`, `globals`,
  `input`, `locals`, `open`, `setattr`, `delattr` and `vars` are refused. These are policy checks inside your own
  process, not a sandbox: do not treat them as isolation from hostile code.
- Names code may use: the remaining builtins, its own names, `command`, `viewer`, `workstation`, `target`, `codegen`.
- `print` is captured up to 65,536 characters; `with_codegen_output_limit()` changes that and
  `with_codegen_output_capture(False)` on the Rift configuration prints to your stdout instead.
- Running or materializing code adds no version to the research record; binding does.
- End a room with `rift.cleanup()`. Never call `nexus.cleanup()` in a running program: no Spellbook can be built after
  it. Use `nexus.deactivate()` to switch Nexus off, or `md.Aether().cleanup()` to end the whole runtime.

## Next

- [Many agents](../codegen/many-agents.md): several rooms at once, or one room on several frames.
- [Foresight and composing](../codegen/foresight-and-composing.md): what code would change before you run it.
- [Synthetic modules](../persistence/synthetic-modules.md): turn accepted code into a module you can import.
- [Attach your frame](../rooms/attach-your-frame.md): why a frame link is refused.
- [Access control](../rooms/access-control.md): the rules a frame gives its rooms.
- [Workstation](../rooms/workstation.md): the named bench a room keeps between calls.
