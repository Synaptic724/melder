"""
Unit tests - what holds itself gets one spell_id exactly when it is wired alike (GitHub #554).

`Wiring` describes a circle by numbers: what each node holds, in which order, and its tag. `Wiring.form` works out,
by trying every way to number the nodes, which wirings are the same, and the ids have to agree with it: for every
wiring of up to three nodes, and for thousands of random ones. Added to them are shapes that are hard to tell apart,
rings read from every place, and large shapes that have to stay quick.
"""
import itertools
import os
import pathlib
import random
import subprocess
import sys
import time
from typing import Any, Callable, ClassVar, Dict, List, Optional, Sequence, Set, Tuple

import pytest

import melder
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


class Bag:
    """A node that keeps what it holds in a set."""

    def __init__(self, tag: int) -> None:
        """Start with a tag and nothing held."""
        self.tag, self.near = tag, set()


class Item:
    """A node whose attributes are set from outside."""


class Wiring:
    """One wiring of nodes: all of them lists, or all of them bags, with a tag each."""

    def __init__(self, kind: str, tags: Sequence[int], holds: Sequence[Sequence[int]]) -> None:
        """Keep the kind, the tags and what each node holds; node 0 is the one that gets bound."""
        self.kind = kind
        self.tags: Tuple[int, ...] = tuple(tags)
        self.holds: Tuple[Tuple[int, ...], ...] = tuple(tuple(held) for held in holds)

    def build(self, order: Optional[random.Random] = None) -> Any:
        """Make the objects, filling the sets in a random order when one is given, and return node 0."""
        made: List[Any] = [[tag] if self.kind == "list" else Bag(tag) for tag in self.tags]
        for node, held in enumerate(self.holds):
            if self.kind == "list":
                made[node].extend(made[child] for child in held)
                continue
            children = list(held)
            if order is not None:
                order.shuffle(children)
            for child in children:
                made[node].near.add(made[child])
        return made[0]

    def reachable(self) -> List[int]:
        """The nodes that node 0 leads to, itself first."""
        found = [0]
        for node in found:
            found.extend(child for child in dict.fromkeys(self.holds[node]) if child not in found)
        return found

    def _listed(self, items: List[Any]) -> Tuple[Any, ...]:
        """What a node holds, in its order; in no order for a bag."""
        return tuple(sorted(items)) if self.kind == "bag" else tuple(items)

    def _trees(self, nodes: List[int]) -> Dict[int, Any]:
        """The nodes that hold no circle, each written out as a tree."""
        trees: Dict[int, Any] = {}
        grown = True
        while grown:
            grown = False
            for node in nodes:
                if node not in trees and all(child in trees for child in self.holds[node]):
                    trees[node] = (self.tags[node], self._listed([trees[child] for child in self.holds[node]]))
                    grown = True
        return trees

    def form(self) -> Any:
        """
        The same value for two wirings exactly when an id has to take them for one.

        What holds no circle counts by what it says, however often it is held. The rest counts node by node, and the
        smallest description over all ways to number those nodes is taken.
        """
        nodes = self.reachable()
        trees = self._trees(nodes)
        if 0 in trees:
            return "tree", trees[0]
        best: Optional[Tuple[Any, ...]] = None
        for order in itertools.permutations([node for node in nodes if node != 0 and node not in trees]):
            number = {0: 0, **{node: place for place, node in enumerate(order, 1)}}
            described = tuple(
                (self.tags[node], self._listed([("c", number[child]) if child in number else ("t", trees[child])
                                                for child in self.holds[node]]))
                for node in (0, *order))
            if best is None or described < best:
                best = described
        return "circle", best

    def renumbered(self, random_source: random.Random) -> Wiring:
        """The same wiring with every node but the first under another number."""
        others = list(range(1, len(self.tags)))
        random_source.shuffle(others)
        number = [0, *others]
        tags, holds = [0] * len(self.tags), [()] * len(self.tags)
        for node, place in enumerate(number):
            tags[place] = self.tags[node]
            holds[place] = tuple(number[child] for child in self.holds[node])
        return Wiring(self.kind, tags, holds)

    def changed(self, random_source: random.Random) -> Wiring:
        """The wiring with one tag or one held thing changed."""
        tags, holds = list(self.tags), [list(held) for held in self.holds]
        node = random_source.randrange(len(tags))
        move = random_source.choice(["tag", "redirect", "add", "drop", "swap"])
        target = random_source.randrange(len(tags))
        if move == "tag" or (move in ("redirect", "drop", "swap") and not holds[node]):
            tags[node] += 1
        elif move == "redirect":
            holds[node][random_source.randrange(len(holds[node]))] = target
        elif move == "add":
            holds[node].append(target)
        elif move == "drop":
            holds[node].pop(random_source.randrange(len(holds[node])))
        else:
            holds[node].reverse()
        if self.kind == "bag":
            holds = [list(dict.fromkeys(held)) for held in holds]
        return Wiring(self.kind, tags, holds)

    @classmethod
    def drawn(cls, random_source: random.Random, kind: str, count: int, regular: bool) -> Wiring:
        """A random wiring; a regular one has as many held things and the same tag at every node."""
        degree = random_source.randint(1, 3)
        holds: List[List[int]] = []
        for node in range(count):
            size = degree if regular else random_source.randint(0, 3)
            if kind == "bag":
                holds.append(random_source.sample(range(count), min(size, count)))
            else:
                holds.append([random_source.randrange(count) for _ in range(size)])
            if node + 1 < count and (not holds[node] or random_source.random() < 0.6):
                holds[node] = [node + 1, *[child for child in holds[node] if child != node + 1]][:max(size, 1)]
        tags = [0 if regular or random_source.random() < 0.7 else 1 for _ in range(count)]
        return cls(kind, tags, holds)


