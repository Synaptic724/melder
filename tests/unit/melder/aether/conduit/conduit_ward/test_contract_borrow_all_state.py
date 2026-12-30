"""Unit: what a contract keeps of borrow all (#565), per lender side."""
from types import SimpleNamespace

import pytest

from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.conduit.conduit_ward.contract.contract import Contract
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions


def _contract() -> tuple[Contract, object, object]:
    """A contract between two stand-in wards."""
    ward_a, ward_b = SimpleNamespace(), SimpleNamespace()
    return Contract(ward_a, ward_b), ward_a, ward_b


def test_each_side_has_its_own_borrow_all_state() -> None:
    """What ward b borrows all of from ward a says nothing about the other way round."""
    contract, ward_a, ward_b = _contract()
    contract._get_borrow_all_map(ward_a)[BorrowAllWay.indexes] = Permissions.create

    assert contract._get_borrow_all_map(ward_b) == {}
    contract.cleanup()


def test_a_stranger_has_no_borrow_all_state() -> None:
    """Only the two wards of the contract have one."""
    contract, _, _ = _contract()

    with pytest.raises(ValueError, match="Invalid ward"):
        contract._get_borrow_all_map(SimpleNamespace())
    contract.cleanup()


def test_ending_a_way_that_was_off_takes_nothing() -> None:
    """Nothing is on, so nothing comes out."""
    contract, ward_a, _ = _contract()

    assert contract._end_borrow_all(ward_a, (BorrowAllWay.spell_ids,)) == []
    contract.cleanup()


@pytest.mark.parametrize("way", list(BorrowAllWay))
def test_a_mark_is_recognized_and_holds_no_id(way: BorrowAllWay) -> None:
    """The mark names the way and nothing that a load would translate."""
    assert way.mark == f"borrow_all:{way.value}"
    assert BorrowAllWay.is_mark(way.mark)
    assert not BorrowAllWay.is_mark("cluster:team:x:y")
