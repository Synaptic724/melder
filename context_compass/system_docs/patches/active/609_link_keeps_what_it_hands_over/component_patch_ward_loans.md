<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitWard, what an index link keeps (#609)

- **From:** commit 7b9fe6d74 (Melder 0.2.8404). Not built.
- **Built from:** section 2 of #609, approved by the owner on 2026-12-31.

## Behavior (`src_components.md`: "ConduitWard and Contracts", "An index link keeps its version")
- `_end_borrow_all_loans`, `_remove_root_from_contracts` and `_give_back_over_link` keep a loan for an index link only
  when the link would hand the version over (`_permission_for_version`). "Covers" in that paragraph means "hands over".

## Checks
The four cases (a given-back borrow, a refused one, a cluster leave, stopping borrow all), by meld and by what is on
loan; a refused index link with parts half borrowed; the #605 tests unchanged.
