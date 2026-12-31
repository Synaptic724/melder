"""
Component: what code run inside a room may import follows the rules that were set.

A precision layer narrows the profile under it and never turns imports on. Roots that the user's own rules allow are
exactly what may be imported. A list that comes out empty means nothing may be imported, never everything that isn't
refused. A refused root stays refused. Each case asks by an `import` statement and by calling `__import__`, as room
code would.
"""
from collections.abc import Iterator
from typing import Dict, List, Sequence, Tuple

import pytest

from tests._codegen_system_support import reset_runtime_singletons
from tests._rooms_support import Rooms


@pytest.fixture(autouse=True)
def fresh_runtime() -> Iterator[None]:
    """Give each test a runtime of its own."""
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


def _imports_in_a_room(
    preset: str, layered: bool, allowed: Sequence[str], roots: Sequence[str],
) -> Dict[str, Tuple[bool, bool]]:
    """
    Set a frame's codegen rules, and ask room code to import each root.

    Args:
        preset: The codegen profile.
        layered: Whether the precision layer lies over it.
        allowed: Roots that the user's own rules allow; empty for none.
        roots: The roots to try.

    Returns:
        Dict[str, Tuple[bool, bool]]: For each root, whether it came by statement and by `__import__`.
    """
    rooms = Rooms("imports")
    change = rooms.rules("imports").begin_codegen_change()
    change.use_profile(preset)
    if layered:
        change.use_precision_profile("precision")
    if allowed:
        change.allow_import_module_roots(*allowed)
    change.commit_change()
    commands = rooms.open("agent", "imports").space.command_system

    def ran(code: str) -> bool:
        """Run code in the room, and tell whether it ran to its end."""
        answer = commands.execute_codegen(code, frame_name="imports")
        return bool(answer.get("accepted")) and answer.get("result") == 1

    return {
        root: (ran(f"import {root}\nresult = 1\n"), ran(f"__import__({root!r})\nresult = 1\n"))
        for root in roots
    }


def _came(result: Dict[str, Tuple[bool, bool]]) -> List[str]:
    """The roots that came by an `import` statement."""
    return sorted(root for root, (statement, _) in result.items() if statement)


ROOTS = ("math", "csv", "json", "calendar", "os", "shutil", "subprocess", "pickle")


@pytest.mark.parametrize(
    "preset, layered, allowed, expected",
    [
        ("safe", False, (), []),
        ("safe", True, (), []),
        ("hybrid", False, (), ["csv", "json", "math"]),
        ("hybrid", True, (), ["json", "math"]),
        ("hybrid", False, ("math",), ["math"]),
        ("hybrid", False, ("math", "json"), ["json", "math"]),
        ("hybrid", False, ("os",), ["os"]),
        ("hybrid", True, ("os",), ["os"]),
        ("hybrid", False, ("subprocess",), []),
        ("permissive", False, ("pickle",), ["pickle"]),
        ("full_access", True, (), ["json", "math"]),
        ("full_access", False, ("calendar",), ["calendar"]),
    ],
    ids=lambda value: str(value),
)
def test_room_code_imports_what_the_rules_name_and_nothing_else(
    preset: str, layered: bool, allowed: Tuple[str, ...], expected: List[str],
) -> None:
    """With an allow list, `__import__` stays refused, and only the named roots come by statement."""
    result = _imports_in_a_room(preset, layered, allowed, ROOTS)

    assert _came(result) == expected
    assert [root for root, (_, by_call) in result.items() if by_call] == []


def test_full_access_without_a_list_imports_anything_both_ways() -> None:
    """No list anywhere leaves only the refused roots out, by statement and by call."""
    result = _imports_in_a_room("full_access", False, (), ROOTS)

    assert result == {root: (True, True) for root in ROOTS}


def test_a_module_list_that_comes_out_empty_creates_no_module() -> None:
    """Module names follow the same rule: a list with nothing left in it allows none, not every other name."""
    rooms = Rooms("modules")
    change = rooms.rules("modules").begin_codegen_change()
    change.use_profile("permissive")
    change.allow_materialize_module_roots("made_here")
    change.deny_materialize_module_roots("made_here")
    change.commit_change()
    commands = rooms.open("agent", "modules").space.command_system

    answer = commands.materialize_codegen("VALUE = 1\n", module_name="elsewhere.one", frame_name="modules")

    assert not answer.get("accepted")
    assert "no roots" in str(answer)
