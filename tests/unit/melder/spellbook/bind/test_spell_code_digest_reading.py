"""
Unit tests - SpellCodeDigest reads each thing once, and writes what holds itself by its wiring (GitHub #409, #411,
#554, #555).

The sizes and time bounds are far from both sides: what took seconds before takes about a millisecond, and the bound
is one second.
"""
import annotationlib
import copy
import datetime
import enum
import functools
import gc
import hashlib
import os
import pathlib
import pickle
import random
import subprocess
import sys
import time
import warnings
import weakref
from typing import Any, Callable, List, Optional, Set, Tuple

import pytest

import melder
from melder.aether.spellbook.bind.code_walk import CircleShape, CodeWalk
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


class Node:
    """A node that knows the next one twice."""

    def __init__(self, following: Optional[Node]) -> None:
        """Keep the next node in two places."""
        self.left, self.right = following, following


class Friend:
    """A thing that knows others."""

    def __init__(self, tag: int) -> None:
        """Start with no friends."""
        self.tag, self.friends = tag, []


class Link:
    """One link of a plain chain."""

    def __init__(self, value: int, following: Optional[Link]) -> None:
        """Keep a value and the next link."""
        self.value, self.following = value, following


class State:
    """A state of a door, which leads to the next one."""

    def __init__(self, name: str) -> None:
        """Start with no next state."""
        self.name, self.following = name, None


class Slot:
    """A slot of a ring buffer."""

    def __init__(self) -> None:
        """Start empty and alone."""
        self.value, self.following = None, None


class Buffer:
    """A buffer that keeps one slot of its ring."""

    def __init__(self, slots: int) -> None:
        """Make a ring of empty slots and keep the first."""
        ring = [Slot() for _ in range(slots)]
        for index, slot in enumerate(ring):
            slot.following = ring[(index + 1) % slots]
        self.head = ring[0]


class Peer:
    """A thing that keeps its neighbours in a set."""

    def __init__(self) -> None:
        """Start with no neighbours."""
        self.near: Set[Peer] = set()


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


def _chain(length: int, last: int) -> Link:
    """A chain of links whose last one holds `last` and every other one 0."""
    head = Link(last, None)
    for _ in range(length - 1):
        head = Link(0, head)
    return head


def _door(stays_closed: bool) -> State:
    """A door that opens and closes, or one that stays closed."""
    opened, closed = State("open"), State("closed")
    opened.following, closed.following = closed, (closed if stays_closed else opened)
    return opened


def _peers(count: int, edges: List[Tuple[int, int]], box: str, seed: int = 0) -> Any:
    """Peers wired by `edges`, made in an order of their own so that sets give them in another order."""
    order = list(range(count))
    random.Random(seed).shuffle(order)
    made = {index: Peer() for index in order}
    peers = [made[index] for index in range(count)]
    for first, second in edges:
        peers[first].near.add(peers[second])
        peers[second].near.add(peers[first])
    return set(peers) if box == "set" else list(peers)


def _ring(size: int, start: int = 0) -> List[Tuple[int, int]]:
    """The links of a ring of `size` peers, numbered from `start`."""
    return [(start + index, start + (index + 1) % size) for index in range(size)]


def _everyone(count: int) -> List[Tuple[int, int]]:
    """The links of `count` peers that all know each other."""
    return [(first, second) for first in range(count) for second in range(first + 1, count)]


def _seconds(target: Any) -> float:
    """How long one id takes."""
    digest = SpellCodeDigest()
    start = time.perf_counter()
    digest.spell_id(target)
    return time.perf_counter() - start


class TestEachThingIsReadOnce:
    """The work grows with the number of things, not with the number of ways to reach them (#409)."""

    def test_nine_objects_that_all_know_each_other_get_an_id_at_once(self) -> None:
        """Nine friends of one another: 3.3 seconds before, about a millisecond now."""
        friends = [Friend(0) for _ in range(9)]
        for friend in friends:
            friend.friends = [other for other in friends if other is not friend]

        assert _seconds(friends[0]) < 1.0

    def test_a_chain_that_knows_the_next_one_twice_gets_an_id_at_once(self) -> None:
        """Eighteen nodes: the time doubled with each one before."""
        head = None
        for _ in range(18):
            head = Node(head)

        assert _seconds(head) < 1.0


