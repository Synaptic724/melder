<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus access rules (the ACLs)

**Signed off:** By the owner, 2026-12-31, by voice (#449): the sheet as it stood at commit 52f60a7fc.

**Out of date since:** #594 (0.2.8396) made a room live. What this sheet says about a room that waits for a
refresh is no longer so, and is still to be corrected.

The 46 modules and 39 classes of story #449, as they are today, at source 0.2.8394. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing. What the part has to
do stands in its design patch until it's signed off and built: `component_design_patch_nexus.md`, in
`466_sort_the_design_docs` (its access rules are signed, 2026-12-30) and in `419_room_access_rules` (not signed).

- **Read by** a reading helper of melder_architect on 2026-12-30, at commit 0595e70bb: every module under
  `nexus/acl/` and `nexus/frame_acl_manager.py`, to its end. Their callers in `nexus/nexus.py` and `nexus/rift/`
  were searched, and read where they call. Not read to the end: the rest of `nexus.py` and `rift/`, and the tests
  beyond a few. Small scripts ran from a folder outside the repository. Where a line comes from a run, it says so.
  melder_architect then read the sheet the same day and saw 2, 10 and two of the kept-out points again with a
  script of its own. All held. The rest of the runs haven't been repeated by a second reader.
  A change of these rules is built on a branch that isn't pushed, and is held (#419). This sheet is about the
  pushed code.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it
  any more, the sheet says so. A D-number stands in `../design/decisions/INDEX.md`. A task or an epic without a
  number is a file in `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it. 1 to 7 are those of the first
  draft of this sheet.
- **The words:** a *world* is one runtime (a frame). A *room* is where an agent works on linked worlds. A *rule*
  allows or denies one operation. A *kind* of rules is view (what a room is shown), command (what its commands may
  touch) or codegen (what code in a codegen room may do). A *preset*, in the code a *profile*, is a ready-made
  group of rules: `safe`, `hybrid`, `permissive`, and `full_access` for codegen only. `precision` is a *layer* that
  is laid on top of a preset, and can't be chosen alone. A *set* is one named choice of rules for a world; rooms
  read the set `default`. A *revision* is one version of one kind of a set. A *draft* is a revision that isn't
  committed. A *compiled answer*, in the code a compiled access surface, is what a room goes by.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `FrameACLRule` | One allow or deny of one operation | 28 |
| `FrameACLRuleSet` | The rules of one level, by name | nothing |
| `FrameACLViewProfile`, `FrameACLCommandProfile`, `FrameACLCodegenProfile` | A preset of one kind | nothing |
| `SafeViewProfileStrategy` and 3 more | Build the view presets | 6, 24 |
| `SafeCommandProfileStrategy` and 3 more | Build the command presets | 1 |
| `SafeCodegenProfileStrategy` and 4 more | Build the codegen presets | 4, 25 |
| `FrameACLViewProfileBuilder` and 2 more | Hold the builders of the presets of one kind | nothing |
| `_NamedCleanableProfile` | What the library needs of a preset | nothing |
| `FrameACLProfileBuilder` | The library of presets | 29 |
| `FrameACLProfile` | A view, a command and a codegen preset together, with extra rules | 19 |
| `FrameACLViewConfiguration` and 2 more | One revision of one kind | 13, 16 |
| `FrameACLConfiguration` | The three kinds as one bundle | nothing |
| `FrameACLConfigurationChain` | The revisions of one kind of one set | 20 |
| `FrameACLContainer` | All the sets of one world | 7, 14, 21, 33 |
| `FrameACLBuilder` | Opens, commits or drops a draft | 11, 12, 15, 32 |
| `FrameACLViewBuilder` and 2 more | The calls that change a draft | 17, 18 |
| `FrameACLValidator` | Checks the form of a bundle, and the bundle against the world | 30 |
| `FrameACLSetCompatibilityValidator` | Checks that the three kinds agree | 2, 3, 22 |
| `FrameACLSetCompatibilityReport` | What that check found | nothing |
| `FrameACLCompiler` | Turns rules and the world's records into answers | 5, 8, 9, 10, 23, 31 |
| `CompiledFrameACLAccessSurface` | Those answers | 26, 27, 34 |
| `FrameACLManager` | Nexus's store of the containers (also in #448) | nothing new |

**New finds:** 11, 12, 14 to 16, 18, 20 to 30, 32 and 34. **With a ticket:** 1 (#425), 2 (#590), 4 (#338),
6 (#425), 7 (#427) and 31 (#425). **Decided:** 1, for `safe` only (#419). **Stays like that:** none.
**Known before, without a ticket:** 3, 5, 10 and 17.
**Kept out until it's repaired:** 8, 9, 13, 19 and 33.

## The objects

### `FrameACLRule`

- **What it does:** Holds one statement: an operation, `allow` or `deny`, and conditions. For example
  `FrameACLRule(rule_name="hide_vault", operation="visible", effect="deny", conditions={"spell_name": "Vault"})`.
  Its name is its key in a ruleset.
- **Why it's like that:**
  - *An empty name or operation, or another effect, is refused,* so that the compiler never has to guess (its
    text). No decision with a day was found.
- **Who relies on it:** The rulesets hold it. The compiler and the two checks read its operation, effect and
  conditions.
- **How it ends:** It holds its name, operation, effect, its own copy of the conditions map, and a lock. It borrows
  nothing. The ruleset that holds it cleans it when the rule is replaced or removed, or when the ruleset ends.
  Cleanup empties the map, drops the fields and then the lock. A second call returns. A later read raises.
- **What looks odd:**
  28. **The conditions map is copied, the lists inside it aren't.** A list that the caller passed stays the
      caller's: appending to it after the commit changes what the next compile reads. A list of refused import
      roots got one more root that way. What speaks for leaving it: rules are written by the application, and a
      tuple avoids it. *Run on 2026-12-30.*

### `FrameACLRuleSet`

- **What it does:** Keeps the rules of one level (world, conduit, spell, member or capability) by name.
  Registering a name again replaces the older rule and cleans it. `rules_by_name` gives a copy of the map.
- **Why it's like that:**
  - *A reader sees a whole map,* not one that is half changed, and a rule is found by name (its text).
- **Who relies on it:** The presets, the revisions, the fluent builders, the checks and the compiler.
- **How it ends:** It owns its rules and borrows nothing. The preset, composed profile or revision that holds it
  cleans it when that one ends. Cleanup cleans each rule, then drops the map and the lock. A second call returns; a
  later call raises. Writes and reads of the map take its lock. `to_json_dict` reads without it, so it can raise if
  the same set is being edited at that moment (from reading).
- **What looks odd:** nothing of its own. See 17 for what replacing by name does in the builders.

### `FrameACLViewProfile`, `FrameACLCommandProfile`, `FrameACLCodegenProfile`

- **What it does:** A preset of one kind: a name, a version and four rulesets.

  | Class | Its rulesets | It also carries |
  | --- | --- | --- |
  | `FrameACLViewProfile` | world, conduit, spell, member | Required records; the name of its extra check |
  | `FrameACLCommandProfile` | world, conduit, spell, member | The name of its extra check |
  | `FrameACLCodegenProfile` | world, conduit, spell, capability | The name of its extra check |

- **Why it's like that:**
  - *Presets have names,* so that a set starts from rules that somebody thought through, and not from none. The
    owner asked for `safe`, `hybrid` and `permissive` instead of one empty default (2026-04-05, task
    `implement_frame_acl_safe_default_profiles`).
  - *A preset is shared, a revision only names it* and carries the user's own rules (their texts).
- **Who relies on it:** The library keeps them. The compiler and the two checks look them up by name.
- **How it ends:** Each owns its four rulesets and borrows nothing. The library cleans the ones that it registered:
  when a name is replaced or removed, and when the library ends. Cleanup cleans the rulesets, drops the fields,
  then the lock. A second call returns; a later read raises.
- **What looks odd:** nothing of its own. See 6 and 24 for what the rows do.

### `SafeViewProfileStrategy`, `HybridViewProfileStrategy`
### `PermissiveViewProfileStrategy`, `PrecisionViewProfileStrategy`

- **What it does:** Each has a `name` and a `build()` that gives a new view preset. This is what they say:

  | What (the rule) | `safe` | `hybrid` | `permissive` | `precision` layer |
  | --- | --- | --- | --- | --- |
  | The world is shown (`visible`, see 6) | yes | yes | yes | yes |
  | The world's description (`show_payload`) | yes | yes | yes | yes |
  | A conduit, with its name and state | yes | yes | yes | yes |
  | A conduit's policy | no | yes | yes | yes |
  | A conduit's peer links | no | yes | yes | yes |
  | A spell, with binding, resolution and metadata | yes | yes | yes | yes |
  | A spell's class and function details | no | yes | yes | yes |
  | A spell's instance members and dynamic access | no | no | yes | yes |
  | Members denied by name (see 6) | `__*`, 13 names | `__*`, 2 names | `__*`, 1 name | `__*`, 1 name |
  | Spells must be published as | `general` | `general` | `general` | `detailed` |
  | Extra check of the user's rules | `safe` | none | none | `precision` |

  The names beside `__*`: `safe` has `__dict__`, `__class__`, `__mro__`, `__bases__`, `__subclasses__`,
  `__globals__`, `__closure__`, `__code__`, `__getattribute__`, `__setattr__`, `__delattr__`, `__reduce__` and
  `__reduce_ex__`; `hybrid` has `__dict__` and `__class__`; the other two have `__dict__`.

- **Why it's like that:**
  - *`safe` is restrictive, `hybrid` is the middle, the strongest is apart:* planned that way (2026-04-05, the
    same task).
  - *Classes, not module functions* (2026-05-03, epic `recompose_nexus_acl_profiles_as_classes`).
  - *`precision` is a layer, not a fourth kind of rules* (2026-04-11, task
    `implement_acl_family_precision_profiles_and_validator_strategies`).
  - *Why these dunder names:* nobody knows beyond their texts.
- **Who relies on it:** The view family builder, and `FrameACLViewProfile.create_*`.
- **How it ends:** They hold, own and borrow nothing, and have no cleanup. The family builder keeps one of each
  and lets go of them when it ends.
- **What looks odd:**
  6. **Hiding the world, and every view rule about a member, is stored and never read.** `deny_frame_visibility()`
     changes nothing in the compiled answer (*run on 2026-12-30*). `deny_member_name` and `deny_member_pattern`,
     and the member row above, have no reader in `nexus/` (*from reading*). What speaks for leaving it: nothing was
     found; the design keeps the three calls and wants them to work (#425).
  24. **The `precision` view layer shows nothing that the preset under it doesn't.** `safe` and `hybrid` deny what
      it adds, and `permissive` has it already. What it does do: every spell of the world must be published as
      `detailed`, which needs `bind(..., profile="detailed")` (see 11). The command layer changes nothing at run
      time either: it differs from the presets only in member rows (see 1). What speaks for leaving it: it asks for
      richer records, and has a place for stricter checks. *From reading; over `safe`, run on 2026-12-30.*

### `SafeCommandProfileStrategy`, `HybridCommandProfileStrategy`
### `PermissiveCommandProfileStrategy`, `PrecisionCommandProfileStrategy`

- **What it does:** Each gives a new command preset:

  | What (the rule) | `safe` | `hybrid` | `permissive` | `precision` layer |
  | --- | --- | --- | --- | --- |
  | World, conduits and spells open to commands (`enable`) | yes | yes | yes | yes |
  | Read a member's attribute | yes | yes | yes | yes |
  | Call a member method | no | yes | yes | yes |
  | Write a member attribute | no | no | yes | no |
  | Dunder members | no | no | no | no |
  | Extra check of the user's rules | `safe` | none | none | `precision` |

- **Why it's like that:**
  - *Command presets were added on 2026-04-11* (the precision task).
  - *Why `safe` denies method calls:* nobody knows beyond its text. The signed design lets them stay under `safe`,
    because a static room uses the objects that exist (D52; the owner, 2026-12-30, #419). Not built.
- **Who relies on it:** The command family builder, and `FrameACLCommandProfile.create_*`. A revision that isn't
  told anything else uses `safe`.
- **How it ends:** They hold, own and borrow nothing, and have no cleanup. The family builder lets go of them when
  it ends.
- **What looks odd:**
  1. **The member rows are asked nowhere.** They aren't compiled, and no command reads them. With all four
     `deny_member_*` calls committed on top of `safe`, `get_target_attribute` still read an attribute and
     `__dict__`, and `execute_target_method` still called a method. #425, #428 point 4. Decided: under `safe`, no
     command writes an attribute or reaches a dunder member, and method calls stay (the owner, 2026-12-30, #419);
     which rows of the other presets hold is open. Not built in the pushed code. What speaks for leaving calls
     open: a static room lives on them (D52). *Run on 2026-12-30.*

### `SafeCodegenProfileStrategy`, `HybridCodegenProfileStrategy`
### `PermissiveCodegenProfileStrategy`, `FullAccessCodegenProfileStrategy`
### `PrecisionCodegenProfileStrategy`

- **What it does:** Each gives a new codegen preset. `stdlib_import_sets.py` (no class) holds the lists that they
  share. What room code may do:

  | What | `safe` | `hybrid` | `permissive` | `full_access` | `precision` layer |
  | --- | --- | --- | --- | --- | --- |
  | `import` statements | no | yes | yes | yes | yes |
  | Import roots that it lists | (imports off) | 23 | 37 | any | 18 |
  | Import roots that it refuses | (imports off) | 6 | none | none | the same 6 |
  | Builtins that it refuses | 13 | the same 13 | none | none | the same 13 |
  | Unsafe reflection, dunder names, nested codegen | no | no | yes | yes | no |
  | `dynamic_access`, `mutation`, `contract_override` (see 25) | no | no | yes | yes | no |

  The 13 builtins: `breakpoint`, `compile`, `delattr`, `dir`, `eval`, `exec`, `getattr`, `globals`, `input`,
  `locals`, `open`, `setattr`, `vars`. `__import__` is refused too while imports are off, and the checks refuse the
  name wherever a list applies (D-11).

  The 23 roots: `base64`, `collections`, `copy`, `csv`, `dataclasses`, `datetime`, `decimal`, `enum`, `fractions`,
  `functools`, `hashlib`, `inspect`, `itertools`, `json`, `math`, `pprint`, `re`, `statistics`, `string`,
  `textwrap`, `time`, `typing`, `uuid`. `permissive` adds `asyncio`, `builtins`, `glob`, `importlib`, `io`, `os`,
  `pathlib`, `random`, `shutil`, `socket`, `subprocess`, `sys`, `tempfile`, `traceback`. The 18 of `precision` are
  the 23 without `csv`, `dataclasses`, `inspect`, `pprint` and `time`. The 6 refused: `asyncio`, `builtins`,
  `ctypes`, `importlib`, `socket`, `subprocess`.

  They also carry rows about conduits and spells (see 4):

  | What | `safe` | `hybrid` | `permissive` | `full_access` | `precision` layer |
  | --- | --- | --- | --- | --- | --- |
  | Query; resolve and bind an existing spell | yes | yes | yes | yes | yes |
  | Link, unlink | no | yes | yes | yes | yes |
  | Create a lesser conduit, transfer ownership | no | no | yes | yes | no |
  | Call a method, read an attribute | no | yes | yes | yes | yes |
  | Create locally, write an attribute | no | no | yes | yes | no |

- **Why it's like that:**
  - *The docs say what a preset really limits,* which is the Python that room code may run (D31).
  - *`open` is refused by `safe`, `hybrid` and `precision`* (2026-10-25, commit d8938890b).
  - *`full_access` is its own preset,* so that `permissive` can be broad without being the open top (2026-04-25,
    task `implement_projection_driven_codegen_acl_validation_profiles`). The same task made the `precision` import
    list narrower than that of `hybrid`.
  - *Without a rule that names a namespace, only the built-in refusals limit which modules a room creates* (the
    owner, 2026-10-25, D-20). No preset names one.
  - These are checks in the room's own process, not isolation (their texts).
- **Who relies on it:** The codegen family builder; the codegen engine, which also takes the 13 for a room without
  rules; the compiler.
- **How it ends:** They hold, own and borrow nothing, and have no cleanup. The family builder lets go of them when
  it ends. The lists are tuples that nobody changes.
- **What looks odd:**
  4. **The rows about conduits and spells bind nothing.** They come out as names in `allowed_commands`, next to
     capability names (under `hybrid`: `bind_existing`, `enable_imports`, `invoke_method`, `link`, `query`,
     `read_attribute`, `resolve_existing`, `unlink`). The viewer shows them, and no command asks them. D31, #338.
     What speaks for leaving it: the docs say so, and the names tell an agent what the preset intends. *Names run
     on 2026-12-30; that nothing asks them is from reading.*
  25. **Three capability rows have no check.** `dynamic_access`, `mutation` and `contract_override` reach
      `allowed_commands` and nothing else. What speaks for leaving it: they name rules that may come. *From
      reading.*

### `FrameACLViewProfileBuilder`, `FrameACLCommandProfileBuilder`, `FrameACLCodegenProfileBuilder`

- **What it does:** Each keeps the preset builders of one kind by name, and gives a new preset on each
  `build_profile(name)`: four for view and command, five for codegen.
- **Why it's like that:**
  - *A new preset on each call,* so that nothing done with one reaches another, and one kind can gain a preset
    without touching the others (their texts).
- **Who relies on it:** The library only.
- **How it ends:** Each owns its preset builders, which hold nothing, and borrows nothing. The library cleans it
  when the library ends: the map is emptied, then the fields and the lock are dropped. A second call returns; a
  later call raises.
- **What looks odd:** nothing of its own. See 29.

### `_NamedCleanableProfile`

- **What it does:** A typing `Protocol`, private: what the library's helpers need of a preset, a `name` and a
  `cleanup()`.
- **Why it's like that:**
  - *The three preset classes have no common base,* and the helpers need these two things only (its text).
- **Who relies on it:** The type hints of `FrameACLProfileBuilder`.
- **How it ends:** Nobody makes one. It holds nothing.
- **What looks odd:** nothing.

### `FrameACLProfileBuilder`

- **What it does:** The library. It keeps the view, command and codegen presets by name, and the three `precision`
  layers in maps of their own, all built when it's made. `create_profile` puts three presets together.
  `remove_*` takes one out, but never `safe` or `precision`.
- **Why it's like that:**
  - *A set starts from a reviewed preset* (its text).
  - *Why the layers stand in maps of their own:* nobody has written it down. The effect is that one can't be chosen
    as a preset.
- **Who relies on it:** `FrameACLManager` owns one. The containers, checks and compilers borrow it.
- **How it ends:** It owns every preset in it and the three family builders, and borrows nothing. The manager
  cleans it when the manager ends, after the containers. Cleanup cleans the presets, then the family builders, then
  drops the fields and the lock. A second call returns; a later call raises. A container or validator that is made
  without a library makes one, and cleans it. Its maps are read and written under its lock.
- **What looks odd:**
  29. **`use_profile("precision")` raises a bare `KeyError: 'precision'`, and there's no public way to add a
      preset,** though the texts of the family builders say that a deployment can. What speaks for leaving it:
      `precision` is a layer by design, and the presets stay few and reviewed. *The error run on 2026-12-30; the
      missing call from reading.*

### `FrameACLProfile`

- **What it does:** A view preset, a command preset and a codegen preset under one name, with three rulesets of
  extra rules. `Nexus.register_frame_acl_profile` stores it, and Nexus can list, return and remove it.
  `apply_frame_acl_profile` on the builder takes one into a draft.
- **Why it's like that:**
  - *The presets are borrowed and the extra rules owned,* so that ending one composed profile can't take a shared
    preset away from others (its text).
- **Who relies on it:** The manager's registry. No code in `src/` applies one, and the calls that make one have no
  caller.
- **How it ends:** It owns its three extra rulesets and borrows the three presets. Whoever made it ends it, or the
  manager once it's registered: when it's replaced or removed, and when the manager ends. Cleanup cleans the extra
  rulesets, lets go of the presets, drops the fields and the lock. A second call returns; a later read raises.
- **What looks odd:**
  19. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.

### `FrameACLViewConfiguration`, `FrameACLCommandConfiguration`, `FrameACLCodegenConfiguration`

- **What it does:** One revision of one kind: the name and version of the preset, of the `precision` layer if there
  is one, four rulesets of the user's own rules, and where it came from (id, source, previous, time, reason). It
  doesn't hold the preset's rules; they're looked up when it's used. What the records must be is taken from the
  preset and the layer.

  | Class | The user's rulesets | It also holds |
  | --- | --- | --- |
  | `FrameACLViewConfiguration` | world, conduit, spell, member | What the records must be |
  | `FrameACLCommandConfiguration` | world, conduit, spell, member | nothing more |
  | `FrameACLCodegenConfiguration` | world, conduit, spell, capability | nothing more |

- **Why it's like that:**
  - *Each kind has its own history* (2026-04-11, task `refactor_frame_acl_container_to_separate_family_chains`).
  - *A revision carries its own story,* so that a chain is just a list of revisions (their texts).
- **Who relies on it:** The builder, the chain, the bundle, the two checks, the compiler, and three getters of
  `Nexus` (`get_current_view_frame_acl_configuration` and its siblings).
- **How it ends:** It owns its four rulesets, which are copies of what was passed in, and borrows nothing. The
  builder ends it while it is a draft that is discarded; after the commit the chain does, at a trim or when the
  chain ends. Cleanup cleans the rulesets, drops the fields and then the lock. A second call returns; a later read
  raises.
- **What looks odd:**
  13. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  16. **A JSON text that leaves fields out is read as `safe` with no rules of the user's.** A payload that held
      only the detail level turned a `permissive` draft into a `safe` one. What speaks for leaving it: old
      documents still load, and `safe` is the narrowest preset. *Run on 2026-12-30.*

### `FrameACLConfiguration`

- **What it does:** The three kinds of one set as one object, for checking, compiling and installing.
  `Nexus.get_current_frame_acl_configuration` gives one made of copies of the current revisions; its id is made of
  their three ids.
- **Why it's like that:**
  - *The checks need all three together* (its text).
- **Who relies on it:** The two checks, the compiler, `insert_head_frame_acl_configuration`,
  `register_named_frame_acl_configuration`, and each room's copy of its rules.
- **How it ends:** It owns its three revisions and borrows nothing. Whoever asked for it ends it, when done.
  Nexus ends its own after compiling, and each room's copy ends with the room's answer for that world. Cleanup
  cleans the three, drops the fields and the lock. A second call returns; a later read raises.
- **What looks odd:** nothing of its own. See 30.

### `FrameACLConfigurationChain`

- **What it does:** Keeps the revisions of one kind of one set, and which one is current. A new one goes on top and
  becomes current. Beyond the limit the oldest is cleaned: 15, as the container makes it (the container never
  takes the class's own default of 30).
- **Why it's like that:**
  - *The chain owns its revisions, and they leave only at the tail* (the owner, 2026-04-05, epic
    `frame_acl_configuration_chain`).
  - *A copied set starts without a predecessor,* because following it raised at the first trim (0.2.8367, #424).
  - *Why 15:* nobody knows.
- **Who relies on it:** The container.
- **How it ends:** It owns its revisions and borrows nothing. The container cleans it when the container ends.
  Cleanup cleans each revision, then drops the fields and the lock. A second call returns; a later call raises. A
  revision that a trim dropped raises for whoever still holds it. The chain's lock covers head, current and map.
- **What looks odd:**
  20. **15 revisions are kept, and no public call lists them or goes back.** `Nexus` had such calls when a world had
      one chain; they left with the split into three kinds (2026-04-11, commit 43f45c294), and no reason for it was
      found. The container still has `select_current_*` and `rollback_*`, which install an old revision without
      any check, and nothing in `src/` calls them. What speaks for leaving it: rules can be written again. *The
      public calls run on 2026-12-30; the rest from git and reading.*

### `FrameACLContainer`

- **What it does:** Holds all the sets of one world: a chain for each kind and each name. It starts with `default`,
  on `safe`. It has one builder and the two checks. It registers named sets, installs bundles, and tells Nexus
  when something changed.
- **Why it's like that:**
  - *Three histories, not one,* so that one kind can change alone (2026-04-11, as above).
  - *Rooms read `default`* (D45; 0.2.8367, #423). A set with the world's own name is refused, because rooms once
    read a copy under that name, and rules under it would count for no room (#423).
- **Who relies on it:** `FrameACLManager` and its builder.
- **How it ends:** It owns the chains, the builder and the two checks. It borrows the library and the call back to
  Nexus. The manager cleans it when the world is disposed or Nexus ends. Order: the builder with any open draft,
  the two checks, the library only if it made it, the view, command and codegen chains, then the fields and the
  lock. A second call returns; a later call raises. A new world with the same name starts from `safe` again. Its
  lock covers the maps of chains; each chain has its own.
- **What looks odd:**
  7. **A set registered under another name is read by no room,** until a Rift can choose its set (#427). A set
     with the world's name is refused. What speaks for leaving it: it is the half of D45 that is built. *That the
     set is stored, run on 2026-12-30; the rest from reading.*
  14. **`insert_head_frame_acl_configuration` installs the bundle kind by kind,** each checked against the others
      as they are at that moment. When the second is refused, the first is already in use, and the open rooms have
      it. A call that goes through compiles every open room four times. What speaks for leaving it: the error names
      the check that failed. *Run on 2026-12-30.*
  21. **`register_named_frame_acl_configuration` runs no check.** A set that a commit would refuse is stored. It
      also compiles the open rooms anew, though no room reads the set. What speaks for leaving it: nothing reads
      it yet. *Run on 2026-12-30.*
  33. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.

### `FrameACLBuilder`

- **What it does:** The writer of drafts for one world. `begin_view_change` (or command, or codegen) copies the
  current revision of that kind into a draft. The draft takes rule calls, `set_profile_name`, a layer, or a JSON
  text. `commit_change` checks and installs it; `discard_change` drops it.
- **Why it's like that:**
  - *One draft at a time,* so that two writers can't mix into rules that nobody wrote (its text).
  - *The draft is over as soon as the chain holds it,* also when a later step raises. Before that,
    `discard_change()` could clean rules that were in use (0.2.8367, #424).
- **Who relies on it:** The application, through `Nexus.get_frame_acl_builder`, and the three fluent builders.
- **How it ends:** It owns an open draft and borrows the container. The container cleans it when the container
  ends; an open draft is cleaned with it, then the fields and the lock go. A second call returns; a later call
  raises. One lock covers every call, and `commit_change` holds it until the open
  rooms are compiled, so other threads' builder calls for the world wait that long.
- **What looks odd:**
  11. **A commit checks the rules against each other, not against the world.** These pass: a rule that names a
      spell that the world doesn't have, a name that two spells have, or a misspelled key; and the `precision`
      view layer on a world whose spells aren't published as `detailed`. The rules are in use then, and the
      compile raises, for the open rooms and for every new room on that world. With a room open, the commit itself
      raises that `ValueError`, which reads like a refusal. A commit that takes the layer out repaired it; a rule
      has to be overwritten by its name (18). What speaks for leaving it: rules can be written before their spells
      are bound. *Run on 2026-12-30.*
  12. **A rule that names a spell which is later disposed does the same:** no room on the world can be compiled
      until the rule is changed. What speaks for leaving it: a rule that silently covers nothing would be worse.
      *Run on 2026-12-30.*
  15. **A JSON text that doesn't parse leaves the draft dead.** The old draft is cleaned before the text is read.
      `commit_change` then raises "already cleaned", and a new change is refused until `discard_change`. What
      speaks for leaving it: a discard clears it. *Run on 2026-12-30.*
  32. **A draft committed after another install undoes it.** `insert_head_frame_acl_configuration` doesn't go
      through the builder. A world description that it had hidden showed again after the older draft's commit,
      without a word.
      What speaks for leaving it: the last write wins, and it's one application that writes the rules. *Run on
      2026-12-30.*

### `FrameACLViewBuilder`, `FrameACLCommandBuilder`, `FrameACLCodegenBuilder`

- **What it does:** The calls that change a draft. Each rule call upserts one rule and returns the builder.

  ```python
  rules = nexus.get_frame_acl_builder("shop")
  draft = rules.begin_view_change()
  draft.deny_conduit_policy()
  draft.commit_change()
  ```

  | Class | Levels of its general calls (`set_..._operation`) | Removes |
  | --- | --- | --- |
  | `FrameACLViewBuilder` | world, conduit, spell, member | a member rule |
  | `FrameACLCommandBuilder` | world, conduit, spell, member | a member rule |
  | `FrameACLCodegenBuilder` | world, conduit, spell, capability | a capability rule |

  Their short calls:
  - view: visibility, description, conduit policy and peer links, spell details, a member name or pattern;
  - command: open or close each level; read, call, write and dunder on members;
  - codegen: imports, import roots, module roots that may be created, builtins, reflection, dunder names,
    nested codegen.

  The codegen builder gathers roots and builtin names into one rule for each list.
- **Why it's like that:**
  - *Typed calls,* so that a draft can be read before it's installed (their texts; 2026-04-25, epics
    `implement_view_and_command_acl_fluent_builders` and `implement_codegen_acl_fluent_builder`).
- **Who relies on it:** The application.
- **How it ends:** Each holds its id and a lock and borrows the generic builder. Its cleanup only lets go of the
  builder, then the fields and the lock; it neither discards nor commits. Nothing in `src/` calls that cleanup, so
  the object goes when the caller drops it. A second call returns; a later call raises.
- **What looks odd:**
  17. **Without `rule_name`, a rule is named after its operation, so a second one replaces the first.** Two
      `deny_member_name` calls keep the last one. Two spell rules that differ only in the spell keep the last one.
      On #428 (2026-12-30); the guide says to name them. What speaks for leaving it: the same name is how a rule is
      changed. *Run on 2026-12-30.*
  18. **No call removes a rule about the world, a conduit or a spell;** only member and capability rules have one.
      What speaks for leaving it: the rule can be overwritten by its name, and the draft gives its rulesets. *From
      reading.*

### `FrameACLValidator`

- **What it does:** Checks a bundle. At a commit: the user's rules use known operations, member rules name a
  member, lists of roots and builtins are well formed, preset versions match, and the preset's own check passes.
  At a compile: the published records have the right version and detail, and each spell rule that names a spell
  names exactly one. The presets' own checks are functions under `validator/profiles/`:

  | Module | What it refuses |
  | --- | --- |
  | `view/safe_strategy.py` | Allowing what `safe` hides, or a dunder member |
  | `view/precision_strategy.py` | A revision that doesn't ask for `detailed` records |
  | `command/safe_strategy.py` | Allowing a member call, write or dunder access |
  | `command/precision_strategy.py` | Nothing (see 30) |
  | `codegen/safe_strategy.py` | Allowing most of what `safe` denies (below) |
  | `codegen/precision_strategy.py` | Allowing local creation |
  | `common.py` | Nothing; used by the presets without a check |

  `codegen/safe_strategy.py` refuses a user allow of: link, unlink, lesser conduits, transfer, local creation,
  method calls, attribute reads and writes, imports and import roots, builtin names, dynamic access,
  mutation, contract override, unsafe reflection and dunder access.

- **Why it's like that:**
  - *Two checks:* this one asks whether the bundle is well formed, the next whether the three kinds agree (text).
  - *A preset's check is a function chosen by a name on the preset,* so that the validator has no branch for each
    preset (2026-04-11, the precision task).
  - *Records carry a version and a detail level* that the view rules require (2026-04-06, task
    `implement_descriptor_acl_payload_contract_validation`).
- **Who relies on it:** The container at each change of a kind, and the manager before each compile.
- **How it ends:** It owns the world's name, three maps of checks and the last id. It borrows the library (and
  cleans one only if it made it). The container cleans it when the container ends: the library if owned, then the
  fields and the lock. A second call returns; a later call raises. Its lock covers a validation.
- **What looks odd:**
  30. **Code that does nothing.** `_validate_safe_view_configuration` and `_validate_safe_codegen_configuration`
      have no caller. `_assert_safe_builtins_not_reallowed` can never raise, because the check before it refuses
      every builtin allow. The command `precision` check returns without checking anything. Without a caller in
      `src/`: `validate_noop_profile_descriptor`, `_collect_effective_operation_effects` (compiler and cross-check),
      `FrameACLConfiguration.create_default`, `from_json_configuration_string` and `set_json_configuration_string`,
      and the manager's calls that compose and register presets. The chain and the container use `hasattr` on our
      own classes, and several modules import one name twice. What speaks for leaving it: harmless today. *From
      reading.*

### `FrameACLSetCompatibilityValidator`

- **What it does:** Reads preset, layer and user rules by operation, without their conditions. One error: command
  rules allow something on members while spells aren't open. Warnings: a level that is shown and not open, or the
  other way; members shown without actions, or actions without shown members; codegen allowing an action that
  command members don't.
- **Why it's like that:**
  - *A second check over all three kinds* (the owner, 2026-04-11, task
    `add_frame_acl_set_compatibility_validator`): errors only for contradictions, warnings for the rest.
- **Who relies on it:** The container.
- **How it ends:** It owns its last report and borrows the library. The container cleans it when the container
  ends: the report first, then the fields and the lock. A second call returns; a later call raises. Its lock covers
  a validation.
- **What looks odd:**
  2. **A spell can't be closed to commands.** Every preset allows an action on members, so any `enable` deny on
     spells is refused, also for one named spell: "command.member enables actions while command.spell does not
     enable spell access". #590 found the same with every member action denied; #428 point 2. What speaks for
     leaving it: it guards against rules that allow actions on spells that nothing can open. *Run on 2026-12-30.*
  3. **A spell that is hidden from view stays open to commands.** The two kinds are separate, the check compares
     whole levels only, and a difference is only a warning: with one of two spells shown, both stayed open. #419,
     #428. What speaks for leaving it: view may be narrow and commands wide, on purpose. *Run on 2026-12-30.*
  22. **The warnings go nowhere.** They stand on the report, which nothing in `src/` reads and no public call
      gives. The default set earns one at every change ("command.member permits actions while view.member does not
      expose members"), because the view presets only deny members. What speaks for leaving it: a warning mustn't
      block. *Run on 2026-12-30.*

### `FrameACLSetCompatibilityReport`

- **What it does:** Holds the warnings and errors of one check, as text.
- **Why it's like that:**
  - *Plain text only,* so that it can outlive the rules that it describes (its text).
- **Who relies on it:** The check, which raises from its errors.
- **How it ends:** It owns two lists and borrows nothing. The check that made it cleans it at its next run or when
  the check ends, so a held `last_report` can be cleaned under its holder: the lists, then the fields and the lock.
  A second call returns; a later read raises.
- **What looks odd:** nothing of its own. See 22.

### `FrameACLCompiler`

- **What it does:** Turns one bundle and the world's published records into the compiled answer. How the rules
  become an answer:
  - A revision names a preset, may name the `precision` layer, and carries the user's own rules.
  - For each level, the allows of preset, layer and user are added up, and so are the denies. Several rules of the
    user's add up in the same way; two with one name are one rule (17).
  - Something is allowed when an allow says so and no deny does. Which of the three a rule came from doesn't
    matter. So a user's allow can't undo a preset's deny, but for builtin names (10), and a user's deny holds where
    the rule is read at all (see 1, 5 and 6).
  - A rule about spells may name which: `spell_name`, `binding_name`, `spellframe`, `spell_id` or
    `spell_index_id`. For `visible` and `enable`, see 5. For the other operations, a naming rule counts for its
    spell only.
  - Import roots: the allow lists narrow one another, and the deny lists add up (context docs). Rules about which
    modules a room may create work the same way (D-20).
  - Conditions on world and conduit rules are ignored (23). Member rules aren't compiled at all (1, 6).

  A compile happens when a room links a world, after every committed change, and at
  `refresh_runtime_projections()`. See "The life of a rule change".
- **Why it's like that:**
  - *It never changes the records,* and it reads preset, layer and user together, because the user's rules alone
    would say far less than what applies (its text).
  - *A rule above closes everything below it* (D50; 31 says where it doesn't).
- **Who relies on it:** `Nexus`, once for each room, world and refresh.
- **How it ends:** It holds its id and a lock and borrows the library; the work is done by functions without state.
  Nexus makes one for each compile and cleans it right after, also when the compile raises: it lets go of the
  library, then drops the fields and the lock. A second call returns; a later call raises.
- **What looks odd:**
  5. **A rule that names one spell can hide every spell.** For `visible` (view) and `enable` (command), once one
     rule names a spell, only naming rules count. A deny by name then leaves no spell, and a rule about all spells
     isn't read any more: "hide all spells, show `Vault`" shows `Vault`. #428 (2026-12-29); the signed design says
     that a rule which names a spell closes that spell only. What speaks for leaving it: an allow by name that
     opens only what it names is wanted (signed, #428). *Run on 2026-12-30.*
  8. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  9. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  10. **`allow_builtin_names` takes a name off the preset's deny list.** Under `hybrid`, after
      `allow_builtin_names("eval")`, room code ran `eval`. `safe` refuses such a rule. The context docs state it.
      What speaks for leaving it: the application has to write it, name by name. *Run on 2026-12-30.*
  23. **A condition on a world or conduit rule is ignored.** A command deny for a conduit named `no-such` closed
      all conduits. What speaks for leaving it: an ignored condition on a deny closes more, not less. *Run on
      2026-12-30 (conduit); the world from reading.*
  31. **A closed level doesn't close what's below it.** Conduits that are hidden from view leave the spells shown,
      and the conduits stay open to commands. Nothing refuses a rule that opens what a higher one has closed. D50;
      the signed design says that it isn't kept today (#425). What speaks for leaving it: a spell isn't part of one
      conduit. *The conduits run on 2026-12-30; the missing refusal from reading.*

### `CompiledFrameACLAccessSurface`

- **What it does:** Holds the answers for one world, as plain values. All its fields, and who reads them:

  | Field | What it holds | Read by |
  | --- | --- | --- |
  | `frame_name` | The world | Nothing; only copied (26) |
  | `configuration_id` | The three revision ids | Shown by `describe_frame_access_contract` |
  | `view_profile_name`, `view_profile_version` | The view preset | Shown there |
  | `codegen_profile_name`, `codegen_profile_version` | The codegen preset | Shown there |
  | `codegen_imports_enabled` | Whether `import` is allowed | The room code checks and builtins |
  | `allowed_import_module_roots` | The roots that the lists allow | The same |
  | `denied_import_module_roots` | The roots that are refused | The same |
  | `denied_builtin_names` | Builtins that are refused and taken away | The same |
  | `static_only_denied_builtin_names` | `__import__`, refused when written, kept for `import` | The room code checks |
  | `generation_module_roots` | Where a room may create modules; no value: no namespace rule | `materialize_codegen` |
  | `denied_generation_module_roots` | Where it may not | `materialize_codegen` |
  | `codegen_unsafe_reflection_allowed` | Unsafe reflection | The room code checks |
  | `codegen_dunder_access_allowed` | Dunder names | The room code checks |
  | `codegen_recursive_codegen_allowed` | Nested codegen | The room code checks |
  | `command_frame_enabled` | Commands may touch the world | The commands |
  | `enabled_conduit_ids` | Conduits open to commands: all or none | The commands |
  | `enabled_spell_index_ids` | Spells open to commands, by index | The commands |
  | `allowed_kinds` | Which of world, conduit and spell show at all | The viewer |
  | `frame_payload_fields` | The fields of the world's description, ten or none | The viewer |
  | `visible_conduit_ids` | Conduits shown | The viewers |
  | `conduit_payload_sections_by_id` | For each: name and state, policy, peers | The viewers |
  | `visible_spell_keys` | Spell records shown | The viewers |
  | `spell_payload_sections_by_key` | For each: which of seven parts | The viewers |
  | `visible_spell_index_ids` | Indexes of the shown spells | Nothing; only copied and filtered (26) |
  | `allowed_commands` | Operation names that codegen rules allow | Shown only (4) |
  | `metadata` | Preset names and counts | Shown by `describe_frame` |

- **Why it's like that:**
  - *Readers get answers, not rules,* so that none can change a rule while asking it. An answer is replaced as a
    whole, never edited (its text).
- **Who relies on it:** The viewers, the command classes and the codegen engine of each room.
- **How it ends:** It owns tuples and three maps and borrows nothing. Each room's three answers for a world (view,
  command, codegen) hold their own copies, and clean them when a new compile replaces them or the room ends. Nexus
  cleans the original once the copies are made. Cleanup clears the maps, then drops the fields and the lock. A
  second call returns. A read that meets a replaced one raises "already cleaned", and a retry reads the new one
  (the owner, 2026-11-08). See 34.
- **What looks odd:**
  26. **Two fields are read by nothing** (`frame_name`, `visible_spell_index_ids`), and several are only shown.
      What speaks for leaving it: they're cheap, and an agent can use what is shown. *From reading (a search of
      `nexus/`).*
  27. **A bind doesn't compile anything.** A spell that was bound after a room linked the world is neither shown
      nor open to commands until the rules are compiled again: two spells before
      `refresh_runtime_projections()`, three after. What speaks for leaving it: a bind stays cheap, and a room can
      ask. *Run on 2026-12-30.*
  34. **The static room's viewer makes a new filtered copy each time it asks, and nothing ends those copies** (D57,
      D64). What speaks for leaving it: a copy holds plain values only. *From reading
      (`rift/frame_viewer/static_frame_viewer.py`).*

### `FrameACLManager`

- **What it does:** Keeps one container for each world, the library, and the registered composed profiles. The
  Nexus core canvas (#448) has the same class; this is the part that the rules need.
- **Why it's like that:**
  - *Three kinds for each world,* so that one can be wide while another is narrow (its text). A world can have
    several sets (D45).
- **Who relies on it:** `Nexus` only.
- **How it ends:** It owns the containers, the composed profiles and the library, and borrows the call back to
  Nexus. Nexus cleans it when Nexus ends, after the gate controller and before the descriptions of the worlds. It
  cleans the containers, then the composed profiles, then the library, and lets the callback go. A world
  that is disposed loses its container at once. A second call returns; a later call raises. Its lock covers its
  maps.
- **What looks odd:** nothing new here. The Nexus core canvas has two (its 22 and 23).

## The life of a rule change

| Call or event | What happens |
| --- | --- |
| `Nexus.get_frame_acl_builder(world)` | The container is made if there is none, with `default` on `safe` |
| | The world's one builder comes back |
| `begin_view_change`, `begin_command_change`, | A draft: a copy of the current revision of that kind |
| `begin_codegen_change` | One draft at a time for a world; a second raises |
| Rule calls, `use_profile`, a layer | The draft changes. Nothing is in force |
| `commit_change` | The draft and the two other current kinds are checked as one bundle |
| | A refusal raises and keeps the draft |
| | Then the draft goes on top of its chain and is current |
| The same call, next | Each room that has linked the world: its gate is closed and waited for (30 s by |
| | default), the rules are compiled anew, the gate opens |
| A call that arrives meanwhile | It waits at the gate, or is refused when the gate is set to raise |
| A compile (one room, one world) | Copies of the three current revisions, checked against the published |
| | records, compiled; the room keeps three copies of the answer. When the check raises, see 11 |
| A room doesn't drain in time | No room is compiled and the call raises. The rules are in force: new rooms |
| | get them, open rooms keep the old ones until `refresh_runtime_projections()` |
| A commit from a thread that is inside | It can't drain, so the same happens (run on 2026-12-30, with the |
| a room of that world | room's own gate ticket) |
| Compiling one room raises | The rooms after it aren't compiled (the method's text) |
| A room ends while this runs | It's left out (#495) |
| Nexus is off; a gate was closed by hand | Points 1 and 2 of the Nexus core canvas |
| `discard_change` | The draft is cleaned; nothing else changes |
| `insert_head_frame_acl_configuration` | No draft. Installs into `default`, kind by kind (14) |
| | A draft that is open is older from then on (32) |
| Two installs on two threads | No lock covers the three kinds, so the result can mix the two (from reading) |
| `register_named_frame_acl_configuration` | Stores a set under a new name (7, 21) |
| A room links a world | That world's rules are checked against its records; then every world of the |
| | room is compiled |
| A bind, or a new version | Nothing is compiled (27) |
| The refresh gate is switched off, or a | The read can raise "already cleaned". It changed nothing, and a |
| link compiles during another thread's read | retry works (the owner, 2026-11-08) |
| The world is disposed | Its container is removed and cleaned, with any open draft; a new world of the |
| | name starts from `safe` |

## What the owner added

On 2026-12-30: the policy engine, which works the rules out, is taken as finished. Its outcome should be worked out
once, as a layer that says what a room has, so that no command applies the rules itself. Not built.

On 2026-12-30, signed in the Nexus design patch, and not built in the pushed code: a policy does what its name says
in every call of the room, and a call that can't take hold raises; a rule that names one spell closes that spell
and no other (5); a hidden spell gives no description and no live object; the preset `safe` stops attribute writes
and dunder access, and method calls stay (1, #419).

**Still to work out,** by the team:

- Which of a ready-made profile's member rules are enforced (the owner has decided `safe`; method calls stay
  allowed under it) (#419).
- Whether a spell hidden from view is closed to commands too. The signed design says that a hidden spell gives no
  live object; it doesn't say in so many words that every command refuses it.
