"""
Integration tests: a saved world that holds what the link policies now refuse still loads (GitHub #422).

A load is all-or-nothing, so a refused link, loan or cluster join would tear the whole world down. Contract:
    - A link with a `block_all` conduit, and what was lent over it, is left out and named in the load report.
    - A `block_all` conduit doesn't rejoin its cluster, and the report names it.
    - A loan that was asked as `block` is left out and named.
    - With `disable_contract_mutation` on, a saved loan still loads: the loader isn't the program.

Older versions could save such a world, because `block_all` let links through and a borrow could ask for `block`.
The test makes one by writing those values into a saved checkpoint.
"""
import gzip
import json
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Tuple, cast

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

Payloads = Dict[str, Dict[str, Dict[str, object]]]


class LeftOutShared:
    """The spell that the lender owns, one object for its cluster."""


class LeftOutLent:
    """The spell that the lender owns, lent by hand."""


class LeftOutOwn:
    """The borrower's own spell: one class is one spell, so it isn't the lender's."""


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Give each test fresh runtime singletons, and leave fresh ones behind."""

    def reset() -> None:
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


@pytest.fixture()
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Route the crystallizer cache into a folder of its own."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    return root


def _recorder() -> Crystallizer:
    """Switch the crystallizer on with its defaults."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _plain_book() -> Spellbook:
    """Return a book on the default frame with its configuration finished, and no frame settings yet."""
    configuration = SpellbookConfiguration()
    configuration.with_defaults()
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(configuration=configuration)


def _dynamic_book() -> Spellbook:
    """Return a book on the default frame in dynamic mode."""
    configuration = SpellbookConfiguration()
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(configuration=configuration)


def _books(switched: bool) -> Tuple[Spellbook, Spellbook]:
    """
    Return the books of the lender and the borrower.

    Args:
        switched: Whether the frame refuses contract mutation. Its settings are then made by the first book.

    Returns:
        Tuple[Spellbook, Spellbook]: The lender's book and the borrower's.
    """
    if not switched:
        return _dynamic_book(), _dynamic_book()
    first = _plain_book()
    first.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, disable_contract_mutation=True,
    )
    return first, _plain_book()


def _roots(
        shared: type = LeftOutLent, existence: str = "unique", switched: bool = False,
) -> Tuple[Conduit, Conduit, str]:
    """Conjure "alpha", which owns one spell, and "beta", linked to it."""
    owner_book, borrower_book = _books(switched)
    spell_id = owner_book.bind(spell=shared, existence=Existence(existence), permissions="create")
    owner = owner_book.conjure(dynamic=True, name="alpha")
    borrower_book.bind(spell=LeftOutOwn, existence=Existence.unique, permissions="create")
    borrower = borrower_book.conjure(dynamic=True, name="beta")
    assert owner.link(borrower)
    return owner, borrower, spell_id


def _save(cache_root: Path, change: Callable[[Payloads], None]) -> str:
    """Seal the world, then write into the saved checkpoint what `change` puts there."""
    crystallizer = Crystallizer()
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)
    path = next(cache_root.rglob(f"{checkpoint_id}.json.gz"))
    item = json.loads(gzip.decompress(path.read_bytes()))
    change(cast(Payloads, item["captured_payloads"]))
    path.write_bytes(gzip.compress(json.dumps(item).encode("utf-8")))
    return checkpoint_id


def _load(checkpoint_id: str) -> Dict[str, object]:
    """Start afresh, as a new process would, and load the checkpoint."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    rebooted = _recorder()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    return rebooted.load_checkpoint(checkpoint_id)


def _block_all(name: str) -> Callable[[Payloads], None]:
    """Change the saved policy of one root to `block_all`."""

    def change(payloads: Payloads) -> None:
        records = [record for record in payloads["conduit"].values() if record.get("conduit_name") == name]
        assert records, name
        for record in records:
            record["policy_name"] = "block_all"

    return change


def _reasons(report: Dict[str, object]) -> List[str]:
    """Name the reasons of the report's shortfalls."""
    return [row["reason"] for row in cast(List[Dict[str, str]], report["shortfalls"])]


def _built(report: Dict[str, object], kind: str) -> int:
    """Count what the report says it built of one kind."""
    return cast(Dict[str, int], report["built_counts"]).get(kind, 0)


def test_a_saved_link_of_a_block_all_conduit_is_left_out_and_named(cache_root: Path) -> None:
    """The world loads, the link and what was lent over it are left out, and the report names them."""
    _recorder()
    owner, borrower, spell_id = _roots()
    with borrower.transaction("link", conduits=[owner, borrower]):
        borrower.add_spell_to_contract(spell_id=spell_id, conduit=owner, permissions="create")

    report = _load(_save(cache_root, _block_all("beta")))

    assert report["status"] == "complete"
    assert _built(report, "link") == 0
    assert _built(report, "contract_detail") == 0
    assert any(reason.startswith("link_left_out_block_all") for reason in _reasons(report))
    assert any(reason.startswith("contract_left_out_block_all") for reason in _reasons(report))


def test_a_saved_loan_asked_as_block_is_left_out_and_named(cache_root: Path) -> None:
    """The link loads, the loan doesn't, and the report says which spell it was."""
    _recorder()
    owner, borrower, spell_id = _roots()
    with borrower.transaction("link", conduits=[owner, borrower]):
        borrower.add_spell_to_contract(spell_id=spell_id, conduit=owner, permissions="create")

    def asked_as_block(payloads: Payloads) -> None:
        details = [
            detail
            for record in payloads["contract"].values()
            for key in ("details_a", "details_b")
            for detail in cast(List[Dict[str, object]], record.get(key, []))
        ]
        assert details
        for detail in details:
            detail["permissions"] = "block"

    report = _load(_save(cache_root, asked_as_block))

    assert report["status"] == "complete"
    assert _built(report, "link") == 1
    assert _built(report, "contract_detail") == 0
    assert f"loan_asked_as_block_left_out: {spell_id}" in _reasons(report)


def test_a_saved_cluster_member_with_block_all_is_left_out_and_named(cache_root: Path) -> None:
    """The cluster loads with the other member, and the report names the one that's left out."""
    _recorder()
    owner, borrower, _spell_id = _roots(LeftOutShared, "unique_per_conduit_cluster")
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(owner, "team")
    cloud.add_conduit_to_cluster(borrower, "team")

    report = _load(_save(cache_root, _block_all("beta")))

    assert report["status"] == "complete"
    assert _built(report, "cluster_member") == 1
    assert any(reason.startswith("member_left_out_block_all") for reason in _reasons(report))


def test_a_saved_loan_loads_with_the_contract_switch_on(cache_root: Path) -> None:
    """A cluster lends under the switch, and loading what it lent isn't refused."""
    _recorder()
    owner, borrower, spell_id = _roots(LeftOutShared, "unique_per_conduit_cluster", switched=True)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(owner, "team")
    cloud.add_conduit_to_cluster(borrower, "team")
    assert borrower.get_spell_in_contracts(spell_id) is not None

    report = _load(_save(cache_root, lambda payloads: None))

    assert report["status"] == "complete"
    restored = Aether().get_conduit_cloud("default").get_conduit_by_name("beta")
    assert restored.get_spell_in_contracts(spell_id) is not None
