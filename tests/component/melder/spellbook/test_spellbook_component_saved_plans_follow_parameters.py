"""
A saved plan is only used while every constructor parameter means what it meant when the plan was made (GitHub #464).

A program saves its build plans, so that its next start is faster. The code of a class holds the name `Storage`, and not
which class that is. When the name meant something else at the next start, the plan from before was used, and the
program got the wrong object without an error.

Every test here starts a small program twice on one computer: a file with the program, a new Aether, the same binds, a
conjure and a meld. Between two starts only the lines of the case differ, so all spell_ids stay the same. What a later
start gives has to be what a first start on an empty computer gives.
"""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.spellbook.spellbook_creation_system import SpellbookCreationSystem
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Case:
    """Two versions of one program that differ in what a parameter means, and what its report gets in each."""

    def __init__(
            self, name: str, before: str, after: str, first: Any, later: Any, later_in_dynamic: Any = None,
    ) -> None:
        """
        Hold one case.

        Args:
            name: What changes between the two starts.
            before: The lines of the program on the first day.
            after: The lines of the program on the next day.
            first: What the report gets on the first day, or the name of the error.
            later: The same on the next day.
            later_in_dynamic: The same in a dynamic world, or None when it is the same as in an automatic one.
        """
        self.name = name
        self.before = before
        self.after = after
        self.first = first
        self._later = later
        self._later_in_dynamic = later_in_dynamic

    def later(self, mode: str) -> Any:
        """Return what the report gets on the next day, in a world of this mode."""
        if mode == "dynamic" and self._later_in_dynamic is not None:
            return self._later_in_dynamic
        return self._later

    @staticmethod
    def of_name(name: str, before: str, after: str, first: Any, later: Any, later_in_dynamic: Any = None) -> Case:
        """Build a case in which the name `Storage` means something else. `before` and `after` are its meanings."""
        lines = (
            "Storage = {0}\n\n\n"
            "class Report:\n    def __init__(self, got: Storage) -> None:\n        self.got = got\n"
        )
        return Case(name, lines.format(before), lines.format(after), first, later, later_in_dynamic)

    @staticmethod
    def of_default(name: str, before: str, after: str, first: Any, later: Any) -> Case:
        """Build a case in which the parameter's `SpellMap` differs. `before` and `after` are the two of them."""
        lines = "class Report:\n    def __init__(self, got={0}) -> None:\n        self.got = got\n"
        return Case(name, lines.format(before), lines.format(after), first, later)