def _disagreements(wirings: List[Wiring], digest: SpellCodeDigest, order: random.Random) -> List[str]:
    """Pairs of wirings that share an id and not a form, or a form and not an id."""
    by_form: Dict[Any, Tuple[str, Wiring]] = {}
    by_id: Dict[str, Tuple[Any, Wiring]] = {}
    wrong: List[str] = []
    for wiring in wirings:
        form, spell_id = wiring.form(), digest.spell_id(wiring.build(order))
        first_id, first = by_form.setdefault(form, (spell_id, wiring))
        if first_id != spell_id:
            wrong.append(f"two ids for one wiring: {first.holds} {first.tags} and {wiring.holds} {wiring.tags}")
        first_form, other = by_id.setdefault(spell_id, (form, wiring))
        if first_form != form:
            wrong.append(f"one id for two wirings: {other.holds} {other.tags} and {wiring.holds} {wiring.tags}")
    return wrong[:3]


class TestAnIdIsOneWiring:
    """The ids agree with the comparison that tries every numbering."""

    def test_every_wiring_of_up_to_three_lists(self) -> None:
        """Each of three lists holds up to two of the three, in order, with a tag of 0 or 1: 17,576 wirings."""
        options = [list(held) for size in range(3) for held in itertools.product(range(3), repeat=size)]
        wirings = [Wiring("list", tags, holds)
                   for holds in itertools.product(options, repeat=3)
                   for tags in itertools.product(range(2), repeat=3)]

        assert _disagreements(wirings, SpellCodeDigest(), random.Random(0)) == []

    def test_every_wiring_of_up_to_three_sets(self) -> None:
        """Each of three nodes keeps any of the three in a set, with a tag of 0 or 1: 4,096 wirings."""
        options = [list(held) for size in range(4) for held in itertools.combinations(range(3), size)]
        wirings = [Wiring("bag", tags, holds)
                   for holds in itertools.product(options, repeat=3)
                   for tags in itertools.product(range(2), repeat=3)]

        assert _disagreements(wirings, SpellCodeDigest(), random.Random(0)) == []

    @pytest.mark.parametrize("regular", [False, True], ids=["mixed", "regular"])
    @pytest.mark.parametrize("kind", ["list", "bag"])
    @pytest.mark.parametrize("seed", range(40))
    def test_random_wirings_and_their_near_copies(self, seed: int, kind: str, regular: bool) -> None:
        """Four to six nodes: the same wiring renumbered, wirings one change away, and others of the same make."""
        source = random.Random(f"{seed} {kind} {regular}")
        count = source.randint(4, 6)
        base = Wiring.drawn(source, kind, count, regular)
        family = [base, *[base.renumbered(source) for _ in range(3)]]
        for _ in range(6):
            near = base.changed(source)
            family.extend([near, near.renumbered(source)])
        family.extend(Wiring.drawn(source, kind, count, regular) for _ in range(10))

        assert _disagreements(family, SpellCodeDigest(), source) == []

    def test_a_ring_read_from_two_places_gives_one_id_exactly_when_it_reads_the_same(self) -> None:
        """All rings of one to seven lists with tags of 0 or 1, read from each of their places."""
        digest = SpellCodeDigest()
        ids: Dict[Tuple[int, ...], Set[str]] = {}
        for length in range(1, 8):
            for tags in itertools.product(range(2), repeat=length):
                ring: List[Any] = [[tag] for tag in tags]
                for index, node in enumerate(ring):
                    node.append(ring[(index + 1) % length])
                for start in range(length):
                    ids.setdefault(tags[start:] + tags[:start], set()).add(digest.spell_id(ring[start]))

        assert all(len(found) == 1 for found in ids.values())
        assert len({next(iter(found)) for found in ids.values()}) == len(ids)

    @pytest.mark.parametrize("seed", range(12))
    def test_a_circle_of_objects_with_data_moves_with_any_of_it(self, seed: int) -> None:
        """A circle of objects, lists and dicts that hold strings; some long, one changed."""
        def made(changed: Optional[int]) -> Item:
            """The circle of this seed, with the data of one place changed when asked."""
            source = random.Random(seed)
            count = source.randint(2, 6)
            nodes: List[Any] = [Item() for _ in range(count)]
            for place, node in enumerate(nodes):
                text = source.choice(["a", "b" * 1200, "c" * 400_000]) + ("!" if place == changed else "")
                node.name = text
                node.boxed = [{"next": nodes[(place + 1) % count]}, source.choice([None, (1, 2)])]
            return nodes[0]

        place = seed % 2

        assert _id(made(None)) == _id(made(None))
        assert _id(made(place)) != _id(made(None))


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