class TestDataCountsAtAnyDepth:
    """Data is read to any depth, and the id doesn't depend on where the call comes from (#411)."""

    @pytest.mark.parametrize("length", [300, 10_000])
    def test_two_long_chains_that_differ_at_their_end_get_two_ids(self, length: int) -> None:
        """Past the recursion limit the id was made from the type alone."""
        assert _id(_chain(length, 1)) != _id(_chain(length, 2))
        assert _id(_chain(length, 1)) == _id(_chain(length, 1))

    def test_an_object_keeps_its_id_when_asked_from_deep_in_the_program(self) -> None:
        """A call 500 frames deep gave another id to a chain of 150 before."""
        chain = _chain(150, 1)

        def deeper(levels: int) -> str:
            """Ask from `levels` frames further down."""
            return _id(chain) if levels == 0 else deeper(levels - 1)

        assert deeper(500) == _id(chain)

    def test_descriptors_inside_descriptors_count_at_any_depth(self) -> None:
        """A nest of 2,000 wrappers and one of 2,001 are two classes."""
        made = []
        for depth in (2000, 2001):
            value: Any = 1
            for _ in range(depth):
                value = staticmethod(value)
            made.append(type("Holder", (), {"__module__": "userworld", "nest": value}))

        assert _id(made[0]) != _id(made[1])


class TestWhatHoldsItselfCountsByItsWiring:
    """Circles count by what each thing holds, how many there are and how they hang together (#554)."""

    def test_two_doors_that_only_differ_in_their_circle_get_two_ids(self) -> None:
        """"Open, closed, open again" and "open, closed, stays closed" had one id."""
        assert _id(_door(False)) != _id(_door(True))
        assert _id(_door(False)) == _id(_door(False))

    def test_two_rings_of_empty_slots_of_another_size_get_two_ids(self) -> None:
        """All slots look alike; only how many there are tells the rings apart."""
        assert _id(Buffer(8)) != _id(Buffer(16))
        assert _id(Buffer(8)) == _id(Buffer(8))

    @pytest.mark.parametrize("box", ["set", "list"])
    @pytest.mark.parametrize(
        "count, one, other",
        [
            pytest.param(6, _ring(3) + _ring(3, 3), _ring(6), id="two_triangles_or_one_ring"),
            pytest.param(6, _ring(3) + _ring(3, 3) + [(0, 3), (1, 4), (2, 5)],
                         [(a, b) for a in (0, 1, 2) for b in (3, 4, 5)], id="three_friends_each_two_ways"),
            pytest.param(45, [link for start in range(0, 45, 3) for link in _ring(3, start)],
                         [link for start in range(0, 45, 5) for link in _ring(5, start)], id="triangles_or_pentagons"),
        ],
    )
    def test_look_alikes_wired_another_way_get_two_ids(
            self, box: str, count: int, one: List[Tuple[int, int]], other: List[Tuple[int, int]]
    ) -> None:
        """Peers that all look alike, each with as many neighbours, wired two ways."""
        assert _id(_peers(count, one, box)) != _id(_peers(count, other, box))

    @pytest.mark.parametrize(
        "count, edges",
        [
            pytest.param(7, _ring(3) + _ring(4, 3), id="a_triangle_and_a_square"),
            pytest.param(12, _ring(12), id="one_ring"),
            pytest.param(9, _everyone(9), id="all_nine_know_each_other"),
            pytest.param(16, [(i, i ^ (1 << b)) for i in range(16) for b in range(4)], id="a_cube_of_16_corners"),
            pytest.param(20, [(a, b) for a in range(10) for b in range(10, 20)], id="two_halves"),
        ],
    )
    def test_the_same_wiring_built_again_gets_the_same_id(self, count: int, edges: List[Tuple[int, int]]) -> None:
        """Built in another order, the sets iterate otherwise; the id stays."""
        ids = {_id(_peers(count, edges, "set", seed)) for seed in range(4)}

        assert len(ids) == 1

    def test_many_look_alikes_that_know_each_other_get_an_id_at_once(self) -> None:
        """Thirty peers that all know each other need no thirty-factorial tries."""
        assert _seconds(_peers(30, _everyone(30), "set")) < 2.0

    def test_the_same_data_gets_the_same_id_in_another_process(self) -> None:
        """Circles and sets of look-alikes, under two hash seeds."""
        script = (
            "from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest\n"
            "class Peer:\n    def __init__(self):\n        self.near = set()\n"
            "Peer.__module__ = 'userworld'\n"
            "peers = [Peer() for _ in range(12)]\n"
            "for i, p in enumerate(peers):\n"
            "    for q in (peers[(i + 1) % 12], peers[(i - 1) % 12]):\n        p.near.add(q)\n"
            "print(SpellCodeDigest().spell_id(set(peers)))\n")
        source_root = str(pathlib.Path(melder.__file__).resolve().parents[1])
        answers = set()
        for seed in ("1", "2"):
            environment = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=source_root)
            done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=environment,
                                  check=True, timeout=120)
            answers.add(done.stdout.strip())

        assert len(answers) == 1


