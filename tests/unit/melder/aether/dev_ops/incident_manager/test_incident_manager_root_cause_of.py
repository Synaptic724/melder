"""
Unit tests for `IncidentManager.root_cause_of`, which names the root cause a producer passes with an incident.

Contract under test (code_description_patch_incident_lifecycle.md, C):
1. The spell's own Phase-4 errors: the first error not superseded by another present code, its message, and the
   other distinct codes in issue order with the superseded ones left out.
2. Else the conduit's recorded ERROR diagnostic naming the spell (as spell_id or root_id).
3. Else the first ERROR diagnostic.
4. Else `failure_code` (None meaning CAUSE_STRUCTURE_NOT_VALID) and a line naming the spell.
"""
from types import SimpleNamespace
from typing import Any, List, Optional

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.spellbook.spell_compiler.system.system_diagnostic import (
    SystemDiagnostic,
    SystemDiagnosticSeverity,
)
from melder.aether.spellbook.spell_compiler.validation.spell_validation_issue import SpellValidationIssue
from melder.aether.spellbook.spell_compiler.validation.spell_validation_result import SpellValidationResult


def _spell(issues: Optional[List[SpellValidationIssue]]) -> Any:
    """
    Build a spell stand-in carrying what `root_cause_of` reads: spell_id, spell_name and the Phase-4 result.

    Args:
        issues: The Phase-4 issues, or None for a spell Phase 4 never judged.

    Returns:
        Any: The stand-in.
    """
    result = None if issues is None else SpellValidationResult("spell-1", "Root", issues)
    return SimpleNamespace(spell_id="spell-1", spell_name="Root", validation_result_phase4=result)


def _error(code: str, message: str) -> SpellValidationIssue:
    """
    Build one Phase-4 error issue.

    Returns:
        SpellValidationIssue: The issue.
    """
    return SpellValidationIssue("error", code, message)


def test_the_first_error_not_superseded_names_the_cause() -> None:
    """
    Verify a superseded code yields to the code that supersedes it, and the others are listed once.

    Contract:
    - BINDING_RESOLUTION_CYCLE is superseded by CIRCULAR_DEPENDENCY, which is present, so CIRCULAR_DEPENDENCY names
      the cause; OTHER is listed as "also"; the superseded code is left out.
    """
    spell = _spell([
        _error("BINDING_RESOLUTION_CYCLE", "cycle through a binding"),
        _error("CIRCULAR_DEPENDENCY", "Root depends on itself through Leaf"),
        _error("OTHER", "something else"),
        _error("OTHER", "something else again"),
    ])

    code, details = IncidentManager.root_cause_of(spell)

    assert code == "CIRCULAR_DEPENDENCY"
    assert details == "Root depends on itself through Leaf (also: OTHER)"


def test_one_error_is_its_own_cause() -> None:
    """
    Verify a spell with a single Phase-4 error: its code and message, nothing appended.

    Contract:
    - `root_cause_of(spell)` alone works for a broken spell.
    """
    code, details = IncidentManager.root_cause_of(_spell([_error("MISSING_PROVIDER", "no provider for Leaf")]))

    assert (code, details) == ("MISSING_PROVIDER", "no provider for Leaf")


def test_a_diagnostic_naming_the_spell_comes_before_an_earlier_one() -> None:
    """
    Verify that without a Phase-4 error, the ERROR diagnostic naming the spell wins over earlier ERRORs.

    Contract:
    - A WARNING naming the spell is ignored; an ERROR naming it by root_id is chosen over an earlier ERROR naming
      another spell.
    """
    diagnostics = [
        SystemDiagnostic("WARN", "warning", severity=SystemDiagnosticSeverity.WARNING, spell_id="spell-1"),
        SystemDiagnostic("FIRST", "names another spell", spell_id="spell-9"),
        SystemDiagnostic("MINE", "names this spell's root", root_id="spell-1"),
    ]

    code, details = IncidentManager.root_cause_of(_spell([]), diagnostics=diagnostics)

    assert (code, details) == ("MINE", "names this spell's root")


def test_the_first_error_diagnostic_when_none_names_the_spell() -> None:
    """
    Verify the first ERROR diagnostic stands in when none names the spell (a visibility failure records its ERROR
    under the missing dependency's id).

    Contract:
    - The first ERROR, in recorded order.
    """
    diagnostics = [
        SystemDiagnostic("VISIBILITY", "Leaf is not visible", spell_id="spell-leaf"),
        SystemDiagnostic("LATER", "later", spell_id="spell-other"),
    ]

    code, details = IncidentManager.root_cause_of(_spell(None), diagnostics=diagnostics)

    assert (code, details) == ("VISIBILITY", "Leaf is not visible")


def test_nothing_recorded_falls_back_to_the_failure_code() -> None:
    """
    Verify the fallback when no error names a cause.

    Contract:
    - The given failure code; None means CAUSE_STRUCTURE_NOT_VALID.
    - The details name the spell and its spell id.
    """
    warnings_only = _spell([SpellValidationIssue("warning", "SOFT", "only a warning")])

    code, details = IncidentManager.root_cause_of(warnings_only)
    resolution_code, _ = IncidentManager.root_cause_of(
        warnings_only, failure_code=IncidentManager.CAUSE_RESOLUTION_NOT_VALID,
    )

    assert code == IncidentManager.CAUSE_STRUCTURE_NOT_VALID == "STRUCTURE_NOT_VALID"
    assert "'Root'" in details and "spell-1" in details
    assert resolution_code == IncidentManager.CAUSE_RESOLUTION_NOT_VALID == "RESOLUTION_NOT_VALID"
