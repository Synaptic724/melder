"""
Unit tests - the text behind a spell_id is composed as before, whatever was read before it, and moves with what is
bound (GitHub #409, #411).

`PlainReading` writes the documented encoding of data a second time, by plain recursion with no memory at all. The
digest has to write the same text for thousands of random values, many of them holding one thing several times, and
for nests far deeper than it reads by calling. Code is compared the other way round: things that look alike and
differ in one place have to get two ids, also from one digest that has just read the other.
"""
import copy
import datetime
import decimal
import enum
import fractions
import functools
import inspect
import math
import pickle
import random
import threading
import types
import uuid
from typing import Any, Callable, ClassVar, Dict, List, Optional, Tuple

import pytest

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


class Color(enum.Enum):
    """An enum whose values are a number and a tuple."""

    RED = 1
    GREEN = (2, "g")


class Flag(enum.IntFlag):
    """Flags that can be combined into members of their own."""

    A = 1
    B = 2


class Word(str, enum.Enum):
    """A member that is also a string."""

    X = "x"


class SubList(list):
    """A list of another type."""


class SubDict(dict):
    """A dict of another type."""


class SubTuple(tuple):
    """A tuple of another type."""


class SubSet(set):
    """A set of another type."""


class SubStr(str):
    """A string of another type."""


class SubInt(int):
    """An int of another type."""


class Plain:
    """An object whose attributes are set from outside."""


class Slotted:
    """An object with slots only, one of them private."""

    __slots__ = ("a", "b", "__hidden")

    def hide(self, value: Any) -> None:
        """Fill the private slot."""
        self.__hidden = value


class Both(Slotted):
    """An object with slots and a dictionary."""


class Cached:
    """An object with a cached property, whose cache is not data."""

    @functools.cached_property
    def heavy(self) -> int:
        """Return a number that would otherwise be worked out."""
        return 7


class Box:
    """An object that holds one thing."""

    def __init__(self, item: Any) -> None:
        """Keep the item."""
        self.item = item


class PlainReading:
    """
    The documented encoding of data that doesn't hold itself, written by recursion and nothing else.

    It covers what `Maker` makes and no more: it is the expectation of these tests, not a second digest.
    """

    def of(self, value: Any) -> str:
        """Return the text of one value."""
        if value is None or value is Ellipsis or value is NotImplemented:
            return repr(value)
        if isinstance(value, enum.Enum):
            return f"enum:{self.name(type(value))}.{value.name}={self.of(value.value)}"
        if isinstance(value, (bool, int, float, complex, str, bytes, bytearray)):
            return self.scalar(value)
        if isinstance(value, (tuple, list)):
            items = tuple.__iter__(value) if isinstance(value, tuple) else list.__iter__(value)
            return f"{self.name(type(value))}[{','.join(map(self.of, items))}]"
        if isinstance(value, (set, frozenset)):
            items = set.__iter__(value) if isinstance(value, set) else frozenset.__iter__(value)
            return f"{self.name(type(value))}{{{','.join(sorted(map(self.of, items)))}}}"
        if isinstance(value, (dict, types.MappingProxyType)):
            entries = dict.items(value) if isinstance(value, dict) else value.items()
            written = ",".join(f"{self.of(key)}:{self.of(item)}" for key, item in entries)
            return f"{self.name(type(value))}{{{written}}}"
        return self.other(value)

    def other(self, value: Any) -> str:
        """Return the text of a class, a callable, a value type, a library object or an application object."""
        if isinstance(value, type):
            return f"class:{self.name(value)}"
        if isinstance(value, functools.partial):
            return f"partial({self.of(value.func)},{self.of(value.args)},{self.of(value.keywords)})"
        if isinstance(value, types.BuiltinFunctionType):
            return f"builtin:{value.__module__}.{value.__qualname__}" if value.__module__ else value.__qualname__
        if isinstance(value, types.MethodDescriptorType):
            return f"builtin:{self.name(value.__objclass__)}.{value.__name__}"
        values = (datetime.date, datetime.timedelta, decimal.Decimal, fractions.Fraction, uuid.UUID, range)
        if isinstance(value, values):
            return f"{self.name(type(value))}:{value!r}"
        if type(value).__module__ != __name__:
            return f"ref:{self.name(type(value))}"
        return f"obj:{self.name(type(value))}{{{';'.join(self.fields(value))}}}"

    @staticmethod
    def name(kind: type) -> str:
        """Return a class's module and qualified name."""
        return f"{kind.__module__}.{kind.__qualname__}"

    def scalar(self, value: Any) -> str:
        """Return a scalar by its type and its builtin repr; a number too long for decimal text in hex."""
        for base in (bool, int, float, complex, str, bytes, bytearray):
            if isinstance(value, base):
                try:
                    return f"{self.name(type(value))}:{base.__repr__(value)}"
                except ValueError:
                    return f"{self.name(type(value))}:hex:{int.__format__(value, 'x')}"
        raise AssertionError(f"not a scalar: {type(value)!r}")

    def fields(self, value: Any) -> List[str]:
        """Return an object's data: its slots along the MRO, then its dictionary without cached properties."""
        written: List[str] = []
        for klass in type(value).__mro__:
            for name in klass.__dict__.get("__slots__", ()):
                private = name.startswith("__") and not name.endswith("__")
                attribute = f"_{klass.__name__}{name}" if private else name
                held = self.of(getattr(value, attribute)) if hasattr(value, attribute) else "<unset>"
                written.append(f"slot {name}={held}")
        for key, item in getattr(value, "__dict__", {}).items():
            if isinstance(key, str) and isinstance(inspect.getattr_static(type(value), key, None),
                                                   functools.cached_property):
                continue
            written.append(f"attr {key if isinstance(key, str) else self.of(key)}={self.of(item)}")
        return written