class TestAClassKeepsItsId:
    """Copying or pickling an object writes `__slotnames__` into its class, which is not code (#555)."""

    @pytest.mark.parametrize(
        "touch",
        [copy.copy, copy.deepcopy, lambda obj: obj.__reduce_ex__(4)],
        ids=["copy", "deepcopy", "pickle"],
    )
    def test_a_copied_or_pickled_object_leaves_its_class_id(self, touch: Callable[[Any], Any]) -> None:
        """The class of a copied object had another id afterwards."""
        made = type("Parcel", (), {"__module__": __name__, "__qualname__": "Parcel", "__slots__": ("weight",)})
        parcel = made()
        parcel.weight = 3
        before = _id(made)

        touch(parcel)

        assert "__slotnames__" in vars(made)  # Python has written its note into the class
        assert _id(made) == before


class TestLongValues:
    """A whole text over a million characters counts each long part by its SHA-256."""

    def test_two_long_values_that_differ_in_their_last_character_get_two_ids(self) -> None:
        """Two strings of 600,000 characters each in one list."""
        first, second = "a" * 600_000, "b" * 600_000

        assert _id([first, second]) != _id([first, second[:-1] + "c"])
        assert _id([first, second]) == _id(["a" * 600_000, "b" * 600_000])

    def test_a_string_that_reads_like_a_stand_in_gets_its_own_id(self) -> None:
        """A short string that spells out a long part's stand-in is not that long part."""
        first, second = "a" * 600_000, "b" * 600_000
        stand_ins = ["long:" + hashlib.sha256(("builtins.str:" + repr(part)).encode()).hexdigest()
                     for part in (first, second)]

        assert _id(stand_ins) != _id([first, second])


