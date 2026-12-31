"""
Component: which links are left after a root spell is released, and after a pull that fails (wave 3 of #497; #414).

Until 0.2.8357, both ended every empty link of the borrower, also the ones that they had nothing to do with. A failed
pull also took the link to the lender itself, and what the same root had been lent before.
"""
from typing import Callable, Dict, Iterator

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from tests._linked_roots_support import World, names_of_links, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def roots_with_a_dependency(frame: str) -> Dict[str, Conduit]:
    """
    Make a root whose spell depends on a spell of another root, and a borrower with one empty link.

    Args:
        frame: The frame's name.

    Returns:
        Dict[str, Conduit]: "parts" owns `Part`, "machines" owns `Machine`, which takes a `Part`, "borrower" has no
        link to either of them, and "idle" is linked to the borrower with nothing lent.
    """
    world = World(frame)
    part = world.make("Part")
    parts = world.root("parts", {"spell": part, "existence": "unique", "permissions": "create"})
    machines = world.root("machines")
    pull(machines, parts, "Part")

    def __init__(self: object, part: part) -> None:
        """Take a part by its type."""

    machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                   "frame": frame})
    machines.bind(spell=machine, existence="unique", permissions="create")
    machines.meld("Machine")
    borrower, idle = world.root("borrower"), world.root("idle")
    borrower.link(idle)
    return {"parts": parts, "machines": machines, "borrower": borrower, "idle": idle}


def lent(borrower: Conduit) -> int:
    """
    Count what is lent to a root, over all of its links.

    Args:
        borrower: The root.

    Returns:
        int: The spells in its Book that others own. The contracts have to say the same.
    """
    in_the_book = sum(len(copies) for copies in borrower._spellbook._contracted_spells_by_id.values())
    in_the_contracts = sum(
        len(contract._details_a) + len(contract._details_b) for contract in borrower._conduit_ward._contracts.values()
    )
    assert in_the_book == in_the_contracts
    return in_the_book


@pytest.fixture()
def refuse_part(monkeypatch: pytest.MonkeyPatch) -> Callable[[Dict[str, Conduit]], None]:
    """Return a switch after which no Book takes a `Part` any more, so that a pull fails at its dependency."""
    add: Callable[[Spellbook, Spell, str], None] = Spellbook._add_contracted_spell

    def switch(roots: Dict[str, Conduit]) -> None:
        """Refuse the `Part` of these roots from now on."""
        part_id = spell_id_of(roots["parts"], "Part")

        def add_all_but_part(book: Spellbook, spell: Spell, conduit_id: str) -> None:
            """Stand in for a Book that refuses the dependency."""
            if spell.spell_id == part_id:
                raise RuntimeError("no parts today")
            add(book, spell, conduit_id)

        monkeypatch.setattr(Spellbook, "_add_contracted_spell", add_all_but_part)

    return switch


def test_the_release_of_a_root_leaves_an_empty_link_that_it_took_nothing_from() -> None:
    """The link a pull made ends once emptied; the ones made with `link()` stay, the idle one too (#598)."""
    roots = roots_with_a_dependency("release")
    borrower = roots["borrower"]
    pull(borrower, roots["machines"], "Machine", link_dependencies=True)
    assert names_of_links(borrower) == ["idle", "machines", "parts"]

    with borrower.transaction("link", conduits=list(roots.values())):
        borrower.remove_root_from_contracts(root_spell_id=spell_id_of(roots["machines"], "Machine"))

    assert (names_of_links(borrower), lent(borrower)) == (["idle", "machines"], 0)


def test_the_release_of_an_unknown_root_ends_no_link() -> None:
    """It takes nothing away, so nothing changes."""
    roots = roots_with_a_dependency("release-unknown")
    borrower = roots["borrower"]
    borrower.link(roots["machines"])

    with borrower.transaction("link", conduits=list(roots.values())):
        report = borrower.remove_root_from_contracts(root_spell_id="unknown")

    assert report == {"success": [], "failed": {}}
    assert names_of_links(borrower) == ["idle", "machines"]


def test_a_released_root_leaves_no_trace_of_its_lender_in_the_devops_registry() -> None:
    """Otherwise, every change of that lender would still ask for the borrower."""
    roots = roots_with_a_dependency("release-registry")
    borrower = roots["borrower"]
    pull(borrower, roots["machines"], "Machine", link_dependencies=True)
    registry = borrower._aetheric_frame.devops_information_registry
    assert roots["machines"].id in registry._borrower_to_providers[borrower.id]

    with borrower.transaction("link", conduits=list(roots.values())):
        borrower.remove_root_from_contracts(root_spell_id=spell_id_of(roots["machines"], "Machine"))

    assert registry._borrower_to_providers.get(borrower.id) is None


def test_a_failed_pull_leaves_the_links_from_before_and_ends_the_one_it_made(
        refuse_part: Callable[[Dict[str, Conduit]], None],
) -> None:
    """The link to the lender and the idle one stay. The one to the dependency's owner was made by the pull."""
    roots = roots_with_a_dependency("failed")
    borrower = roots["borrower"]
    borrower.link(roots["machines"])
    refuse_part(roots)

    with pytest.raises(RuntimeError, match="no parts today"):
        pull(borrower, roots["machines"], "Machine", link_dependencies=True)

    assert (names_of_links(borrower), lent(borrower)) == (["idle", "machines"], 0)
    registry = borrower._aetheric_frame.devops_information_registry
    assert registry._borrower_to_providers.get(borrower.id) is None


def test_after_a_failed_pull_the_same_pull_works_once_the_reason_is_gone(
        refuse_part: Callable[[Dict[str, Conduit]], None], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nothing is left over that would be in its way."""
    roots = roots_with_a_dependency("once-more")
    borrower = roots["borrower"]
    borrower.link(roots["machines"])
    refuse_part(roots)
    with pytest.raises(RuntimeError, match="no parts today"):
        pull(borrower, roots["machines"], "Machine", link_dependencies=True)
    monkeypatch.undo()

    pull(borrower, roots["machines"], "Machine", link_dependencies=True)

    assert (names_of_links(borrower), lent(borrower)) == (["idle", "machines", "parts"], 2)


def test_a_failed_pull_leaves_what_the_same_root_was_lent_before(
        refuse_part: Callable[[Dict[str, Conduit]], None],
) -> None:
    """The borrower has the machine already, without its parts, and only asks for them now."""
    roots = roots_with_a_dependency("lent-before")
    borrower = roots["borrower"]
    pull(borrower, roots["machines"], "Machine", link_dependencies=False)
    refuse_part(roots)

    with pytest.raises(RuntimeError, match="no parts today"):
        pull(borrower, roots["machines"], "Machine", link_dependencies=True)

    assert (names_of_links(borrower), lent(borrower)) == (["idle", "machines"], 1)
    registry = borrower._aetheric_frame.devops_information_registry
    assert registry._borrower_to_providers[borrower.id] == {roots["machines"].id}


def test_a_pull_that_finds_its_dependency_lent_with_another_permission_changes_nothing() -> None:
    """Case 16 of the ConduitWard draft: the call is refused, and nothing has changed."""
    roots = roots_with_a_dependency("permission")
    borrower = roots["borrower"]
    pull(borrower, roots["parts"], "Part", permissions="read")
    borrower.link(roots["machines"])

    with pytest.raises(RuntimeError, match="different permissions"):
        pull(borrower, roots["machines"], "Machine", link_dependencies=True)

    assert (names_of_links(borrower), lent(borrower)) == (["idle", "machines", "parts"], 1)