class Maker:
    """Random values that don't hold themselves, many of them held more than once."""

    def __init__(self, seed: int) -> None:
        """Start with a random source of its own and nothing made."""
        self.random = random.Random(seed)
        self.made: List[Any] = []

    def scalar(self) -> Any:
        """A scalar, a text length around the ones the digest treats apart, or a member of an enum."""
        length = self.random.choice([0, 1, 30, 899, 900, 901, 1000, 1500])
        if self.random.random() < 0.01:
            return 10 ** 5000
        return self.random.choice([
            0, 1, -7, 10 ** 20, True, False, None, Ellipsis, NotImplemented, 1.5, -0.0, math.inf, math.nan, 2j,
            "s" * length, "a=b", b"b" * length, bytearray(b"ab"), SubStr("t"), SubInt(4),
            Color.RED, Color.GREEN, Flag.A | Flag.B, Word.X,
        ])

    def hashable(self, depth: int) -> Any:
        """A value that can be a key of a dict or a member of a set."""
        kind = self.random.choice(["scalar", "scalar", "tuple", "frozen", "named"])
        if kind == "tuple" and depth < 4:
            return tuple(self.hashable(depth + 1) for _ in range(self.random.randint(0, 3)))
        if kind == "frozen" and depth < 4:
            return frozenset(self.hashable(depth + 1) for _ in range(self.random.randint(0, 3)))
        if kind == "named":
            return self.random.choice([int, Plain, len, str.upper, range(3), uuid.UUID(int=3)])
        value = self.scalar()
        return b"ab" if isinstance(value, bytearray) else value

    def value(self, depth: int = 0) -> Any:
        """A value of any kind; one that was made before comes back now and then."""
        if depth > 4 or self.random.random() < 0.3:
            return self.scalar()
        if self.made and self.random.random() < 0.2:
            return self.random.choice(self.made)
        kind = self.random.choice(["list", "tuple", "set", "frozen", "dict", "subclass", "object", "other"])
        count = self.random.randint(0, 3 if depth < 3 else 2)
        if kind == "list":
            made = [self.value(depth + 1) for _ in range(count)]
        elif kind == "tuple":
            count = self.random.randint(7, 11) if self.random.random() < 0.15 else count
            made = tuple(self.value(depth + 1) for _ in range(count))
        elif kind in ("set", "frozen"):
            members = {self.hashable(depth + 1) for _ in range(count)}
            made = members if kind == "set" else frozenset(members)
        elif kind == "dict":
            made = {self.hashable(depth + 1): self.value(depth + 1) for _ in range(count)}
        elif kind == "subclass":
            made = self.random.choice([SubList([self.value(depth + 1)]), SubDict(k=self.value(depth + 1)),
                                       SubTuple((self.value(depth + 1),)), SubSet({1, "2"})])
        elif kind == "object":
            made = self.an_object(depth, count)
        else:
            made = self.something(depth)
        self.made.append(made)
        return made

    def an_object(self, depth: int, count: int) -> Any:
        """An object with attributes, slots or both."""
        kind = self.random.choice([Plain, Slotted, Both, Cached])
        made = kind()
        if isinstance(made, Slotted):
            if self.random.random() < 0.7:
                made.a = self.value(depth + 1)
            if self.random.random() < 0.4:
                made.hide(self.value(depth + 1))
        if isinstance(made, Cached) and self.random.random() < 0.5:
            assert made.heavy == 7
        if not isinstance(made, Slotted) or isinstance(made, Both):
            for index in range(count):
                if self.random.random() < 0.15:
                    made.__dict__[index] = self.value(depth + 1)
                else:
                    setattr(made, self.random.choice([f"x{index}", f"x{index}=y"]), self.value(depth + 1))
        return made

    def something(self, depth: int) -> Any:
        """A partial, a lock, a value type's object, a mapping proxy or a class."""
        return self.random.choice([
            functools.partial(len, self.value(depth + 1), key=self.value(depth + 1)),
            threading.Lock(), datetime.date(2026, 1, 2), datetime.timedelta(days=3), decimal.Decimal("1.5"),
            fractions.Fraction(2, 3), types.MappingProxyType({"k": self.value(depth + 1)}), Box, list.append, len,
        ])


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


