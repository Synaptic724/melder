"""Probe (melder_0, 2026-12-13; #209 item C9, re-checked on 0.2.8332): why does an index-link borrower's Book flag stay
down after its lender notches to a version staged after conjure and never melded, and does registering the borrower's
new active copy with the RiskManager - what the lender's own promotion does for the lender - raise it?

The world of probe_borrower_meld_after_lender_notch.py: one dynamic frame, caching off; the lender binds Resource
(version 1), conjures, stages version 2 on the same index after conjure; a borrower root links to the lender, borrows
the index (`add_index_to_contract`) and melds version 1; the lender notches to version 2. At each step the probe prints
what RiskManager holds for each conduit - whether the conduit tracks the index (lineage), and whether the index is in
its structural or resolution risk set - plus the index's structural validity, each conduit's resolution verdict for
version 2, and both Books' `_spellbook_validation_required` flags. Then, per case:
  as_is          the borrower melds version 2 by spell_id
  register_copy  first `borrower_book._register_spell_with_risk_manager(borrower id, version 2)`, then the same meld

Every read is internal, for the diagnosis; the steps are public calls but for the one registration the case forces.
Read-only on src/: run with the repository's src first on sys.path, e.g.
    PYTHONPATH=<repo>/src python -X gil=0 probes/probe_c9_borrower_risk_after_lender_notch.py
"""
from typing import List

from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook


class Resource:
    """Version 1 of the borrowed index, bound bare before conjure."""

    version: int = 1


def resource_version_2() -> type:
    """Version 2: new code under Resource's own name and module, so it is staged at version 1's address."""
    return type("Resource", (), {"version": 2, "__module__": __name__, "__qualname__": "Resource",
                                 "__doc__": "Version 2 of the borrowed index."})


def book(*, first: bool) -> Spellbook:
    """A Book of the default frame with one phase worker; the first settles the frame dynamic, caching off."""
    configuration = SpellbookConfiguration("default")
    configuration.load_default_dictionary()
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    new_book = Spellbook(aetheric_frame="default", configuration=configuration)
    if first:
        new_book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
    return new_book


def risk_line(label: str, conduit: Conduit, index_id: str, v2: Spell) -> str:
    """One conduit's RiskManager view of the index, its verdict for version 2 and its Book flag."""
    risk_manager = conduit.spellbook._get_risk_manager()
    bucket = risk_manager._conduit_states.get(conduit._id)
    verdict = risk_manager._spell_system_states.get_conduit_resolution_state(conduit._id).get_spell_validity(
        v2.spell_id)
    tracked: List[str] = []
    if bucket is not None:
        tracked = [name for name, values in (("lineage", bucket.lineages), ("structural", bucket.risky_structural),
                                             ("resolution", bucket.risky_resolution)) if index_id in values]
    return (f"{label}: tracks {tracked or ['nothing']} | verdict for version 2: {verdict} | Book flag "
            f"{conduit.spellbook._spellbook_validation_required}")


def run(case: str) -> None:
    """Build the lender and its borrower, notch to version 2, show the risk state, then meld from the borrower."""
    lender_book = book(first=True)
    v1_id = lender_book.bind(spell=Resource, existence=Existence.unique, permissions="create")
    lender = lender_book.conjure(dynamic=True, name="lender")
    index = lender.get_spell_by_spell_id(v1_id).spell_index
    v2_id = lender.bind_inactive(spell=resource_version_2(), spell_index=index, existence=Existence.unique,
                                 permissions="create")
    v2 = lender.get_spell_by_spell_id(v2_id)
    borrower: Conduit = book(first=False).conjure(dynamic=True, name="borrower")
    lender.link(borrower)
    borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    print(f"{case}: the borrower melds version 1: version {borrower.meld(spell_id=v1_id).version}")
    print(f"{case}: before the notch - " + risk_line("lender", lender, index.id, v2))
    print(f"{case}: before the notch - " + risk_line("borrower", borrower, index.id, v2))
    lender.notch_spell(spell_index=index, spell_id=v2_id)
    print(f"{case}: after the notch - the index's structural validity: {v2.system_state.validity}")
    print(f"{case}: after the notch - " + risk_line("lender", lender, index.id, v2))
    print(f"{case}: after the notch - " + risk_line("borrower", borrower, index.id, v2))
    if case == "register_copy":
        borrower.spellbook._register_spell_with_risk_manager(borrower._id, v2)
        print(f"{case}: after registering the borrower's copy - " + risk_line("borrower", borrower, index.id, v2))
    try:
        print(f"{case}: the borrower's meld of version 2 builds version {borrower.meld(spell_id=v2_id).version}")
        print(f"{case}: after it - " + risk_line("borrower", borrower, index.id, v2))
    except RuntimeError as error:
        print(f"{case}: the borrower's meld of version 2 raised {type(error).__name__}: {error}")
    borrower.cleanup()
    lender.cleanup()


def main() -> None:
    """Run each case in a fresh world (Aether and Nexus reset between runs)."""
    from melder.aether.aether import Aether
    from melder.nexus.nexus import Nexus

    for case in ("as_is", "register_copy"):
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        run(case)


main()