class TestNothingIsKept:
    """What one id reads is let go of when it is there, also when the reading fails."""

    @staticmethod
    def _holder() -> Tuple[Any, weakref.ReferenceType[Any]]:
        """An object with something in it, and a weak reference to that."""

        class Inner:
            """Held by the outer object."""

        class Outer:
            """Holds one thing."""

            def __init__(self) -> None:
                """Hold an Inner."""
                self.inner = Inner()

        outer = Outer()
        return outer, weakref.ref(outer.inner)

    def test_what_was_read_is_let_go_of_after_the_id(self) -> None:
        """The digest keeps no object it has read."""
        digest = SpellCodeDigest()
        outer, inner = self._holder()

        digest.spell_id(outer)
        del outer
        gc.collect()

        assert inner() is None

    def test_what_was_read_is_let_go_of_when_the_reading_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A read that raises leaves nothing behind."""
        def fail(*arguments: Any) -> None:
            """Stand in for a read that raises."""
            raise ValueError("a read failed")

        monkeypatch.setattr(SpellCodeDigest, "_read_object", fail)
        digest = SpellCodeDigest()
        outer, inner = self._holder()

        try:
            digest.spell_id(outer)
        except ValueError:
            pass
        else:
            pytest.fail("the read didn't raise")
        del outer
        gc.collect()

        assert inner() is None

    def test_the_memory_of_code_can_be_forgotten(self) -> None:
        """After forgetting, the code is read again and gives the same id."""
        digest = SpellCodeDigest()
        before = digest.spell_id(Peer)

        digest.forget_code_memory()

        assert len(digest._code_memo) == 0  # the only way to see the memory is the memo itself
        assert digest.spell_id(Peer) == before
        digest.cleanup()
        digest.forget_code_memory()  # a cleaned digest has nothing to forget


class Color(enum.Enum):
    """An enum for the members made by hand."""

    RED = 1


def _bare_member(name: Any, value: Any) -> Color:
    """A member of Color made without the enum machinery, with the name and value given."""
    member = object.__new__(Color)
    if name is not None:
        object.__setattr__(member, "_name_", name)
        object.__setattr__(member, "_value_", value)
    return member


def _kept() -> Color:
    """A member to point at weakly; the enum keeps it alive."""
    return Color.RED


def _holder(value: Any) -> type:
    """A class of its own whose one attribute is `value`."""
    return type("Holder", (), {"__module__": "userworld", "value": value})


def _closure_of(filled: bool) -> Any:
    """A function whose closure cell is filled or still empty."""

    def reach() -> Any:
        """Return what the cell holds."""
        return later

    if filled:
        later = 1
    return reach


class Plain:
    """An object with a slot and nothing else."""

    __slots__ = ("weight",)


def _weighed(set_it: bool) -> Plain:
    """A Plain whose slot is set or not."""
    made = Plain()
    if set_it:
        made.weight = 1
    return made


def _keyed(key: Any) -> Friend:
    """A Friend with one more attribute, stored under a key that needn't be a string."""
    made = Friend(0)
    made.__dict__[key] = 1
    return made


