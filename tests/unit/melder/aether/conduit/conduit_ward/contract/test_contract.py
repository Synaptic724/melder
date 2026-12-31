import pytest
from unittest.mock import MagicMock, patch
from threading import RLock
from types import SimpleNamespace

from melder.aether.conduit.conduit_ward.contract.contract import Contract
from melder.aether.conduit.conduit_ward.contract.details import Detail
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.contract.contract_types.contract_types import ContractTypes
from melder.aether.conduit.conduit_ward.contract.detail_reason import DetailReason
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex

# Fixtures
@pytest.fixture
def mock_conduit_ward_a():
    """
    Purpose:
        Provide a mock ConduitWard representing ward A.
    Contract:
        Returns a MagicMock with ward and conduit identifiers populated.
    Returns:
        MagicMock: Ward A mock instance.
    """
    ward = MagicMock()
    ward._id = "ward_a_id"
    ward._conduit = MagicMock()
    ward._conduit._id = "conduit_a_id"
    ward._conduit_ward = ward # Self-reference for _get_peer
    return ward

@pytest.fixture
def mock_conduit_ward_b():
    """
    Purpose:
        Provide a mock ConduitWard representing ward B.
    Contract:
        Returns a MagicMock with ward and conduit identifiers populated.
    Returns:
        MagicMock: Ward B mock instance.
    """
    ward = MagicMock()
    ward._id = "ward_b_id"
    ward._conduit = MagicMock()
    ward._conduit._id = "conduit_b_id"
    ward._conduit_ward = ward # Self-reference for _get_peer
    return ward

@pytest.fixture
def mock_spell_index():
    """
    Purpose:
        Provide a mock SpellIndex for contract detail tests.
    Contract:
        Returns a MagicMock with a version map populated.
    Returns:
        MagicMock: SpellIndex mock instance.
    """
    mock = MagicMock(spec=SpellIndex)
    mock._spells_in_index = {"sha123": "version_data"}
    return mock

@pytest.fixture
def sample_detail_a(mock_spell_index):
    """
    Purpose:
        Provide a sample Detail for ward A.
    Contract:
        Returns a MagicMock Detail with a spell_id and cleanup hook.
    Args:
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        MagicMock: Detail mock for ward A.
    """
    detail = MagicMock(spec=Detail)
    detail.spell_id = "spell_a_id"
    detail.cleanup = MagicMock()
    return detail

@pytest.fixture
def sample_detail_b(mock_spell_index):
    """
    Purpose:
        Provide a sample Detail for ward B.
    Contract:
        Returns a MagicMock Detail with a spell_id and cleanup hook.
    Args:
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        MagicMock: Detail mock for ward B.
    """
    detail = MagicMock(spec=Detail)
    detail.spell_id = "spell_b_id"
    detail.cleanup = MagicMock()
    return detail

@pytest.fixture
def contract(mock_conduit_ward_a, mock_conduit_ward_b):
    """
    Purpose:
        Construct a Contract instance for tests.
    Contract:
        Returns a Contract bound to the ward A/B fixtures.
    Args:
        mock_conduit_ward_a: Ward A mock fixture.
        mock_conduit_ward_b: Ward B mock fixture.
    Returns:
        Contract: Contract under test.
    """
    return Contract(mock_conduit_ward_a, mock_conduit_ward_b)

# ----------------------------------------------------------------------
# Initialization Tests
# ----------------------------------------------------------------------

def test_contract_init_success(mock_conduit_ward_a, mock_conduit_ward_b):
    """
    Purpose:
        Verify Contract initializes core fields.
    Contract:
        Stores ward references, empty detail maps, a lock, and a non-null id.
    Args:
        mock_conduit_ward_a: Ward A mock fixture.
        mock_conduit_ward_b: Ward B mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If initialization fields are incorrect.
    """
    c = Contract(mock_conduit_ward_a, mock_conduit_ward_b)
    assert c._ward_a == mock_conduit_ward_a
    assert c._ward_b == mock_conduit_ward_b
    assert c._details_a == {}
    assert c._details_b == {}
    assert isinstance(c._lock, type(RLock()))
    assert not c._cleaned
    assert c._id is not None

# ----------------------------------------------------------------------
# Cleanup Tests
# ----------------------------------------------------------------------

