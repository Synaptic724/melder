"""
Integration: a load keeps what a lender blocks and whitelists (#569, row 5).

The rules are saved with the world. A load applies a whitelist before the links, so that a `block_all` lender links
again, and a block after the loans, so that what was held back is held back again and comes back with the unblock.
Every load case runs through both load drivers.
"""
import json
from typing import Dict, Iterator, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests.integration.melder.crystallizer.test_restore_leaves_out_refused_links_integration import (
    _dynamic_book,
)
from tests.integration.melder.crystallizer.test_restore_link_policies_integration import (
    _activate,
    _checkpointed,
    _reboot,
    parallel,
)
from tests.integration.melder.crystallizer.test_graft_merge_keeps_the_target_binding_integration import (
    EnglishGreeter,
    EnglishGreeterNext,
    Greeter,
    _activate_crystallizer,
    _book,
    cache_root,
)


class Lent:
    """A spell that the lender shares."""


class Opened:
    """A spell that a `block_all` lender whitelists."""


class Closed:
    """A spell that a `block_all` lender keeps."""


class Borrowers:
    """A spell of the borrower's own."""


class Cog:
    """A spell that a borrower's pull brings from the conduit that owns it."""


class Gear:
    """A spell that takes a `Cog`."""

    def __init__(self, cog: Cog) -> None:
        """Keep the cog, which is somebody else's to end."""
        self.cog = cog


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Isolate the restore test behind fresh runtime singletons."""
    def reset() -> None:
        """Replace all shared roots with an empty runtime."""
        Aether._reset_singleton_for_tests()
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Crystallizer._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether

    reset()
    yield
    reset()


def _loaded(checkpoint: str, parallel: bool) -> Tuple[Dict[str, object], Conduit, Conduit]:
    """Load the checkpoint as a new process would, with this load driver, and find the two conduits."""
    rebooted = _reboot(parallel)
    rebooted.reload_cached_checkpoint(checkpoint)
    report = rebooted.load_checkpoint(checkpoint)
    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    return report, cloud.get_conduit("alpha"), cloud.get_conduit("beta")


def _spell_id(conduit: Conduit, spell: type) -> str:
    """The id of this class's active version in the conduit."""
    return next(
        spell_id for spell_id, found in conduit._spellbook._spells_by_id.items() if found.spell is spell
    )


