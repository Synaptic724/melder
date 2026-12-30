<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: compiled access, records, commands and views (#594)

- **From:** commit cb54bc7fc (Melder 0.2.8394). Not built.
- **Built from:** section 2 of #594 with its four proposals, approved by the owner on 2026-12-30, and the live-room part
  of `428_nexus_architecture/component_design_patch_nexus.md`.

## Behavior (`src_components.md`: "Nexus Descriptor And ACL Managers", "AR Runtime Surface", "RiftSpace Command System",
"Rift-Backed Frame Viewer Surface")
- `FrameACLCompiler`: judging one record is a function that the link and every later read use.
- `CompiledFrameACLAccessSurface`: borrows the frame's descriptor; the visible and enabled lists are worked out on read.
- `SpellRecord`, `ConduitRecord`: a record keeps its published values after its cleanup, so a read takes no lock; a
  cleared record is treated as gone.
- Commands: a check for one conduit or spell asks about that one record, not through a list.
- Views: a call takes a list once. `count_spell_records` and `count_conduit_records` count what the room shows.
- A rule that names one spell, when a second spell matches it later: it opens only the spell it matched when it was set,
  and closes every spell it matches.

## Interface and failure modes
`refresh_runtime_projections()` stays and works, and is no longer needed. Gone: `ValueError: Missing SpellRecord ...` in
listings after a spell ends, and a scope the room opens being refused until a refresh.

## Docs that users read
`docs/expert/agent-rooms.md` and its examples stop telling a program to refresh.