def _pinned(name: str) -> List[Any]:
    """One of five small circles of data, by name."""
    made: List[Any] = [1]
    if name == "a_list_that_holds_itself":
        made.append(made)
    elif name == "a_ring_of_three":
        ring = [[tag] for tag in (0, 1, 1)]
        for index, node in enumerate(ring):
            node.append(ring[(index + 1) % 3])
        made = ring[0]
    elif name == "a_dict_that_holds_itself":
        table: Dict[str, Any] = {"page": 1}
        table["me"] = table
        return table
    elif name == "one_list_held_twice":
        made = ["a"]
        inner = ["b", made]
        made.extend([inner, inner])
    else:
        made.append(made)
        made = [made, {"k": made}, (made, 2)]
    return made


class TestCircleIdsStayAsTheyWere:
    """A circle's id is stored like any other; these texts are the ones 0.2.8374 wrote."""

    @pytest.mark.parametrize(
        "name, digest",
        [
            ("a_list_that_holds_itself", "86684f2f5fb0a14ced746cf6d7d5d0feca6fd2062990403d122ad9511248a712"),
            ("a_ring_of_three", "dd20d1967bdcc1c639e22c6d091635793fafd22aa6383aa8cefec161fa015744"),
            ("a_dict_that_holds_itself", "3adcd3fa43dce9c95acbedc5d6b9aceb4c61a2322ca3097e6c717c9d966006ae"),
            ("one_list_held_twice", "e35eb167599497e2e2ae2708b40db388dd731b4345c57c8edfeb1b575e01e29a"),
            ("a_list_held_three_ways", "9a4b8469164d2f48a62a53e127ea8c6a04fabc8a42ee44f832e223c118d27acc"),
        ],
    )
    def test_a_circle_of_data_reads_as_it_did(self, name: str, digest: str) -> None:
        """Data only, so the text is the same under every interpreter."""
        assert SpellCodeDigest().target_encoding(_pinned(name)) == f"value circle:{digest}"