@pytest.mark.parametrize("how", ["hand", "index", "all_indexes"])
@pytest.mark.parametrize("whole_index", [False, True])
def test_a_load_keeps_a_block_and_what_it_holds_back(how: str, whole_index: bool, parallel: bool) -> None:
    """The loaded borrower is refused, and the unblock gives the loan back with no new borrow."""
    recorder = _activate(parallel)
    owner_book, borrower_book = _dynamic_book(), _dynamic_book()
    lent = owner_book.bind(spell=Lent, existence=Existence.unique, permissions="create")
    alpha = owner_book.conjure(dynamic=True, name="alpha")
    borrower_book.bind(spell=Borrowers, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    alpha.link(beta)
    if how == "hand":
        beta.add_spell_to_contract(spell_id=lent, conduit=alpha)
    elif how == "index":
        beta.add_index_to_contract(index=alpha.get_spell_by_spell_id(lent).spell_index, conduit=alpha)
    else:
        beta.borrow_all_indexes(conduit=alpha)
    if whole_index:
        alpha.block_spell_index(spell_id=lent)
    else:
        alpha.block_spells(spell_ids=[lent])

    _, alpha, beta = _loaded(_checkpointed(recorder), parallel)

    with pytest.raises(KeyError, match="blocks"):
        beta.meld("Lent")
    assert alpha.meld("Lent") is not None
    if whole_index:
        assert alpha.unblock_spell_index(spell_id=_spell_id(alpha, Lent)) is True
    else:
        assert alpha.unblock_spells(spell_ids=[_spell_id(alpha, Lent)]) is True
    assert beta.meld("Lent") is not None


@pytest.mark.parametrize("whole_index", [False, True])
def test_a_load_opens_a_whitelist_before_the_links(whole_index: bool, parallel: bool) -> None:
    """A `block_all` lender links again and lends what it whitelisted, and only that."""
    recorder = _activate(parallel)
    owner_book, borrower_book = _dynamic_book(), _dynamic_book()
    opened = owner_book.bind(spell=Opened, existence=Existence.unique, permissions="create")
    closed = owner_book.bind(spell=Closed, existence=Existence.unique, permissions="create")
    alpha = owner_book.conjure(dynamic=True, name="alpha")
    alpha.set_new_policy(Policies.block_all)
    if whole_index:
        alpha.whitelist_spell_index(spell_id=opened)
    else:
        alpha.whitelist_spells(spell_ids=[opened])
    borrower_book.bind(spell=Borrowers, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    alpha.link(beta)
    beta.add_spell_to_contract(spell_id=opened, conduit=alpha)

    report, alpha, beta = _loaded(_checkpointed(recorder), parallel)

    assert "link_refused" not in str(report) and "loan_blocked_left_out" not in str(report)
    assert beta.meld("Opened") is not None
    with pytest.raises(RuntimeError, match="block_all"):
        beta.add_spell_to_contract(spell_id=_spell_id(alpha, Closed), conduit=alpha)
    assert closed is not None


def test_a_load_keeps_a_pulled_dependency_blocked(parallel: bool) -> None:
    """A loan that a pull brought (#579) and its owner then blocked loads held back, until the unblock."""
    recorder = _activate(parallel)
    parts_book, maker_book, borrower_book = _dynamic_book(), _dynamic_book(), _dynamic_book()
    cog = parts_book.bind(spell=Cog, existence=Existence.unique, permissions="create")
    alpha = parts_book.conjure(dynamic=True, name="alpha")
    maker = maker_book.conjure(dynamic=True, name="maker")
    maker.link(alpha)
    maker.add_spell_to_contract(spell_id=cog, conduit=alpha)
    gear = maker.bind(spell=Gear, existence=Existence.unique, permissions="create")
    borrower_book.bind(spell=Borrowers, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    beta.link(maker)
    # The pull links the borrower to the owner of the cog and borrows it over that link.
    beta.add_spell_to_contract(spell_id=gear, conduit=maker, link_dependencies=True)
    assert beta.meld("Cog") is not None
    alpha.block_spells(spell_ids=[cog])

    _, alpha, beta = _loaded(_checkpointed(recorder), parallel)

    with pytest.raises(KeyError, match="blocks"):
        beta.meld("Cog")
    assert alpha.unblock_spells(spell_ids=[_spell_id(alpha, Cog)]) is True
    assert beta.meld("Cog") is not None


@pytest.mark.parametrize("whole_index", [False, True])
def test_a_graft_carries_what_the_owner_blocked(whole_index: bool) -> None:
    """A version grafted into a running world stays blocked there, so no borrower of the host gets it."""
    crystallizer = _activate_crystallizer()
    source = _book("graft-blocks-source")
    first = source.bind(spell=EnglishGreeter, spellframe=Greeter, binding_name="english",
                        existence=Existence.unique, permissions="create")
    root = source.conjure(dynamic=True, name="graft-blocks-source")
    index = source.find_spell_by_spell_id(first).spell_index
    second = root.bind_inactive(spell=EnglishGreeterNext, spell_index=index, spellframe=Greeter,
                                binding_name="english", existence=Existence.unique, permissions="create")
    if whole_index:
        root.block_spell_index(spell_id=first)
    else:
        root.block_spells(spell_ids=[first, second])
    record = json.loads(json.dumps(crystallizer.capture_index_graft(index.id)))
    root.cleanup()
    source.cleanup()
    host = _book("graft-blocks-host")
    lender = host.conjure(dynamic=True, name="graft-blocks-host")
    borrower_book = _book("graft-blocks-host")
    borrower = borrower_book.conjure(dynamic=True, name="graft-blocks-borrower")
    lender.link(borrower)
    borrower.borrow_all_spell_ids(conduit=lender)

    report = crystallizer.graft_index(record, host)

    assert report["status"] == "complete"
    assert (borrower.get_all_spells_in_contracts(validate=False) or {}).get(lender.id, []) == []
    with pytest.raises(KeyError):
        borrower.meld(spellframe=Greeter, binding_name="english")
    bound = list(host._spells_by_id)
    with pytest.raises(RuntimeError, match="unblock"):
        if whole_index:
            lender.whitelist_spell_index(spell_id=bound[0])
        else:
            lender.whitelist_spells(spell_ids=bound)
