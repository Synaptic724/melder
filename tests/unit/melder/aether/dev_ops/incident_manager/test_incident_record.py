"""
Unit tests for `IncidentRecord`, the detached, read-only record an agent receives for one incident.

Contract under test (component_patch_devops_incidents.md, "After - IncidentRecord"):
- A frozen, slotted, value-only dataclass: assignment raises FrozenInstanceError.
- `details` stays out of equality and hashing.
- `value_details` turns an Enum member into its value, copies lists, tuples and dicts with their contents converted,
  keeps str/int/float/bool/None, and refuses anything else - or a dict key that is not a str - with a TypeError naming
  the key path.
"""
from dataclasses import FrozenInstanceError
from typing import Dict

import pytest

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentDetail, IncidentRecord
from melder.aether.spellbook.existence.existence import Existence


def _record(**overrides: object) -> IncidentRecord:
    """
    Build one IncidentRecord with every field set, overriding the named ones.

    Args:
        **overrides: Field values replacing the defaults.

    Returns:
        IncidentRecord: The record.
    """
    fields: Dict[str, object] = {
        "incident_id": "inc-1",
        "kind": "spell_broken",
        "severity": "error",
        "status": "open",
        "summary": "Spell 'Root' is broken.",
        "spellbook_id": "book-1",
        "spell_index_id": "idx-1",
        "root_ids": ("spell-1",),
        "conduit_ids": ("conduit-1",),
        "change_id": "tx-1",
        "found_by": None,
        "root_cause_code": "STRUCTURE_NOT_VALID",
        "root_cause_details": "details",
        "root_incident_id": None,
        "dependent_incident_ids": (),
        "occurrence_count": 1,
        "opened_at": 1.0,
        "last_seen_at": 1.0,
        "resolved_at": None,
        "resolved_by": None,
        "details": {"a": 1},
    }
    fields.update(overrides)
    return IncidentRecord(**fields)


def test_a_record_refuses_assignment() -> None:
    """
    Verify a record is frozen.

    Contract:
    - Assigning any field raises FrozenInstanceError and leaves the value unchanged.
    """
    record = _record()

    with pytest.raises(FrozenInstanceError):
        record.status = "resolved"

    assert record.status == "open"


def test_equality_and_hash_leave_details_out() -> None:
    """
    Verify `details` is declared compare=False and hash=False.

    Contract:
    - Two records that differ only in `details` are equal and hash alike.
    - Two records that differ in another field are not equal.
    """
    first = _record(details={"a": 1})
    second = _record(details={"b": [2, 3]})

    assert first == second
    assert hash(first) == hash(second)
    assert first != _record(occurrence_count=2)


def test_value_details_turns_an_enum_member_into_its_value() -> None:
    """
    Verify an Enum member - a StrEnum one included - becomes its plain value.

    Contract:
    - The transfer's `Existence` member becomes its string value, of type str exactly, not the member.
    """
    converted = IncidentRecord.value_details({"creations": {"existence": Existence.unique}})

    nested = converted["creations"]
    assert isinstance(nested, dict)
    assert nested["existence"] == "unique"
    assert type(nested["existence"]) is str


def test_value_details_keeps_scalars_with_their_types() -> None:
    """
    Verify str, int, float, bool and None are kept as they are.

    Contract:
    - A bool stays a bool (not 1/0), an int an int, a float a float.
    """
    converted = IncidentRecord.value_details(
        {"text": "x", "count": 3, "ratio": 0.5, "flag": True, "nothing": None}
    )

    assert converted == {"text": "x", "count": 3, "ratio": 0.5, "flag": True, "nothing": None}
    assert type(converted["flag"]) is bool
    assert type(converted["count"]) is int
    assert type(converted["ratio"]) is float


def test_value_details_copies_nested_containers() -> None:
    """
    Verify lists, tuples and dicts are copied with their contents converted.

    Contract:
    - The result equals the input in value, keeps lists as lists and tuples as tuples, and shares no container
      with it: a later change to the input does not reach the result.
    """
    source_list = [1, ("a", 2.0), {"k": [None]}]
    source: Dict[str, object] = {"items": source_list, "pair": ("x", "y")}

    converted = IncidentRecord.value_details(source)
    source_list.append("late")

    items = converted["items"]
    assert items == [1, ("a", 2.0), {"k": [None]}]
    assert isinstance(items, list)
    assert converted["pair"] == ("x", "y")
    assert isinstance(converted["pair"], tuple)


def test_value_details_refuses_an_object_naming_its_key_path() -> None:
    """
    Verify a value that is not a value type is refused where it sits.

    Contract:
    - TypeError, naming the key path down to the offending value.
    """
    with pytest.raises(TypeError, match=r"details\['borrowers'\]\[0\]\['conduit'\]"):
        IncidentRecord.value_details({"borrowers": [{"conduit": object()}]})


def test_value_details_refuses_a_dict_key_that_is_not_a_str() -> None:
    """
    Verify a nested dict with a non-str key is refused.

    Contract:
    - TypeError naming the path of the dict that holds the key.
    """
    with pytest.raises(TypeError, match=r"details\['options'\]"):
        IncidentRecord.value_details({"options": {1: "one"}})


def test_value_details_refuses_a_set() -> None:
    """
    Verify a set - a container outside the detail alias - is refused.

    Contract:
    - TypeError naming the key.
    """
    with pytest.raises(TypeError, match=r"details\['ids'\]"):
        IncidentRecord.value_details({"ids": {"a", "b"}})


def test_the_detail_alias_accepts_the_recursive_value_shapes() -> None:
    """
    Verify the module's `IncidentDetail` alias names the shapes `value_details` returns.

    Contract:
    - A converted payload is assignable to `Dict[str, IncidentDetail]` and round-trips through `value_details`
      unchanged.
    """
    payload: Dict[str, IncidentDetail] = {"a": [1, ("b", {"c": None})]}

    assert IncidentRecord.value_details(payload) == payload
