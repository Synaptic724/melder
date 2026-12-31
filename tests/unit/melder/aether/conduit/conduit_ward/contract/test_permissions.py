import pytest

from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions


def test_permissions_members_are_stable() -> None:
    """
    Verify the public Permissions enum exposes the expected member names in order.
    """
    members = list(Permissions)

    assert members == [
        Permissions.read,
        Permissions.create,
        Permissions.block,
    ]


def test_permissions_values_are_unique() -> None:
    """
    Verify each Permissions member has a unique enum value.
    """
    values = {member.value for member in Permissions}

    assert len(values) == 3


def test_for_lending_asks_create_for_a_blocked_spell_and_the_spells_own_otherwise() -> None:
    """
    Verify what Melder asks for when it lends by itself: `create` for `block`, else the spell's own.
    """
    assert Permissions.for_lending(Permissions.block) is Permissions.create
    assert Permissions.for_lending("block") is Permissions.create
    assert Permissions.for_lending(Permissions.read) is Permissions.read
    assert Permissions.for_lending(Permissions.create) is Permissions.create


def test_for_lending_refuses_a_name_that_is_no_permission() -> None:
    """
    Verify an unknown value is refused rather than lent as something.
    """
    with pytest.raises(ValueError):
        Permissions.for_lending("everything")
