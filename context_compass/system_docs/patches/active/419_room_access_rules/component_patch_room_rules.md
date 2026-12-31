<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: rooms, Nexus ACL and the command systems

- **From:** commit 7c9a2239e (Melder 0.2.8389). Not built.
- **Built from:** part 2 of #419 (approved by the owner on 2026-12-29, the seven choices as proposed) with the
  architect's answer in part 3, and the access-rules design (`466_sort_the_design_docs/component_design_patch_nexus.md`,
  approved by the owner on 2026-12-30). Second landing: #419, #421, #425 and points 1 to 4 of #428.

## Behavior (`src_components.md`: "AR Runtime Surface", "Nexus Descriptor And ACL Managers", "RiftSpace Workstation and
Command Surface", "Frame ACL Manager" and "Builder Surface", "Rift-Backed Frame Viewer Surface", "RiftSpace Command
System")
- One gate, used by the viewer (also over several worlds), every command that names or hands out a spell or a conduit,
  and the research commands: a hidden spell gives no description, permissions, members, code or live object.
- Research commands read a version only when a linked world holds it, active or parked, and the room sees its index;
  lists leave the others out.
- `allow_spell_source()` / `deny_spell_source()` among the view rules, on in every profile. Off: no code, first lines,
  path or method text, the class profile included, and the call says it's withheld. On: the class or function asked for;
  the whole file only for a room from which nothing is hidden (no rule hides anything in its worlds, and no unlinked
  world has a spell in that file). What can't be cut out by name or line, such as a lambda, gives no code then.
- A hidden world hides its conduits and spells; a rule that opens something in it is refused, naming both.
- A denied member is left out of every list; for commands, reading, writing, calling and dunder access are refused, and
  a member denied in one linked world is denied for every object in the room.
- One rule for one spell hides or closes that spell only; allowing by name still means only these. A spell can be closed
  under every ready-made profile, so `deny_spell_enable()` also stops a static room from handing out any object.
- A room can ask what is withheld: it learns a name or an id, never what is inside.

## Interface and failure modes
new: the two source rules. Changed (breaking): refusals where a room got objects or code; old versions no linked world
holds can't be read. A rule that can't take hold raises and says what to do. A room that hides nothing reads as today,
apart from the old versions.