def _nest(box: str, depth: int) -> Tuple[Any, str]:
    """A number inside `depth` boxes of one kind, and the text it has to read as."""
    value: Any = 7
    text = "builtins.int:7"
    inner = f"obj:{PlainReading.name(Box)}{{attr item="
    for _ in range(depth):
        if box == "list":
            value, text = [value], f"builtins.list[{text}]"
        elif box == "tuple":
            value, text = (value,), f"builtins.tuple[{text}]"
        elif box == "dict":
            value, text = {"k": value}, f"builtins.dict{{builtins.str:'k':{text}}}"
        elif box == "frozenset":
            value, text = frozenset({value}), f"builtins.frozenset{{{text}}}"
        elif box == "partial":
            value = functools.partial(len, value)
            text = f"partial(builtin:builtins.len,builtins.tuple[{text}],builtins.dict{{}})"
        else:
            value, text = Box(value), inner + text + "}"
    return value, text


class TestTheTextIsComposedAsBefore:
    """What the digest writes is what plain recursion writes: the memory changes the work, not the text."""

    @pytest.mark.parametrize("seed", range(120))
    def test_random_values_read_as_plain_recursion_writes_them(self, seed: int) -> None:
        """Twenty-five values each, from one digest, with things held more than once."""
        maker, digest, plain = Maker(seed), SpellCodeDigest(), PlainReading()

        for _ in range(25):
            value = [maker.value(), maker.value(1)]
            assert digest.target_encoding(value) == "value " + plain.of(value)

    @pytest.mark.parametrize("depth", [*range(1, 15), 20, 99, 100, 101, 400, 3000])
    @pytest.mark.parametrize("box", ["list", "tuple", "dict", "frozenset", "partial", "object"])
    def test_a_nest_of_any_depth_reads_as_it_is(self, box: str, depth: int) -> None:
        """Ten levels are read by calling and the rest from a list; the text doesn't show where."""
        value, text = _nest(box, depth)

        assert SpellCodeDigest().target_encoding([value]) == f"value builtins.list[{text}]"

    @pytest.mark.parametrize("length", [899, 900, 901, 998, 999, 1000, 1001, 1002, 5000])
    def test_texts_around_the_lengths_the_digest_treats_apart(self, length: int) -> None:
        """Long strings are read once, and long texts are kept in parts; both read as short ones do."""
        long = "x" * length
        value = [long, (long,), {long: long}, {long, "y"}, [["y" * (length // 2)]] * 3, Box(long)]

        assert SpellCodeDigest().target_encoding(value) == "value " + PlainReading().of(value)

    def test_a_text_just_under_a_million_characters_is_written_whole(self) -> None:
        """Eleven strings of 90,000 characters, one of them held twice."""
        parts = [chr(97 + index) * 90_000 for index in range(10)]
        value = [*parts, parts[0]]

        assert SpellCodeDigest().target_encoding(value) == "value " + PlainReading().of(value)

    @pytest.mark.parametrize("at", [0, 5, 11])
    def test_a_change_anywhere_in_a_text_over_a_million_characters_moves_the_id(self, at: int) -> None:
        """Past a million the long parts count by their hash; the change in any of them still shows."""
        def made(changed: Optional[int]) -> List[Any]:
            """Twelve long strings in three lists, one string ending otherwise."""
            parts = [chr(97 + index) * 100_000 for index in range(12)]
            if changed is not None:
                parts[changed] = parts[changed][:-1] + "!"
            return [parts[:4], (parts[4], {"k": parts[5]}), [Box(part) for part in parts[6:]]]

        assert _id(made(at)) != _id(made(None))
        assert _id(made(at)) == _id(made(at))

    def test_a_long_part_held_twice_reads_as_two_equal_parts(self) -> None:
        """Sharing is not part of an id, also past a million characters."""
        part = ["q" * 300_000]
        shared = [part, part, part, part]
        copied = [["q" * 300_000] for _ in range(4)]

        assert _id(shared) == _id(copied)


class TestWhatWasReadBeforeChangesNothing:
    """One digest keeps code in mind across ids; no id may take anything from another thing."""

    TEMPLATE: ClassVar[str] = (
        "def build(step, table):\n"
        "    class T:\n"
        "        kept = table\n"
        "        def work(self, x, y=step):\n"
        "            return x + y + {constant}\n"
        "        def read(self):\n"
        "            return step, self.kept\n"
        "    return T\n"
    )

    def _things(self, maker: Maker) -> List[Any]:
        """Classes, functions, objects and values that share code and data with each other."""
        builds = []
        for constant in (1, 2):
            space: Dict[str, Any] = {"__name__": "userworld"}
            exec(self.TEMPLATE.format(constant=constant), space)
            builds.append(space["build"])
        things: List[Any] = []
        for _ in range(12):
            made = maker.random.choice(builds)(maker.random.randint(0, 1), maker.value(2))
            things.extend([made, made.work, made(), [made, made(), maker.value(1)], maker.value(0)])
        ring: List[Any] = [maker.value(1)]
        ring.append(ring)
        things.extend([ring, [ring, ring], Box(ring)])
        return things

    @pytest.mark.parametrize("seed", range(8))
    def test_one_digest_reading_many_things_in_any_order_gives_what_a_fresh_one_gives(self, seed: int) -> None:
        """Sixty-three things, three orders, with the memory of code kept in between."""
        maker = Maker(1000 + seed)
        things = self._things(maker)
        alone = [_id(thing) for thing in things]
        shared, order = SpellCodeDigest(), list(range(len(things)))

        for _ in range(3):
            maker.random.shuffle(order)
            assert [shared.spell_id(things[index]) for index in order] == [alone[index] for index in order]

        shared.forget_code_memory()
        assert [shared.spell_id(thing) for thing in things] == alone


class TestThingsThatLookAlikeStayApart:
    """Each id comes from the code and data of the very thing, never from one that only looks like it."""

    BASE: ClassVar[str] = (
        "class Meta(type):\n"
        "    def describe(cls):\n"
        "        return 'meta'\n"
        "class Base:\n"
        "    def shared(self):\n"
        "        return 10\n"
        "def limit(size):\n"
        "    def wrap(function):\n"
        "        @functools.wraps(function)\n"
        "        def inner(*args):\n"
        "            return function(*args), size\n"
        "        return inner\n"
        "    return wrap\n"
        "def make(captured):\n"
        "    class T(Base, metaclass=Meta):\n"
        "        rate = 5\n"
        "        def run(self, x: int = 1, *, y=2) -> int:\n"
        "            total = x + y\n"
        "            return total + captured + self.rate\n"
        "        @property\n"
        "        def size(self):\n"
        "            return 'small'\n"
        "        @size.setter\n"
        "        def size(self, value):\n"
        "            self.rate = value\n"
        "        @classmethod\n"
        "        def build(cls):\n"
        "            return cls.__name__\n"
        "        @limit(3)\n"
        "        def guarded(self):\n"
        "            return f'{self.rate:03d}'\n"
        "        class Inner:\n"
        "            depth = 1\n"
        "    return T\n"
        "T = make(100)\n"
    )
    CHANGES: ClassVar[Dict[str, Tuple[str, str]]] = {
        "a_default": ("x: int = 1", "x: int = 2"),
        "a_keyword_default": ("y=2)", "y=3)"),
        "a_default_of_another_type": ("x: int = 1", "x: int = 1.0"),
        "an_annotation": ("x: int = 1", "x: float = 1"),
        "a_return_annotation": ("-> int:", "-> str:"),
        "a_captured_value": ("make(100)", "make(101)"),
        "a_class_value": ("rate = 5", "rate = 6"),
        "a_class_value_of_another_type": ("rate = 5", "rate = True"),
        "an_operator": ("total = x + y", "total = x - y"),
        "a_local_name": ("total = x + y\n            return total", "other = x + y\n            return other"),
        "an_attribute_read": ("captured + self.rate", "captured + self.size"),
        "a_getter": ("return 'small'", "return 'large'"),
        "a_setter": ("self.rate = value", "self.rate = -value"),
        "classmethod_or_staticmethod": ("@classmethod", "@staticmethod"),
        "a_decorator_argument": ("@limit(3)", "@limit(4)"),
        "the_decorator_itself": ("return function(*args), size", "return size, function(*args)"),
        "a_format": ("{self.rate:03d}", "{self.rate:04d}"),
        "an_inherited_method": ("return 10", "return 11"),
        "a_metaclass_method": ("return 'meta'", "return 'other'"),
        "a_nested_class": ("depth = 1", "depth = 2"),
        "one_more_member": ("rate = 5\n", "rate = 5\n        extra = None\n"),
        "a_generator": ("return f'{self.rate:03d}'", "yield f'{self.rate:03d}'"),
        "a_coroutine": ("def guarded(self):", "async def guarded(self):"),
    }
    SAME: ClassVar[Dict[str, Tuple[str, str]]] = {
        "a_class_docstring": ("    class T(Base, metaclass=Meta):\n",
                              "    class T(Base, metaclass=Meta):\n        \"\"\"Said.\"\"\"\n"),
        "a_method_docstring": ("def shared(self):\n", "def shared(self):\n        \"\"\"Said.\"\"\"\n"),
        "a_comment": ("total = x + y\n", "total = x + y  # the sum\n"),
        "blank_lines": ("class Base:\n", "\n\nclass Base:\n\n"),
        "another_order": ("        rate = 5\n        def run", "        def run"),
    }

    def _made(self, change: Optional[Tuple[str, str]]) -> type:
        """The base class, or the one with a change in its source, run as a module of its own."""
        source = self.BASE
        if change is not None:
            old, new = change
            assert old in source
            source = source.replace(old, new, 1)
            if change == self.SAME["another_order"]:
                source = source.replace("        class Inner:", "        rate = 5\n        class Inner:", 1)
        space: Dict[str, Any] = {"__name__": "userworld", "functools": functools}
        exec(source, space)
        return space["T"]

    @pytest.mark.parametrize("change", sorted(CHANGES))
    def test_one_changed_thing_gives_another_id(self, change: str) -> None:
        """Also from a digest that has just read the other one, whichever came first."""
        base, other = self._made(None), self._made(self.CHANGES[change])
        first, second = SpellCodeDigest(), SpellCodeDigest()

        ids = first.spell_id(base), first.spell_id(other)

        assert ids[0] != ids[1]
        assert (second.spell_id(other), second.spell_id(base)) == (ids[1], ids[0])
        assert _id(self._made(self.CHANGES[change])) == ids[1]

    @pytest.mark.parametrize("change", sorted(SAME))
    def test_what_is_not_code_leaves_the_id(self, change: str) -> None:
        """Docstrings, comments, blank lines and the order of a class body."""
        assert _id(self._made(self.SAME[change])) == _id(self._made(None))

    def test_using_a_class_leaves_its_id(self) -> None:
        """Running its methods, reading its annotations, copying and pickling its objects."""
        made = self._made(None)
        before = _id(made)
        held = made()
        for _ in range(200):
            held.run(1)
        assert made.run.__annotations__
        held.size = 4
        copy.deepcopy(held)
        with pytest.raises(pickle.PicklingError):
            pickle.dumps(held)

        assert _id(made) == before

    def test_two_functions_that_share_their_code_differ_by_their_data(self) -> None:
        """One code object, two sets of defaults and captured values."""
        def maker(captured: int) -> Any:
            """Return a function that keeps a value."""

            def function(x: int = 0) -> int:
                """Add the captured value."""
                return x + captured

            return function

        one, two, three = maker(1), maker(2), maker(1)
        three.__defaults__ = (5,)
        digest = SpellCodeDigest()

        assert len({digest.spell_id(one), digest.spell_id(two), digest.spell_id(three)}) == 3
        assert digest.spell_id(maker(1)) == digest.spell_id(one)


def _toggle_list(holder: Box, step: int) -> None:
    """Add to the list, or take the last off."""
    if step % 2:
        holder.item.append(step)
    else:
        holder.item.pop()


def _toggle_dict(holder: Box, step: int) -> None:
    """Add a key, or take it out again."""
    if step % 2:
        holder.item[1000 + step % 50] = step
    else:
        holder.item.pop(1000 + (step - 1) % 50, None)


def _toggle_attribute(holder: Box, step: int) -> None:
    """Add an attribute, or delete it again."""
    if step % 2:
        holder.__dict__[f"extra{step % 50}"] = step
    else:
        holder.__dict__.pop(f"extra{(step - 1) % 50}", None)


def _toggle_class_value(holder: Box, step: int) -> None:
    """Add a class value to the held class, or delete it again."""
    if step % 2:
        setattr(holder.item, f"extra{step % 50}", step)
    elif f"extra{(step - 1) % 50}" in holder.item.__dict__:
        delattr(holder.item, f"extra{(step - 1) % 50}")


class TestDataThatChangesWhileItIsRead:
    """Another thread may be at work on what is being bound; the read takes what it finds and never fails."""

    @pytest.mark.parametrize(
        "make, change",
        [
            pytest.param(lambda: list(range(1500)), _toggle_list, id="a_list"),
            pytest.param(lambda: dict.fromkeys(range(1500)), _toggle_dict, id="a_dict"),
            pytest.param(lambda: 0, _toggle_attribute, id="the_attributes"),
            pytest.param(lambda: type("T", (), {f"v{i}": i for i in range(200)}), _toggle_class_value, id="a_class"),
        ],
    )
    def test_an_id_is_read_while_another_thread_changes_the_data(
            self, make: Callable[[], Any], change: Callable[[Box, int], None]
    ) -> None:
        """A hundred ids beside a thread that adds and removes all the time."""
        holder = Box(make())
        for index in range(100):
            holder.__dict__[f"kept{index}"] = index
        stop = threading.Event()

        def churn() -> None:
            """Change the data until told to stop."""
            step = 0
            while not stop.is_set():
                change(holder, step)
                step += 1

        worker = threading.Thread(target=churn)
        worker.start()
        try:
            digest = SpellCodeDigest()
            found = [digest.spell_id(holder) for _ in range(100)]
        finally:
            stop.set()
            worker.join(timeout=30)

        assert all(len(spell_id) == 64 for spell_id in found)