def _keyed_class(key: Any) -> type:
    """A class with an entry stored under a key that isn't a string, which Python warns about."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return type("W", (), {"__module__": "userworld", key: 1})


class TestEveryKindOfValueCounts:
    """Each kind of value a class or an object can hold is part of its id."""

    @pytest.mark.parametrize(
        "one, other",
        [
            pytest.param(_holder(sys), _holder(os), id="a_module"),
            pytest.param(_holder(_id.__code__), _holder(_chain.__code__), id="a_code_object"),
            pytest.param(_holder(datetime.date(2020, 1, 1)), _holder(datetime.date(2020, 1, 2)), id="a_date"),
            pytest.param(_holder({"a": 1, "b": 2}), _holder({"a": 1, "b": 3}), id="a_dict_of_two"),
            pytest.param(_holder(weakref.ref(_kept())), _holder(weakref.proxy(_kept())), id="a_weak_reference"),
            pytest.param(_holder(pytest.approx), _holder(pytest.raises), id="a_library_function"),
            pytest.param(_holder(pytest.mark.skip), _holder(pytest.mark.xfail), id="a_library_object"),
            pytest.param(_holder(annotationlib.ForwardRef("A")), _holder(annotationlib.ForwardRef("B")),
                         id="a_forward_reference"),
            pytest.param(_holder(_closure_of(False)), _holder(_closure_of(True)), id="an_empty_cell"),
            pytest.param(_holder(_bare_member(None, None)), _holder(Color.RED), id="a_member_with_nothing_set"),
            pytest.param(_holder(_bare_member(5, 1)), _holder(_bare_member(6, 1)), id="a_member_named_by_a_number"),
            pytest.param(_holder(_weighed(False)), _holder(_weighed(True)), id="an_unset_slot"),
            pytest.param(_keyed(5), _keyed(6), id="an_attribute_stored_under_a_number"),
            pytest.param(_keyed_class(5), _keyed_class(6), id="a_class_name_that_is_a_number"),
        ],
    )
    def test_two_values_of_one_kind_give_two_ids(self, one: Any, other: Any) -> None:
        """Change the value, and the id changes."""
        assert _id(one) != _id(other)

    def test_a_type_alias_and_a_generic_function_count(self) -> None:
        """A PEP 695 alias and type parameter are read without being evaluated."""
        spaces: List[Dict[str, Any]] = []
        for aliased, parameter in (("int", "T"), ("str", "T"), ("int", "U")):
            space: Dict[str, Any] = {"__name__": "userworld"}
            exec(f"type Name = {aliased}\nclass W:\n    alias = Name\n    def take[{parameter}](self, x: {parameter}):"
                 " return x\n", space)
            spaces.append(space)

        assert len({_id(space["W"]) for space in spaces}) == 3


class TestCirclesWithMoreInThem:
    """Sets, shared things and long values inside circles."""

    def test_a_pool_whose_members_point_back_counts_them(self) -> None:
        """Connections held in a set, each pointing back to its pool."""

        def pool(size: int) -> Friend:
            """A pool of `size` members."""
            made = Friend(0)
            made.friends = {Friend(1) for _ in range(size)}
            for member in made.friends:
                member.friends = [made]
            return made

        assert _id(pool(5)) != _id(pool(6))
        assert _id(pool(5)) == _id(pool(5))

    def test_whom_two_things_share_inside_a_circle_counts(self) -> None:
        """Two things that know a thing that knows itself: the same one, or one each."""

        def pair(shared: bool) -> List[Friend]:
            """Two friends of self-knowing friends."""
            first, second = Friend(0), Friend(0)
            first.friends, second.friends = [first], [second]
            left, right = Friend(1), Friend(1)
            left.friends, right.friends = {first}, {first if shared else second}
            return {left, right, first, second}

        assert _id(pair(True)) != _id(pair(False))

    def test_a_set_that_holds_a_function_which_holds_the_set(self) -> None:
        """A member read as several parts while its circle isn't closed."""

        def looped(extra: int) -> Set[Any]:
            """A set with a function that returns it, and a number."""
            items: Set[Any] = set()

            def reach() -> Set[Any]:
                """Return the set."""
                return items

            items.add(reach)
            items.add(extra)
            return items

        assert _id(looped(1)) != _id(looped(2))
        assert _id(looped(1)) == _id(looped(1))

    def test_long_members_of_a_set_and_long_values_in_a_circle_count(self) -> None:
        """Texts over a thousand characters, sorted in a set and held by a thing that holds itself."""

        def looped(last: str) -> Friend:
            """A friend of itself that holds two long strings in a set."""
            made = Friend(0)
            made.friends = [made, {"a" * 2000, "b" * 2000 + last}]
            return made

        assert _id({"a" * 600_000, "b" * 600_000}) != _id({"a" * 600_000, "b" * 599_999 + "c"})
        assert _id(looped("x")) != _id(looped("y"))


class TestTheWalkAndTheShape:
    """A walk and a shape are cleaned once, and refuse work afterwards."""

    def test_a_cleaned_walk_refuses_work(self) -> None:
        """Ask, wrap and text_of raise after cleanup, and a second cleanup does nothing."""
        walk = CodeWalk()
        walk.cleanup()
        walk.cleanup()

        with pytest.raises(RuntimeError):
            walk.ask(1, None, lambda value, owner, walk_: ("text", []))
        with pytest.raises(RuntimeError):
            walk.wrap(["a"])
        with pytest.raises(RuntimeError):
            walk.text_of(["a", "b"])

    def test_a_cleaned_shape_refuses_work(self) -> None:
        """A shape writes its text, and raises after cleanup; a second cleanup does nothing."""
        shape = CircleShape({0: [1], 1: [0]}, set(), {0: 0, 1: 1})
        assert shape.text()
        shape.cleanup()
        shape.cleanup()

        with pytest.raises(RuntimeError):
            shape.text()


