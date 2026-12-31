"""
Probe (read-only, melder 0.2.8335 working tree, run with -X gil=0): where does a borrower's P5 incident land?

A lender Book binds Service(dep: Dep) and Dep; a borrower Book contracts Service's index but not Dep's. The borrower's
meld of Service fails its full check in the borrower's conduit (Dep is not visible there). Report the meld's error,
both Books' incident records, each Book's open reasons for Service's lineage and each Book's flag.
"""
from typing import List

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook


class Dep:
    """The lender's dependency, not shared with the borrower."""


class Service:
    """The lender's spell the borrower contracts."""

    def __init__(self, dep: Dep) -> None:
        """Keep the dependency."""
        self.dep = dep


class Seed:
    """Something for the borrower to conjure."""


def main() -> None:
    """Build the world, meld through the borrower, print what was recorded."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    frame = "probe-borrowed-p5"
    lender_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    lender_book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    borrower_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    lender_book.bind(spell=Dep, existence=Existence.many, permissions="create")
    service_id = lender_book.bind(spell=Service, existence=Existence.many, permissions="create")
    borrower_book.bind(spell=Seed, existence=Existence.many)
    lender = lender_book.conjure(dynamic=True, name="lender")
    borrower = borrower_book.conjure(dynamic=True, name="borrower")
    lender.link(borrower)
    service = lender_book.find_spell_by_spell_id(service_id)
    assert service is not None
    lineage = service.spell_index.id
    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.add_index_to_contract(index=service.spell_index, conduit=lender, permissions="create")
    print("lender meld:", type(lender.meld(spell_id=service_id)).__name__)
    devops = lender_book._aetheric_frame.dev_ops_manager
    risk = devops.risk_manager
    print("before borrower meld: open reason lender/borrower:",
          risk.lineage_has_open_reason(lender_book.id, lineage), risk.lineage_has_open_reason(borrower_book.id, lineage),
          "flags:", lender_book._spellbook_validation_required, borrower_book._spellbook_validation_required)
    attempts: List[str] = []
    for label, call in (("spell_id", lambda: borrower.meld(spell_id=service_id)), ("class", lambda: borrower.meld(Service))):
        try:
            attempts.append(f"{label}: built {type(call()).__name__}")
        except Exception as error:  # probe: report whatever the meld raises
            attempts.append(f"{label}: {type(error).__name__}: {str(error).splitlines()[0]}")
    for line in attempts:
        print("borrower meld", line)
    for name, book in (("lender", lender_book), ("borrower", borrower_book)):
        for record in devops.incident_manager.list_records(spellbook_id=book.id):
            print(f"  {name} incident {record.incident_id}: {record.kind} {record.status} by={record.resolved_by} "
                  f"lineage_is_service={record.spell_index_id == lineage} found_by={record.found_by} "
                  f"cause={record.root_cause_code}")
    print("after: open reason lender/borrower:",
          risk.lineage_has_open_reason(lender_book.id, lineage), risk.lineage_has_open_reason(borrower_book.id, lineage),
          "flags:", lender_book._spellbook_validation_required, borrower_book._spellbook_validation_required)


main()
