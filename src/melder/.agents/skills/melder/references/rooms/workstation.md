# The workstation: keep things between commands

Read this when an agent must hold objects, methods or results across steps in a room.

Level: beginner to advanced.

Surface: `rift.space.workstation`, `bind_object()`, `bind_attribute()`, `bind_method()`, `get()`, `release()`,
`describe_bindings()`, `set_target()`, `call_target()`, `cleanup_target()`, `execute_target_method()`,
`md.Workstation`

Every room has one workstation: named slots that stay between commands. It holds what you give it; it never builds or
looks up anything.

## Beginner: save, read and release

```python
"""Goal: keep named things in a room across steps."""

import melder as md


class Ledger:
    """A plain object to keep a handle on."""


def main() -> None:
    """Bind, read and release."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration())
    config = nexus.create_rift_configuration()
    config.with_space_type("capability")
    rift = nexus.create_rift(configuration=config, rift_name="bench")
    bench = rift.space.workstation
    assert isinstance(bench, md.Workstation) and bench.owner_space_id == rift.space.space_id

    # Three stores: objects, attributes and methods. The same name in two stores is not a clash...
    ledger = Ledger()
    bench.bind_object("ledger", ledger)
    assert bench.get("ledger") is ledger
    bench.bind_attribute("ledger", "the March ledger")
    # ...but a bare get() must then be told which store.
    try:
        bench.get("ledger")
    except ValueError as error:
        assert "ambiguous" in str(error)
    else:
        raise AssertionError("expected a refusal")
    assert bench.get("ledger", store="objects") is ledger

    # Names only, per store, plus the active target and its store.
    summary = bench.describe_bindings()
    assert summary == {"objects": ["ledger"], "attributes": ["ledger"], "methods": [],
                       "target_name": [], "target_store": []}
    assert bench.release("ledger", store="attributes") == "the March ledger"  # removes and returns it

    rift.cleanup()
    try:
        bench.get("ledger")
    except RuntimeError:
        print("the workstation ends with its rift")
    else:
        raise AssertionError("expected a refusal")
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Intermediate: work through a target

```python
"""Goal: pick one target, call it, keep the results, then put it down or close it."""

import melder as md


class Connection:
    """A connection with two closing methods."""

    def __init__(self) -> None:
        """Start open."""
        self.closed: list[str] = []

    def query(self, text: str) -> str:
        """Pretend to read rows."""
        return f"rows for {text}"

    def close(self) -> None:
        """Record the close."""
        self.closed.append("close")

    def dispose(self) -> None:
        """Record the dispose."""
        self.closed.append("dispose")


def main() -> None:
    """One active target at a time."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration())
    config = nexus.create_rift_configuration()
    config.with_space_type("capability")
    rift = nexus.create_rift(configuration=config, rift_name="ops")
    bench, commands = rift.space.workstation, rift.space.command_system
    connection = Connection()
    bench.bind_object("db", connection)
    bench.set_target("db")

    # A command calls a method of the target and can keep the result under a name you choose.
    rows = commands.execute_target_method("query", "orders", bind_as_name="last")
    assert bench.get("last") == rows == "rows for orders"
    assert commands.get_target_attribute("closed") == []

    # A callable target is called directly.
    bench.bind_method("ask", connection.query)
    bench.set_target("ask", store="methods")
    assert bench.call_target("users", bind_as_name="last") == "rows for users"

    # clear_target() only puts the target down. cleanup_target() first calls its closing methods: every one of
    # cleanup, close and dispose that it has (or the names you pass).
    bench.set_target("db")
    bench.clear_target()
    assert connection.closed == []
    bench.set_target("db")
    bench.cleanup_target()
    assert connection.closed == ["close", "dispose"]
    assert bench.get("db") is connection  # the binding stays; only the selection is gone
    try:
        bench.get_target()
    except ValueError as error:
        assert "no active target" in str(error)
    else:
        raise AssertionError("expected a refusal")

    rift.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Advanced: weak or strong, by room kind

```python
"""Goal: see what a static room keeps - it binds weakly unless you say otherwise."""

import gc

import melder as md


class Greeter:
    """Has one method."""

    def greet(self) -> str:
        """Say hello."""
        return "hello"


class Counter:
    """Counts calls."""

    def __init__(self) -> None:
        """Start at zero."""
        self.count = 0

    def tick(self) -> int:
        """Count one call."""
        self.count += 1
        return self.count


def main() -> None:
    """Weak references are the static room's default (capability and codegen rooms hold strongly)."""
    nexus = md.Nexus()
    nexus.activate(nexus.create_configuration())
    rift = nexus.create_rift(rift_name="reader")  # the default room is static
    bench, commands = rift.space.workstation, rift.space.command_system

    # A weak binding lasts only while someone else holds the object. A temporary is gone at once...
    greeter = Greeter()
    bench.bind_object("greeter", greeter)
    bench.bind_object("temporary", Greeter())
    bench.bind_method("greet", greeter.greet)  # ...and so is a bound method, a new object each time
    gc.collect()
    assert bench.describe_bindings()["objects"] == ["greeter"]
    assert bench.describe_bindings()["methods"] == []
    bench.bind_method("greet", greeter.greet, weak_ref=False)
    assert bench.get("greet")() == "hello"

    # Values that take no weak reference (int, str, dict, list) are refused, never quietly held strongly.
    try:
        bench.bind_attribute("limit", 10)
    except TypeError as error:
        assert "weak references" in str(error)
    else:
        raise AssertionError("expected a refusal")
    bench.bind_attribute("limit", 10, weak_ref=False)

    # A result kept from a command meets the same default - after the method has already run.
    counter = Counter()
    bench.bind_object("counter", counter)
    bench.set_target("counter")
    try:
        commands.execute_target_method("tick", bind_as_name="ticks")
    except TypeError:
        assert counter.count == 1
    else:
        raise AssertionError("expected a refusal")
    commands.execute_target_method("tick", bind_as_name="ticks", bind_result_weak_ref=False)
    assert bench.get("ticks") == 2

    rift.cleanup()
    nexus.deactivate()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `ValueError`: a missing name, a name in two stores without `store=`, no active target, an unknown store, an empty
  name, or `cleanup_target()` finding none of the methods.
- `TypeError`: weak storage of a value that takes no weak reference. In static rooms that is the default.
- `RuntimeError`: `call_target()` on a target that isn't callable, or any call after the rift ended.
- One workstation per room: every agent in it shares the names and the one target.
- Ending the rift drops the bindings without closing the objects; close them with `cleanup_target()` first.
- `call_target()` keeps results with the room's default; only `execute_target_method()` takes `bind_result_weak_ref`.

## Next

- [Rift rooms](../rooms/rift-rooms.md): which commands each room has.
- [Codegen room](../codegen/codegen-room.md): the workstation inside generated code.
