<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: MutationResearch: what it refuses, and what a refusal leaves

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

Components: "Component: MutationResearch" and its two subcomponents, "Spellbook Core: failure modes"; flows "Bind
Spell" and "Conduit.notch_spell"; `src_architecture.md` "Sequence: Bind Spell".

## Behavior
- `stage_ancestry` with a parent that isn't declared, or that is a composition: after: ValueError;
  `synthesize_candidate(stage_ancestry=True)` asks before it composes.
- `ResearchSet.join` from the lane "default": after: RuntimeError.
- "to a version without a record raises: the lender's switch stands, the borrowers are moved back, and their melds fail
  until a notch back and forth" and "OPEN FINDING, GitHub #402" (three places)
  after: a notch stands; the borrowers have followed; its incident is recorded; it commits; then the call raises (#402).
- A bind that research refuses the entry of: after: `bind` and `bind_inactive` go on to their end (frame, Nexus, post
  hooks, commit, the check of late binds). The refusal is kept in the `BindWindow`; at the outermost end one
  RuntimeError names every bind without a record and what to do. When the window's check fails too, its
  `SpellbookValidationError` is raised with the other as a note. An aborted window raises its own error, and the log has
  the refusal.
- Crystallizer, Nexus and the frame keep their places and errors (question 1 of #398).

## Unknowns
None.