def test_contract_cleanup_success(contract, sample_detail_a, sample_detail_b):
    """
    Purpose:
        Ensure cleanup nulls references and cleans details.
    Contract:
        cleanup clears wards, detail maps, and invokes detail cleanup.
    Args:
        contract: Contract fixture under test.
        sample_detail_a: Detail fixture for ward A.
        sample_detail_b: Detail fixture for ward B.
    Returns:
        None.
    Raises:
        AssertionError: If cleanup does not clear or clean expected fields.
    """
    contract._details_a["spell_a_id"] = sample_detail_a
    contract._details_b["spell_b_id"] = sample_detail_b
    
    contract.cleanup()
    
    assert contract._cleaned
    assert not hasattr(contract, "_ward_a")
    assert not hasattr(contract, "_ward_b")
    assert not hasattr(contract, "_details_a")
    assert not hasattr(contract, "_details_b")
    assert sample_detail_a.cleanup.called
    assert sample_detail_b.cleanup.called

def test_contract_cleanup_idempotent(contract):
    """
    Purpose:
        Verify cleanup can be called multiple times safely.
    Contract:
        Repeated cleanup calls preserve cleaned state and do not raise.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If cleanup is not idempotent.
    """
    contract.cleanup()
    assert contract._cleaned
    contract.cleanup() # Second call should not raise or change state further
    assert contract._cleaned

def test_contract_cleanup_noops_when_marked_cleaned_inside_lock(contract):
    """
    Purpose:
        Verify cleanup re-checks cleaned state after entering the lock.
    Contract:
        If cleaned flips to True inside the lock, cleanup returns before mutating fields.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If cleanup continues after the second cleaned check.
    """
    class LockThatMarksCleaned:
        """Context manager that flips the contract to cleaned once the lock is entered."""

        def __init__(self, target_contract):
            self._target_contract = target_contract

        def __enter__(self):
            self._target_contract._cleaned = True
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

    contract._lock = LockThatMarksCleaned(contract)

    original_ward_a = contract._ward_a
    original_ward_b = contract._ward_b
    original_details_a = contract._details_a
    original_details_b = contract._details_b

    with patch.object(Contract, "_clean_up") as mock_clean_up:
        contract.cleanup()

    mock_clean_up.assert_not_called()
    assert contract._cleaned is True
    assert contract._ward_a is original_ward_a
    assert contract._ward_b is original_ward_b
    assert contract._details_a is original_details_a
    assert contract._details_b is original_details_b

# ----------------------------------------------------------------------
# _clean_up Tests
# ----------------------------------------------------------------------

def test_clean_up_clears_maps_and_cleans_details(contract, sample_detail_a, sample_detail_b):
    """
    Purpose:
        Verify _clean_up clears detail maps and cleans entries.
    Contract:
        _clean_up calls detail cleanup, empties maps, and keeps wards intact.
    Args:
        contract: Contract fixture under test.
        sample_detail_a: Detail fixture for ward A.
        sample_detail_b: Detail fixture for ward B.
    Returns:
        None.
    Raises:
        AssertionError: If cleanup does not clear or preserve expected state.
    """
    contract._details_a["spell_a_id"] = sample_detail_a
    contract._details_b["spell_b_id"] = sample_detail_b

    contract._clean_up()

    assert contract._details_a == {}
    assert contract._details_b == {}
    assert sample_detail_a.cleanup.called
    assert sample_detail_b.cleanup.called
    assert contract._ward_a is not None
    assert contract._ward_b is not None
    assert contract._cleaned is False

# ----------------------------------------------------------------------
# Context Manager Tests
# ----------------------------------------------------------------------

def test_contract_context_manager_acquires_and_releases_lock(contract):
    """
    Purpose:
        Verify contract context manager acquires and releases the lock.
    Contract:
        __enter__ acquires the lock and __exit__ releases it.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If the lock is not acquired or released.
    """
    lock = MagicMock()
    contract._lock = lock

    with contract as entered:
        assert entered is contract

    lock.acquire.assert_called_once_with()
    lock.release.assert_called_once_with()

# ----------------------------------------------------------------------
# _get_peer Tests
# ----------------------------------------------------------------------

def test_get_peer_returns_correct_ward(contract, mock_conduit_ward_a, mock_conduit_ward_b):
    """
    Purpose:
        Verify _get_peer returns the opposite ward participant.
    Contract:
        Passing ward A returns ward B and vice versa.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_conduit_ward_b: Ward B mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the peer lookup is incorrect.
    """
    assert contract._get_peer(mock_conduit_ward_a) == mock_conduit_ward_b
    assert contract._get_peer(mock_conduit_ward_b) == mock_conduit_ward_a