class TestManyCirclesSideBySide:
    """Rings held together in one set, none of them first: the id is which rings there are, and how often."""

    @staticmethod
    def _rings(kinds: List[Tuple[int, ...]], seed: int) -> Set[Item]:
        """Every node of one ring per kind, a kind being the tags around the ring, made in an order of its own."""
        source = random.Random(seed)
        order = list(range(len(kinds)))
        source.shuffle(order)
        members: List[Item] = []
        for place in order:
            nodes = [Item() for _ in kinds[place]]
            for index, node in enumerate(nodes):
                node.tag, node.following = kinds[place][index], nodes[(index + 1) % len(nodes)]
            members.extend(nodes)
        source.shuffle(members)
        return set(members)

    @staticmethod
    def _told_apart(kinds: List[Tuple[int, ...]]) -> Tuple[Tuple[int, ...], ...]:
        """What tells two collections apart: each ring from its smallest turn, in no order."""
        return tuple(sorted(min(tags[turn:] + tags[:turn] for turn in range(len(tags))) for tags in kinds))

    @pytest.mark.parametrize("seed", range(30))
    def test_collections_of_rings_get_one_id_exactly_when_they_hold_the_same_rings(self, seed: int) -> None:
        """Up to nine rings of one to five nodes: rebuilt, turned, one tag or one ring other than before."""
        source = random.Random(seed)
        shapes = [tuple(source.randint(0, 1) for _ in range(source.randint(1, 5))) for _ in range(3)]
        base = [source.choice(shapes) for _ in range(source.randint(2, 9))]
        turned = [tags[1:] + tags[:1] for tags in base]
        longer = [*base[:-1], base[-1] + (0,)]
        other = [*base[:-1], (1 - base[-1][0], *base[-1][1:])]
        ids: Dict[Tuple[Tuple[int, ...], ...], Set[str]] = {}

        for kinds in (base, turned, base[::-1], longer, other, base[:-1], [*base, base[0]]):
            ids.setdefault(self._told_apart(kinds), set()).add(_id(self._rings(kinds, source.randrange(1000))))

        assert all(len(found) == 1 for found in ids.values())
        assert len({next(iter(found)) for found in ids.values()}) == len(ids)


def _cycle(size: int, start: int = 0) -> List[Tuple[int, int]]:
    """The links of a ring of `size` nodes, numbered from `start`."""
    return [(start + index, start + (index + 1) % size) for index in range(size)]


def _petersen(size: int, step: int) -> List[Tuple[int, int]]:
    """The generalised Petersen graph: a ring, a second ring that steps `step`, and a spoke between each pair."""
    return (_cycle(size) + [(size + index, size + (index + step) % size) for index in range(size)]
            + [(index, size + index) for index in range(size)])


