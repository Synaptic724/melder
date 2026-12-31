import hashlib
from collections import Counter
from typing import Any, Callable, ClassVar, Dict, List, Optional, Set, Tuple, Union, cast

# Melder Imports
from melder.utilities.general_base.cleanable import Cleanable

# One part of a reading: text as it stands, or the number of a thing whose text is written later.
Part = Union[str, int]
# What reading one thing gives: its kind ("text", "set" or "digest") and its parts.
Reading = Tuple[str, List[Part]]
# What a thing in a circle sees around it: the colors of what it holds, and of what holds it, with the position.
Seen = Tuple[Tuple[int, ...], Tuple[Tuple[int, int], ...]]


#region CircleShape


class CircleShape(Cleanable):
    """
    One text for how the things of a circle hang together, whatever order a set gives its members in.

    Purpose:
        The part of a spell_id that a circle can't get by being read from one end: which thing holds which. Two
        shapes get one text only when they are wired the same, and the same shape gets the same text wherever it was
        read from and however its sets happened to iterate (GitHub #554).

    Contract:
        - Each thing starts with a color for what it holds itself (`base`). Colors are sharpened by the colors around
          each thing, holders and held, until nothing changes.
        - What still looks alike falls into groups that don't touch each other. Each group gets a text of its own,
          and the texts are sorted, so many equal groups cost no more than one after another.
        - In a group, the members of one color are tried one at a time: the picked one gets a color of its own, the
          colors are sharpened again, and the smallest text wins. Members that can swap places with each other (and
          with what only they hold) are tried once; when all of them can, they get their colors in one step.
        - Before another member is tried, it's matched against the first one tried: when the whole shape can be
          mapped onto itself so that the one becomes the other, both would give one text, and it's skipped. Such
          maps, and those that two tries with one text show, spare later tries wherever they keep the colors.

    Threading / Concurrency:
        Holds no lock. One instance serves one call of the thread that made it.

    Lifecycle / Cleanup:
        Holds numbers only: the things' numbers, their colors and who holds whom. `cleanup()` deletes them; it is
        idempotent, and `text` raises through `check_cleaned()` afterwards.

    Registration:
        MELDER KERNEL - guarded. Made and cleaned by `CodeWalk` for one circle. Never bound as a spell.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The wiring text of a circle for a spell_id: equal only for equal wiring.
    """

    __slots__ = Cleanable.__slots__ + ["_children", "_sets", "_base", "_parents", "_members", "_maps"]

    def __init__(self, children: Dict[int, List[int]], sets: Set[int], base: Dict[int, int]) -> None:
        """
        Take the shape to write.

        Contract:
            - `children` and `sets` are taken over, not copied; the caller doesn't change them afterwards.

        Args:
            children: For each thing of the circle, the things of the circle it holds, in order. For a set, any order.
            sets: The things whose held things have no order.
            base: The first color of each thing: equal for things that hold the same apart from the circle.

        Returns:
            None.
        """
        super().__init__()
        self._children: Dict[int, List[int]] = children
        self._sets: Set[int] = sets
        self._base: Dict[int, int] = base
        self._members: Dict[int, Set[int]] = {node: set(children[node]) for node in sets}
        self._parents: Dict[int, List[Tuple[int, int]]] = {node: [] for node in children}
        for node, held in children.items():
            for position, child in enumerate(held):
                self._parents[child].append((node, -1 if node in sets else position))
        # The ways found so far to map the shape onto itself.
        self._maps: List[Dict[int, int]] = []

    def cleanup(self) -> None:
        """
        Delete the shape; the instance can't write it afterwards.

        Contract:
            - Idempotent: a second call returns at once.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        del self._children
        del self._sets
        del self._base
        del self._maps
        del self._members
        del self._parents

    def text(self) -> str:
        """
        Write the shape.

        Raises:
            RuntimeError: If this shape has been cleaned.

        Returns:
            str: The same text for the same wiring, and another one for another wiring.
        """
        self.check_cleaned()
        colors = dict(self._base)
        top = self._sharpen(colors, list(colors), max(colors.values()) + 1)
        return self._write(list(colors), colors, top)[0]

    def _near(self, node: int) -> List[int]:
        """
        Return what a thing holds and what holds it.

        Args:
            node: The thing.

        Returns:
            List[int]: Its held things and its holders.
        """
        return self._children[node] + [parent for parent, _ in self._parents[node]]

    def _seen(self, node: int, colors: Dict[int, int]) -> Seen:
        """
        Return what a thing sees around it, in colors.

        Args:
            node: The thing.
            colors: The colors, which cover the thing and all around it.

        Returns:
            Seen: The colors of what it holds (sorted for a set), and of its holders with the position it has there.
        """
        held = [colors[child] for child in self._children[node]]
        if node in self._sets:
            held.sort()
        return tuple(held), tuple(sorted((colors[parent], position) for parent, position in self._parents[node]))

    def _line(self, node: int, colors: Dict[int, int]) -> str:
        """
        Write one thing: its first color, its color and what it sees.

        Args:
            node: The thing.
            colors: The colors, which cover the thing and all around it.

        Returns:
            str: The line.
        """
        return f"{self._base[node]}/{colors[node]}{self._seen(node, colors)}"

    def _sharpen(self, colors: Dict[int, int], changed: List[int], top: int) -> int:
        """
        Split colors until all things of one color see the same around them.

        Args:
            colors: The colors, changed in place.
            changed: The things whose color is new since the colors were last sharp.
            top: The next color that isn't used.

        Returns:
            int: The next color that isn't used now.
        """
        # The things of each color, in a dictionary: a thing leaves its color without the others being gone through.
        members: Dict[int, Dict[int, None]] = {}
        for node, color in colors.items():
            members.setdefault(color, {})[node] = None
        while changed:
            touched = {near for node in changed for near in self._near(node) if near in colors}
            splits: Dict[int, Dict[Seen, List[int]]] = {}
            for node in touched:
                if len(members[colors[node]]) > 1:
                    splits.setdefault(colors[node], {}).setdefault(self._seen(node, colors), []).append(node)
            changed = []
            for color in sorted(splits):
                parts = [splits[color][seen] for seen in
                         sorted(splits[color], key=lambda seen: (-len(splits[color][seen]), seen))]
                left = len(members[color]) - sum(map(len, parts))
                if left < len(parts[0]):  # the largest part keeps the color, so the rest is looked at again
                    others = [node for node in members[color] if node not in touched] if left else []
                    members[color] = dict.fromkeys(parts.pop(0))
                    if others:
                        parts.append(others)
                else:
                    for part in parts:
                        for node in part:
                            del members[color][node]
                for part in parts:
                    for node in part:
                        colors[node] = top
                    members[top] = dict.fromkeys(part)
                    top += 1
                    changed.extend(part)
        return top

    def _groups(self, free: Dict[int, None]) -> List[List[int]]:
        """
        Split things into groups that don't touch each other.

        Args:
            free: The things, emptied here.

        Returns:
            List[List[int]]: The groups.
        """
        groups: List[List[int]] = []
        while free:
            group = [free.popitem()[0]]
            for node in group:  # it grows while it's walked
                for near in self._near(node):
                    if near in free:
                        del free[near]
                        group.append(near)
            groups.append(group)
        return groups

    def _separate(
            self, nodes: List[int], colors: Dict[int, int], top: int
    ) -> Tuple[Dict[int, int], int, List[List[int]]]:
        """
        Color apart, at once, what can swap places, and return the groups that still look alike.

        Contract:
            - While all that looks alike is one group whose tried members can all swap places, they get their colors
              in one step: any order of them reads the same.

        Args:
            nodes: The things of this level.
            colors: The colors, which cover them and all around them. Not changed; a changed copy is returned.
            top: The next color that isn't used.

        Returns:
            Tuple[Dict[int, int], int, List[List[int]]]: The colors, the next unused color and the groups of things
            that share a color with another one.
        """
        while True:
            count = Counter(colors.values())
            groups = self._groups(dict.fromkeys(node for node in nodes if count[colors[node]] > 1))
            if len(groups) != 1 or len(groups[0]) == 1:
                return colors, top, groups
            tied, different = self._choices(groups[0], colors)
            if len(different) != 1:
                return colors, top, groups
            colors = dict(colors)
            for node in tied:
                colors[node] = top
                top += 1
            top = self._sharpen(colors, tied, top)

    def _write(self, nodes: List[int], colors: Dict[int, int], top: int) -> Tuple[str, List[int]]:
        """
        Write some things: those with a color of their own in the order of the colors, then each group.

        Args:
            nodes: The things to write.
            colors: The colors, which cover them and all around them; all around them have a color of their own.
            top: The next color that isn't used.

        Returns:
            Tuple[str, List[int]]: The text, and the things in the order they're written.
        """
        colors, top, groups = self._separate(nodes, colors, top)
        count = Counter(colors.values())
        order = sorted((node for node in nodes if count[colors[node]] == 1), key=colors.__getitem__)
        parts: List[Tuple[str, List[int]]] = []
        outer = len(self._maps)
        found: List[Dict[int, int]] = []
        for group in groups:
            if len(group) == 1:
                parts.append((self._line(group[0], colors), group))
            else:
                around = {node: colors[node] for member in group for node in (member, *self._near(member))}
                parts.append(self._pick(group, around, top))
                # A map found for one group says nothing about the next one, which would only have to look at it.
                found.extend(self._maps[outer:])
                del self._maps[outer:]
        self._maps.extend(found)
        parts.sort()
        text = "|".join([self._line(node, colors) for node in order] + ["(" + part[0] + ")" for part in parts])
        return text, order + [node for part in parts for node in part[1]]

    def _swappable(self, one: int, two: int, colors: Dict[int, int]) -> bool:
        """
        Return whether two things can swap places, with what only they hold, and nothing changes.

        Args:
            one: A thing.
            two: Another one of the same color.
            colors: The colors, which cover both and all around them.

        Returns:
            bool: True when swapping them leaves every holder holding the same.
        """
        swap, pairs = {one: two, two: one}, [(one, two)]
        for first, second in pairs:  # it grows: what only one of them holds swaps with what only the other holds
            for a, b in zip(self._children[first], self._children[second]):
                if (a != b and a not in swap and b not in swap and len(self._parents[a]) == 1
                        and len(self._parents[b]) == 1 and colors[a] == colors[b]):
                    swap[a], swap[b] = b, a
                    pairs.append((a, b))
        return self._holds_as_before(swap)

    def _holds_as_before(self, moves: Dict[int, int]) -> bool:
        """
        Return whether moving things as given leaves every holder holding the same: a map of the shape onto itself.

        Args:
            moves: Where each moved thing goes; a thing that isn't named stays.

        Returns:
            bool: True when the shape reads the same after the moves.
        """
        for moved, image in moves.items():
            if self._base[moved] != self._base[image]:  # it holds something else, or is another kind of thing
                return False
            held = [moves.get(child, child) for child in self._children[moved]]
            if held != self._children[image] and (moved not in self._sets or set(held) != self._members[image]):
                return False
            if moved != image:
                for parent, _ in self._parents[moved]:
                    if parent not in moves and (parent not in self._sets or image not in self._members[parent]):
                        return False
        return True

    def _tied(self, group: List[int], colors: Dict[int, int]) -> Optional[int]:
        """
        Return the lowest color that several things of a group share, or None when each has its own.

        Args:
            group: The things.
            colors: Their colors.

        Returns:
            Optional[int]: The color, or None.
        """
        seen: Set[int] = set()
        tied: Set[int] = set()
        for node in group:
            (tied if colors[node] in seen else seen).add(colors[node])
        return min(tied) if tied else None

    def _mirror(
            self, one: int, two: int, group: List[int], colors: Dict[int, int], top: int
    ) -> Optional[Dict[int, int]]:
        """
        Look for a map of the shape onto itself that takes one member of a group to another.

        Contract:
            - Both get a color of their own, side by side, and after each sharpening the first member of each side's
              lowest shared color gets one more, until all differ. The two sides then give a map, which is checked.
            - It may miss a map that another choice would have found; the member is then tried as any other.

        Args:
            one: A member that has been tried.
            two: Another one of the same color.
            group: The things of the group, which `colors` covers with all around them.
            colors: The colors before either was picked.
            top: The next color that isn't used.

        Returns:
            Optional[Dict[int, int]]: The checked map, or None when none was found.
        """
        left, right = dict(colors), dict(colors)
        left[one], right[two] = top, top
        left_top, right_top = self._sharpen(left, [one], top + 1), self._sharpen(right, [two], top + 1)
        while left_top == right_top:
            color = self._tied(group, left)
            if color is None:
                break
            picked = next(node for node in group if left[node] == color)
            matched = next((node for node in group if right[node] == color), None)
            if matched is None:
                return None
            left[picked], right[matched] = left_top, right_top
            left_top = self._sharpen(left, [picked], left_top + 1)
            right_top = self._sharpen(right, [matched], right_top + 1)
        where = {right[node]: node for node in group}
        if left_top != right_top or len(where) != len(group) or any(left[node] not in where for node in group):
            return None
        moves = {node: where[left[node]] for node in group}
        return moves if self._holds_as_before(moves) else None

    def _choices(self, group: List[int], colors: Dict[int, int]) -> Tuple[List[int], List[int]]:
        """
        Pick the color to try in a group, and say which of its things can't swap places with each other.

        Contract:
            - The color is the same however the group was listed: one that several things of the group share, of
              things with an order rather than of sets, with the fewest things, the lowest color first.

        Args:
            group: The things of the group.
            colors: The colors, which cover them and all around them.

        Returns:
            Tuple[List[int], List[int]]: The group's things of that color, and those of them to try.
        """
        count: Dict[int, int] = {}
        unordered: Dict[int, bool] = {}
        for node in group:
            count[colors[node]] = count.get(colors[node], 0) + 1
            unordered[colors[node]] = node in self._sets
        color = min(count, key=lambda one: (count[one] == 1, unordered[one], count[one], one))
        tied = [node for node in group if colors[node] == color]
        different: List[int] = []
        for node in tied:
            if not any(self._swappable(one, node, colors) for one in different[:4]):
                different.append(node)
        return tied, different

    def _pick(self, group: List[int], colors: Dict[int, int], top: int) -> Tuple[str, List[int]]:
        """
        Write a group by trying its picked color's things one at a time, and keeping the smallest text.

        Args:
            group: The things of the group, which touch each other.
            colors: The colors, which cover them and all around them.
            top: The next color that isn't used.

        Returns:
            Tuple[str, List[int]]: The smallest text, and the things in the order it writes them.

        Raises:
            RuntimeError: When the group offers nothing to try, which would be a Melder defect.
        """
        best: Optional[Tuple[str, List[int]]] = None
        orders: Dict[str, List[int]] = {}
        done: Set[int] = set()
        first: Optional[int] = None
        kept: List[Dict[int, int]] = []  # the maps that keep the colors of this level
        looked = 0
        for node in self._choices(group, colors)[1]:
            if looked < len(self._maps):  # maps found since the last look
                kept.extend(moves for moves in self._maps[looked:]
                            if all(colors.get(at) == colors.get(to) for at, to in moves.items()))
                looked = len(self._maps)
                self._spare(done, list(done), kept)
            if node in done:
                continue
            done.add(node)
            self._spare(done, [node], kept)
            if first is not None:
                moves = self._mirror(first, node, group, colors, top)
                if moves is not None:  # it would read as the first one did
                    self._maps.append(moves)
                    continue
            first = node if first is None else first
            picked = dict(colors)
            picked[node] = top
            found = self._write(group, picked, self._sharpen(picked, [node], top + 1))
            if best is None or found[0] < best[0]:
                best = found
            if found[0] in orders:  # two tries read the same, so the one maps onto the other
                self._maps.append(dict(zip(orders[found[0]], found[1])))
            orders.setdefault(found[0], found[1])
        if best is None:
            raise RuntimeError(
                "[CODE_WALK] A group of a circle offered nothing to try while a spell_id was worked out; this is a "
                "Melder defect, please report it."
            )
        return best

    @staticmethod
    def _spare(done: Set[int], more: List[int], swaps: List[Dict[int, int]]) -> None:
        """
        Add to the tried things all that the swaps found so far lead to: they would read the same.

        Args:
            done: The things that needn't be tried, grown in place.
            more: The things to start from: a newly tried one, or all of them when a new map was found. Grown.
            swaps: The ways to swap that have been found.

        Returns:
            None.
        """
        for node in more:  # it grows while it's walked
            for swap in swaps:
                other = swap.get(node, node)
                if other not in done:
                    done.add(other)
                    more.append(other)


#region CodeWalk


class CodeWalk(Cleanable):
    """
    What one spell_id reads: each thing once, whatever leads to it, and no deeper in Python's stack for deep data.

    Purpose:
        The work of an id grows with the number of things read, not with the number of ways to reach them
        (GitHub #409), and data of any depth is read (GitHub #411).

    Contract:
        - A thing is what a read function reads: an object met with the class it belongs to. It is read once, and
          every way to it takes its text.
        - The first `INLINE` levels are read by calling; deeper things are read from a list, one after the other.
        - A thing is finished once all in it are. Its text goes into its users; a text longer than `SHORT` is kept
          as parts. When a whole text would be longer than `WHOLE`, each long part counts by its SHA-256.
        - Things that are never finished form circles: their text is `circle:` and the SHA-256 of what each holds
          apart from the circle and of how they hang together (`CircleShape`), wherever the reading started.

    Threading / Concurrency:
        Holds no lock. One instance serves one `text_of` call of the thread that made it.

    Lifecycle / Cleanup:
        Keeps a reference to every thing it was asked about until `cleanup()`, so that no two of them share an id
        while it lasts, and lets all of them go there. The maker cleans it, also when a read raises. `cleanup()` is
        idempotent; `ask`, `wrap` and `text_of` raise through `check_cleaned()` afterwards.

    Registration:
        MELDER KERNEL - guarded. Made and cleaned by `SpellCodeDigest` for one target. Never bound as a spell.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Reads everything behind one spell_id once, and writes circles by their wiring.
    """

    # A finished text up to this length is copied into its users; a longer one stays in parts.
    SHORT: ClassVar[int] = 1000
    # A whole text longer than this counts each of its long parts by the part's SHA-256.
    WHOLE: ClassVar[int] = 1000000
    # How many levels are read by calling, before deeper things wait in a list.
    INLINE: ClassVar[int] = 10

    __slots__ = Cleanable.__slots__ + [
        "_numbers",
        "_kept",
        "_texts",
        "_sizes",
        "_long",
        "_stands_for",
        "_pieces",
        "_waiting",
        "_wanted_by",
        "_unread",
        "_depth",
        "_open",
    ]

    def __init__(self) -> None:
        """
        Start an empty walk.

        Returns:
            None.
        """
        super().__init__()
        self._numbers: Dict[Tuple[int, int], int] = {}
        self._kept: List[Any] = []
        self._texts: List[Optional[str]] = []
        self._sizes: List[int] = []
        self._long: Dict[int, List[Part]] = {}
        self._stands_for: Dict[int, str] = {}
        self._pieces: Dict[int, Reading] = {}
        self._waiting: Dict[int, int] = {}
        self._wanted_by: Dict[int, List[int]] = {}
        self._unread: List[Tuple[int, Any, Optional[type], Callable[[Any, Optional[type], CodeWalk], Reading]]] = []
        self._depth: int = 0
        self._open: int = 0

    def cleanup(self) -> None:
        """
        Let go of everything the walk read; it can't be used afterwards.

        Contract:
            - Idempotent: a second call returns at once.
            - Clears the kept things and the unread ones before deleting its fields.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self._kept.clear()
        self._unread.clear()
        self._pieces.clear()
        del self._numbers
        del self._kept
        del self._texts
        del self._sizes
        del self._long
        del self._stands_for
        del self._pieces
        del self._waiting
        del self._wanted_by
        del self._unread
        del self._depth
        del self._open

    @staticmethod
    def sha_of(text: str) -> str:
        """
        Return the SHA256 hex digest of a text (UTF-8, lone surrogates passed through).

        Args:
            text: The text.

        Returns:
            str: 64 hex characters.
        """
        return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()

    def text_of(self, pieces: List[Part]) -> str:
        """
        Return the text of a target from its parts, once everything behind them is read.

        Args:
            pieces: The target's parts, as `ask` handed them out on this walk.

        Raises:
            RuntimeError: If this walk has been cleaned.
            RecursionError: When the read functions themselves call each other deeper than Python allows.

        Returns:
            str: The target's text; `circle:<sha>` when something in it is held by a circle.
        """
        self.check_cleaned()
        if len(pieces) == 1 and isinstance(pieces[0], str):  # a finished thing: all behind it is finished
            return pieces[0]
        root = self._new_node(None)
        self._close(root, "text", pieces)
        while self._unread:
            number, value, owner, read = self._unread.pop()
            self._close(number, *read(value, owner, self))
            if self._sizes[number]:
                self._settle(number)
        if not self._sizes[root]:
            return self._circle_text()
        text = self._texts[root]
        return text if text is not None else self._written(self._long[root], self._sizes[root])

    def ask(
            self, value: Any, owner: Optional[type], read: Callable[[Any, Optional[type], CodeWalk], Reading]
    ) -> Part:
        """
        Return the part that stands for a thing, reading it now or later when it's new.

        Contract:
            - A thing already asked for, with the same owner, is not read again.

        Args:
            value: The thing.
            owner: The class it belongs to, or None.
            read: How to read it: called with the thing, its owner and this walk.

        Raises:
            RuntimeError: If this walk has been cleaned.

        Returns:
            Part: The thing's text when it is finished and short, else its number.
        """
        if self._cleaned:
            self.check_cleaned()
        key = (id(value), id(owner))
        number = self._numbers.get(key)
        texts = self._texts
        if number is None:
            number = len(texts)
            self._numbers[key] = number
            self._kept.append(value)
            texts.append(None)
            self._sizes.append(0)
            if self._depth >= self.INLINE:
                self._unread.append((number, value, owner, read))
            else:
                self._depth += 1
                before = self._open
                kind, pieces = read(value, owner, self)
                self._depth -= 1
                if self._open != before:
                    self._close(number, kind, pieces)
                elif kind == "digest":  # every part is text: finished without looking through the parts
                    texts[number], self._sizes[number] = self.sha_of("".join(cast(List[str], pieces))), 64
                elif kind == "text" and len(text := "".join(cast(List[str], pieces))) <= self.SHORT:
                    texts[number], self._sizes[number] = text, len(text)
                else:
                    self._close(number, kind, pieces)
        known = texts[number]
        if known is not None:
            return known
        self._open += 1
        return number

    def wrap(self, pieces: List[Part]) -> Part:
        """
        Make one part of several, for a place that takes one, such as a member of a set.

        Args:
            pieces: The parts.

        Raises:
            RuntimeError: If this walk has been cleaned.

        Returns:
            Part: Their text when it is finished and short, else the number of the wrapping.
        """
        if self._cleaned:
            self.check_cleaned()
        number = self._new_node(None)
        self._close(number, "text", pieces)
        return self._part(number)

    def _new_node(self, value: Any) -> int:
        """
        Give a new thing its number, and keep it until the walk ends.

        Args:
            value: The thing; None for a wrapping.

        Returns:
            int: Its number.
        """
        number = len(self._texts)
        self._kept.append(value)
        self._texts.append(None)
        self._sizes.append(0)
        return number

    def _part(self, number: int) -> Part:
        """
        Return a thing's text, or its number while it has none, counting how many numbers were given out.

        Args:
            number: The thing.

        Returns:
            Part: The text or the number.
        """
        text = self._texts[number]
        if text is not None:
            return text
        self._open += 1
        return number

    def _close(self, number: int, kind: str, pieces: List[Part]) -> None:
        """
        Finish a thing whose parts are all finished, or let it wait for them.

        Args:
            number: The thing.
            kind: Its kind.
            pieces: Its parts.

        Returns:
            None.
        """
        sizes = self._sizes
        missing = [piece for piece in pieces if isinstance(piece, int) and not sizes[piece]]
        if not missing:
            self._finish(number, kind, pieces)
            return
        self._pieces[number] = (kind, pieces)
        self._waiting[number] = len(missing)
        for child in missing:
            self._wanted_by.setdefault(child, []).append(number)

    def _settle(self, number: int) -> None:
        """
        Finish every thing that only waited for a finished one, and for those, and so on.

        Args:
            number: The thing just finished.

        Returns:
            None.
        """
        finished = [number]
        while finished:
            for holder in self._wanted_by.pop(finished.pop(), ()):
                self._waiting[holder] -= 1
                if self._waiting[holder] == 0:
                    self._finish(holder, *self._pieces.pop(holder))
                    finished.append(holder)

    def _finish(self, number: int, kind: str, pieces: List[Part]) -> None:
        """
        Write a thing whose parts are all finished.

        Args:
            number: The thing.
            kind: "digest" (the SHA-256 of the parts), "set" (its members sorted by their text) or "text".
            pieces: Its parts; for a set, the opening first and then one part per member.

        Returns:
            None.
        """
        texts, sizes = self._texts, self._sizes
        for position, piece in enumerate(pieces):  # a finished short thing goes in by its text
            if isinstance(piece, int):
                text = texts[piece]
                if text is not None:
                    pieces[position] = text
        if kind == "set":
            members = sorted(pieces[1:], key=self._order_of)
            pieces = pieces[:1]
            for position, member in enumerate(members):
                if position:
                    pieces.append(",")
                pieces.append(member)
            pieces.append("}")
        size = min(sum([len(piece) if isinstance(piece, str) else sizes[piece] for piece in pieces]), self.WHOLE + 1)
        if kind == "digest":
            texts[number], sizes[number] = self.sha_of(self._written(pieces, size)), 64
        elif size <= self.SHORT:
            texts[number], sizes[number] = "".join(cast(List[str], pieces)), size
        else:
            self._long[number], sizes[number] = pieces, size
            self._stands_for[number] = "long:" + self.sha_of(self._written(pieces, self.WHOLE + 1))

    def _order_of(self, piece: Part) -> str:
        """
        Return the text a set's member is sorted by: its whole text.

        Args:
            piece: The member's part.

        Returns:
            str: The text.
        """
        if isinstance(piece, str):
            return piece
        return self._written([piece], self._sizes[piece])

    def _written(self, pieces: List[Part], size: int) -> str:
        """
        Join parts into their whole text; when that is longer than `WHOLE`, long parts count by their SHA-256.

        Args:
            pieces: The parts, all finished.
            size: The length of the whole text, counted no further than one past `WHOLE`.

        Returns:
            str: The text.
        """
        if size > self.WHOLE:
            return "".join(piece if isinstance(piece, str) else self._stands_for[piece] for piece in pieces)
        written: List[str] = []
        unwritten = [iter(pieces)]
        while unwritten:
            for piece in unwritten[-1]:
                if isinstance(piece, str):
                    written.append(piece)
                else:
                    unwritten.append(iter(self._long[piece]))
                    break
            else:
                unwritten.pop()
        return "".join(written)

    def _circle_text(self) -> str:
        """
        Write the things that never got finished: what each holds apart from the circle, and their wiring.

        Returns:
            str: `circle:` and the SHA-256 of it.
        """
        texts, sizes = self._texts, self._sizes
        labels: Dict[int, str] = {}
        children: Dict[int, List[int]] = {}
        sets: Set[int] = set()
        for number, (kind, pieces) in self._pieces.items():
            held: List[int] = []
            own: List[Optional[str]] = []
            for piece in pieces:
                if isinstance(piece, str):
                    own.append(piece)
                elif sizes[piece]:
                    own.append(texts[piece] if texts[piece] is not None else self._stands_for[piece])
                else:
                    own.append(None)
                    held.append(piece)
            if kind == "set":
                sets.add(number)
                own = [own[0], str(len(held)), *sorted(text for text in own[1:] if text is not None)]
            children[number] = held
            labels[number] = self.sha_of(repr((kind, own)))
        ranks = {label: rank for rank, label in enumerate(sorted(set(labels.values())))}
        shape = CircleShape(children, sets, {number: ranks[label] for number, label in labels.items()})
        try:
            wiring = shape.text()
        finally:
            shape.cleanup()
        return "circle:" + self.sha_of("\n".join(sorted(labels.values())) + "\n" + wiring)