def _sha(text: str) -> str:
    """Return the SHA256 hex digest of a text, as an id does."""
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def _spaced(source: str) -> Dict[str, Any]:
    """Run source as a module of the application would, under the name `userworld`."""
    space: Dict[str, Any] = {"__name__": "userworld", "functools": functools, "enum": enum}
    exec(source, space)
    return space


class TestTheSameCompositionAsBefore:
    """
    Reading each thing once changes how an id is worked out, not what it is made of. These texts are the ones 0.2.8373
    wrote, and the tests pass on it too.
    """

    def test_a_nested_value_reads_as_it_did(self) -> None:
        """Containers, scalars and what they hold, in order; a set sorted by its members' texts."""
        value = {"b": {3, "a", (2, 1)}, "a": [1, (2.5, "x")], "c": None, "d": b"z", "e": 2 ** 70}

        assert SpellCodeDigest().target_encoding(value) == (
            "value builtins.dict{builtins.str:'b':builtins.set{builtins.int:3,builtins.str:'a',"
            "builtins.tuple[builtins.int:2,builtins.int:1]},builtins.str:'a':builtins.list[builtins.int:1,"
            "builtins.tuple[builtins.float:2.5,builtins.str:'x']],builtins.str:'c':None,builtins.str:'d':"
            "builtins.bytes:b'z',builtins.str:'e':builtins.int:1180591620717411303424}")

    def test_a_partial_an_enum_member_and_shared_things_read_as_they_did(self) -> None:
        """A thing held twice is written twice, as it was."""
        space = _spaced("class Color(enum.Enum):\n    RED = 1\n")
        shared = [1]
        value = (functools.partial(len, shared), space["Color"].RED, shared)

        assert SpellCodeDigest().target_encoding(value) == (
            "value builtins.tuple[partial(builtin:builtins.len,builtins.tuple[builtins.list[builtins.int:1]],"
            "builtins.dict{}),enum:userworld.Color.RED=builtins.int:1,builtins.list[builtins.int:1]]")

    def test_an_objects_data_reads_as_it_did(self) -> None:
        """Slots first, then the instance dictionary in insertion order."""
        space = _spaced("class Base:\n    __slots__ = ('size',)\nclass W(Base):\n    pass\n")
        made = space["W"]()
        made.size, made.tags, made.again = 3, ["a"], None

        assert SpellCodeDigest().target_encoding(made).endswith(
            "{slot size=builtins.int:3;attr tags=builtins.list[builtins.str:'a'];attr again=None}")

    @pytest.mark.parametrize("names", [("a", "a0"), ("a", "a="), ("a", "a=b"), ("x", "x=", "x0")])
    def test_a_classes_entries_are_ordered_by_their_whole_lines(self, names: Tuple[str, ...]) -> None:
        """Also for names that hold "=", which only `type()` or `setattr` can give."""
        made = type("W", (), {"__module__": "userworld", **{name: 1 for name in names}})
        namespace = _sha("\n".join(sorted(f"{name}=builtins.int:1" for name in names)))

        assert SpellCodeDigest().target_encoding(made) == "class " + _sha(
            "module userworld\nqualname W\nmeta builtins.type\nbases builtins.object\n"
            f"own {namespace}\nmro builtins.object")


def _crown(size: int, seed: int = 0) -> Any:
    """Two rows of peers, each knowing all of the other row but the one across from it."""
    return _peers(2 * size, [(a, size + b) for a in range(size) for b in range(size) if a != b], "set", seed)