def test_get_peer_raises_for_invalid_ward(contract):
    """
    Purpose:
        Ensure _get_peer rejects wards outside the contract.
    Contract:
        _get_peer raises ValueError for unknown wards.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If the expected ValueError is not raised.
    """
    invalid_ward = MagicMock()
    with pytest.raises(ValueError, match="Ward is not a member of this contract."):
        contract._get_peer(invalid_ward)

# ----------------------------------------------------------------------
# _get_opposite_conduit Tests
# ----------------------------------------------------------------------

def test_get_opposite_conduit_found(contract, mock_conduit_ward_a, mock_conduit_ward_b):
    """
    Purpose:
        Verify _get_opposite_conduit resolves the peer conduit.
    Contract:
        Known conduit ids map to the opposite ward's conduit.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_conduit_ward_b: Ward B mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If conduit lookup returns the wrong peer.
    """
    assert contract._get_opposite_conduit(contract, "conduit_a_id") == mock_conduit_ward_b._conduit
    assert contract._get_opposite_conduit(contract, "conduit_b_id") == mock_conduit_ward_a._conduit

def test_get_opposite_conduit_not_found(contract):
    """
    Purpose:
        Ensure _get_opposite_conduit returns None for unknown ids.
    Contract:
        Unknown conduit ids yield a None result.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If a conduit is returned for an unknown id.
    """
    assert contract._get_opposite_conduit(contract, "non_existent_id") is None

# ----------------------------------------------------------------------
# _get_detail_map Tests
# ----------------------------------------------------------------------

def test_get_detail_map_returns_correct_map(contract, mock_conduit_ward_a, mock_conduit_ward_b):
    """
    Purpose:
        Verify _get_detail_map returns the map for each ward.
    Contract:
        Ward A maps to _details_a and ward B maps to _details_b.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_conduit_ward_b: Ward B mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the returned map is incorrect.
    """
    assert contract._get_detail_map(mock_conduit_ward_a) is contract._details_a
    assert contract._get_detail_map(mock_conduit_ward_b) is contract._details_b

def test_get_detail_map_raises_for_invalid_ward(contract):
    """
    Purpose:
        Ensure _get_detail_map rejects wards outside the contract.
    Contract:
        _get_detail_map raises ValueError for invalid wards.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If the expected ValueError is not raised.
    """
    invalid_ward = MagicMock()
    with pytest.raises(ValueError, match="Invalid ward for contract access."):
        contract._get_detail_map(invalid_ward)

# ----------------------------------------------------------------------
# _add Tests
# ----------------------------------------------------------------------

def test_add_new_detail(contract, mock_conduit_ward_a, sample_detail_a):
    """
    Purpose:
        Verify adding a new detail inserts it into the ward map.
    Contract:
        _add returns True and stores the detail under its spell_id.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        sample_detail_a: Detail fixture for ward A.
    Returns:
        None.
    Raises:
        AssertionError: If the detail is not added correctly.
    """
    assert contract._add(mock_conduit_ward_a, sample_detail_a) is True
    assert contract._details_a["spell_a_id"] == sample_detail_a
    assert len(contract._details_a) == 1

