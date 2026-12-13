# component_patch: Conduit Runtime (`Conduit.cleanup_spell` by spell_id)

## Metadata
- Patch ID: transfer_rollback_reports_2026_12_12
- Component: Conduit Runtime (Normal and Lesser) - the public facade `Conduit.cleanup_spell`,
  src/melder/aether/conduit/conduit.py
- Created: 2026-12-13T08:56:19Z (the owner's go of 2026-12-13, with C11 of epic #209)

## Before
- `Conduit.cleanup_spell(self, *, spell: Any) -> None`: `spell` required, typed `Any`, documented as "The owned spell
  to dispose." and handed to `Spellbook._dispose_spell` as given. A spell_id string failed inside the Spellbook with a
  bare AttributeError (a str has no `spell_id`); no way to name the version by its spell_id, although `notch_spell`,
  `add_to_spell_index` and `remove_from_spell_index` take `spell_id=` (0.2.8249).

## After
- `Conduit.cleanup_spell(self, *, spell: Optional[Spell] = None, spell_id: Optional[str] = None) -> None`.
- After the checks it already makes and in the same order - cleaned, the dynamic frame, the owning Spellbook, the
  frame posture that refuses a bind (`Spellbook._refuse_spell_cleanup_where_bind_is_refused`) - the version is
  resolved as the index moves resolve theirs: `Conduit._check_spell_argument(verb="cleanup_spell", ...)` (exactly one;
  a non-str `spell_id` or a str `spell` is a TypeError naming the remedy), then for a spell_id
  `Conduit._owned_spell_by_id` (`Spellbook._get_owned_spell` under the Book lock: the exact owned version, active or
  parked, else ValueError naming the spell_id). A `spell` is passed on as given and the Spellbook checks it as before.
- The resolved Spell goes to `Spellbook._dispose_spell` unchanged: the Book's locked decision, the contracts' release,
  the disposal and the index-destroy emission are untouched.
- The docstring says the call takes the Spell object or its spell_id, names every refusal, and keeps the rest.

## Interface Deltas
- Additive and keyword-only: every existing `cleanup_spell(spell=<Spell>)` call behaves as before.
- New: `cleanup_spell(spell_id=<str>)`.
- Changed failure: a str given as `spell` raises TypeError ("cleanup_spell `spell` takes a Spell object; to name a
  spell by its spell_id, pass spell_id='...'") where it raised AttributeError; a call with neither argument raises
  ValueError where it raised TypeError (missing keyword).

## State and Failure Deltas
- A refused argument starts and changes nothing: the argument check reads only the arguments, and the spell_id lookup
  reads the Book's maps under its lock and releases it.
- A version disposed by another call between the lookup and `_dispose_spell` is refused by `_dispose_spell` as
  already disposed (RuntimeError), as a Spell object disposed meanwhile is today.

## Dependency Ordering
- The spell_id lookup takes the Book lock alone and releases it before `_dispose_spell` takes it again; no lock is
  held across the two, so no new lock-order edge.

## Validation Expectations
- Component, the GIL off: `cleanup_spell(spell_id=...)` retires a parked version (the index keeps its active one) and
  an active sole version (the index is destroyed), as `spell=` does; both or neither given -> ValueError; a str given
  as `spell` -> TypeError naming `spell_id=`; a spell_id this Book does not own (unknown, or another Book's) ->
  ValueError; each refusal leaves the version live and its index intact.