def _steps(wrapped: bool) -> List[Tuple[int, int]]:
    """The links of a 4 by 4 rook's graph, or of the Shrikhande graph; both give each peer six neighbours."""
    if not wrapped:
        return [(a, b) for a in range(16) for b in range(a + 1, 16) if a // 4 == b // 4 or a % 4 == b % 4]
    ways = {(1, 0), (3, 0), (0, 1), (0, 3), (1, 1), (3, 3)}
    return [(a, b) for a in range(16) for b in range(a + 1, 16) if ((b // 4 - a // 4) % 4, (b % 4 - a % 4) % 4) in ways]


class TestShapesThatAreHardToCompare:
    """Much symmetry, and nothing that can swap places on its own."""

    def test_a_crown_of_twenty_peers_gets_an_id_at_once(self) -> None:
        """Each try was looked at in full, although the shape maps one onto the other: 12 seconds."""
        assert _seconds(_crown(10)) < 3.0
        assert _id(_crown(10, 1)) == _id(_crown(10, 2))

    def test_a_shape_where_no_peer_maps_onto_another_gets_one_id(self) -> None:
        """The Frucht graph: every peer has three neighbours, and no two of them can trade places."""
        chords = [-5, -2, -4, 2, 5, -2, 2, 5, -2, -5, 4, 2]
        frucht = _ring(12) + [(at, (at + step) % 12) for at, step in enumerate(chords)]
        ladder = _ring(6) + _ring(6, 6) + [(at, at + 6) for at in range(6)]

        assert len({_id(_peers(12, frucht, "set", seed)) for seed in range(6)}) == 1
        assert _id(_peers(12, frucht, "set")) != _id(_peers(12, ladder, "set"))

    def test_two_shapes_with_the_same_counts_everywhere_get_two_ids(self) -> None:
        """A rook's graph and a Shrikhande graph look alike from every peer."""
        assert _id(_peers(16, _steps(False), "set")) != _id(_peers(16, _steps(True), "set"))
        assert _id(_peers(16, _steps(True), "set", 1)) == _id(_peers(16, _steps(True), "set", 2))


class _Key:
    """A dictionary key that holds the dictionary."""

    def __init__(self, table: Dict[Any, Any]) -> None:
        """Keep the table."""
        self.table = table


def _through_a_key(value: int) -> Dict[Any, Any]:
    """A dictionary whose key holds it."""
    table: Dict[Any, Any] = {}
    table[_Key(table)] = value
    return table


def _through_a_tuple(value: int) -> List[Any]:
    """A list that holds a tuple that holds the list."""
    items: List[Any] = [value]
    items.append((items, value))
    return items


def _through_a_partial(value: int) -> List[Any]:
    """A list that holds a partial of itself."""
    items: List[Any] = [value]
    items.append(functools.partial(len, items))
    return items


def _through_a_bound_method(value: int) -> Any:
    """An object that keeps one of its own bound methods."""
    space = _spaced("class Job:\n    def __init__(self, size):\n        self.size, self.run = size, self.start\n"
                    "    def start(self):\n        return self.size\n")
    return space["Job"](value)


def _through_a_closure(value: int) -> Any:
    """A nested function that calls itself."""

    def countdown(steps: int) -> int:
        """Count down, then return the value."""
        return countdown(steps - 1) if steps else value

    return countdown


def _through_an_enum_value(value: int) -> Any:
    """A member whose value holds the member."""
    space = _spaced("class Kind(enum.Enum):\n    ONE = []\n")
    member = space["Kind"].ONE
    member.value.extend([value, member])
    return member


class TestCirclesThroughUnusualThings:
    """Something that holds itself through a key, a tuple, a partial, a method, a closure or an enum."""

    @pytest.mark.parametrize(
        "made",
        [_through_a_key, _through_a_tuple, _through_a_partial, _through_a_bound_method, _through_a_closure,
         _through_an_enum_value],
        ids=["a_key", "a_tuple", "a_partial", "a_bound_method", "a_closure", "an_enum_value"],
    )
    def test_the_id_is_the_same_when_built_again_and_moves_with_a_value(self, made: Callable[[int], Any]) -> None:
        """No error, one id for one build, and another for another value."""
        assert _id(made(1)) == _id(made(1))
        assert _id(made(1)) != _id(made(2))
