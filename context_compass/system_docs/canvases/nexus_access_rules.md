<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus access rules (the ACLs)

**Signed off:** Not yet. This is a draft.

The access rules of story #449, as they are today, at source 0.2.8393: how rules are written, kept, checked and
turned into the answers that a room goes by. A canvas changes nothing. What the part has to do stands in its design
patch until it's signed off and built (`466_sort_the_design_docs`, `419_room_access_rules`).

- **Read by** melder_architect on 2026-12-30, at commit 9260413f2: the rule store (container, builder, manager), the
  compiler's command and view answers, the cross-check of the three kinds of rules, and the preset profiles' rows.
  Not read to their end: the profile registry, the revision chain, the check of rules against the world's records,
  and the codegen side of the compiler, which comes from the context docs.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it,
  the sheet says so.
- **The words:** a **profile** is a ready-made set of rules. A **rule set** of a world is the profile plus the
  user's own rules, under a name. **Static** and **capability** are kinds of room, not profiles.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| Preset profiles | Ready-made rules: `safe`, `hybrid`, `permissive`, `precision`, and `full_access` for room code | 1 |
| View / command / codegen configuration | One profile's name, an optional second one on top, and the user's own rules, for one kind | |
| `FrameACLConfiguration` | The three kinds together, as one selection | 3 |
| Revision chain | The history of one named set; the current one is in force | |
| `FrameACLContainer` | All the sets of one world; it starts with "default", on `safe` | 7 |
| `FrameACLBuilder` | The one way to change them: begin, add rules, commit or discard | |
| Validator and cross-check | Refuses a set that doesn't fit the world, or whose kinds contradict each other | 2, 3 |
| `FrameACLManager` | Nexus's store of the containers, one for each world | |
| `FrameACLCompiler` | Turns a set and the world's records into yes and no answers | 4, 5 |
| Compiled access surface | Those answers: what's shown, what's open to commands, what room code may do | 1, 6 |

## The three kinds of rules

| Kind | It decides | Who goes by it |
| --- | --- | --- |
| View | Which worlds, conduits and spells are shown, and which parts of each description | The viewer |
| Command | Whether commands may touch the world, a conduit, a spell; and what they may do with a member | The commands, for the first three. Nothing, for members |
| Codegen | What code in a codegen room may do: imports, builtins, dunder names, reflection, running more code | The code validator of a codegen room |

## What the profiles say

All four command profiles leave the world, its conduits and its spells open. They differ on members:

| Command profile | Read an attribute | Call a method | Write an attribute | Dunder |
| --- | --- | --- | --- | --- |
| `safe` | yes | no | no | no |
| `hybrid`, `precision` | yes | yes | no | no |
| `permissive` | yes | yes | yes | no |

| View profile | Also shown beside names and bindings |
| --- | --- |
| `safe` | Not the policy, the peer links, the class or function profiles, the instance members |
| `hybrid` | Policy, peer links, class and function profiles. Not the instance members |
| `permissive`, `precision` | All of those |

For room code, `safe` takes no imports and denies `open` and the other builtins of one list; `hybrid` and
`precision` deny the same builtins; `permissive` and `full_access` allow them.

## How rules combine

1. A set names a profile, and may name a second one, `precision`, on top.
2. The user's own rules come on top of those.
3. All allows are added up, and all denies. Something is allowed when an allow says so and no deny does. So a
   user's rule can tighten a profile, and can't lift what the profile denies.
4. A rule about spells may name which: by spell name, binding name, spellframe, spell id or index.
5. For imports of room code, the allow lists narrow each other and the deny lists add up.

## The life of a change

| Call | What happens |
| --- | --- |
| `begin_view_change` / `begin_command_change` / `begin_codegen_change` | A draft of the current set. One draft at a time for a world |
| Rule calls, `use_profile` | The draft changes. Nothing is in force yet |
| `commit_change` | The draft is checked, then becomes the current revision. The last 15 are kept |
| After the commit | Every Rift linked to the world is held at its gate, its answers are compiled anew, and let go |
| `discard_change` | The draft is dropped |

A room always reads the set called "default" (D45), and a change reaches open rooms at once (0.2.8367, #423).

## How it ends

Nexus owns the manager, the manager owns a container for each world, the container owns its chains, its builder and
its validators. Each cleans what it owns and only lets go of what it borrows. A compiled answer belongs to the room's
projection of that world and is cleaned when the projection is replaced or the room ends (D57, D64).

## What looks odd

1. **A profile denies on members, and nothing reads it.** The rows above are written and checked, and no command
   asks them: under `safe` a method is still called and `__dict__` still read. *Run by melder_architect on
   2026-12-30.* (#425)
2. **A spell can't be closed to commands.** `deny_spell_enable` is refused: the cross-check finds member actions
   allowed while spells aren't. The refusal stays with every member action denied. *Run on 2026-12-30.* (#590)
3. **View and command rules may disagree, and that's only a warning.** A spell hidden from view can stay open to
   commands. *From reading the cross-check.* (#419, #428)
4. **The codegen kind has rules about conduits and spells that bind nothing.** They compile into a list of allowed
   commands that the viewer shows and no command asks. *From the context docs.* (#338)
5. **A view rule that names one spell hides every spell.** *By melder_1's reading of 0.2.8393.* (#428)
6. **Some stored rules are read by nothing:** hiding a whole world, the view's member rules in several views, and the
   four member rules of commands. *By melder_1's reading.* (#425)
7. **A user can register a set under another name, and no room reads it**, until a Rift can choose its set (#427).
   A set named like its world is refused.

## What the owner added

On 2026-12-30: the policy engine, which works the rules out, is taken as finished. Its outcome should be worked out
once, as a layer that says what a room has, so that no command applies the rules itself.

**Still to work out,** by the team:

- Which of a ready-made profile's member rules are enforced (the owner has decided `safe`; method calls stay
  allowed under it) (#419).
- Whether a spell hidden from view is closed to commands too.
