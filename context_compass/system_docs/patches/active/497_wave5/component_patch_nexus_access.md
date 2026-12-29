<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Nexus: which access set a room reads, and a failed commit

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

Components: "Component: Nexus Descriptor And ACL Managers", "Subcomponent: Frame ACL Manager", "Subcomponent: Frame
ACL Builder Surface"; flows "Nexus.create_rift" and "Frame ACL Family Revision".

## Behavior
- `Rift.create_frame_link` copies "default" into a set with the frame's name, read by all three families.
  after: no copy; `FrameLinkContract` selects "default" in all three, so a change without a name reaches every open and
  new room, `insert_head_frame_acl_configuration` too (#423).
- `register_named_frame_acl_configuration` of a set named like its frame: allowed. after: ValueError (until #427).
- An unknown set: KeyError. after: it also names the sets there are and says that rooms read "default".
- The first version in a chain keeps the predecessor it had in the chain it was copied from, and the first trim raises.
  after: it has no predecessor.
- A commit that fails once its rules are in use keeps the draft, and `discard_change()` ends rules in use.
  after: the builder has no active change; the rules stay in use. A commit that validation refuses keeps its draft.
- A failed refresh raises the raw error. after: RuntimeError - the rules have changed, every new room gets them, open
  rooms can still have the old ones, why, and `refresh_runtime_projections()` as the way out - chained from it (#424).
- A room that ends while the rules change: the refresh raises and no room gets them. after: the refresh leaves it out;
  ended means that Nexus doesn't hold it any more.

## Unknowns
None.