class Programs:
    """The programs that the tests start: one frame around the lines of each case, and the cases."""

    # Everything is bound at every start, whether a case uses it or not. So no spell_id tells two starts apart.
    FRAME = '''
"""A program that is started again and again."""
import typing

import melder as md


class First:
    """A storage with a size and a color."""

    def __init__(self, size: typing.Any = 0, color: str = "plain") -> None:
        self.size, self.color = size, color


class Second:
    """Another storage."""


class Missing:
    """Bound nowhere."""


class Shape(typing.Protocol):
    """A contract."""


class Form(typing.Protocol):
    """Another contract."""


class Round:
    """Bound under Shape."""


class Square:
    """Bound under Form."""


class North:
    """Bound under the category "sides", as "north"."""


class South:
    """Bound under the category "sides", as "south"."""


def make_first() -> Second:
    """Make a storage."""
    return Second()


def make_second() -> Square:
    """Make another one, with other code."""
    made = Square()
    return made


{lines}

def bind(book: md.Spellbook) -> None:
    """Bind everything, the same at every start."""
    book.bind(spell=First, existence="{storage}")
    book.bind(spell=Second, existence="unique")
    book.bind(spell=Round, spellframe=Shape, existence="unique")
    book.bind(spell=Square, spellframe=Form, existence="unique")
    book.bind(spell=North, spellframe="sides", binding_name="north", existence="unique")
    book.bind(spell=South, spellframe="sides", binding_name="south", existence="unique")
    book.bind(spell=make_first, existence="unique")
    book.bind(spell=make_second, existence="unique")
    for name in ("Left", "Right"):
        if name in globals():
            book.bind(spell=globals()[name], existence="unique")
    book.bind(spell=Report, existence="many")
'''

    SWAPPED = (
        "Wide, Narrow = {0}\n\n\n"
        "class Report:\n    def __init__(self, wide: Wide, narrow: Narrow) -> None:\n"
        "        self.got = [wide, narrow]\n"
    )
    # Left and Right both ask for the one First, and each gives it a size.
    SHARED = (
        "class Left:\n    def __init__(self, storage=md.SpellMap(First, override={{'size': {0}}})) -> None:\n"
        "        self.storage = storage\n\n\n"
        "class Right:\n    def __init__(self, storage=md.SpellMap(First, override={{'size': {1}}})) -> None:\n"
        "        self.storage = storage\n\n\n"
        "class Report:\n    def __init__(self, left: Left, right: Right) -> None:\n"
        "        self.got = [left.storage, right.storage]\n"
    )

    # A program that conjure refuses has no plans to save.
    REFUSED_AT_CONJURE = ("PhaseExecutionError", "SpellbookValidationError")

    CASES = (
        Case.of_name("the name means another class", "First", "Second", "First(0, plain)", "Second"),
        Case.of_name("the name means another Protocol", "Shape", "Form", "Round", "Square"),
        Case.of_name("a list instead of one", "First", "list[First]", "First(0, plain)", ["First(0, plain)"]),
        Case.of_name("one instead of a list", "list[First]", "First", ["First(0, plain)"], "First(0, plain)"),
        Case.of_name("a number instead of a bound class", "First", "int", "First(0, plain)", "TypeError"),
        Case.of_name("a bound class instead of a number", "int", "First", "TypeError", "First(0, plain)"),
        Case.of_name(
            "a list that may no longer stay away", "typing.Optional[list[Missing]]", "list[Missing]",
            "TypeError", "SpellbookValidationError", [],
        ),
        Case.of_name("a text that names another class", "First", "'Second'", "First(0, plain)", "Second"),
        Case(
            "two names swap what they mean", SWAPPED.format("First, Second"), SWAPPED.format("Second, First"),
            ["First(0, plain)", "Second"], ["Second", "First(0, plain)"],
        ),
        Case.of_default(
            "a SpellMap names another class", "md.SpellMap(First)", "md.SpellMap(Second)", "First(0, plain)", "Second",
        ),
        Case.of_default(
            "a SpellMap names another function", "md.SpellMap(make_first)", "md.SpellMap(make_second)",
            "Second", "Square",
        ),
        Case.of_default(
            "a SpellMap names another frame", "md.SpellMap(spellframe=Shape)", "md.SpellMap(spellframe=Form)",
            "Round", "Square",
        ),
        Case.of_default(
            "a SpellMap names another binding name", "md.SpellMap(spellframe='sides', binding_name='north')",
            "md.SpellMap(spellframe='sides', binding_name='south')", "North", "South",
        ),
        Case.of_default(
            "an override has another number", "md.SpellMap(First, override={'size': 1})",
            "md.SpellMap(First, override={'size': 2})", "First(1, plain)", "First(2, plain)",
        ),
        Case.of_default(
            "an override has another text", "md.SpellMap(First, override={'color': 'red'})",
            "md.SpellMap(First, override={'color': 'blue'})", "First(0, red)", "First(0, blue)",
        ),
        Case.of_default(
            "an override has another kind of value", "md.SpellMap(First, override={'size': 1})",
            "md.SpellMap(First, override={'size': '1'})", "First(1, plain)", "First('1', plain)",
        ),
        Case.of_default(
            "an override names another parameter", "md.SpellMap(First, override={'size': 1})",
            "md.SpellMap(First, override={'color': 'red'})", "First(1, plain)", "First(0, red)",
        ),
        Case.of_default(
            "an override comes", "md.SpellMap(First)", "md.SpellMap(First, override={'size': 5})",
            "First(0, plain)", "First(5, plain)",
        ),
        Case.of_default(
            "an override comes that conjure refuses", "md.SpellMap(First)", "md.SpellMap(First, override=5)",
            "First(0, plain)", "PhaseExecutionError",
        ),
        Case.of_default(
            "an override goes", "md.SpellMap(First, override={'size': 5})", "md.SpellMap(First)",
            "First(5, plain)", "First(0, plain)",
        ),
        Case.of_default(
            "an override by position has another number", "md.SpellMap(First, override=[1, 'red'])",
            "md.SpellMap(First, override=[2, 'red'])", "First(1, red)", "First(2, red)",
        ),
        Case.of_default(
            "an override by position beside a name", "md.SpellMap(First, override={'__args__': [1], 'color': 'red'})",
            "md.SpellMap(First, override={'__args__': [2], 'color': 'red'})", "First(1, red)", "First(2, red)",
        ),
        Case(
            "two consumers give one object the same number, and then two", SHARED.format(1, 1), SHARED.format(1, 2),
            ["First(1, plain)", "First(1, plain)"], "PhaseExecutionError",
        ),
    )