def _grid_of_16(ways: Callable[[int, int], bool]) -> List[Tuple[int, int]]:
    """The links of 16 nodes on a 4 by 4 board, chosen by row and column distance."""
    return [(a, b) for a in range(16) for b in range(a + 1, 16) if ways((b // 4 - a // 4) % 4, (b % 4 - a % 4) % 4)]


def _gadgets(twisted: bool) -> List[Tuple[int, int]]:
    """
    Cai, Fuerer and Immerman's pair over four nodes that all know each other: alike from every node, and yet two.

    Each of the four becomes four middle nodes (one per even choice of its three links) and two ports per link; the
    ports of the two ends of a link are joined, and for the twisted one a single pair is joined crosswise.
    """
    base = list(itertools.combinations(range(4), 2))
    numbers: Dict[Tuple[Any, ...], int] = {}
    links: List[Tuple[int, int]] = []

    def number(*name: Any) -> int:
        """Return the number of a named node."""
        return numbers.setdefault(name, len(numbers))

    for corner in range(4):
        ends = [edge for edge in base if corner in edge]
        for size in (0, 2):
            for chosen in itertools.combinations(ends, size):
                links.extend((number(corner, "middle", chosen), number(corner, edge, edge in chosen)) for edge in ends)
    for place, (one, two) in enumerate(base):
        for side in (False, True):
            links.append((number(one, (one, two), side), number(two, (one, two), side != (twisted and place == 0))))
    return links


class TestShapesThatLookAlikeFromEveryNode:
    """Regular shapes, built in any order: one id each, and no two shapes with one id."""

    SHAPES: ClassVar[Dict[str, List[Tuple[int, int]]]] = {
        "five_that_all_know_each_other": list(itertools.combinations(range(5), 2)),
        "three_by_three": [(a, b) for a in range(3) for b in range(3, 6)],
        "triangular_prism": _petersen(3, 1),
        "ring_of_six": _cycle(6),
        "two_triangles": _cycle(3) + _cycle(3, 3),
        "cube": [(i, i ^ (1 << bit)) for i in range(8) for bit in range(3)],
        "wagner": _cycle(8) + [(index, index + 4) for index in range(4)],
        "ring_of_eight": _cycle(8),
        "two_squares": _cycle(4) + _cycle(4, 4),
        "octahedron": [(a, b) for a, b in itertools.combinations(range(6), 2) if a // 2 != b // 2],
        "petersen": _petersen(5, 2),
        "pentagonal_prism": _petersen(5, 1),
        "tesseract": [(i, i ^ (1 << bit)) for i in range(16) for bit in range(4)],
        "clebsch": [(i, i ^ flip) for i in range(16) for flip in (1, 2, 4, 8, 15)],
        "rooks": _grid_of_16(lambda row, column: row == 0 or column == 0),
        "shrikhande": _grid_of_16(
            lambda row, column: (row, column) in {(1, 0), (3, 0), (0, 1), (0, 3), (1, 1), (3, 3)}),
        "paley_13": [(a, b) for a in range(13) for b in range(13) if (b - a) % 13 in {1, 3, 4, 9, 10, 12}],
        "heawood": _cycle(14) + [(index, (index + 5) % 14) for index in range(0, 14, 2)],
        "moebius_kantor": _petersen(8, 3),
        "desargues": _petersen(10, 3),
        "dodecahedron": _petersen(10, 2),
        "icosahedron": ([(0, i) for i in range(1, 6)] + [(11, i) for i in range(6, 11)] + _cycle(5, 1) + _cycle(5, 6)
                        + [(i, i + 5) for i in range(1, 6)] + [(i, (i % 5) + 6) for i in range(1, 6)]),
        "torus_4_by_5": [(row * 5 + column, row * 5 + (column + 1) % 5) for row in range(4) for column in range(5)]
                        + [(row * 5 + column, (row + 1) % 4 * 5 + column) for row in range(4) for column in range(5)],
        "crown_of_ten": [(a, 5 + b) for a in range(5) for b in range(5) if a != b],
        "gadgets": _gadgets(False),
        "gadgets_twisted": _gadgets(True),
    }

    @staticmethod
    def _built(edges: List[Tuple[int, int]], seed: int) -> Set[Bag]:
        """The nodes wired both ways, made and linked in an order of their own."""
        source = random.Random(seed)
        count = 1 + max(max(edge) for edge in edges)
        order = list(range(count))
        source.shuffle(order)
        made = {index: Bag(0) for index in order}
        links = list(edges)
        source.shuffle(links)
        for one, two in links:
            made[one].near.add(made[two])
            made[two].near.add(made[one])
        return {made[index] for index in order}

    @pytest.mark.parametrize("shape", sorted(SHAPES))
    def test_a_shape_built_in_any_order_gets_one_id(self, shape: str) -> None:
        """Six orders of making and linking the nodes."""
        edges = self.SHAPES[shape]

        assert len({_id(self._built(edges, seed)) for seed in range(6)}) == 1

    def test_no_two_of_the_shapes_share_an_id(self) -> None:
        """Several pairs have as many nodes and as many neighbours at every node."""
        ids = {name: _id(self._built(edges, 1)) for name, edges in self.SHAPES.items()}

        assert len(set(ids.values())) == len(ids)


def _linked(count: int, two_way: bool) -> Item:
    """A ring of objects that hold the same, each knowing the next, and the one before when asked."""
    nodes = [Item() for _ in range(count)]
    for index, node in enumerate(nodes):
        node.following = nodes[(index + 1) % count]
        if two_way:
            node.before = nodes[index - 1]
    return nodes[0]


def _held(node: Item, count: int) -> Set[Item]:
    """Every node of a ring of `count`, in a set, so that none of them comes first."""
    members: Set[Item] = set()
    for _ in range(count):
        members.add(node)
        node = node.following
    return members


def _tree(count: int) -> Item:
    """A full binary tree whose nodes know their parent."""
    nodes = [Item() for _ in range(count)]
    for index, node in enumerate(nodes):
        node.parent = nodes[(index - 1) // 2] if index else None
        node.held = nodes[2 * index + 1: 2 * index + 3]
    return nodes[0]


def _registry(count: int, box: str) -> Item:
    """One object that keeps many, each of which keeps it."""
    owner = Item()
    members = [Item() for _ in range(count)]
    for member in members:
        member.owner = owner
    if box == "list":
        owner.members = members
    elif box == "set":
        owner.members = set(members)
    else:
        owner.members = {str(index): member for index, member in enumerate(members)}
    return owner


def _torus(side: int) -> Set[Bag]:
    """A square grid closed at its edges, every node knowing its four neighbours."""
    grid = [[Bag(0) for _ in range(side)] for _ in range(side)]
    for row in range(side):
        for column in range(side):
            grid[row][column].near = {grid[(row + 1) % side][column], grid[row - 1][column],
                                      grid[row][(column + 1) % side], grid[row][column - 1]}
    return {node for row in grid for node in row}


def _halves(count: int) -> Set[Bag]:
    """Two halves, every node of one knowing every node of the other."""
    one, two = [Bag(0) for _ in range(count)], [Bag(0) for _ in range(count)]
    for node in one:
        node.near = set(two)
    for node in two:
        node.near = set(one)
    return set(one) | set(two)


class TestLargeShapesStayQuick:
    """Shapes a program may well hold get their id in seconds at most; the bounds are far above what they take."""

    @pytest.mark.parametrize(
        "make, bound",
        [
            pytest.param(lambda: _linked(40_000, False), 8.0, id="a_ring_of_40000"),
            pytest.param(lambda: _linked(10_000, True), 8.0, id="a_two_way_ring_of_10000"),
            pytest.param(lambda: _held(_linked(8_000, False), 8_000), 5.0, id="a_set_of_every_node_of_a_ring_of_8000"),
            pytest.param(lambda: set().union(*[_held(_linked(3, False), 3) for _ in range(3_000)]), 5.0,
                         id="a_set_of_every_node_of_3000_rings"),
            pytest.param(lambda: _tree(8_191), 8.0, id="a_tree_of_8191_that_knows_its_parents"),
            pytest.param(lambda: _registry(2_000, "list"), 5.0, id="2000_that_know_their_list"),
            pytest.param(lambda: _registry(2_000, "set"), 5.0, id="2000_that_know_their_set"),
            pytest.param(lambda: _registry(2_000, "dict"), 5.0, id="2000_that_know_their_dict"),
            pytest.param(lambda: _torus(24), 8.0, id="a_torus_of_576"),
            pytest.param(lambda: [_linked(3, False) for _ in range(1_000)], 5.0, id="1000_rings_of_3"),
            pytest.param(lambda: _halves(100), 8.0, id="two_halves_of_100"),
        ],
    )
    def test_an_id_takes_seconds_at_most(self, make: Callable[[], Any], bound: float) -> None:
        """One id, timed."""
        target = make()
        digest = SpellCodeDigest()

        start = time.perf_counter()
        digest.spell_id(target)

        assert time.perf_counter() - start < bound


class TestOneIdInEveryProcess:
    """Sets of strings and of objects come out in another order in each process; the ids don't."""

    SCRIPT: ClassVar[str] = (
        "import random\n"
        "from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest\n"
        "class Bag:\n    def __init__(self, tag):\n        self.tag, self.near = tag, set()\n"
        "Bag.__module__ = 'userworld'\n"
        "def wired(count, degree, seed):\n"
        "    source = random.Random(seed)\n"
        "    bags = [Bag(str(i % 3)) for i in range(count)]\n"
        "    for bag in bags:\n"
        "        bag.near = {bags[i] for i in source.sample(range(count), degree)}\n"
        "    return set(bags)\n"
        "words = {'w' + str(i) for i in range(50)}\n"
        "values = [words, frozenset((w, len(w)) for w in words), {w: {w, w * 3} for w in sorted(words)}]\n"
        "values += [wired(count, degree, seed) for seed in range(6) for count, degree in ((5, 2), (9, 3), (16, 4))]\n"
        "values += [values]\n"
        "print(' '.join(SpellCodeDigest().spell_id(value) for value in values))\n"
    )

    def test_sets_and_circles_read_alike_under_every_hash_seed(self) -> None:
        """Twenty-two values under three seeds."""
        source_root = str(pathlib.Path(melder.__file__).resolve().parents[1])
        answers = set()
        for seed in ("0", "1", "12345"):
            environment = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=source_root)
            done = subprocess.run([sys.executable, "-c", self.SCRIPT], capture_output=True, text=True,
                                  env=environment, check=True, timeout=120)
            answers.add(done.stdout.strip())

        assert len(answers) == 1
        assert len(answers.pop().split()) == 22