def test_add_existing_detail_same_permissions_merges_sources(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Ensure adding a duplicate detail with same permissions merges sources.
    Contract:
        _add returns False and unions sources in the existing detail.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If sources are not merged correctly.
    """
    detail1 = Detail(
        spell_index=mock_spell_index,
        spell_id="shared_spell",
        permissions=Permissions.read,
        contract_type=ContractTypes.received,
        sources={"root_x"}
    )
    detail2 = Detail(
        spell_index=mock_spell_index,
        spell_id="shared_spell",
        permissions=Permissions.read,
        contract_type=ContractTypes.received,
        sources={"root_y"}
    )
    
    contract._add(mock_conduit_ward_a, detail1)
    assert contract._add(mock_conduit_ward_a, detail2) is False # Should return False for merge
    assert "shared_spell" in contract._details_a
    assert contract._details_a["shared_spell"].sources == {"root_x", "root_y"}

def test_add_existing_detail_different_permissions_raises(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Ensure permission mismatches raise when adding duplicate details.
    Contract:
        _add raises RuntimeError when permissions differ for the same spell_id.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If RuntimeError is not raised on mismatch.
    """
    detail1 = Detail(
        spell_index=mock_spell_index,
        spell_id="shared_spell",
        permissions=Permissions.read,
        contract_type=ContractTypes.received,
        sources={"root_x"}
    )
    detail2 = Detail(
        spell_index=mock_spell_index,
        spell_id="shared_spell",
        permissions=Permissions.create, # Different permission
        contract_type=ContractTypes.received,
        sources={"root_y"}
    )
    
    contract._add(mock_conduit_ward_a, detail1)
    with pytest.raises(RuntimeError, match="different permissions"):
        contract._add(mock_conduit_ward_a, detail2)

# ----------------------------------------------------------------------
# _remove Tests
# ----------------------------------------------------------------------

def test_remove_existing_detail(contract, mock_conduit_ward_a, sample_detail_a):
    """
    Purpose:
        Verify _remove deletes an existing detail entry.
    Contract:
        After removal, the spell_id no longer exists in the map.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        sample_detail_a: Detail fixture for ward A.
    Returns:
        None.
    Raises:
        AssertionError: If the detail is not removed.
    """
    contract._details_a["spell_a_id"] = sample_detail_a
    contract._remove(mock_conduit_ward_a, "spell_a_id")
    assert "spell_a_id" not in contract._details_a
    assert len(contract._details_a) == 0

def test_remove_non_existent_detail(contract, mock_conduit_ward_a):
    """
    Purpose:
        Ensure _remove is a no-op for missing details.
    Contract:
        Removing a missing spell_id leaves the map unchanged.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the map is modified unexpectedly.
    """
    contract._remove(mock_conduit_ward_a, "non_existent_spell")
    assert len(contract._details_a) == 0 # No change

# ----------------------------------------------------------------------
# _remove_source Tests
# ----------------------------------------------------------------------

def test_remove_source_from_detail_not_last(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Verify removing a non-last source keeps the detail.
    Contract:
        _remove_source returns False, removes only the specified source.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If sources or detail state are incorrect.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id",
        permissions=Permissions.read,
        contract_type=ContractTypes.received,
        sources={"root_1", "root_2"}
    )
    contract._details_a["spell_id"] = detail
    
    assert contract._remove_source(mock_conduit_ward_a, "spell_id", "root_1") is False
    assert "root_1" not in detail.sources
    assert "root_2" in detail.sources
    assert "spell_id" in contract._details_a # Detail should still exist

def test_remove_source_from_detail_last_one(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Ensure removing the last source deletes the detail.
    Contract:
        _remove_source returns True, removes the detail, and calls cleanup.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the detail is not removed or cleaned.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id",
        permissions=Permissions.read,
        contract_type=ContractTypes.received,
        sources={"root_1"}
    )
    contract._details_a["spell_id"] = detail
    
    assert contract._remove_source(mock_conduit_ward_a, "spell_id", "root_1") is True
    assert "spell_id" not in contract._details_a # Detail should be gone
    assert detail.cleaned is True

def test_remove_source_none_removes_entire_detail(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Verify passing None as root_spell_id removes the detail.
    Contract:
        _remove_source returns True, removes detail, and calls cleanup.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the detail is not removed or cleaned.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id",
        permissions=Permissions.read,
        contract_type=ContractTypes.received,
        sources={"root_1", "root_2"}
    )
    contract._details_a["spell_id"] = detail
    
    assert contract._remove_source(mock_conduit_ward_a, "spell_id", None) is True
    assert "spell_id" not in contract._details_a
    assert detail.cleaned is True

def test_remove_source_non_existent_spell(contract, mock_conduit_ward_a):
    """
    Purpose:
        Ensure removing a source from a missing detail is a no-op.
    Contract:
        _remove_source returns False and leaves the map unchanged.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the map is modified unexpectedly.
    """
    assert contract._remove_source(mock_conduit_ward_a, "non_existent", "root_1") is False
    assert len(contract._details_a) == 0

# ----------------------------------------------------------------------
# _clear_contract Tests
# ----------------------------------------------------------------------

def test_clear_contract_success(contract, sample_detail_a, sample_detail_b):
    """
    Purpose:
        Verify _clear_contract removes all details and cleans them.
    Contract:
        Both detail maps are cleared and cleanup is called on each detail.
    Args:
        contract: Contract fixture under test.
        sample_detail_a: Detail fixture for ward A.
        sample_detail_b: Detail fixture for ward B.
    Returns:
        None.
    Raises:
        AssertionError: If details are not cleared or cleaned.
    """
    contract._details_a["spell_a_id"] = sample_detail_a
    contract._details_b["spell_b_id"] = sample_detail_b
    
    contract._clear_contract()
    
    assert len(contract._details_a) == 0
    assert len(contract._details_b) == 0
    assert sample_detail_a.cleanup.called
    assert sample_detail_b.cleanup.called

def test_clear_contract_empty_contract(contract):
    """
    Purpose:
        Ensure _clear_contract is safe when maps are empty.
    Contract:
        Calling _clear_contract on an empty contract leaves maps empty.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If the maps are modified unexpectedly.
    """
    contract._clear_contract()
    assert len(contract._details_a) == 0
    assert len(contract._details_b) == 0

# ----------------------------------------------------------------------
# _check_if_exists_and_permissions Tests
# ----------------------------------------------------------------------

def test_check_if_exists_and_permissions_true(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Verify permission check returns True for matching permissions.
    Contract:
        _check_if_exists_and_permissions returns True for existing detail.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the permission check returns False.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id",
        permissions=Permissions.read,
        contract_type=ContractTypes.received
    )
    contract._details_a["spell_id"] = detail
    assert contract._check_if_exists_and_permissions(mock_conduit_ward_a, "spell_id", Permissions.read) is True

def test_check_if_exists_and_permissions_false_permissions_mismatch(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Ensure permission check fails when permissions differ.
    Contract:
        _check_if_exists_and_permissions returns False on mismatch.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the permission check returns True.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id",
        permissions=Permissions.read,
        contract_type=ContractTypes.received
    )
    contract._details_a["spell_id"] = detail
    assert contract._check_if_exists_and_permissions(mock_conduit_ward_a, "spell_id", Permissions.create) is False

def test_check_if_exists_and_permissions_false_not_exists(contract, mock_conduit_ward_a):
    """
    Purpose:
        Ensure permission check returns False for missing spells.
    Contract:
        _check_if_exists_and_permissions returns False when detail is absent.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the permission check returns True.
    """
    assert contract._check_if_exists_and_permissions(mock_conduit_ward_a, "non_existent", Permissions.read) is False

# ----------------------------------------------------------------------
# _check_if_exists Tests
# ----------------------------------------------------------------------

def test_check_if_exists_true(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Verify existence check returns True when detail exists.
    Contract:
        _check_if_exists returns True for an existing spell_id.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the existence check returns False.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id",
        permissions=Permissions.read,
        contract_type=ContractTypes.received
    )
    contract._details_a["spell_id"] = detail
    assert contract._check_if_exists(mock_conduit_ward_a, "spell_id") is True

def test_check_if_exists_false(contract, mock_conduit_ward_a):
    """
    Purpose:
        Ensure existence check returns False when detail is missing.
    Contract:
        _check_if_exists returns False for unknown spell_id.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the existence check returns True.
    """
    assert contract._check_if_exists(mock_conduit_ward_a, "non_existent") is False

# ----------------------------------------------------------------------
# _find_spell_in_ward Tests
# ----------------------------------------------------------------------

def test_find_spell_in_ward_found_in_a(contract, mock_conduit_ward_a, mock_spell_index):
    """
    Purpose:
        Verify _find_spell_in_ward returns ward A for spells in A's map.
    Contract:
        When spell_id exists in _details_a, ward A is returned.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the wrong ward is returned.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id_a",
        permissions=Permissions.read,
        contract_type=ContractTypes.received
    )
    contract._details_a["spell_id_a"] = detail
    assert contract._find_spell_in_ward("spell_id_a") == mock_conduit_ward_a

def test_find_spell_in_ward_found_in_b(contract, mock_conduit_ward_b, mock_spell_index):
    """
    Purpose:
        Verify _find_spell_in_ward returns ward B for spells in B's map.
    Contract:
        When spell_id exists in _details_b, ward B is returned.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_b: Ward B mock fixture.
        mock_spell_index: SpellIndex mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If the wrong ward is returned.
    """
    detail = Detail(
        spell_index=mock_spell_index,
        spell_id="spell_id_b",
        permissions=Permissions.read,
        contract_type=ContractTypes.received
    )
    contract._details_b["spell_id_b"] = detail
    assert contract._find_spell_in_ward("spell_id_b") == mock_conduit_ward_b

def test_find_spell_in_ward_not_found(contract):
    """
    Purpose:
        Ensure _find_spell_in_ward returns None for unknown spell ids.
    Contract:
        Missing spell_ids yield a None result.
    Args:
        contract: Contract fixture under test.
    Returns:
        None.
    Raises:
        AssertionError: If a ward is returned unexpectedly.
    """
    assert contract._find_spell_in_ward("non_existent_spell") is None

# ----------------------------------------------------------------------
# _grant Tests
# ----------------------------------------------------------------------

def test_grant_spells_to_ward(contract, mock_conduit_ward_a):
    """
    Purpose:
        Verify _grant creates Detail entries for each spell id.
    Contract:
        _grant populates the ward map with Detail entries using local SpellIndex.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If details are not created or stored correctly.
    """
    spell_index_a = SpellIndex("spell_1")
    spell_index_b = SpellIndex("spell_2")
    spellbook = SimpleNamespace(
        spells={
            spell_index_a: MagicMock(),
            spell_index_b: MagicMock(),
        }
    )
    mock_conduit_ward_a._conduit._spellbook = spellbook

    contract._grant(mock_conduit_ward_a, ["spell_1", "spell_2"], Permissions.create)

    assert len(contract._details_a) == 2

    detail_a = contract._details_a["spell_1"]
    detail_b = contract._details_a["spell_2"]
    assert detail_a.spell_index is spell_index_a
    assert detail_b.spell_index is spell_index_b
    assert detail_a.permissions is Permissions.create
    assert detail_b.permissions is Permissions.create
    assert detail_a.contract_type is ContractTypes.initiated
    assert detail_b.contract_type is ContractTypes.initiated
    assert detail_a.reason is DetailReason.other
    assert detail_b.reason is DetailReason.other

def test_grant_spells_to_ward_raises_for_missing_spell_id(contract, mock_conduit_ward_a):
    """
    Purpose:
        Ensure _grant rejects spell ids not found in the local spellbook.
    Contract:
        _grant raises ValueError when no local SpellIndex matches a spell_id.
    Args:
        contract: Contract fixture under test.
        mock_conduit_ward_a: Ward A mock fixture.
    Returns:
        None.
    Raises:
        AssertionError: If missing spell ids do not raise ValueError.
    """
    spell_index_a = SpellIndex("spell_1")
    spellbook = SimpleNamespace(
        spells={
            spell_index_a: MagicMock(),
        }
    )
    mock_conduit_ward_a._conduit._spellbook = spellbook

    with pytest.raises(ValueError, match="Spell id"):
        contract._grant(mock_conduit_ward_a, ["spell_2"], Permissions.read)


@pytest.mark.parametrize("side", ["a", "b"])
def test_a_contract_says_whether_one_side_lends_a_spell(
        contract: Contract, sample_detail_a: MagicMock, sample_detail_b: MagicMock, side: str,
) -> None:
    """
    Purpose:
        Ensure `_shares_unless_cleaned` looks at what both sides lend.
    Contract:
        True for a spell that either ward lends, and False for one that nobody lends.
    Args:
        contract: Contract fixture under test.
        sample_detail_a: What ward A lends.
        sample_detail_b: What ward B lends.
        side: The ward that lends.
    Returns:
        None.
    """
    ward, detail = (contract._ward_a, sample_detail_a) if side == "a" else (contract._ward_b, sample_detail_b)
    contract._add(ward, detail)

    assert contract._shares_unless_cleaned(detail.spell_id) is True
    assert contract._shares_unless_cleaned("nobody lends this") is False


def test_a_contract_that_has_ended_lends_nothing(contract: Contract, sample_detail_a: MagicMock) -> None:
    """
    Purpose:
        Ensure a walk that reaches a contract after its end gets an answer (GitHub #545).
    Contract:
        `_shares_unless_cleaned` answers False, and doesn't raise.
    Args:
        contract: Contract fixture under test.
        sample_detail_a: What ward A lent.
    Returns:
        None.
    """
    contract._add(contract._ward_a, sample_detail_a)
    contract.cleanup()

    assert contract._shares_unless_cleaned("spell_a_id") is False
