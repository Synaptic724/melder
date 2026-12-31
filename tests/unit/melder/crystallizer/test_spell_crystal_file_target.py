"""
Unit: `SpellCrystal.file_target(payload)` names what a load imports to rebuild a version from a file (GitHub #621).

Two saved versions with the same answer come back as one class, so a load and a graft bind only one of them.
"""

from typing import Dict, Optional, Tuple

import pytest

from melder.crystallizer.crystals.spell_crystal import SpellCrystal


def _payload(rebindability: str, module_kind: str) -> Dict[str, object]:
    """A custody payload with the keys that the question reads."""
    return {
        "rebindability": rebindability,
        "root_module_kind": module_kind,
        "root_module_name": "shop.widgets",
        "root_target_qualname": "Outer.Widget",
    }


@pytest.mark.parametrize(
    "rebindability, module_kind, expected",
    [
        ("hydratable", "user_source", ("shop.widgets", "Outer.Widget")),
        ("hydratable", "site_package", ("shop.widgets", "Outer.Widget")),
        ("hydratable", "synthetic_module", None),
        ("replay_required", "user_source", None),
    ],
    ids=["a file of the program", "an installed package", "a version that keeps its own code", "no import"],
)
def test_file_target_names_only_what_an_import_rebuilds_from_a_file(
        rebindability: str, module_kind: str, expected: Optional[Tuple[str, str]],
) -> None:
    """A synthetic version keeps its own code and a target that can't be imported has no file to come back from."""
    assert SpellCrystal.file_target(_payload(rebindability, module_kind)) == expected