class Computer:
    """A computer with a Melder folder of its own, on which a program is started again and again."""

    def __init__(self, folder: Path, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Set up an empty computer.

        Args:
            folder: Holds the program and Melder's folder.
            mode: "automatic" or "dynamic", the kind of world that the program builds.
            monkeypatch: Lent by pytest. It takes the environment and the program's module back after the test.
        """
        self.home: Path = folder / "home"
        self._folder: Path = folder
        self._mode: str = mode
        self._starts: int = 0
        self._monkeypatch: pytest.MonkeyPatch = monkeypatch
        self._cleaned: bool = False

    def cleanup(self) -> None:
        """End the world of the last start, and let go of what pytest lent. A second call does nothing."""
        if self._cleaned:
            return
        Aether().cleanup()
        del self._monkeypatch
        self._cleaned = True

    def start(self, lines: str, storage: str = "unique") -> Any:
        """
        Start the program with these lines, in a new Aether.

        Args:
            lines: The lines of a case.
            storage: The existence of First. With "many", the whole plan is one of objects that nobody shares.

        Returns:
            Any: What the report got, as text, or the name of the error that a user would see.
        """
        program = self.load(Programs.FRAME.format(lines=lines, storage=storage))
        book = self.new_book()
        program.bind(book)
        try:
            return self.shown(book.conjure(name="root").meld(program.Report).got)
        except (TypeError, PhaseExecutionError, SpellbookValidationError) as error:
            # What a user would see is the result: a first start and a later one have to raise the same.
            return type(error).__name__

    def load(self, source: str) -> ModuleType:
        """Begin a new start: end the last world, and import the program from a folder that no start has used."""
        Aether().cleanup()
        self._monkeypatch.setenv("MELDER_HOME", str(self.home))
        self._starts += 1
        file = self._folder / "start_{0}".format(self._starts) / "the_program.py"
        file.parent.mkdir(parents=True)
        file.write_text(source, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("the_program", file)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        self._monkeypatch.setitem(sys.modules, "the_program", module)
        spec.loader.exec_module(module)
        return module

    def new_book(self) -> Spellbook:
        """Open a Spellbook in the frame of the program, whose first one says what kind of world it is."""
        is_first = Aether().find_frame("ops") is None
        book = Spellbook(aetheric_frame="ops")
        if is_first and self._mode == "dynamic":
            book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        return book

    def saved(self) -> List[Tuple[str, bytes, int]]:
        """Return the saved plans: each file with its content and the time of its last save."""
        files = sorted(self.home.rglob("*.meldercache"))
        return [(file.name, file.read_bytes(), file.stat().st_mtime_ns) for file in files]

    @staticmethod
    def shown(got: Any) -> Any:
        """Write down what somebody got, so that the objects of two starts can be compared."""
        if isinstance(got, list):
            return [Computer.shown(item) for item in got]
        name = type(got).__name__
        return "First({0!r}, {1})".format(got.size, got.color) if name == "First" else name


@pytest.fixture()
def new_computer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[str, str], Computer]]:
    """Give the test empty computers, by name and mode, and end their worlds after it."""
    computers: List[Computer] = []

    def make(name: str, mode: str) -> Computer:
        """Set up one more computer."""
        computers.append(Computer(tmp_path / name, mode, monkeypatch))
        return computers[-1]

    yield make
    for computer in computers:
        computer.cleanup()


@pytest.fixture()
def structural_runs(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """Give the test a list that grows with each run of the phases that a replay of the first half leaves out."""
    runs: List[str] = []
    original = SpellbookCreationSystem.run_structural_phases

    def counted(*args: Any, **kwargs: Any) -> Any:
        """Write the run down, and do it."""
        runs.append("run")
        return original(*args, **kwargs)

    monkeypatch.setattr(SpellbookCreationSystem, "run_structural_phases", staticmethod(counted))
    return runs


@pytest.mark.parametrize("mode", ["automatic", "dynamic"])
@pytest.mark.parametrize("case", Programs.CASES, ids=lambda case: case.name)
def test_later_start_gives_what_a_first_start_gives(
        case: Case, mode: str, new_computer: Callable[[str, str], Computer],
) -> None:
    """The second start used to go on with the plan of the first one, and gave the object from before."""
    computer = new_computer("used", mode)
    assert computer.start(case.before) == case.first
    assert computer.saved() != []

    later = computer.start(case.after)

    assert later == case.later(mode)
    assert later == new_computer("empty", mode).start(case.after)


@pytest.mark.parametrize(
    ("case", "mode"),
    [
        pytest.param(case, mode, id="{0}-{1}".format(case.name, mode))
        for case in Programs.CASES for mode in ("automatic", "dynamic")
        if case.later(mode) not in Programs.REFUSED_AT_CONJURE
    ],
)
def test_unchanged_program_goes_on_using_its_saved_plans(
        case: Case, mode: str, new_computer: Callable[[str, str], Computer], structural_runs: List[str],
) -> None:
    """Neither half of the cache is made anew: the phases for who gets what don't run, and no file is saved again."""
    computer = new_computer("used", mode)
    assert computer.start(case.after) == case.later(mode)
    saved, runs = computer.saved(), len(structural_runs)

    assert computer.start(case.after) == case.later(mode)

    assert len(structural_runs) == runs
    assert computer.saved() == saved


@pytest.mark.parametrize("mode", ["automatic", "dynamic"])
@pytest.mark.parametrize(
    ("before", "after", "first", "later"),
    [
        ("{'size': [1]}", "{'size': [2]}", "First([1], plain)", "First([2], plain)"),
        ("[(1, [1])]", "[(1, [2])]", "First((1, [1]), plain)", "First((1, [2]), plain)"),
        ("{'size': {'a': 1}}", "{'size': {'a': 2}}", "First({'a': 1}, plain)", "First({'a': 2}, plain)"),
    ],
    ids=["a list", "a list in a tuple", "a dict"],
)
def test_changed_object_in_an_override_arrives_without_new_plans(
        before: str, after: str, first: str, later: str, mode: str, new_computer: Callable[[str, str], Computer],
        structural_runs: List[str],
) -> None:
    """Each start reads such a value from the SpellMap, so the saved plans stay right."""
    lines = (
        "class Report:\n    def __init__(self, got=md.SpellMap(First, override={0})) -> None:\n        self.got = got\n"
    )
    computer = new_computer("used", mode)
    assert computer.start(lines.format(before)) == first
    saved, runs = computer.saved(), len(structural_runs)

    assert computer.start(lines.format(after)) == later

    assert len(structural_runs) == runs
    assert computer.saved() == saved


@pytest.mark.parametrize("storage", ["unique", "many"])
@pytest.mark.parametrize(
    ("override", "got"),
    [
        ("{'color': 'a_text_of_the_user'}", "First(0, a_text_of_the_user)"),
        ("[1, 'a_text_of_the_user']", "First(1, a_text_of_the_user)"),
        ("{'__args__': [1, 'a_text_of_the_user']}", "First(1, a_text_of_the_user)"),
        ("{'size': ('a_text_of_the_user', 1)}", "First(('a_text_of_the_user', 1), plain)"),
    ],
    ids=["by name", "by position", "by position in a dict", "in a tuple"],
)
def test_saved_plan_holds_no_value_of_an_override(
        override: str, got: str, storage: str, new_computer: Callable[[str, str], Computer],
) -> None:
    """The file holds a reference to each value, as the docstring of SpellMap says, and a later start still gets it."""
    lines = (
        "class Report:\n    def __init__(self, got=md.SpellMap(First, override={0})) -> None:\n        self.got = got\n"
    ).format(override)
    computer = new_computer("used", "automatic")

    assert computer.start(lines, storage) == got
    assert computer.start(lines, storage) == got

    files = [content for _name, content, _time in computer.saved()]
    assert files != []
    assert not any(b"a_text_of_the_user" in content for content in files)


class LinkedPrograms:
    """A program with two roots that are linked. The report asks for a storage of the other root by a SpellContract."""

    SOURCE = '''
"""A program with two roots, which is started again and again."""
import typing

import melder as md


class Storage(typing.Protocol):
    """What the report asks for."""


class First:
    """A storage of the other root, bound as "first"."""

    def __init__(self, size: int = 0, color: str = "plain") -> None:
        self.size, self.color = size, color


class Second:
    """Another one, bound as "second"."""


class Report:
    """Asks for a storage that is only there after the link."""

    def __init__(self, got: Storage = md.SpellContract(spellframe=Storage, {contract})) -> None:
        self.got = got
'''

    @staticmethod
    def start(computer: Computer, contract: str) -> Any:
        """
        Start the program: conjure both roots, link them, lend both storages, and meld the report.

        Args:
            computer: Where it is started. Its mode has to be "dynamic".
            contract: The arguments of the SpellContract that differ between two starts.

        Returns:
            Any: What the report got, as text.
        """
        program = computer.load(LinkedPrograms.SOURCE.format(contract=contract))
        lender, borrower = computer.new_book(), computer.new_book()
        lent = [
            lender.bind(spell=storage, spellframe=program.Storage, binding_name=name, existence="unique",
                        permissions="create")
            for storage, name in ((program.First, "first"), (program.Second, "second"))
        ]
        report = borrower.bind(spell=program.Report, existence="unique")
        platform: Conduit = lender.conjure(dynamic=True, name="platform")
        services: Conduit = borrower.conjure(dynamic=True, name="services")
        platform.link(services)
        for spell_id in lent:
            services.add_spell_to_contract(spell_id=spell_id, conduit=platform, permissions="create")
        return Computer.shown(services.meld(spell_id=report).got)


@pytest.mark.parametrize(
    ("before", "after", "first", "later"),
    [
        ("binding_name='first'", "binding_name='second'", "First(0, plain)", "Second"),
        (
            "binding_name='first', override={'color': 'a_text_of_the_user'}",
            "binding_name='first', override={'color': 'blue'}", "First(0, a_text_of_the_user)", "First(0, blue)",
        ),
        ("binding_name='first'", "binding_name='first', override={'size': 5}", "First(0, plain)", "First(5, plain)"),
    ],
    ids=["another binding name", "another text", "an override comes"],
)
def test_contract_over_a_link_follows_the_program_too(
        before: str, after: str, first: str, later: str, new_computer: Callable[[str, str], Computer],
) -> None:
    """Such a plan is made after the link. It has always followed a change, and its file holds no value either."""
    computer = new_computer("used", "dynamic")

    assert LinkedPrograms.start(computer, before) == first
    assert not any(b"a_text_of_the_user" in content for _name, content, _time in computer.saved())
    assert LinkedPrograms.start(computer, after) == later
