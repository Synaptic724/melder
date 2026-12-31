"""
Component tests - objects that hold themselves, through a Spellbook (GitHub #409, #411, #554).

Two objects that only differ somewhere inside are two spells and each is melded as itself; the same data built again
is the same spell, whatever order its sets come out in; and a change anywhere inside is another id. Each case goes
through `bind`, `conjure`, `meld`, `inspect_spell`, `check_if_bound` or `ensure_bound`.
"""
import random
import threading
from typing import Any, Callable, Dict, Iterator, List, Optional, Set

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


def _reset_world() -> None:
    """Replace the process singletons with a fresh Aether and Nexus."""
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def isolated_worlds() -> Iterator[None]:
    """Give each case a fresh world and leave a fresh one behind."""
    _reset_world()
    yield
    _reset_world()


def _book() -> Spellbook:
    """A Spellbook with one phase worker."""
    configuration = SpellbookConfiguration("default").with_defaults()
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame="default", configuration=configuration)


class Step:
    """One step of a process, which names the next ones."""

    def __init__(self, name: str) -> None:
        """Start with no next step."""
        self.name, self.following, self.near = name, [], set()


def _workflow(retry: int, seed: int = 0) -> Step:
    """Fetch, parse and store in a circle; parse also goes back to itself or to fetch, by `retry`."""
    source = random.Random(seed)
    names = ["fetch", "parse", "store"]
    order = list(range(3))
    source.shuffle(order)
    made = {index: Step(names[index]) for index in order}
    for index in range(3):
        made[index].following.append(made[(index + 1) % 3])
    made[1].following.append(made[retry])
    return made[0]


def _mesh(count: int, extra: int, seed: int = 0) -> Step:
    """Peers in a ring, each knowing its two neighbours, and two of them `extra` places apart knowing each other."""
    source = random.Random(seed)
    order = list(range(count))
    source.shuffle(order)
    made = {index: Step("peer") for index in order}
    links = [(index, (index + 1) % count) for index in range(count)] + [(0, extra)]
    source.shuffle(links)
    for one, two in links:
        made[one].near.add(made[two])
        made[two].near.add(made[one])
    root = Step("mesh")
    root.near = {made[index] for index in order}
    return root


def _chain(length: int, last: int) -> Step:
    """A chain of steps whose last one carries the number in its name."""
    head = Step(f"end {last}")
    for _ in range(length - 1):
        above = Step("step")
        above.following.append(head)
        head = above
    return head


def _pairs() -> List[Any]:
    """Pairs of objects that differ only inside, each made from a seed for the order of its parts."""
    return [
        pytest.param(lambda seed: _workflow(1, seed), lambda seed: _workflow(0, seed),
                     id="a_retry_of_parse_or_of_fetch"),
        pytest.param(lambda seed: _mesh(8, 4, seed), lambda seed: _mesh(8, 3, seed),
                     id="a_mesh_with_another_shortcut"),
        pytest.param(lambda seed: _chain(400, 1), lambda seed: _chain(400, 2), id="chains_that_differ_at_their_end"),
    ]


@pytest.mark.parametrize("one, other", _pairs())
def test_two_objects_that_differ_inside_are_two_spells_and_each_is_melded_as_itself(
        one: Callable[[int], Step], other: Callable[[int], Step]
) -> None:
    """Both bind, and each id gives back the very object."""
    first, second = one(1), other(1)
    book = _book()
    first_id = book.bind(spell=first, existence=Existence.unique, binding_name="one")
    second_id = book.bind(spell=second, existence=Existence.unique, binding_name="other")

    conduit = book.conjure(name="root")

    assert first_id != second_id
    assert conduit.meld(spell_id=first_id) is first
    assert conduit.meld(spell_id=second_id) is second
    assert (book.inspect_spell(first), book.inspect_spell(second)) == (first_id, second_id)


@pytest.mark.parametrize("one, other", _pairs())
def test_the_same_data_built_again_is_refused_and_found(
        one: Callable[[int], Step], other: Callable[[int], Step]
) -> None:
    """Another order of making and linking gives the same id, so it counts as registered."""
    book = _book()
    spell_id = book.bind(spell=one(1), existence=Existence.unique, binding_name="one")

    with pytest.raises(RuntimeError, match="already registered as spell_id " + spell_id):
        book.bind(spell=one(2), existence=Existence.unique, binding_name="again")

    assert book.check_if_bound(one(3))
    assert not book.check_if_bound(other(1))
    assert book.ensure_bound(spell=one(4), existence=Existence.unique, binding_name="one") == (spell_id, False)


def test_a_change_deep_inside_a_bound_object_is_another_id() -> None:
    """An object that changed after its bind is asked for by its new data."""
    flow = _workflow(1)
    book = _book()
    book.bind(spell=flow, existence=Existence.unique)
    assert book.check_if_bound(flow)

    flow.following[0].following[0].name = "save"

    assert not book.check_if_bound(flow)


def test_binds_of_circles_beside_each_other_get_the_ids_of_a_fresh_digest() -> None:
    """Four threads bind circles into one conjured Book at once."""
    book = _book()
    book.bind(spell=_workflow(1), existence=Existence.unique)
    book.conjure(dynamic=True, name="root")
    batches = [[_mesh(8 + 3 * batch + step, 3) for step in range(3)] for batch in range(4)]
    errors: List[BaseException] = []
    answers: Dict[int, str] = {}
    seen: Set[str] = set()

    def bind_all(batch: int) -> None:
        """Bind each mesh of one batch in a window of its own, and keep what it got."""
        for step, made in enumerate(batches[batch]):
            try:
                answers[10 * batch + step] = book.bind(spell=made, existence=Existence.unique,
                                                       binding_name=f"mesh {batch} {step}")
            except BaseException as error:
                errors.append(error)

    threads = [threading.Thread(target=bind_all, args=(batch,)) for batch in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    seen.update(answers.values())

    assert errors == []
    assert len(seen) == len(answers) == 12
    assert all(answers[10 * batch + step] == SpellCodeDigest().spell_id(made)
               for batch, made_ones in enumerate(batches) for step, made in enumerate(made_ones))
