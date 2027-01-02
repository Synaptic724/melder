"""
GENERATED BUILD ASSET - DO NOT EDIT MANUALLY.

Verbatim text of `context_compass/system_docs/src_architecture.md`,
captured at build time so an installed melder can serve it without the
repository present.

Imported LAZILY - only when something actually slices this document.
`LINE_COUNT` and `CONTENT_SHA256` are the same proof the index carries,
repeated here so a consumer can verify without loading the manifest.

Regenerate with:
    python src/melder/_build_assets/_build_asset_runner.py
"""

DOCUMENT_FILE = 'src_architecture.md'
LINE_COUNT = 7644
CONTENT_SHA256 = 'a621a0a56c7b2da4064122f26f97c629b8828ea9ef8b2ba6e2f0a21f415a8768'

TEXT = """# Src Architecture (C4)

## What Melder Is (Read This First)

Melder is not a DI container. The beginner docs start with `bind`, `conjure` and `meld`, so it looks like one:
dependency injection is the first thing a new user touches, and it is one capability of Melder, not what Melder is.
Melder is a runtime that agents live in and build in (owner, 2026-10-15). Read every other section of this document,
and judge every behaviour of the code, through this picture.

### How Melder Is Used

- Agents load their world into the Python runtime and work inside it. They bind objects as spells, meld them in
  conduits, try them, change them, bind new versions and notch to the one they want, tear scopes down, record the
  blueprint and build the next thing. The iteration happens in the runtime, not outside it.
- Many agents work at once, each in its own conduits, sharing through links, contracts and clusters and handing
  work to each other by ownership transfer. Several agents can iterate on the same object: each notch moves the
  active version, the borrowers linked to the index follow it and rebuild, and nobody's existing objects are taken
  away. After five or ten versions the subsystem converges on the object the agents want.
- Versions are first-class. A spell index holds a lineage of versions and a notch only moves which one is active.
  MutationResearch records the versions (lanes, nodes, history), compositions pin specific member versions
  together, and the creation stores key objects by version id, so a `unique` spell can have one live object per
  version - several singletons at once, by design.
- Agents can build the subsystem they are sitting in: codegen rooms (Nexus, Rift, RiftSpace) run agent-written code
  against the live world under ACL profiles, and MutationResearch keeps the history of what changed.

### Runtime Model: Structure Is the Contract

Owner ruling (2026-10-14). Melder is a runtime that agents work inside, not a container that owns every object it
hands out.

What must be correct is the structure: bindings, spell indexes and their versions, which conduit owns which spell,
contracts and links, lineage and clusters, verdicts, and the record the Crystallizer keeps of them. That is what
Melder validates, gates, records and restores; a restore rebuilds structure with fresh identities and no saved
application objects.

Generated objects are working material. An object may be superseded by a newer version, left pending after a
transfer or a contract change, or kept by application code after Melder lets go of it, and agents clean such objects
up when they choose. Melder's infrastructure cleans up its own state: a store disposes what it records when it ends,
a scope teardown ends its stores, and a purge disposes what it retires. A root's teardown cleans only what the root
holds (owner, 2026-10-18): what its stores record and what its managed pools keep - their idle objects and the
children recorded with their objects, out ones included; an object a holder leased from a pool stays that holder's
(Operational Invariants). It does not police userland objects: it does
not dispose an object because something else changed (a transfer, a contract change, a removed definition), and an
object it lets go of is not a leak. A transfer hands over stewardship, not a working setup (Sequence: Transfer Spell
Ownership).

So a defect is structure that is wrong or stuck: a record that names the wrong owner, so the wrong teardown disposes
an object (a cluster's shared object recorded in its leader's store), or state an agent cannot get past (a torn-down
root still recorded in its cluster). An object that still references something its owner has since disposed - after
a transfer, a contract change or a teardown, or a holder whose `many` dependency the scope that built it disposed - is
pending work for the agent, not a defect.

Do not judge Melder by DI-container rules - one live instance per type, every object torn down with its scope, the
newest version replacing the old. Old versions staying alive, objects left pending after a transfer or a contract
change, and a borrower rebuilding after a notch are features. Read the code path before calling anything a bug,
and ask the owner when the intent is unclear.

## Metadata
- Doc ID: ARCH-SRC-2026-01-17
- Status: in_progress
- Owner:
- Created: 2026-01-17
- Updated: 2026-12-24T13:50:23Z
- History: git keeps it, not this document. Commit d404fbac4 holds the hand-over notes that were taken out on
  2026-12-24 (GitHub #401), a8a33d17a the document before the trim of 2026-12-11, and 9f240166f before the trim of
  2026-10-24. The release notes in `release_docs/` say what each release changed.

## Scope and Intent
This document describes the Melder core architecture at the C4 level for
`src/melder`. It focuses on system boundaries, runtime entrypoints,
boot/configuration sequencing, and execution lifecycle for dependency
resolution and cleanup. It is intended to stand on its own after context
compaction.
Melder is framed here as a Dependency Graph Runtime (DGR) with DI-style
binding and resolution as a subset capability.

In scope (core runtime):
- Spellbook binding and conjure pipeline.
- Aether global singleton and per-frame state.
- Conduit runtime (normal and lesser), contracts, and policies.
- SpellCompiler phases and validation pipeline.
- Meld resolution runtime and Creations lifecycle manager.
- Control-plane state (SpellSystemStates, risk, change control and change records, incidents).
- Logging and cleanup contracts.

Out of scope:
- Tests and examples.
- JSON sidecar metadata files (`__*.json`).
- External docs beyond the codebase.

## Indexing

This document is AUTHORED. Nothing generates its prose. Its only generated
companion is its index, `src_architecture_index`, rebuilt in the SAME pass as
any edit. The index lists every section's line range and name, plus a staleness
proof of this document (`line_count`, `line_ending`, `content_sha256`). Consume
it by slicing a named section rather than reading this document whole, and
recompute the staleness proof before trusting any range.

Format rules the index depends on, and which this document obeys:
- exactly one H1 (the document title)
- the navigable unit is H2 `## <Concern>`, at consistent depth
- section names unique and stable - index rows are selected BY NAME
- NO container headings: every H2 here is a selectable concern, so there is no
  wrapper heading to select by mistake

An index records `line_count`, `content_sha256`, and `line_ending`. Insert one
line near the top and every range below it is wrong while the index still parses
and still returns content - the WRONG content, confidently. On mismatch: STOP,
regenerate, never eyeball an offset.

The commands that rebuild, slice and check the index belong to the documentation
tooling, which does not ship with this document.

### Verifying the `path:line` citations in this document

The index checks this document's structure, not the `path:line` citations in its `EVIDENCE:` blocks, and those rot
silently when code moves: the file keeps existing, the citation keeps parsing, and it points at the wrong code. The
citation check - every cited file exists and every range lies inside it - is kept once, in src_components' Indexing
section, and covers this document too. In-bounds is necessary, not sufficient: open a citation you rely on, confirm
the symbol is there, and cite a function by its `def` line.

## DO NOT ASSUME / Unknowns Gate
Rule: No Unverified Claims.
Any statement that is not directly supported by evidence must be treated as UNKNOWN.

Evidence means at least one of:
- A specific source file reference (preferred: file + symbol/method/class name).
- A citation to an explicit, already-verified artifact (e.g., a prior approved doc section).

If not evidenced => UNKNOWN.

UNKNOWN items must be explicitly labeled UNKNOWN (or added to the Unknowns section).
UNKNOWN items must be investigated by reading the relevant source(s).
If investigation cannot be completed (missing source access, ambiguity, or time),
the item must remain UNKNOWN and must not be promoted to fact.

No reasonable assumptions.
Do not infer behavior from naming, patterns, conventions, or typical frameworks.
Only the code/docs count.

When unsure:
- Mark it UNKNOWN.
- Identify the most likely evidence target (file + symbol).
- Investigate, then update the doc (or leave it UNKNOWN).

## Unknowns
This section is a living list of claims currently not backed by evidence.
Each item must include:
- What is unknown.
- Why it matters (impact).
- Where to investigate (file(s) + symbol(s)).
- Current status (uninvestigated / investigating / blocked).

- PERMANENTLY REMOVED. These do not exist in `src/melder` and their absence is intentional, so do not treat a failed
  search for them as a gap: `meld/contracts/mutation_contract.py` (`MutationContract`, `MUTATION_CONTRACT_DISABLED`);
  the `structure_profiles` subsystem; the `spell_examiner` AI-profile files (live profiles are `binding_profile.py`,
  `general_profile.py`, `detailed_profile.py`, and `spell_compiler/profiles/resolution_profile.py`);
  `rift_event_configuration.py`; `phase12_*_executor.py`; `MeldGate` / `MeldGateController` (superseded by
  `utilities/synchronization/creation_gate.py` and `creation_gate_controller.py`); `SpellCrafter` (renamed
  `SpellCompiler`); `Configuration` (renamed `SpellbookConfiguration`); `Pack` and `Package` with
  `utilities/helpers/package.py` (0.2.8321, #353: `from melder import Pack, Package` raises ImportError; bind
  arguments with `functools.partial` or a plain callable). A path sweep and a symbol sweep are DIFFERENT CHECKS. A
  path resolves whenever the file exists, which stays true through every rename INSIDE that file, so a green path
  sweep says nothing about whether the symbols are real. Both were re-verified as of 2026-08-02 - paths via the graph
  join, symbols against an index of every `class` and `def` in `src/`. Do not widen a future stamp beyond what was
  actually run.

- UNKNOWN: Producer call sites for advanced state flags `SpellState.contract_violation`,
  `SpellState.mutation_candidate`, `SpellState.mutation_quarantined`, and `SpellState.mutation_failed` are not
  verified in runtime code. Why it matters: These flags/reasons exist in DevOps state enums and are used for
  diagnostics/governance, but missing producers make state semantics ambiguous during incidents and mutation rollout.
  SpellContract behavior is known: its contract-unvalidated paths are evidenced in
  `src/melder/aether/spellbook/spell_compiler/validation/strategies/contract_provider_presence_strategy.py`,
  `src/melder/aether/spellbook/spell_compiler/spell_compiler.py`,
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py`,
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py`, and `src/melder/aether/conduit/meld/meld.py`. Where to
  investigate: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py`,
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py`. Producers for these flags
  belong to the future MR runtime-seam slice (select/staged/promoted acts), not to any existing code path. Current
  status: blocked (producers await the MR runtime-seam slice; follow-up stories:
  `STORY-2026-02-13-spellstate-advanced-flag-producers`, `STORY-2026-02-13-mutation-research-runtime-wiring`).

- UNKNOWN: whether two patch releases of one Python minor give a class one spell_id. The digest reads instruction
  streams, constant and name tables and, for a class that holds one, a standard-library function's code, and the
  interpreter's cache tag names the minor only (cpython-314), so two patch releases agree exactly when they compile
  the same instructions for the code the digest reads. Measured on one release: 3.14.7's free-threaded build with
  the GIL off and on and its GIL build agree byte for byte over 788 targets (every class and plain function of
  `src/melder`'s importable modules and four user-like classes), and -O moves 8 of them (code that asserts). Why it
  matters: a creation cache or a record keyed by a spell_id goes cold, or a restore maps every id, when a patch
  release changes the compiled code. Where to investigate:
  `src/melder/aether/spellbook/bind/spell_code_digest.py:SpellCodeDigest._code_digest` with the same targets
  digested on two patch releases. Current status: uninvestigated (one patch release installed).

- RESOLVED at 0.2.8336 (C14 of GitHub #209): why a borrower's consumer that melded while the borrower held no active
  copy of a linked index stayed on UnresolvedInputError ("nothing registered provides it") after the lender's notch
  handed the borrower a version again. Measured on 0.2.8330 after a `cleanup_spell` landed inside a failing notch, and
  on 0.2.8335 - that path gone since C15 - through a version grant notched away and back, both with the GIL off: a
  consumer bound after the notch back resolved the version, the stale one did not. The cause: making a parked
  borrowed copy active again (`Spellbook._reactivate_contracted_spell`) marked only the copy's SpellContract
  consumers (rule 2), while a consumer that Phase 4 refused waits under the copy's frame key, which only an added
  copy announced (`Spellbook._add_contracted_spell`). Since 0.2.8336 a reactivation announces the same keys (Failure
  Modes, the borrower reactivation entry).
  EVIDENCE: src/melder/aether/spellbook/spellbook.py:1980-2096 (`_reactivate_contracted_spell`) and
  `tests/component/melder/aether/conduit/test_conduit_component_reactivated_grant_wakes_refused_consumer.py`.
- `new_ulid()`'s per-thread minting off Windows (0.2.8326, #360). What is unknown: whether Linux and macOS show the
  contention the change removes - the shared pair table's reference count and `os.urandom` slowing down on many
  threads - and the gain it measured on Windows (32 CPUs); and the fork hook's test has not run here, since Windows
  has no `os.fork`. Why it matters: the measured speed-up, and the fork guard's proof, are from one platform. Where to
  investigate: `tests/unit/melder/utilities/helpers/test_ulid_factory.py`
  (`test_new_ulid_in_a_forked_child_never_reuses_its_parents_batch`, which runs where `os.fork` exists) and
  `src/melder/utilities/helpers/ulid_factory.py:new_ulid` timed at 1 and 16 threads with the GIL off. Current status:
  uninvestigated (CI runs the fork test on Linux and macOS).
- RESOLVED at 0.2.8336 (C13 of #209): what read the Aether configuration once Nexus had created the first frame of
  an unconfigured Aether. That path sealed nothing until 0.2.8336, so with nothing installed no configuration was
  installed or frozen while frames existed. Since 0.2.8336 `Aether._create_frame` seals the first frame as
  `_ensure_frame_locked` does, so once any frame exists a configuration is installed and frozen and
  `Aether.configuration` is never None (Failure Modes, the C13 entry).
- What repairs an ACTIVE version that a failed ownership transfer's rollback left in the target Book (C11 of #209).
  The report lists it (`left_in_target`, state "active") and names no repair: only a parked version left there was
  probed, and its repair is the target conduit's `cleanup_spell(spell_id=...)` (Failure Modes, the incomplete
  transfer rollback entry). Why it matters: an incident an agent cannot act on. Where to investigate:
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._parked_repair` and
  `TransferOfOwnership._rollback_spellbook_move`, with a probe whose move back of the active member fails. Current
  status: uninvestigated.
- Whether a real notch reaches the direct meld's known limit (0.2.8335, GitHub #372): a notched version with no
  Phase-5 root blueprint of its own, whose spell-level verdict a consumer's target pass already stamped `valid` and
  which `flag_dependencies_without_own_plan` skipped, so its direct meld runs no pass and never publishes the
  root-level verdict its notch gated; its `validation_required` incident then stays open until
  `devops_validate_pending` in a Nexus capability or codegen room runs its full check (`Conduit._validate_pending`;
  the capability room's since 0.2.8339, a codegen room's alone at 0.2.8338, the public `Conduit.validate_pending()`
  from 0.2.8335 to 0.2.8337; Sequence: Incident Lifecycle, step 5). The component test that pins it writes the
  notch's root-level mark itself. Why it matters: an incident that a meld never resolves holds the Book's flag up.
  Where to investigate: `src/melder/aether/conduit/meld/meld.py:Meld._ensure_resolution_resolvable` and
  `Meld._ensure_runtime_resolution_ready`,
  `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.flag_dependencies_without_own_plan`,
  with a probe that notches a consumed existing-object version and melds it directly. Current status: uninvestigated.
- Whether any path publishes a resolution verdict for an old spell id of a removed lineage (0.2.8335): the registry's
  spell-id map can still name a cleaned state for an earlier selected id, and since the publishers stopped swallowing
  errors such a publication raises AttributeError into its publisher instead of being dropped. Why it matters: a
  check that raises where it used to pass. Where to investigate:
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates.get_by_spell_id`
  and `SpellSystemStates.unregister_index`, with `RiskManager._apply_resolution_verdict`. Current status:
  uninvestigated.
- Two smaller points of the 0.2.8335 change, read but not run: whether the phase scheduler wraps an error of Phase 6's
  verdict recorder in PhaseExecutionError on its way to the check's caller
  (`src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem._run_scheduler_with_phases`), and
  how the hosted logging provider routes the RiskManager's new logger groups (`dev_ops`, `risk`)
  (`src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:RiskManager.__init__`). A change record
  reads a spell or index id only under the metadata keys `spell_id`, `spell_index_id` and `index_id`, so a verb that
  names them under other keys records None (`TransactionMediator._change_record_for`). Current status:
  uninvestigated.
- RESOLVED at 0.2.8340 (GitHub #209; patch plane_load_claims_2026_12_17): the two points the 0.2.8336 fixes of C13
  and C14 left out, read but not probed until 2026-12-17. (1) `Aether._create_frame` inserted its frame with no
  FRAME_CREATE plane claim, and no load held a plane claim at all: `Aether._ensure_frame` opened FRAME_CREATE on every
  call not already inside a plane session, existing frame or not, but nothing outside the plane began CHECKPOINT_LOAD
  or FORMATION_LOAD, so a frame born on another thread inside a load's span could decide the restored world. Probed
  on 0.2.8339 (#209 notes 7816235598 and 7822155699): a first frame born there sealed the spell-id regime before the
  load's `aether_configuration` stage, so a record binding one spell id in two frames under per-frame ids failed
  ("binds one spell id in two frames"); Nexus's `create_dynamic_frame` of a recorded name froze Nexus's posture on the
  frame before the frames stage, so the restored root ran under it and Nexus's root joined the frame; and a frame
  frozen under another posture before the load kept it with no report. Since 0.2.8340 a load holds its plane claim
  for its whole span, a frame birth that starts on another thread takes FRAME_CREATE through either of Aether's doors
  and waits for it, and the restore reports a recorded posture it did not apply (Operational Invariants and Failure
  Modes, the plane load claims entries). One gap stays known and not fixed: frame births share their claims, so a
  birth whose claims a sibling birth's end released can still land inside a load (Failure Modes, the shared
  frame-birth claims entry). (2) Probed on 0.2.8339, no defect (#209 note 7816242425): a borrowed copy is parked only
  inside a lender's notch - its borrower fan-out or that fan-out's undo - and the notch's dependent walk (D2) is
  seeded with the notched index; Phase 3 records each gathered collection member as a dependency, which files a
  `list[...]` consumer as a reverse dependent of the member's lineage - the lender's index for a borrowed copy, as
  the probe measured - so the walk marks every list consumer that gathered the copy (`gated`,
  `impacted_by_dependency`) and its next meld re-plans without it. Making the copy active again announces its frame
  key (a framed copy's type key too) to the Book's collection watchers, under which every list consumer registers,
  so all of them re-plan with it (C14). An instance already built keeps the list it was built with.
  EVIDENCE:
  - src/melder/crystallizer/crystal_loader_system/crystal_loader_system.py:315-385
    (`CrystalLoaderSystem._held_plane_claim`)
  - src/melder/aether/aether.py:1321-1413 (`Aether._ensure_frame`) and :1596-1673 (`Aether._create_frame`)
  - `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`
  - src/melder/aether/conduit/conduit.py:6377-6633 (`Conduit.notch_spell`) and :7358-7386
    (`Conduit._undo_borrower_fan_out`), the only paths to the park (`Spellbook._inactivate_contract_spell`, through
    `Conduit._deactivate_borrowed_spell` and `ConduitWard._emit_index_notch`)
  - src/melder/aether/spellbook/spellbook.py:4776-5026 (`Spellbook._apply_notch`; the D2 seed at :4954)
  - src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:1703-1738 (the dependency ids) and
    src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:970-1050
    (`SpellSystemStates.update_dependencies`, the reverse edges)
  - src/melder/aether/spellbook/spellbook.py:1980-2096 (`Spellbook._reactivate_contracted_spell`)

## System Context (C4)
Melder is a Dependency Graph Runtime embedded into user systems. User code
binds classes/functions/instances into a Spellbook, then conjures Conduits to
resolve instances via Meld. DI-style binding and resolution are a subset of
the runtime behavior. The live system now also includes:
- a hidden substrate/utility layer (`Aether`, `AetherUtilitySystem`,
  `AethericFrame`)
- a public AR runtime surface (`Nexus`, `Rift`, `RiftSpace`)
- tooling/introspection layers centered on SpellExaminer profile builders

Dependencies include:
- Python runtime (warns if < 3.14 or if GIL is enabled; 3.14+ is the supported floor).
- Melder's own ULID factory (`new_ulid`, `ULID_Factory`) for unique identifiers; it imports no third-party
  ULID package.
- Logging via `InitHelpers` + `AetherUtilitySystem` + `SafeLogger`
  (channel resolver first, stdlib fallback second).

## Glossary and Core Terms
- Aether: Global singleton that owns AethericFrames and global registries.
- AethericFrame: Per-frame container for conduits, registries, and dev-ops state.
- Dependency Graph Runtime (DGR): Runtime that builds and executes dependency
  graphs at resolution time, supports late binding via contracts/links, and
  enforces runtime validation gates before activation.
- Spellbook: User-facing binding and conjure surface for the DGR.
- Spell: Bound object metadata (spellframe, spell_id, existence, permissions).
- SpellIndex: Stable index (ULID) that categorizes and targets spells and holds
  the active selected spell; a meld by its id (`meld(spell_index_id=...)`, 0.2.8317) builds that spell. Version
  history is owned by MutationResearch. It keeps the binding its first version
  was bound with - the kind of spellframe and the address that gives (`SpellIndex.binding_signature`) - and
  admits only versions bound the same way, so a notch never moves its address (0.2.8273).
- Conduit: Runtime scope and activation host for resolving spells via Meld.
- ConduitWard: Relationship manager for contracts, policies, and lineage links.
- Creations: Instance registry for a conduit; enforces existence semantics. It files each binding's objects under
  its store key, on one shelf per spell_id (0.2.8274).
- SpellSpace: Scoped handle for unique_per_spell_space instances.
- SpellCompiler: Per-spell pipeline for requirements, graph, frame, validation.
- SpellSystemStates: Per-frame control plane for lineage topology and validity.
- ChangeControlManager: DevOps tracker for dirty roots and pending changes, and since 0.2.8335 keeper of the frame's
  last 256 change records (`ChangeRecord`, one per change that ended; Sequence: Change Records).
- RiskManager: DevOps aggregator of each conduit's open reasons - structural, spell-level and root-level resolution,
  and open late-bind windows - into its Book's validation-required flag, which it alone writes, under its lock; it
  announces when a lineage has nothing left to check in a Book, or left it (0.2.8335).
- IncidentManager: DevOps registry of a dynamic frame's incidents - `spell_broken`, `impacted_by_dependency`,
  `validation_required` and the ownership transfer's kinds - opened by melder's producers and resolved on the
  RiskManager's announcement; agents read them through a Nexus room's `devops_list_incidents` command (0.2.8338,
  GitHub #380; the public `Conduit.list_incidents` from 0.2.8335 to 0.2.8337; Sequence: Incident Lifecycle).
- Bind window: one root bind session of a Spellbook on one thread, from `begin_transaction("bind")` to its
  outermost end; its record (`BindWindow`) holds what it staged and late-bound, and its late binds hold the Book's
  flag up through the window's reason (0.2.8335).
- AetherUtilitySystem: Process-wide utility host for shared providers,
  currently logger resolver/fallback registration.
- Nexus: Public singleton AR root over hidden Aether substrate state.
- FrameDescriptorManager: Nexus-owned manager for frame-scoped descriptors,
  passive publication, and Nexus-managed frame-record ownership.
- FrameACLManager: Nexus-owned manager for frame-local ACL containers,
  profile registries, and frame-level ACL change fan-out.
- NexusFrameBuilder: fluent authored-frame builder created by
  `NexusFrameManager.begin(...)` to stage one Nexus-managed frame
  configuration before rooted creation.
- FrameACLBuilder: frame-local mutable ACL authoring surface that owns one
  active view/command/codegen draft session for a `FrameACLContainer`.
- Rift: Live AR runtime object that attaches to Nexus-managed frames and
  userland target frames.
- RiftSpace: Room/workspace object owned by a Rift.
- FrameLinkContract: Rift-local frame selection contract storing the selected
  view, command, and codegen ACL family names per frame.
- FrameViewer: Rift-backed public viewer host that reads current view
  projections on demand and requires explicit `frame_name` for frame-local
  operations.
- ViewMultiFrame / ViewFrame / ViewConduit / ViewSpell: on-demand viewer helper
  surfaces above the current Rift projection state.
- Workstation: Room-local strong/weak binding canvas for saved objects,
  attributes, methods, and one active target.
- CommandSystem: Room-local mediated command layer above the
  viewer/workstation split, specialized by room mode.
- CodegenSystem: room-owned internal codegen engine that builds transaction
  contexts, validates code, builds namespaces, compiles/executes code, and
  publishes codegen lifecycle events for one `CodegenRiftSpace`.
- RiftDevOpsSystem: the room-owned DevOps object of one capability or codegen room (0.2.8338, GitHub #380): it holds
  the argument contracts of the room's DevOps commands and calls the conduit's private DevOps door
  (`Conduit._list_incidents`, `Conduit._validate_pending`); the static room builds none.
- StaticFrameViewer: Static-room viewer overlay that filters spell-facing
  query/projection paths down to already-live spell surfaces.
- SpellExaminer profile layer: registry-backed `general` and `detailed`
  examination profiles used for richer inspection over raw candidates and live
  spells.
- Aetheric Mediator Plane: Aether-held top-level transaction plane under
  `aether/aetheric_mediator/`; three of its eight transaction families are live since 0.2.8340 - a frame birth
  through either of Aether's frame doors submits FRAME_CREATE, and a crystallizer load holds CHECKPOINT_LOAD or
  FORMATION_LOAD for its span (until 0.2.8340 one: FRAME_CREATE through `_ensure_frame`).
  Serializes above-frame structural work by scope. Imports
  `melder.utilities` only, never `melder.aether`. A claimant is an `Identity`, one actor on one thread (its
  contract since 0.2.8340): the same identity on the same thread joins its open session, and a session's end
  releases every claim its identity holds. Since 0.2.8341 (GitHub #382) the plane nests transactions, modelled on
  the frame-level DevOps mediator: `Mediator.begin(..., existing_request_id=...)` nests a call of any identity
  under an open session on the calling thread, `Mediator.get_active_session()` answers that thread's newest open
  session, and a joined call's plan is claimed into its session's identity at once or refused at once, never
  waiting (`NestedTransactionJoiner`; until 0.2.8341 a join claimed nothing). Aether's root frame births all claim
  under Aether's one identity, on whatever thread runs them (Failure Modes, the shared frame-birth claims entry); a
  birth on a thread inside a plane session - a crystallizer load's own thread - nests under that session since
  0.2.8341, where at 0.2.8340 it skipped the plane.
- Mediator: the aetheric plane's root - admission, per-identity sessions,
  strategy dispatch, outcome policy, and reporting in one object.
- NestedTransactionJoiner (0.2.8341): the plane's nesting rules in a class of their own, owned by `Mediator` - a
  joined call is planned through its own strategy and its plan claimed into its session's identity, all or nothing,
  never waiting; the frame-level counterparts are `TransactionMediator`'s joins and
  `EmbargoManager.extend_embargoes`.
- ClaimTable: atomic all-or-nothing, mode-aware scope-claim table. A LEAF -
  it never calls another plane component, which is what makes the plane's
  lock order provably one-way.
- ClaimMode: `x` exclusive / `s` shared / `ix` intent. DevOps' vocabulary
  verbatim. `ix` is the hierarchical parent marker: hold `ix` on the parent
  and `x` on the child, and disjoint children proceed in parallel while a
  whole-parent `x` still excludes every one of them.
- ScopeKey / ScopePrefix: canonical builders and the closed namespace
  vocabulary (`world`, `frame:<name>`, `subsystem:<name>`) for plane scope
  keys. The hierarchy is expressed by MODE, not by key shape.
- OutcomePolicy: per-transaction failure posture - `UNWIND` (run inverses and
  raise) or `LEAVE_BROKEN` (run nothing, record a residue ledger for a
  repairing agent).
- Policies: Conduit link/visibility rules used in dynamic mode.
- Permissions: Spell access levels across conduits (read/create/block).
- SpellMap: Declarative DI placeholder for explicit spell/frame/binding targets.
- SpellContract: Late-bound contract socket for dynamic linking across conduits.
- Mutation override overlay: `Spell.apply_mutation_override(...)` /
  `clear_mutation_override()`, emitting the `mutation_contract_set` /
  `mutation_contract_cleared` change reasons.
- ParameterDIShape: Phase 1 classification of how a parameter should resolve.
- Class lookup: a request that names a class - a class annotation, `list[Class]`, the type part of a single string
  annotation, `SpellMap(spell=Class)` without a spellframe. It reaches a spell only when the spell is bound bare: no
  spellframe and the default binding, an existing object through its class (0.2.8278). A spell bound under a
  spellframe is reached through the frame - Melder's interface dict, keyed by binding name - and a bare spell bound
  under a binding name through that name (`SpellMap(Class, binding_name=...)`, `meld(Class, binding_name=...)`).
- Hidden provider: a spell of the class a class lookup names that the lookup cannot reach - bound under a spellframe
  or a binding name, never a Protocol's own definition (`CompilerPhase3._hidden_type_key`, 0.2.8281). When a class
  lookup finds nothing, Phase 3 records the class's hidden providers on the socket (`hidden_spell_ids`,
  `hidden_frame_keys`) and Phase 4 refuses the consumer with the error HIDDEN_PROVIDER, naming each address and the
  lookup that reaches it; an empty required `list[Class]` names them in its Phase 6 report instead.
- Unresolved input: a single typed constructor parameter that no registered spell provides. It compiles as
  an UNRESOLVED_INPUT socket; the constructing meld supplies it by override, and `UnresolvedInputError`
  names it when a construction would go without it (2026-09-26). Since 0.2.8281 a class lookup whose class is
  registered only under a spellframe or a binding name is no such input: its consumer is refused (HIDDEN_PROVIDER).
- Key-set plan: the code one override key set compiles to in a `SitePlanOverrideRuntime`; it builds only what
  the payload does not supply. The empty key set is the normal plan of the many_only and generalized
  families (2026-09-26).
- Custody key: the key the Crystallizer's record keeps one spell's crystal under - the spell id under
  process-wide spell ids, `"<spell_id>@<frame>"` under per-frame ids, where one spell id can be bound in
  several frames (0.2.8214).
- Managed spell: a spell bound with `Existence.managed_spell_quantity` (0.2.8241-0.2.8246). Its objects are leased
  from the `ManagedSpellQuantity` pool its owning root keeps for that version, given back explicitly through
  `ReleaseManagedSpell` (optionally reset) and reused; the pool, not the meld, decides when an object is disposed.
  Its bind settings - mode, limit, queue timeout and reset methods, and for `elastic` the pool's five retention
  settings (0.2.8322, GitHub #351) - are settings of the one spell, not part of its spell_id (0.2.8254); since
  0.2.8258 they are fields of its binding manifest, a retention setting hashed only when set.
- ReleaseManagedSpell: the process singleton Aether builds last and owns - the class-keyed registry of the pools
  live root stores hold, through which a managed object goes back to its pool (0.2.8244).
- spell_id: the SHA256 of a registered object's code - its functions' instructions and the constants they load, its
  class-level values, the code of its bases outside the standard library and, for an existing object, its data - and
  of nothing from the bind call (`SpellCodeDigest`, 0.2.8257). Docstrings, comments and line numbers never move it;
  any code change does. One object is one spell.
- Binding manifest: how a spell is kept - its spellframe and kind, address, existence, disposal names, resolvable
  and managed settings - as a value record whose SHA256 is the binding hash (`BindingManifest`,
  `Spell.binding_manifest`, `Spell.binding_hash`, 0.2.8258).
- Store key: `Spell.store_key`, `<spell_id>:<binding_hash>` - the key a Creations store files a spell's objects,
  disposal record and build guard under, so each binding of one object has a slot of its own; a store keeps one
  shelf per spell_id, the store keys filed under it (0.2.8274).
- SpellIdRegistry: which Spellbook owns each spell_id in one uniqueness scope - one the Aether owns, which every
  frame borrows, under process-wide unique spell ids; one per frame under per-frame ones (0.2.8327). A bind claims
  its spell_id there in one atomic step and the Book releases it when it gives the id up.

## System Boundary and External Interfaces
External interfaces are Python APIs:
- package-root hardcopy document objects:
  `__architecture__`, `__components__`, `__graph_network__`, and
  `__graph_details__`
- `md.__skills__`: where the agent skill that ships with the package is (`melder/.agents`; 0.2.8433)
- `Aether.create_configuration()`,
  `Aether.create_configuration_builder()`, `Aether.configure(...)`, and
  `Aether.activate(...)` for root logger-policy installation; while any frame
  exists both refuse a configuration whose `process_wide_unique_spell_ids`
  differs from the regime the first frame sealed (0.2.8209)
- `Aether.process_wide_unique_spell_ids` (0.2.8213): a read-only, lock-free answer to which spell-id regime is
  in force - the sealed value once a frame exists, before that the installed configuration's value, else True
- `get_configuration_dictionary()` on `AetherConfiguration`,
  `CrystallizerConfiguration`, `MutationResearchConfiguration` and
  `NexusConfiguration` (0.2.8212): a snapshot of the property values a root
  configuration holds, so a host can compare policies without private access
- `Aether.attach_logger(...)` and `Aether.enable_logging(...)` for explicit
  post-boot root logger attachment or config-backed automatic logger enablement
- `Crystallizer.create_configuration()`, `configure(...)`, `activate(...)`,
  `deactivate()`, and `create_spell_crystal(...)` for crystallizer policy and
  spell-world manifest construction; profile/checkpoint facades
  (`create_profile`, `set_active_profile`, `describe_profile`,
  `list_profile_names`, `clear_profile`, `delete_profile`,
  `create_checkpoint`, `describe_checkpoint`, `checkpoint_replay_data`,
  `list_checkpoint_ids`, `load_checkpoint`, `flush_checkpoint`,
  `reload_cached_checkpoint`, `list_cached_checkpoint_ids`,
  `get_spell_crystal`) as the ONLY public
  surface over the buried persistence record; emit sink verbs (`emit`,
  `emit_spell_crystal`, `emit_spell_activity`, `emit_spell_removed`,
  `emit_spellbook_removed`, `emit_spell_index_removed`,
  `emit_contract_removed`, `emit_conduit_removed`, `emit_frame_removed`, `emit_nexus_state`,
  `emit_mutation_research_state`) are pushed by structural units at their
  own confirmation/teardown points and are NO-OPs while the crystallizer is
  inactive; `create_spell_index_crystal` / `create_contract_crystal` are
  the builder companions the seams emit through. Since 0.2.8214 `emit_spell_activity`, `emit_spell_removed`
  and `get_spell_crystal` take `frame_name`: under per-frame spell ids it names one frame's copy of a spell,
  and the two emit verbs refuse without it while recording
- `Aether.mutation_research` as the access path to the hosted mutation root: its configuration lifecycle
  (`create_configuration()`, `create_configuration_builder()`, `configure(...)`, `activate(...)`), the ResearchSet
  registry (`research_set(...)`, `create_research_set(...)`, `list_research_set_names()`) and the agent verb surface
  of a ResearchSet (spells and compositions, lanes, joins, history, campaigns, network snapshots), the research
  record (world entries, promotions, residency, campaigns, diffs), the foresight and crystal-well reads over
  recorded source, candidate preview and synthesis, and the composition reads. The spellbook's bind, bind_inactive
  and notch confirmation points auto-record while the root is active. The user surface is the Rift rooms'
  `research_*` commands, advertised via `list_supported_command_methods`. Spellbook and Conduit expose the root
  through borrowed read-only `mutation_research` properties; frames carry no mutation dimension. The full verb
  inventory is in src_components (Subcomponent: MutationResearch Root (ResearchSet Registry)).
- `Spellbook.bind(...)` and `SpellBinder` fluent binding helpers.
- `SpellIndex.binding_signature` (0.2.8273): the binding every version of an index is bound with, `(kind,
  frame_key, binding_key)` - the kind of spellframe its first version was bound with (none, a string category,
  a Protocol) and the address that gives - read-only and kept after cleanup. `SpellIndex.check_admits(spell, *,
  verb)` is the check `bind_inactive` and `add_to_spell_index` run before a version joins the index.
- `Spell.binding_manifest` and `Spell.binding_hash` (0.2.8258): the binding a spell was registered with and its
  SHA256, read-only; `BindingManifest.describe()` gives them as plain data. The SpellCrystal records the binding
  hash (record 4.3.0) and a restore's `RestoreReport.describe()["binding_changes"]` lists each binding it rebuilt
  differently.
- `Spell.store_key` (0.2.8274): `<spell_id>:<binding_hash>`, read-only and kept after cleanup - the key a creation
  store files the spell's objects under, one slot per binding.
- `Spellbook.scan(...)` and `Scan.scan_module(...)` for deferred module
  registration through `scan_bind` metadata
  (0.2.8228: `scan_bind` takes `bind()`'s target options - `resolvable`, per-target
  `disposal_method_names`, keyword metadata - and only an object's own declaration
  makes it a target, bound once per scan)
- `Conduit.notch_spell(...)`, `Conduit.add_to_spell_index(...)`, and `Conduit.remove_from_spell_index(...)` for
  transaction-backed SpellIndex member switching, move-in, and move-out flows. THE CONDUIT ADMITS THE TRANSACTION
  through the frame-local DevOps `TransactionMediator` (not the aetheric plane) - it calls
  `mediator.start_transaction(...)` ITSELF and calls into Spellbook inside the held window. Spellbook exposes no
  public verb here. THE CHAIN HAS THREE LAYERS, NOT TWO, and the middle one is easy to miss: `Conduit.<verb>` (public;
  opens and closes the transaction) -> `Spellbook._<verb>` (internal entry, called inside the window) ->
  `Spellbook._apply_<verb>` (the seam that mutates index membership). All three name the spell they act on by
  `spell_id=` - the spell_id `bind` or `bind_inactive` returned - or by `spell=`, exactly one, and resolve a spell_id
  inside the call to the exact spell the conduit's Spellbook owns, active or parked (0.2.8249). Both or neither is a
  ValueError, a non-str spell_id or a str given as `spell` a TypeError, and a spell_id that Spellbook does not own a
  ValueError before anything starts. Before the transaction and again inside the held window a notch also refuses a
  spell of another index (ValueError); the index moves leave the rest to their seams (RuntimeError: an active spell,
  another Book's spell or target index, a non-member or only member on removal). A notch whose incoming version fails
  its structural check stands, the version active and broken for the lender and its borrowers (0.2.8334, C15 of
  GitHub #209): the call raises SpellbookValidationError after the notch has committed, its first line saying the
  version is now active and broken and naming the version to notch back to. `notch_spell` takes a keyword-only
  `validate: bool = True` (0.2.8334): True checks the version the notch makes active every time, fresh; False runs no
  Phases 1-4, so the call never raises for a broken version and its first meld checks it; a `validate` that is not a
  bool is a TypeError before anything starts. From 0.2.8262 to 0.2.8333 such a notch was refused with nothing moved,
  its first line saying the notch did not happen and naming the version still active, and only a version never
  compiled was checked. Since 0.2.8253 the spell_id lookups
  (`get_spell_by_spell_id`, `find_spell_by_spell_id`) answer a parked spell_id with that parked spell, so a parked
  version can be named by its spell_id or by the Spell they return. Every version of an index is bound the way its
  first version was (0.2.8273): `bind_inactive` and `add_to_spell_index` refuse a version bound another way
  (ValueError) before anything is registered or moved, and a notch, which never moves the index's address, refuses an
  address another spell holds (RuntimeError) with nothing moved. A target a `cleanup_spell` is disposing, or has taken
  off the Book's maps, after the in-window check - `cleanup_spell` takes no transaction - is refused by the seam with
  RuntimeError "notch_spell refused: '<name>' (spell_id <id>) is being disposed by cleanup_spell, ..." or "notch_spell
  refused: spell_id '<id>' is not a version parked in this Spellbook - ..." and nothing moved (0.2.8285).
  EVIDENCE:
  - src/melder/aether/conduit/conduit.py:6377, 6577 (`notch_spell`; starts the transaction)
  - src/melder/aether/conduit/conduit.py:6527-6531 (`notch_spell` refuses a `validate` that is not a bool; 0.2.8334)
  - src/melder/aether/conduit/conduit.py:6611-6633 (`notch_spell` passes `validate` on, ends the transaction failed
    on an abort, else commits, then raises a failed check's report; 0.2.8334)
  - src/melder/aether/conduit/conduit.py:6635-6853 (`_resolve_notch_target`, `_owned_notch_target`,
    `_check_spell_argument`, `_owned_spell_by_id`, `_resolve_spell_to_move`)
  - src/melder/aether/conduit/conduit.py:6855, 6959 (`add_to_spell_index`; starts it)
  - src/melder/aether/conduit/conduit.py:6993, 7072 (`remove_from_spell_index`; starts it)
  - src/melder/aether/spellbook/spellbook.py:5605 (`_add_to_spell_index` entry)
  - src/melder/aether/spellbook/spellbook.py:5643 (`_apply_add_to_index` seam)
- The Nexus rooms' DevOps commands (0.2.8338, GitHub #380): the agent's side of incidents, reached in a room rather
  than on Conduit. `devops_list_incidents(conduit_id, *, status=None, frame_name=None)`, listed by the capability and
  codegen rooms, returns the incidents melder recorded for one reachable conduit's Book as detached, frozen
  `IncidentRecord` values, open first; `status` is None, an `IncidentStatus` member or its str value ("open",
  "acknowledged", "resolved", "suppressed"), anything else refused before the conduit is read.
  `devops_validate_pending(conduit_id, *, spell_ids=None, frame_name=None)`, listed by the capability and codegen
  rooms (by the codegen room only at 0.2.8338; the capability room too since 0.2.8339, the owner's decision of
  2026-12-17: notches happen there through the live conduits it hands out), runs the owed full checks of the Book's
  pending `validation_required` incidents in one call and returns the spell ids that passed, raising one
  SpellbookValidationError after the batch when any failed (Sequence: Incident Lifecycle; Sequence: Validate
  Pending). The static room lists neither. A command reaches only a conduit its room's lookup admits - raw-runtime
  access, the frame's command enablement and the conduit's command ACL - and a listed one is served by
  `describe_commands()`, `tool_definitions()` (`status` an enum of the four values, `spell_ids` an array of strings) and
  `run_command`. From 0.2.8335 to 0.2.8337 (GitHub #372, never released) the two were the public
  `Conduit.list_incidents(*, status=None)` and `Conduit.validate_pending(*, spell_ids=None)`; Conduit keeps their logic
  as the private `_list_incidents(status)` and `_validate_pending(spell_ids)`, which the room's `RiftDevOpsSystem` calls
  after its argument checks. Neither `IncidentRecord` nor `IncidentStatus` is exported from the `melder` root. A notch,
  a late bind, a meld, a transfer and `validate_resolution()` keep their calls, returns and error types; in a dynamic
  frame they record incidents, and the meld's validation errors gain a first line naming one. An untyped
  `end_transaction()` - on the Conduit or the Spellbook - whose innermost session is the Book's bind window ends it as
  `end_transaction("bind")` does, so it can raise SpellbookValidationError for a broken late bind. The frame's change
  records (`ChangeRecord`, Sequence: Change Records) have no public reader yet.
  EVIDENCE:
  - src/melder/nexus/rift/command_system/command_system.py:1298-1428 (`devops_list_incidents`,
    `devops_validate_pending`) and src/melder/nexus/rift/command_system/command_system.py:162-166 (the DevOps name
    group; two groups at 0.2.8338); src/melder/nexus/rift/command_system/capability_command_system.py:1726-1749 and
    src/melder/nexus/rift/command_system/codegen_command_system.py:2335-2361 (each room's list)
  - src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:174-334 (`list_incidents`,
    `validate_pending` and their argument checks)
  - src/melder/aether/conduit/conduit.py:8386-8433 (`_list_incidents`) and
    src/melder/aether/conduit/conduit.py:8435-8582 (`_validate_pending`, `_pending_validation_targets`)
  - src/melder/aether/conduit/conduit.py:3961-3978 and src/melder/aether/spellbook/spellbook.py:6684-6707 (the
    untyped end's routing)
- `Spellbook.find_spell_by_spell_id(spell_id)` and `Conduit.get_spell_by_spell_id(spell_id,
  aetheric_frame_name="default")` (0.2.8253): the spell a spell_id names - the active version, else the parked one -
  or None from the Book, and ValueError from the Conduit for a spell_id no conduit of the frame claims. A spell_id and
  a SpellIndex are separate things (owner ruling, 2026-10-17): the spell an index has active is a lookup by the
  index's id (`Conduit.get_spell_by_index_id`), and a meld by it (`meld(spell_index_id=...)`, 0.2.8317), never the
  answer to a spell_id. `Conduit.get_spell_permissions(spell_id)` answers the permissions that version was bound with.
  The Rift rooms' `get_spell_by_spell_id(spell_id, *, frame_name=None)` and `get_spell_by_source_id` answer the spell
  their argument names - a capability or codegen room the Spell, a static room its live object - or raise.
  EVIDENCE:
  - `src/melder/aether/spellbook/spellbook.py:Spellbook.find_spell_by_spell_id`,
    `Spellbook._get_spell_by_id_via_aether`
  - `src/melder/aether/conduit/conduit.py:Conduit.get_spell_by_spell_id`, `Conduit.get_spell_permissions`
  - `src/melder/nexus/rift/command_system/command_system.py:CommandSystem.get_spell_by_spell_id`,
    `CommandSystem.get_spell_by_source_id`
  - `src/melder/nexus/rift/command_system/static_command_system.py:StaticCommandSystem.get_spell_by_spell_id`,
    `StaticCommandSystem.get_spell_by_source_id`
- `Spellbook.registered_spell_id(target)` (0.2.8324, GitHub #356): the spell_id `target` is registered under where
  `bind` would refuse it with `SpellIdCollisionError` - exported from the root, a `RuntimeError` carrying `spell_id` -
  or None; read-only, the guard's own test. Since 0.2.8327 (GitHub #361) it answers from the spell-id registry, so
  another Book's spell counts from that Book's bind, conjured or not.
- `Spellbook.ensure_bound(spell=..., ...)` and `Conduit.ensure_bound(...)` (0.2.8325, GitHub #358): `bind`'s
  arguments; `(spell_id, True)` when the call bound the target, `(spell_id, False)` when it was already registered
  where bind would refuse it - one step against every bind of the Book, and since 0.2.8327 against the binds of every
  Book of its uniqueness scope: a race lost to another Book answers found. `check_if_bound(target)` on both asks the
  same question as a bool, and `Spellbook.process_wide_unique_spell_ids` is the Aether's spell-id regime read through
  the Book.
- `Spellbook.conjure(...)` for building a root Conduit.
- `Conduit.meld(...)` for resolving instances - by a quoted name, a class, `spell_id=` (one version, active only),
  `spell_index_id=` (0.2.8317: a SpellIndex the conduit's Spellbook owns with an active version, or borrows through
  an index link, naming the version the index has active) or a spellframe/binding address. `SpellSpace.meld` and
  `Conduit.managed_spell_meld` take the same forms. `spell_index_id` takes no other selector (ValueError) and must be
  a str (TypeError); an id the Book cannot answer raises KeyError naming it.
- `Conduit.purge(...)`, `Conduit.has_live_creation(...)`, `Conduit.describe_live_creation_status(...)` and
  `SpellSpace.purge(...)`, the doors that build nothing: a spell_id given to them names that version wherever
  the conduit can see it - its Book's own or a borrowed copy, active or parked (0.2.8269) - and every other
  selector names the version an index has active, as `meld` does. In the store the door selects they act on
  every binding of the version's spell_id: purge retires, and the probes count, what each binding filed (0.2.8274).
- `Conduit.managed_spell_meld(spell=None, *, spell_id=None, spellframe=None, binding_name=None, override=None,
  spell_index_id=None)` (0.2.8245; `spell_index_id` 0.2.8317): a meld of a managed spell that returns a
  `ManagedSpellLease`; its `with` gives the object back.
- Managed spells (0.2.8241-0.2.8246): `Existence.managed_spell_quantity` and the keyword-only bind options
  `managed_spell_mode` (`ManagedSpellMode`: elastic | limited_quantity | queue), `managed_spell_limit`,
  `managed_spell_timeout_seconds` and `managed_spell_reset_methods` on `Spellbook.bind` / `bind_inactive`, the
  Conduit facades, `SpellBinder.as_managed_spell_quantity` and `scan_bind`, and on the same surfaces, for `elastic`
  only, the pool's five retention settings `managed_spell_baseline_idle`, `managed_spell_stretch_percent`,
  `managed_spell_settle_time_seconds`, `managed_spell_decay_percent_per_interval` and
  `managed_spell_decay_interval_seconds` (0.2.8322, GitHub #351; each None by default, which keeps the pool's
  default); `ReleaseManagedSpell()` (`release`, `managed`, `release_all`, `describe`), `ManagedSpellLease` and
  `ManagedSpellExhaustedError`, exported at the package root with `ManagedSpellMode`. The options are the spell's
  settings, not part of its spell_id (0.2.8254): changing them is `cleanup_spell` and a new `bind`, which keeps the
  spell_id and the pool - where both are allowed, a dynamic frame that binds (0.2.8318; Operational Invariants).
- `Conduit.create_lesser_conduit(...)` for child scopes.
- `Conduit.enter_lesser_conduit(...)` (0.2.8203) for a child scope used as a `with` block. `with` on any
  Conduit is a dispose scope: at block exit a lesser returns to its root's pool and a root is torn down, and
  disposal failures are raised after that. Spellbook, Aether, AethericFrame, ConduitWard and SpellIndex keep
  `with` as a lock. `Cleanable.using_cleanup()` and `async_using_cleanup()` (every Cleanable) let cleanup
  errors propagate.
- `Aether.get_conduit_by_name(...)` (named roots and active named lessers) and
  `Aether.get_conduit_by_id(...)` (any live conduit) for frame-scoped discovery; root-only discovery is
  the `*_root_*` family (`get_root_conduit_by_name`, `get_root_conduit_by_id`, `list_root_conduit_ids`,
  ...), and `ConduitCloud.list_conduits()` lists one frame's named scopes (0.2.79).
- `Aether.find_frame(name)`, `Aether.get_frame(name)` and `Aether.list_frame_names()` (0.2.8208) find frames
  without creating one: the live frame or None, the live frame or ValueError, and the live names in the order
  they were created. Five reads let a host compare configuration facts without private access:
  `AethericFrame.shared_spellbook_configuration`, `AethericFrameConfiguration.frozen`,
  `SpellbookConfiguration.frozen`, `SpellbookConfiguration.aether_frame` and `Conduit.spellbook`.
- `Conduit.link(...)` / `Conduit.sever_link(...)` for dynamic linking.
- `SpellbookConfiguration` properties and hooks.
- `Nexus.configure(...)`, `Nexus.activate(...)`, `Nexus.create_rift(...)`,
  and `Nexus.create_rift_configuration(...)` for AR bootstrap. While Nexus is
  active, `configure(...)` and `activate(...)` handed another configuration
  refuse (0.2.8210); deactivate first.
- `Rift.get_nexus_frame(...)`, `Rift.create_nexus_frame(...)`, and the
  singular `Rift.space` / viewer helpers for live AR work.
  - Nexus-facing create/get paths both return rooted conduits, not frame
    objects.
  - `create_nexus_frame(...)` is strict-create and raises if the frame already
    exists.
  - `get_nexus_frame(...)` is the recovery path for existing managed frames.
- Every room's command system answers `describe_commands()`, `describe_command(name)`, `run_command(name,
  arguments)` and `tool_definitions()` (0.2.8314, GitHub #339): the room's commands as a catalog, per-command help, a
  by-name entry point that refuses a bad call with a payload, and tool definitions with JSON Schema inputs, all read
  from the commands' signatures and docstrings.
- `SpellExaminer.create_profile(target, profile="general"|"detailed", ...)`
  for reflective profile generation.
- `ProtocolCrafter.craft_protocol_code(...)`,
  `craft_protocol_module_code_from_source_file(...)`, and
  `write_protocol_module_from_source_file(...)` for protocol generation and
  bounded interface-file maintenance.

External IO:
- Logging provider registration through `AetherUtilitySystem` and
  `SafeLogger`.
- `ProtocolCrafter` reads Python source files and can write generated protocol
  modules or append/remove bounded protocol blocks in interface files.
- User-provided callables bound as spells.

## Architecture Summary (C4)
Melder runtime flow is layered:
1) Global substrate (`Aether`) owns frames, conduit registries, and hidden
   process-wide support objects.
2) Utility and logging resolution (`AetherUtilitySystem`, `InitHelpers`,
   `SafeLogger`) provide system-wide logger/provider indirection.
3) Spellbooks bind spells, run structural/resolution phases, and conjure
   Conduits.
4) Conduits resolve spells via Meld and manage object lifecycles via
   Creations.
5) Public AR state (`Nexus`, `Rift`, `RiftSpace`) mediates live access into
   the Melder-owned object world.
6) Tooling/introspection layers centered on `SpellExaminer` build reflective
   profile views over live runtime truth.
7) Two process-wide records stand beside the runtime, both hosted by `Aether`: `Crystallizer` keeps the world's
   structure as data and rebuilds it, and `MutationResearch` keeps the history of its versions.
8) Package-root hardcopy document and helper exports expose agent-facing
   `StaticSystemDocument` objects plus root configuration/protocol tooling
   without entering the runtime graph itself.
9) At the bottom, `StorageFolders` says where everything that Melder writes lies: a cache folder and a data folder of
   the user, never inside the installed package (0.2.8354, GitHub #488). It uses nothing else of Melder; the Aether owns
   one, and the Crystallizer, every Spellbook and the loader at import ask one (Persistence & Restore, "Where stored
   files lie").

Spell registration uses Bind to reflect objects into SpellIndex + Spell.
SpellCompiler and PhaseScheduler run phases before Conduit creation.
ConduitWard and contracts govern cross-conduit sharing.
SpellSystemStates and ChangeControl track structural/resolution validity and dirty roots
used by Meld to gate execution and trigger revalidation. The RiskManager folds each conduit's open reasons into one
validation-required flag per Book, which it alone writes, under its lock (0.2.8335). In a dynamic frame the
IncidentManager records what is broken, or still owes its full check, as incidents that melder's producers open and
that resolve when the RiskManager announces a lineage settled; the ChangeControlManager keeps one change record per
transaction that ended (0.2.8335, GitHub #372; Sequences: Incident Lifecycle, Change Records). Agents reach those
incidents and the owed checks through Nexus room commands, not through Conduit (0.2.8338, GitHub #380): each
capability and codegen room owns one `RiftDevOpsSystem`, which its `devops_list_incidents` and
`devops_validate_pending` commands hand a conduit the room's lookup admitted (at 0.2.8338 the capability room served
the read alone; both since 0.2.8339, the owner's decision of 2026-12-17); the DevOps system checks the arguments
and calls the conduit's private `_list_incidents` or `_validate_pending`, so the read and the check stay beside the
conduit's Meld and creation gate. The static room owns none and serves neither.
SpellIndex member mutation is transaction-backed at the public CONDUIT surface
(not the Spellbook surface - the Conduit opens and closes the transaction) and
the member-store work is IMPLEMENTED behind the `_apply_notch`,
`_apply_add_to_index`, and `_apply_remove_from_index` seams, which execute
inside the held transaction window. Versions coexist by design (owner ruling 2026-10-15): a notch
moves which version is active, the borrowers follow it, and older versions stay alive. Inside the
window, once the incoming version passes its check, the conduit has every linked borrower park its copy of the
outgoing version, makes a parked copy of the incoming version active again (a version grant, 0.2.8250) and
moves index-link borrowers to the new one (0.2.8275), which they build at their next meld: each change of a
borrower's active copy marks that copy's
SpellContract consumers, and the notch marks everything downstream of the notched lineage, for
revalidation at their next meld (0.2.8250). MutationResearch records
the versions, compositions pin specific ones, and the creation stores key objects by version id,
so a `unique` can have one live object per version while agents iterate on one object and converge
on the version they want. A notch names its target by spell_id or by Spell and checks that it is the Book's
version of that
index before anything moves; the two index moves take a spell_id the same way (0.2.8249). The seam checks the
version it is handed once more, under the Book lock and before anything moves, so a target disposed, or being
disposed, since the conduit's check is refused and the index keeps its active version (0.2.8285). A notch whose
incoming version fails its structural check stands, the version active and broken for the lender and its borrowers,
and the call raises after the commit, naming the version to notch back to (0.2.8334, C15 of GitHub #209); from
0.2.8262 to 0.2.8333 it was undone inside the window and refused, its borrowers untouched. Compiling never undoes a
notch, as it never undoes a late bind (#362), and every notch checks the version it makes active fresh unless
`notch_spell(validate=False)` leaves the check to the version's first meld. Every version of an index is bound the
way its first version was, so a notch moves which version serves the index's address, never the address, and
refuses an address another spell holds (0.2.8273).
EVIDENCE: src/melder/aether/spellbook/spellbook.py:4776-6093 (the three seams, remeasured 2026-12-16 at 0.2.8336);
src/melder/aether/spellbook/spellbook.py:4718-4774 (the notch entry's check, its report and its journal entry,
0.2.8334);
`src/melder/aether/conduit/conduit.py:Conduit.notch_spell`, `Conduit._owned_notch_target` (the target check),
`Conduit._resolve_spell_to_move` (the index moves' spell_id), `Conduit._deactivate_borrowed_spell`,
`Conduit._activate_borrowed_spell` and
`src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._emit_index_notch` (the borrowers); the marks:
`src/melder/aether/spellbook/spellbook.py:Spellbook._mark_contract_dependents_dirty` and
`src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates.mark_dependents_for_revalidation`.

## Entrypoints and Runtime Guardrails
- `melder/__init__.py` warns on Python < 3.14 and on GIL-enabled builds
  via `_detect_nogil_mode()`.
- Registration of Melder internals as spells is blocked by `assert_allowed(candidate,
  context="bind")`, a module-level function in `bind.py`. There is NO guard class, no
  singleton, and no import-time guard construction; the check is a plain function over
  an imported frozenset. Instances resolve through `type(candidate)`, so binding an
  instance of an internal class is refused exactly like binding the class.
- Lookup is EXACT MATCH and does NOT walk the MRO. A user subclass of an internal class carries its own module and
  qualname, is absent from the manifest, and binds normally. Exact match is deliberate (owner, 2026-07-24): a marker
  read through inheritance would make every user subclass of a guarded base unbindable.
- `INTERNAL_MANIFEST` is a `frozenset` of `(module, qualname)` pairs imported from the hand-written loader
  `melder._build_assets._bind_guard.bind_guard`, which re-exports it alongside `MANIFEST_VERSION`, `BUILT_FOR_VERSION`
  and `MANIFEST_ENTRY_COUNT` (645 entries at 0.2.8346). The TRUTH is the COMMITTED manifest
  `_bind_guard/manifest/bind_guard_manifest.py`; the loader hydrates it through a `.meldercache` in the
  `__bind_guard__/` folder of Melder's cache folder (`StorageFolders`, 0.2.8354) that is an ACCELERATOR and never the
  source. The manifest module is imported
  lazily on cache miss only, so a warm process never parses it. `_builder.py` is build-time only and is regenerated
  explicitly with `python src/melder/_build_assets/_build_asset_runner.py`.
- Guarding and exporting are ORTHOGONAL: the guard restricts REGISTRATION, never USE.
  Exported, user-constructible surfaces such as the custom exceptions, `SafeGuard`, and
  `ProtocolCrafter` remain importable and usable while being unbindable.
- The only live enforcement call site is
  `src/melder/aether/spellbook/bind/bind.py:778` (in `Bind._bind_logic`) -
  `assert_allowed(spell, context="bind")`, a direct call to the
  module-level function. Identity resolution is factored into the pure helper
  `_internal_identity_of(candidate)` in the same module.
- Enforcement is ONE module-level function; there is no guard object or proxy.
- THE TEST SEAM IS FAIL-LOUD. `test_bind.py` patches `bind.assert_allowed` directly at seven sites, and every one of
  those `monkeypatch.setattr` calls uses `raising=True`, so if the enforcement seam is ever renamed or moved again,
  the tests fail immediately instead of silently creating an attribute nothing reads. That matters because
  `test_bind.py` neutralizes the guard for its whole file via an autouse fixture; a silently-dead patch would let the
  real manifest (652 entries) begin refusing binds mid-suite with no signal pointing back at the fixture. Preserve
  `raising=True` if these sites are ever touched.
- The guard is entirely absent from the package root: `melder/__init__.py` neither
  imports nor instantiates any guard, and exports no guard symbol.
- The first `Aether()` boot eagerly constructs hidden singleton support
  objects, including `AetherUtilitySystem`, `Crystallizer`, `Nexus` and, last,
  `ReleaseManagedSpell` (0.2.8244).

## Boot and Configuration Sequence
1) First `Aether()` boot:
   - Constructs the hosted singleton-level roots under `Aether._lock`, in
     this fixed order: `Crystallizer`, `AetherUtilitySystem`, `LoadGate`, the
     aetheric `Mediator` plane, `MutationResearch`, `Nexus`, then
     `ReleaseManagedSpell` (0.2.8244). Crystallizer leads because
     MutationResearch and Nexus read it out of the host as they construct.
     All seven are EAGER; MutationResearch by owner ruling (2026-08-03), so
     a bare `MutationResearch()` returns the hosted root.
     `ReleaseManagedSpell` comes last: root stores register their pools in
     it only once frames exist, and it reads no other hosted root. No
     `AethericFrame` is constructed at boot. Beside the roots it builds the
     process-wide `SpellIdRegistry` (0.2.8327), which every frame borrows
     under process-wide unique spell ids; under per-frame ones each frame
     builds its own when it is born. Right after it, the `InstalledPackages`
     that every Book and load borrows (0.2.8363); `cleanup` ends it right after
     the registry.
     Every root lives as long as the Aether: a failed construction raises
     and discards the instance, and `cleanup` deletes them last, so Aether
     reads them - with its frame registry and logger - unguarded: no
     `getattr`, `hasattr` or `None` test (0.2.8342, GitHub #209).
     EVIDENCE: src/melder/aether/aether.py:203-289
   - Starts with a null `SafeLogger` wrapper and no attached raw logger.
   - Requires a later explicit `attach_logger(...)` call to attach a real
     logger.
   - A live root-owned `AetherConfiguration` /
     `AetherConfigurationBuilder` lifecycle already exists through
     `Aether.create_configuration*()`, `configure(...)`, and `activate(...)`;
     it can enable automatic channel logger activation in the utility system,
     but that path is disabled by default.
2) User constructs a `Spellbook` or explicitly engages `Nexus`.
3) `Spellbook.__init__`:
   - Takes the live `Aether()` and keeps it (`self._aether`) (0.2.8352, GitHub #496), then ensures the frame exists
     (`Aether._ensure_frame`; since 0.2.8340 a birth on a thread outside an active
     crystallizer load waits for the load, and an existing frame is returned with no plane claim; since 0.2.8341 a
     birth on a thread inside a plane session nests under it).
   - Initializes `SpellbookConfiguration`:
      - If Aether already has a frame-owned shared `SpellbookConfiguration`,
        adopts it.
      - If a config is provided and does not match frame, raises.
      - Otherwise creates a fresh `SpellbookConfiguration` and loads defaults.
   - Initializes logging through `InitHelpers` and
     `AetherUtilitySystem` (provider-backed channel logger first,
     explicit logger override or stdlib fallback second).
   - Initializes spell registries and SpellValidationSystem.
   - Pulls SpellSystemStates from the frame.
   - Captures configuration Bind seeds into its own immutable callback registry. Runtime add/clear
     replaces that Book's registry only. Publishes its DevOps identity after initialization succeeds.
4) `Spellbook.conjure(...)`:
   - Opens a `ChangeTransactionType.CONJURE` transaction on the spellbook
     identity, then resolves the EFFECTIVE conjure mode via
     `_settle_or_inherit_conjure_mode(dynamic)` as it enters the transaction
     window (settle-then-inherit law, 2026-07-20): settle an unfrozen world
     when `dynamic=True` was asked, otherwise inherit the settled world's mode.
     A missing posture returns the caller's flag unchanged and defers to the
     honest refusal in `SpellbookCreationSystem.check_system_state`. BEFORE
     settling, conjure refuses the active-Crystallizer configuration discipline
     on the mode settlement would produce (`_effective_conjure_mode`,
     0.2.8211), so a refused conjure leaves the frame posture as it was. The
     EFFECTIVE mode is then threaded down the whole chain - creation system,
     blueprint dynamic/automatic mode where the conduit's state is born, the
     conjure dynamic hint, the crystallizer config-discipline guard, and cloud
     registration. The transaction is ended in a `finally`.
   - Validates and freezes `SpellbookConfiguration`.
   - Binds `SpellbookConfiguration` into Aether for the frame.
   - Derives and binds `AethericFrameConfiguration` for narrow frame posture.
   - Classifies the structural tier of the conduit bundle; a full hit replays the phase 3-4 rows,
     otherwise runs phases 1-4 (requirements, symbolic graph, local frame, validation).
   - Runs foundational conduit phases 5-7 (root blueprints, system validation, change control).
   - Runs conduit plan phases 8-11 (occurrence, injection, patch maps, execution plan) when foundational phases report no resolution errors.
   - Constructs a normal Conduit and registers it in Aether.
   - Fires pre/activated/post hooks and wires ownership into spells: every active version, and every version
     parked with `bind_inactive` before conjure, which gets the owner stamp alone (0.2.8248).
5) `Nexus` AR path (when engaged):
   - `Nexus.configure(...)` installs frozen process-wide AR policy. It refuses
     while Nexus is active, as does `activate(...)` handed another
     configuration (0.2.8210).
   - `Nexus.activate()` opens Rift creation.
   - `Nexus.create_rift_configuration()` builds a Rift config whose primary
     room posture is chosen through `space_type`.
   - `Nexus.create_rift(...)` creates a bare `Rift`, programs one primary room
     from `space_type`, and registers the live Rift without requiring an
     initial target frame.
   - `Rift.create_nexus_frame(...)` / `Nexus.create_nexus_frame_for_rift(...)`
     now use the normal public Spellbook API:
     - build the Spellbook-facing `SpellbookConfiguration`
     - construct a `Spellbook`
     - call `spellbook.conjure(name=<root_conduit_name>, dynamic=True)`
     - publish descriptor/ACL state from the rooted result
     - return the rooted conduit rather than the frame object
     - raise if the target Nexus-managed frame already exists
   - `Rift.create_frame_link(frame_name)` is the separate attachment step: it
     validates generic target-frame policy through `Nexus`, requires descriptor
     truth, delegates Nexus-managed frame authorization back through `Nexus`
     when the target frame is Nexus-managed, ensures the frame-name ACL contract
     exists, mutates the frame contract, and refreshes the owned-space viewer.

## Data Flows and Sequences
### Sequence: Import to Ready
1. `import melder`:
   - Runtime warnings for Python version and GIL mode.
   - `Aether()` boot runs eagerly from the package root.
   - No guard object is constructed at import. `INTERNAL_MANIFEST` is imported as a
     committed build asset the first time `bind.py` is imported.

### Sequence: Spellbook Initialization
1. `Spellbook.__init__`:
   - It takes the live `Aether()` and keeps it (`self._aether`, borrowed) (0.2.8352, GitHub #496).
     `_ensure_frame(aetheric_frame)`: an existing frame is looked up under the Aether lock and returned with
     no plane claim; a birth takes the plane's FRAME_CREATE claim unless the active load's LoadGate admits the
     thread and it holds no plane session, so on a thread outside an active crystallizer load it waits for the
     load, up to the plane's 30 s wait (0.2.8340; Operational Invariants, the plane load claims entry). On a thread
     inside a plane session the birth nests under that session since 0.2.8341; at 0.2.8340 that thread was covered
     and took no claim.
   - `_initialize_configuration` (adopt or create `SpellbookConfiguration`).
   - `_initialize_logging` (SafeLogger and optional factory).
   - Initialize registries, validators, and SpellSystemStates.

### Sequence: Bind Spell
1. `Spellbook.bind(...)`:
   - Enum conversion for permissions and existence.
   - Retains one immutable Bind callback set inside the existing admitted transaction.
   - Bind pre callbacks inspect the original reference before reflection; rejection is by exception.
   - `Bind._bind_logic` produces the Spell and its SpellIndex, which keeps this call's binding - the kind of
     spellframe and the address (`SpellIndex.for_binding`, 0.2.8273).
   - Protocol admission checks class and actual existing-object targets before a Spell is published.
   - Disposal candidates resolve once into a Spell-owned ordered list.
     Book names own overlaps; priority places their block first or last (default).
   - The spell_id is the SHA256 of the target's code (`SpellCodeDigest`, 0.2.8257), nothing from the bind
     call; the Spell builds its binding manifest and binding hash from the bind call (0.2.8258).
   - The duplicate spell-ID guard claims the spell_id in the uniqueness scope's `SpellIdRegistry` in one atomic step
     (`Spellbook._claim_spell_id_or_refuse`, 0.2.8327): when a Book already holds it - another Book, conjured or not,
     or this one - the bind raises `SpellIdCollisionError` before anything is published; a bind that fails before
     the id joins the Book's owned ids gives the claim back.
   - Bind activation receives the actual new Spell before profile completion and publication.
   - Spellbook registers the SpellSystemStates lineage, then publishes the spell maps (the lineage first since
     0.2.8316). After conjure - a late bind - it first records the spell in this thread's bind window and opens the
     window's reason with the RiskManager (`open_window_reason`, which writes the Book's validation flag up under the
     RiskManager's lock and raises rather than passing silently), then registers the lineage marked
     `SpellState.late_bind_in_progress` with the binding thread's id, so a meld on another thread that can find the
     spell takes the validation lane and is refused there until the window ends (Sequence: Meld-Time Validation Gate,
     step 10). A bind window is one record per root bind session of the Book (`BindWindow`), created by
     `begin_transaction` at the window's root start on its thread and filed under the session's request id in
     `Spellbook._bind_windows`; a nested bind joins the outer session and so its window (0.2.8335). Until 0.2.8334
     the Book pinned the flag up itself and kept the late binds in Book-level lists, which a second thread's window
     could empty in the gap between the first window's session end and its last step, leaving the first late bind
     uncompiled and its mark set (C16 of GitHub #209).
   - If Conduit exists, stamps ownership and registers existing objects.
   - Captured post callbacks receive the registered Spell after normal publication, before outer commit.
     Inactive binding follows the same stages and supplies the final parked Spell to post. Right after its
     collision check, before the hooks and any registration, it checks that the target index is live and this
     Book's (RuntimeError) and that it admits the version (`SpellIndex.check_admits`, ValueError; 0.2.8273), so a
     refusal leaves nothing registered.
2. The window's commit (its outermost end) compiles nothing (0.2.8328, #362): right after it, in the same call, the
   Spellbook runs Phases 1-4 on the spells the window late-bound that are still its active versions
   (`Spellbook._compile_committed_late_binds`), skipping one the binding thread already compiled in its window. A
   spell that fails stays bound and broken - nothing is undone - and the call raises SpellbookValidationError whose
   first line names it as bound but broken, then the report; one the binding thread compiled broken in its window is
   reported the same way. The compile reads only its own window's record. In a dynamic frame it then records the
   window's incidents (0.2.8335; Sequence: Incident Lifecycle): `spell_broken` for each broken spell, with the
   window's request id as change id and its dependents, and `validation_required` for each clean spell bound
   resolvable, which still owes its full check - its summary names the spell's next direct meld or
   `devops_validate_pending` in a Nexus capability or codegen room as what runs it (0.2.8339; a Nexus codegen room's
   at 0.2.8338, `Conduit.validate_pending()` until then); a failure to record one is a note on the raised error, or
   an ERROR log line when nothing is raised.
   A window body that raises aborts the window and compiles nothing.
3. The window's end, committed or not and after that compile, pops the window's record, clears exactly its own
   late-bind marks and closes its own reason (`close_window_reason`), each failure logged at ERROR and never raised
   over an error in flight, then cleans the record (`Spellbook._finish_bind_window` -> `_end_bind_window`). The flag
   is written only by the RiskManager, through the Book's plain setter `_set_spellbook_validation_required`; a
   window that late-bound nothing opens and closes no reason. An untyped `end_transaction()`, on the Spellbook or on
   the Conduit, whose innermost session is the Book's bind session ends the window exactly as
   `end_transaction("bind")` does, and so can raise the late bind's SpellbookValidationError (0.2.8335); until
   0.2.8334 it ended the session without the window's compile or end, leaving the mark and the pin set.
   When research refuses a bind's record, the bind still goes to its end and the refusal is kept in the window; at its
   outermost end one RuntimeError names every bind without a record (0.2.8367, GitHub #402).
   EVIDENCE:
   - src/melder/aether/spellbook/spellbook.py:6561-6580 (`begin_transaction`: one `BindWindow` per root bind
     session, filed under its request id)
   - src/melder/aether/spellbook/spellbook.py:8904-8919 (the late bind: the window record, `open_window_reason`,
     then `register_index` with the mark)
   - src/melder/aether/spellbook/spellbook.py:6684-6730 (`end_transaction`: the typed and untyped routing, the
     window id read before the end, `_finish_bind_window` at the outermost end)
   - src/melder/aether/spellbook/spellbook.py:6949-7173 (`_end_bind_window`, `_finish_bind_window`)
   - src/melder/aether/spellbook/spellbook.py:7174-7243 (`_compile_committed_late_binds`) and
     src/melder/aether/spellbook/spellbook.py:7327-7471 (`_record_late_bind_incidents`)
   - src/melder/aether/spellbook/spellbook.py:9610-9641 (`_set_spellbook_validation_required`, a plain store)
   - src/melder/aether/conduit/conduit.py:3961-3978 (`Conduit.end_transaction`: an untyped end of the Book's bind
     session goes to the Book's bind end)
   - src/melder/aether/spellbook/bind_window.py:8-242 (`BindWindow`)
   - src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:753-837 (`open_window_reason`,
     `close_window_reason`)

### Sequence: Conjure Conduit
1. `Spellbook.conjure(...)`:
   - Validate/freeze `SpellbookConfiguration`, bind to Aether.
   - Classify the structural tier of the conduit bundle BEFORE the structural run (2026-09-26): when every
     owned spell's captured rows carry the live key, the live world stamp and a replayable verdict, replay
     the phase 3-4 registry writes and skip phases 1-4; otherwise (miss, partial, caching off, the
     existing-conduit route, `validation_warnings=True`, or a logged replay failure) run structural
     phases 1-4 for every spell.
   - Only for `conjure(validation_warnings=True)`: log one WARNING event listing the Phase-4
     validation warnings grouped by code (unresolved inputs included), before the Phase 1-4 artifacts
     are released. The default logs nothing; internal conjure routes never pass True (2026-09-26).
   - Classify the creation cache BEFORE the conduit phases: the live set of
     resolvable, non-existing-creation spell ids is compared with the cached
     ids, and the bundle's recorded world stamp with the live one (0.2.8220),
     giving `disabled`, `full_hit` (every live id cached AND the stamps equal),
     `mixed` or `full_miss`.
   - Run conduit foundational phases 5-7. What phase 5 builds for the whole Book - the blueprint of every root and
     the system index - belongs to this run, which hands it to phases 6 and 7 and ends it with itself; a spell is
     given its own blueprint only (0.2.8346; Operational Invariants, the resolution run entry).
   - Run conduit plan phases 8-11 only when foundational resolution has no
     errors AND the cache path is not `full_hit`. A full hit passes
     `force_skip_plan_phases=True`, loads both-lane creation contexts from
     the cache, and does not re-enforce the resolution verdict (it was
     enforced when the bundle was built). No cache path skips phases 1-7.
     EVIDENCE:
     - src/melder/aether/spellbook/spellbook_creation_system.py:249-270
     - src/melder/aether/spellbook/spellbook_creation_system.py:524-551
     - src/melder/aether/spellbook/spellbook_creation_system.py:623-757
   - Live 8-11 mapping:
     - phase 8 analyzer
     - phase 9 processor
     - phase 10 planner
     - phase 11 codegen creation
   - Construct Conduit and register it with Aether.
   - Fire conjure hooks and wire Conduit into spells: each active version gets the owner stamp, its resolution
     flag cleared and an existing object registered; each version parked with `bind_inactive` before conjure gets
     the owner stamp alone (0.2.8248), so after a notch it melds like a version staged after conjure.
     EVIDENCE: `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.define_conduit_into_spells`.

### Sequence: Meld Resolution
1. `Conduit.meld(...)`:
   - In dynamic mode, enforce CreationGate checks/ticketing; delegate to `Meld.meld(...)`.
   - A `spell_index_id=` meld (0.2.8317) first asks the conduit's Spellbook for the spell_id of the version the index
     has active (`Spellbook._selected_spell_id_for_index_id`: one lock-free read of the Book's own indexes by id,
     then of the indexes it borrows) and continues as an id meld; a dynamic conduit holds its creation-gate ticket
     from before that read until the meld returns, so a notch, which drains the gate first, cannot land between.
2. `Meld.meld(...)`:
   - Resolve spell by id or (spellframe, binding). A spell_id no active version carries raises KeyError "[MELD] No
     spell found with spell_id: <id>", which goes on to name the version's SpellIndex and the meld that reaches the
     version the index has active when the id is a version the Book can see parked (0.2.8317).
   - Enforce structural/resolution validity gates and choose reuse vs instantiate.
3. `CreationContext` compiled execution:
   - Select no-hooks/hooks and no-overrides/overrides lanes.
   - Execute codegen-creation-backed runtime lanes and return the resolved instance.
   - many_only and generalized roots run one site-plan runtime: normal melds its normal plan, override melds
     the plan compiled for their key set, which builds only what the payload does not supply (2026-09-26).
     Warm automatic melds by id, by registered name and by class, override payloads and existing objects
     included, use the fast meld door: two success-only door registries, one keyed by spell id and one by
     the name string or class object the caller passed, read by `Conduit.meld` and `SpellSpace.meld`
     with one guard ladder (2026-09-27).
   - Dynamic spells: the door takes the spell-index CreationGate ticket BEFORE it reads the context and
     holds it until the executor returns, calling the executor slots itself (2026-09-26).
4. Creations registration/reuse occurs inside compiled execution per Existence. Each slotted
   lifetime is built once under its slot's build lock (store `slot_guard`, or Spell lock for
   unique); the store lock is only taken as a leaf around publication (2026-09-25).
   The door takes that lock once: for a per-conduit or SpellSpace root, the normal site plan it calls
   does not take the root's lock again (0.2.73).
   Every disposal-bearing `many` registers in the meld's innermost scope - the spellspace store, else the
   melding conduit's - also one built inside a slotted site's first build: a `many` belongs to the scope that
   built it, not to the holder it is passed to (0.2.8267).
   A managed site leases instead (0.2.8245): the plan pops an idle object from the version's pool inline - a plan
   constant on an automatic root, a per-creation read of the owner store's pool elsewhere - and only an empty pool
   calls the site's miss, which reserves a place first, builds the children, then the object, and records the
   object's disposal-bearing `many` children with it. Each injection is its own lease.
5. A meld that would construct a spell without one of its unresolved inputs raises `UnresolvedInputError` naming the
   consumer, parameter, expected type and override keys, before anything under it is built (2026-09-26). Since 0.2.8386
   (GitHub #551) a definition-only input (a class bound `resolvable=False`, asked by annotation or `SpellMap`) is
   refused the same way.

### Sequence: Meld-Time Validation Gate
1. `Meld._ensure_lineage_resolvable(...)` checks SpellSystemState validity.
2. If validity is UNKNOWN/GATED:
   - Acquire `spell._lock` and run the structural phases, compiled from the owner's Book, `spell._spellbook`, whoever
     melds first (0.2.8390, GitHub #580).
   - Raise SpellbookValidationError if validity stays invalid/gated.
3. If per-conduit resolution validity is UNKNOWN/GATED:
   - Run `spell._spellbook._run_resolution_phases_for_target_spell(conduit_id, spell)`.
   - Raise SpellbookValidationError if validity stays invalid/gated.
4. Under dynamic ownership every rerun above (and the deferred lane's run) first enters the spell's rebuild
   window: freeze and drain the spell-index gate, then take `spell._lock`, run the phases, publish the
   rebuilt context when its plan is present, reopen the gate (2026-09-26).
5. A spell flagged `resolution_required` takes the deferred lane (`Meld._ensure_runtime_resolution_ready`)
   instead of step 3: 8-11 for its own Phase 5 root or an existing creation, otherwise its full target pass
   5-11, which must leave it resolution-valid (0.2.8215). A successful target pass flags each owned dependency
   it compiled only inside the target's plan, so that dependency's first direct meld resolves it.
6. The per-conduit verdict step 3 reads belongs to a definition's life, not to its id (0.2.8219):
   `SpellSystemStates.unregister_index` retires the removed spell id's verdicts in every conduit state and
   `register_index` retires any verdict already held for the version id it publishes, so a definition bound
   again under the same content-stable id reads `unknown` in each conduit and step 3 runs for it there. Each
   retirement is reported to the RiskManager with its lineage (`on_resolution_verdicts_retired`, 0.2.8335), which
   reopens the lineage's spell-level reason in every conduit bucket tracking it: a conduit that is not registered
   again waits for a check instead of keeping the clean key of a verdict it no longer holds.
7. A meld enters this gate only while its Book's validation-required flag is up, and the warm meld doors serve a
   meld only while it is down. The RiskManager computes the flag from the open reasons of the Book's conduit buckets
   and writes it under its own lock, in the lock hold of the change that called for it (0.2.8335): a structural
   reason per lineage; a spell-level and a root-level resolution reason per lineage, on separate keys since 0.2.8335
   (a spell-level `valid` no longer closes the reason of a root-level verdict still `gated`, the verdict this gate
   reads for a Phase-5 root), where a root-level key opens only from a published root-level verdict that is not
   `valid`; and one reason per open late-bind window, keyed by its request id. A lineage whose state carries
   `SpellState.non_resolvable` - its selected version was bound resolvable=False, which every meld door refuses
   before this gate (0.2.8247) - is left out: such a definition never receives a resolution verdict, so counting it
   would hold the flag up for the Book's life. A window reason is never left out, so while a late bind of the Book is
   open no meld of the Book takes a warm door before step 10 has checked it. Until 0.2.8334 the Book's setter ORed in
   a pin of its own late-bind list (0.2.8316), and the RiskManager computed the flag from a copy of its sets and
   wrote it outside every lock, so two writes for one Book could land out of order.
8. A satisfied SpellContract is not checked on every meld (0.2.8250, rule 2). A change of the provider a contract
   consumer resolves marks the consumer `gated` + `contract_unvalidated` - the borrower Book's contracted-map
   mutators (`Spellbook._mark_contract_dependents_dirty`) and a notch's downstream walk do - so step 2 is its
   recheck: Phase 4's presence check finds the provider, the lineage becomes `valid` and step 2 gates the conduit
   verdict (`structure_changed`), so step 3 rebuilds against the provider now active; since 0.2.8367 (GitHub #532) a
   missing provider is only a warning, the lineage becomes `valid` too, and its plan raises UnresolvedInputError naming
   the contract when a meld needs the value and nobody supplies it. A warm meld
   of a borrower's consumer costs 2.6 us on 3.14t with the GIL off.
9. The catch-up (0.2.8250): before step 2 when the spell will compile at this meld (`Meld._may_compile`: its
   lineage unregistered, `unknown` or `gated`, or its verdict for the resolution conduit `unknown` or `gated`;
   never for a `resolution_required` spell), and first in step 5's deferred lane,
   `Meld._refresh_stale_dependencies` walks the dependencies its plan will expand - every socket target of its
   recorded topology and, for a SpellContract socket, the provider the Book's active contracted maps hold, each at
   the version its lineage selects now - and refreshes each stale one (`gated` or `unknown`) under that
   dependency's rebuild window and lock: phases 1-4 with its owner Book; broken -> `invalid` and
   SpellbookValidationError naming it; not `valid` -> the same error; `valid` -> its own plan is reset
   (CreationContext cleaned, Phase 5+ artifacts cleared, `resolution_required`), so its own next meld runs its
   full target pass. A dependent two hops from a notch thus compiles over its dependency's current structure
   instead of a version id the notch parked.
10. The late-bind refusal (0.2.8316, #330; the owner's rule of 2026-11-22: no wait, the caller retries). A spell
   another thread is late-binding - its id in `SpellSystemStates.late_bind_thread_ids`, read lock-free - is refused
   with MeldExecutionError "'<name>' (spell_id <id>) is being late-bound by another thread ... Meld again once that
   bind finishes" before anything is compiled or built from it: at the gate's entry, at the deferred lane's entry,
   for each dependency the catch-up of step 9 visits (the error then names the melded spell first), and, when a
   compile follows the structural branch, for each dependency of the plan it is about to expand
   (`Meld._refuse_planned_late_binds`). The binding thread passes everywhere, so its window can meld what it binds.
   With no late bind open in the frame each check is one empty-map read. Known limit (C6 of #209): a consumer the
   binding thread itself compiled over a window spell serves its plan to other threads' melds until the window ends;
   nothing undoes the spell it was built over.
11. Incidents (0.2.8335; Sequence: Incident Lifecycle). In a dynamic Meld each failed check of this gate is recorded as
    its lineage's `spell_broken` incident, and the SpellbookValidationError the gate raises gains a first line naming it
    - "'<name>' (spell_id <id>) failed its structural check at this meld; incident inc-<n> is open for it on Spellbook
    <id> (devops_list_incidents in a Nexus capability or codegen room)." (it ended "(Conduit.list_incidents())." until
    0.2.8338) - with the report after it unchanged. The producers: P3, step 2's rerun pinning the spell invalid; P4,
    step 9's refresh pinning a dependency invalid, the melded consumer among the dependents; P5, a full check failing at
    resolution - step 3's target pass raising or leaving the verdict not valid, and the deferred lane's own pass. P3 and
    P4 are pinned to the lineage's owner Book, or to the reported spell's own Book when the registry records no owner;
    P5 is pinned to the Book of the Meld whose check failed, where that verdict and its reason live, so a borrower's
    failed full check of a lender's spell is listed in the borrower's Book. A P5 failure whose ERROR diagnostics naming
    the target all restate a broken dependency (`broken_spell_in_dag`, `root_not_viable`) records the class as
    `impacted_by_dependency`, pointing to its cause's incident (0.2.8407, #529). P5's diagnostics are read inside the
    recording's best-effort block, and a recording failure becomes a note on the raised error. An automatic Meld records
    nothing and raises what it raised before; the hard blocks of a lineage or verdict already invalid rerun and record
    nothing; no gate decision changes, and a passing check records nothing - the verdicts it publishes close the
    reasons, and the RiskManager's announcement resolves the incident.
   EVIDENCE:
   - src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:1214-1263
     (`_validation_required_locked`, `_write_flag_locked`) and
     src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:1156-1212 (`_apply_resolution_verdict`:
     one set per level)
   - src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:712-751 (`on_resolution_verdicts_retired`)
     and src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:1799-1853
     (`_forget_resolution_verdicts_locked` reports the lineage)
   - src/melder/aether/conduit/meld/meld.py:1103-1143 (P3, in `_ensure_lineage_resolvable`),
     src/melder/aether/conduit/meld/meld.py:2311-2391 (P4, `_refresh_dependency_structure`),
     src/melder/aether/conduit/meld/meld.py:1610-1708 (P5 in the gate) and
     src/melder/aether/conduit/meld/meld.py:1225-1238 (P5 in the deferred lane)
   - src/melder/aether/conduit/meld/meld.py:2393-2507 (`_run_target_pass`),
     src/melder/aether/conduit/meld/meld.py:2565-2772 (`_report_broken_spell`, `_record_broken_spell`: the pin, the
     dependents, the post-open check) and src/melder/aether/conduit/meld/meld.py:2939-2998
     (`_restates_broken_dependency`, `_recorded_diagnostics`)

### Sequence: What a Change Marks, and How Far a Check Reaches
Read at 9758736c4 (0.2.8346). It holds for a dynamic frame and a conjured Book: an automatic frame refuses these
changes after conjure, and before conjure no consumer is marked, because conjure checks every spell.
1. A mark gates a lineage's own state and raises its Book's validation flag. It builds nothing and disposes nothing:
   the next meld of that spell runs the check (Sequence: Meld-Time Validation Gate). A mark has one of three reaches:
   - *own* - the changed lineage alone (`register_index`, `mark_structural_change`);
   - *downstream* - everything built on it, however far. `mark_dependents_for_revalidation` follows the registry edges
     and, in every Book of the frame, the SpellContract consumers of each reached binding key.
     `compute_impact_closure` follows the edges only;
   - *waiting* - in ONE Book, the consumers that wait at an address or collect it: `list[...]`, UNRESOLVED_INPUT,
     AMBIGUOUS_INPUT and OVERRIDE_REQUIRED sockets (`mark_collection_dependents_dirty`). It stops at those consumers.
2. Which change marks what:
   - Late bind: own at once; waiting at the window's commit, under the spell's frame key and, for a spell bound under
     a spellframe or a binding name, its class's name too. Incident: `validation_required`, or `spell_broken`.
   - Notch: own, with the version's old verdicts retired; downstream; waiting at the commit. Incident: as a late bind.
   - A borrowed copy arrives or becomes active again (grant, link, a lender's notch): in the borrower's Book, waiting,
     then the SpellContract consumers of the copy's key and everything downstream of those. No incident.
   - Since 0.2.8367 (GitHub #532) a copy that arrives or leaves also marks what the Book builds itself on consumers
     that it has borrowed (`SpellSystemStates.mark_dependents_on_borrowed_consumers`); the lender's classes keep their
     plans. `validate_resolution()` marks downstream of what was broken when it began, before phases 1-4, and of every
     broken spell before it raises (`SpellbookCreationSystem.run_structural_phases`, #535), so what stands on a broken
     class is refused until a check passes, a borrower's classes too.
   - A borrowed copy is parked or leaves (a lender's notch, uncontract, clear, sever): the SpellContract consumers of
     its key and everything downstream of those. A sever marks, in each Book that borrowed, only the consumers of what
     left with the link, and a clear does the same in the Book of the conduit that asked (0.2.8358, GitHub #405). No
     waiting, no incident.
   - A pull does more than mark: it takes the stored objects of the SpellContract consumers it marks out of the
     borrowing conduit's own store, so the next meld of a `unique` consumer builds a new object. Since 0.2.8406 (GitHub
     #604) where a loan ends (uncontract, clear, sever, borrow all ending, a cluster's take-back) the consumers are only
     marked and keep what they stored. A managed consumer keeps its pool, and a conduit that is ending, or whose frame
     is, takes nothing out (0.2.8358). The disposal record goes with the object, so Melder never runs its disposal
     methods. That is meant: what a contract change drops isn't disposed, and whoever works in the world cleans it up
     (the owner, 2026-10-14; D48 in system_docs/design/decisions/INDEX.md). Objects further downstream stay stored, and
     can still hold the dropped one. A lender's notch only marks.
   - Ownership transfer: own; downstream by the edges; waiting in the SOURCE Book, the one its commit names
     (`Conduit._build_transfer_transaction_metadata`, `TransferOwnershipTransactionStrategy`). It also sets a "dirty"
     flag on each conduit it touches (`mark_conduit_dirty`), which nothing in src/melder reads.
   - `cleanup_spell` of the version that an index serves: own, then downstream by the edges, taken before they go
     (`unregister_index`). No waiting, no incident.
   - `bind_inactive`: nothing, also not a consumer that collects its address. The notch to that version marks.
   - `cleanup_spell` of a parked version, and the two index moves: nothing, unless an index ends empty. That one goes
     through `unregister_index` as above.
3. How far each check reaches:
   - A meld: its own spell, and the stale dependencies that its plan expands, one at a time, each behind its own gate.
   - The end of a late-bind window, and a notch with `validate=True`: phases 1-4 of the version it made active.
   - `devops_validate_pending`: the active version of each lineage with an unresolved `validation_required` incident,
     each checked as a meld checks it and then, in any case, by its full pass (`Meld._run_full_target_pass`). A lineage
     that is marked but has no incident isn't in the batch.
   - `Conduit.validate_resolution()` (0.2.8395, GitHub #531): the classes of the Book that a change marked or an earlier
     check refused, what each is built on first, one at a time, each held as a meld holds it and judged through the
     meld's own gates, resolved in this conduit's Book; melds of other classes go on. It runs in the Book's `VALIDATE`
     transaction where the frame lets the Book change, so it waits for conjure, binds, notches, transfers and another
     check, and they for it. A class another thread is still late-binding, and what would be built on it, is passed
     over. With `refresh_structural` this Book's own classes run their structural phases again first; a borrowed class
     does so only when it's stale. One cause raises its own error, several one report.
   - Every arrival and departure (0.2.8395, GitHub #531): each is announced once, by the operation that made it, after
     its maps and index settle (`Spellbook._mark_for_change`, `SpellSystemStates.mark_readers_of_change`). The Book's
     watchers of the arrived and the departed address names (collections, and classes refused over several providers,
     among them) and what the Book sees built on the changed class are marked, and above a reader the Book owns,
     everything built on it in any Book. So a second provider refuses a class that had picked one, after a member's own
     late bind too, and a class refused over a hidden provider that is cleaned up melds as a missing input. A parked
     version that arrives isn't announced.
4. OPEN FINDINGS, each with its ticket:
   - Closed by 0.2.8395: #385, #386, #210 and #392 (and #221, #502, #503, #522, #528, #541, #544).
   - #387: `cleanup_spell` opens no incident for the spells it marks, so `devops_list_incidents` and
     `devops_validate_pending` don't show them.
   EVIDENCE:
   - src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:1189-1477 (the downstream
     walk), src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:2161-2235 (waiting) and
     src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:1563-1673 (`unregister_index`)
   - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:866-914
     (`_default_dirty_marker`, the mark of every commit)
   - src/melder/aether/spellbook/spellbook.py:6256-6469 (`_dispose_spell`) and
     src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:1232-1275 (`_gate_transfer_impacts`)
   - src/melder/aether/conduit/conduit.py:7724-7808 (`validate_resolution`) and
     src/melder/aether/conduit/conduit.py:8435-8582 (`_validate_pending`, `_pending_validation_targets`)

### Sequence: Create Lesser Conduit
1. Parent Conduit fires pre-create hook.
2. Acquires a pooled shell or constructs a lesser with the shared Book/configuration.
   An optional exact name is assigned for this use before activation; idle shells remain unnamed.
3. Wires root-lineage pointers (`_root_conduit_id`, `_meld._resolution_conduit_id`) and root-conduit ward reference.
4. Fires activation, then attaches to the immediate parent. The named branch publishes Cloud,
   structural recording and Nexus metadata under its existing child lock, before post-created.
5. Pool return (`cleanup()`, or the exit of a `with` block over the lesser) disposes descendants first,
   then the lesser's SpellSpaces, then its own store. A named scope then retires records and named
   discovery and clears its name; an anonymous leaf checks the name once and performs no
   Cloud/recorder/Nexus work. Both detach, restore temporary hooks and publish the ready shell idle.
   Disposal failures do not stop the return: they are raised as one ExceptionGroup once the shell is
   back in its pool (0.2.8203). A descendant still attached after failing, or a failed named
   retirement, keeps the lesser attached for retry. A second soft cleanup of a pooled shell does nothing.

### Sequence: Upgrade Lesser to Normal
1. `Conduit.upgrade_to_normal(name, configuration=None, hooks=None)` validates an attached,
   childless dynamic lesser, the requested root name and hook payload, then drains its creation gate.
2. Constructs an empty new Spellbook through ordinary local/default/frame-wide configuration selection.
3. Prepares the same Conduit as an independent normal root with its own pool/cluster facade, retaining
   its ID and creation stores. Ward conversion removes both directions of the old parent relationship.
4. Calls the separate `Spellbook._conjure_existing_conduit` route with that prepared target. The Book
   runs normal configuration/compilation under the preserved ID, replaces Meld/Space lookup aliases
   and hooks, and clears old input/fast-door caches. Definitions and old verdicts do not transfer.
5. Registers the root, restores its original gate admission and runs normal activation/publication.
   Explicit `hooks` are local additions after activation. Pre-attachment failure restores the lesser.
6. The caller quiesces lineage changes, concurrent scope acquisition and foreign-thread managed
   Spaces. Current-thread managed, registered manual and idle pooled Spaces are rebound in place.

### Sequence: Link and Sever Conduits
1. `Conduit.link(target_conduit)`:
   - Requires dynamic mode and valid target.
   - Delegates to `ConduitWard._link` to establish contract.
   - Fires `on_conduit_post_link` hook on success.
2. `Conduit.sever_link(target_conduit)`:
   - Requires dynamic mode.
   - Delegates to `ConduitWard._sever_link` to remove contract.
   - Fires `on_conduit_post_unlink` hook on success.

### Sequence: Transfer Spell Ownership
1. `Conduit.transfer_spell_ownership(...)` checks, before anything starts and each with a RuntimeError: the conduit is
   not cleaned and is a normal root, the frame posture allows ownership transfer, the world is dynamic, and the target
   is a live root other than the source (0.2.8358, #478) in this conduit's aetheric frame (0.2.8280: "Cannot transfer
   spell ownership across different AethericFrames: <source> != <target>. ...", as `link` refuses a cross-frame peer).
   Only then does it open the `TRANSFER_OWNERSHIP` transaction, whose metadata (`_build_transfer_transaction_metadata`,
   through `_discover_transfer_footprint`) first refuses a place that an arriving object needs and the target's own
   object has (0.2.8358, D71), and with `move_creations=False` a managed spell while one of its objects is out
   (0.2.8360, D74), and with `force_unshare=False` a borrower that the new owner can't lend to
   (`refuse_unreachable_borrowers`, asked again in `preflight`, 0.2.8373), then runs the read-only preflight below, and
   hand the move to `ConduitWard._transfer_spell_ownership`.
2. `TransferOfOwnership.preflight()` captures borrowers, deps, creations.
3. `TransferOfOwnership.execute()`:
   - Marks lineage disabled (transfer_in_progress) and flips registries under lock.
   - Stamps every member that carries an owner stamp onto the target root - the active one in the flip, the
     parked ones as they migrate - registering each stamp-back first, so a failed transfer stamps them back and
     discards the empty managed pools its stamps composed (0.2.8246).
   - With `move_creations=True` (the default since 0.2.8239) moves the source store's instances of every index
     member into the target's store - a holder alone: the `many` objects built for it stay in the store that
     recorded them (0.2.8267) - and a managed version's pool with its idle objects and count; with `False` takes
     the active member's instances (its pool among them) out of the source store, neither moved nor disposed.
     Lineage instances stay where they were resolved. A transfer disposes nothing, and no arriving object replaces
     one of the target's own (0.2.8358): a place of the spell's own taken meanwhile fails the transfer, which is taken
     back. One exception to disposing nothing: a managed pool left behind by an earlier `move_creations=False`
     (src_components, Managed Spell Pools). A dependency's own move can fail alone (`_transfer_owned_dependencies`
     passes over it), for instance when a meld takes its place while the spells move: the spell still moves, the call returns
     without an error and reports the dependency as if it had moved, and the dependency stays with the old owner, with
     an `ownership_transfer_failed` incident open.
   - Unshares or repoints contracts/clusters.
   - Optionally transfers or dirties dependencies.
   - Marks lineage dirty/gated for revalidation.
   - When a step fails (0.2.8332, C11 of GitHub #209): `_rollback()` runs every undo step registered so far, newest
     first, whatever the earlier ones raised - since 0.2.8355 (GitHub #475) those that give a borrower its share back
     after all others, so the spell has its old owner first - then the cluster-share restore, and returns each one that
     raised as one line; `_lift_disable(gated=True)` leaves the index gated; `_versions_left_in_target` names the
     index's versions the target Book still owns. When a step failed or a version stayed behind, the error gets one note
     and the source conduit's logger one ERROR line naming both and, for a parked version, the repair; the
     `ownership_transfer_failed` incident lists them, critical when a version stayed behind. The original error is
     re-raised, the same object (Operational Invariants and Failure Modes and Error Paths, the failed transfer entries).
   - The failed transfer's two incidents - `ownership_transfer_failed`, and `ownership_transfer_needs_revalidation`
     when no conduit has a revalidator - are per-event (recorded per failure, outside the one-per-lineage key of the
     keyed kinds) and since 0.2.8335 (producer P6; Sequence: Incident Lifecycle) carry the Book that owns the
     lineage after the rollback (the source conduit's Book when the registry records none), the source and target
     conduits, the `TRANSFER_OWNERSHIP` request id as change id (the active root request `execute` runs inside;
     None outside a transaction) and the error's type and text as root cause; then the post-open check settles them
     when the lineage has no open reason left in that Book - except `ownership_transfer_failed` after an incomplete
     undo, which owes a repair and closes only when the spell leaves that Book (0.2.8355, GitHub #475). A failure to
     record the reminder, to read the pin or to run the check is one more note on the original error; until 0.2.8335 the
     reminder's failure was swallowed. EVIDENCE:
     src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:3872-4128 (`_record_incident`,
     `_record_revalidation_reminder`, `_incident_pin`, `_settle_if_no_open_reason`)
4. The target receives stewardship, not a working setup (0.2.8240). The spells the transferred one depends on
   stay with the source unless `include_dependencies` moves the direct ones, so once the source tears down, a
   moved instance can hold dependencies that were just disposed; the target purges what it does not want, binds
   what it needs (`UnresolvedInputError` names each missing input) and melds its own version.
   - Since 0.2.8369 (GitHub #546) who is concerned is looked up before the dependencies move
     (`_find_concerned_conduits`, which can fail, and then everything goes back); `_gate_transfer_impacts` takes that
     answer, only sets the marks, stays last, clears what a meld at the new owner left that came before a dependency,
     and leaves out a root that has ended since the look-up. The spell is disabled only until the flip, which registers
     it anew; from then on it is gated, so a meld at the new owner runs. A transfer passes over roots that end meanwhile
     (#545).
   - Since 0.2.8373 (GitHub #552, #557) a transfer moves or ends every loan of the spell, a loan of the whole index and
     of a parked version included, and holds those borrowers for its whole span. With `force_unshare=False` each loan
     moves to the new owner with its permission, over a link in the same direction; a borrower that the new owner can't
     lend to refuses the transfer before anything changes, naming it. The target's own earlier loan ends, and a refused
     removal of it fails the transfer. A cluster's loans are taken back, the links kept, and when the new owner is a
     member the cluster lends from it inside the transfer (`_take_back_cluster_shares`, `_lend_cluster_shares`); a link made
     for a cluster loan that then fails is cut again, and the report names members without the spell
     (`cluster_members_without_it`). The default `force_unshare=True` ends borrowers, index and parked ones too; the
     cluster's loans follow the spell in both modes (0.2.8375, GitHub #559), so `cluster_members_without_it` is filled
     under the default too.

### Sequence: SpellIndex Mutation Entry
1. Caller targets one live SpellIndex member through `Conduit.notch_spell(...)`,
   `Conduit.add_to_spell_index(...)`, or `Conduit.remove_from_spell_index(...)`.
   The entry point is the Conduit. Each verb names its spell by `spell_id=` (the
   spell_id `bind` or `bind_inactive` returned) or by `spell=`, exactly one, checked by
   the shared `_check_spell_argument` (0.2.8249). A notch's `_owned_notch_target`
   resolves the spell_id through the Spellbook's `_get_owned_spell` - the exact owned
   spell, active or parked - and refuses a spell the Spellbook does not own or one of
   another index before anything starts; the index moves' `_resolve_spell_to_move`
   resolves it the same way (`_owned_spell_by_id`) and refuses only a spell_id the
   Spellbook does not own, leaving the rest to their seams (step 5).
2. The Conduit derives the binding key plus source/target SpellIndex metadata
   and starts the corresponding transaction family through the frame's DevOps
   mediator: `notch`, `add_to_index`, or `remove_from_index`.
3. The resolved transaction strategy seals the owning spellbook/conduit
   surfaces and the targeted binding key for the duration of the mutation. The
   notch claims the Spellbook, the acting conduit and the conduits linked to it
   EXCLUSIVE and freezes their creation gates until it ends.
4. Inside the held transaction window a notch checks its target again
   (`_owned_notch_target`; a refusal ends the transaction as failed before the
   Spellbook is called), then the Conduit calls the Spellbook's
   internal entry - `_notch_spell(...)`, `_add_to_spell_index(...)` or
   `_remove_from_spell_index(...)` - which in turn delegates the member-store
   work to `_apply_notch(...)`, `_apply_add_to_index(...)` or
   `_apply_remove_from_index(...)`. THE ENTRY AND THE SEAM ARE DIFFERENT
   METHODS; the entry is what the Conduit calls, the seam is what mutates.
5. The seams execute the member-store work inside that held window:
   - notch first checks, under the Book lock, that the incoming version is the
     one parked in this Book under its spell_id, parked in the index and not
     being disposed by a `cleanup_spell`, and refuses it otherwise, nothing moved
     (`_refuse_unparked_incoming`, 0.2.8285); then it
     moves the index's address claim from the outgoing version
     to the incoming one by compare-and-set (`AethericFrame.repoint_lookup`)
     and refuses, nothing moved, an address another spell holds (0.2.8273);
     then it parks the outgoing active member, promotes the incoming parked
     member, repoints the index pointer,
     re-registers the index gated + dirty for lazy meld-time recompile (with
     the version's binding key), then marks everything downstream of the
     lineage for revalidation - its dependents by registry edge in any Book
     and the SpellContract consumers of its binding key, transitively
     (`SpellSystemStates.mark_dependents_for_revalidation`, 0.2.8250);
   - add/remove are membership-only moves that leave the spell owned and
     inactive with its id-keyed state untouched; add destroys an emptied source
     index, remove mints a fresh inactive index instead of destroying anything
     and registers it with the frame as `bind` registers the index it creates (0.2.8259);
   - before moving, the add and remove seams refuse (RuntimeError) a spell the
     Spellbook does not own and an active one; add also a target index it does not
     own and (ValueError) a version bound another way than the target index
     (`SpellIndex.check_admits`, 0.2.8273), remove a spell outside the source index
     or its only member; remove mints the new index with the moved version's
     binding (`SpellIndex.for_binding`), its source index's.
6. A notch then checks the version it made active, still inside the window (0.2.8262): when `validate` is True, the
   default, and the Book is conjured, `Spellbook._check_notched_version` runs its phases 1-4 there - every time,
   fresh, since 0.2.8334 (C15 of GitHub #209): a remembered result goes out of date in either direction, a cause
   removed or a provider bound between two notches, so it is never trusted - while the version is active and so in
   the pool Phase 3 resolves against. The phase runner runs Phases 1-4 only, so a version's Phase-5 root blueprint
   and later artifacts stay. From 0.2.8262 to 0.2.8333 the check ran only for a version never compiled - no Phase-4
   result and no Phase-5 root blueprint, the test the commit's structural validator used. With `validate=False` no
   Phases 1-4 run (0.2.8334): the version is active unchecked, its lineage gated by the seam as after any notch, so
   its first meld - or `Conduit.validate_resolution()` - checks it. The frozen creation gates keep every other meld
   of the sealed conduits waiting until the window ends, so no meld compiles the version at the same time as the
   check and none builds from it before the check has run. A version that passes, or is not checked, goes on to
   step 7. A version that fails stays active and broken (0.2.8334): nothing is undone; its Phase 1-4 result stays on
   it and Phase 4 has set its lineage `invalid`, so its melds raise SpellbookValidationError; and `_notch_spell` builds,
   while that result is still on the version, the report step 8 raises - SpellbookValidationError whose first line
   is `_notch_broken_line`'s "notch_spell: '<name>' (spell_id <id>) is now the active version of the index but failed
   its structural check, so it stays active and broken; notch back to '<name>' (spell_id <id>) to restore the version
   it replaced." ("...; the index had no active version before it." for an index with none), chained from the
   check's error - and goes on to step 7. A check that fails to run (any other error from it) aborts the window:
   `Spellbook._revert_refused_notch` runs the seam back toward the outgoing version (change reason
   `mutation_rolled_back`; its claim move gives the address back), registers the lineage's dependencies and the
   outgoing version's topology again, and resets the version's Phase 1-4 artifacts; the error propagates as it is,
   the transaction ends as failed, and step 7 never runs. From 0.2.8262 to 0.2.8333 a version that failed its check
   took that reversal too: `_notch_spell` raised SpellbookValidationError whose first line said the notch did not
   happen and named the version still active (`_notch_refusal_line`, removed with C15), the transaction ended as
   failed, and step 7 never ran.
7. Still inside the window, as `_notch_spell`'s after-switch hook, the conduit updates its borrowers, by design
   (0.2.8275), and since 0.2.8334 whatever the check found, or after no check with `validate=False`, so the
   borrowers follow a broken version too: `Conduit._deactivate_borrowed_spell` has every linked peer park its
   contracted copy of the outgoing version, `Conduit._activate_borrowed_spell` has every linked peer make
   a parked copy of the incoming version active again - a version grant parked by an earlier notch away
   comes back (0.2.8250) - and `ConduitWard._emit_index_notch` moves each index-link contract's
   subscription to the new version, parking the old copy and activating the new one on the receiver.
   An error there undoes the notch - `_revert_refused_notch`, then `Conduit._undo_borrower_fan_out` - and the
   transaction ends as failed; the fan-out's error is raised, not a report step 6 built, and the reversal resets
   the version's Phase 1-4 artifacts. A notch that stands - a broken version's too, since 0.2.8334 - is then
   journaled to the research record (`_record_research_promotion`).
   When that record raises, the notch stands (0.2.8367, GitHub #402): the borrowers have followed, its incident is
   recorded, it commits, and then the call raises.
   Every change of a borrower's active copy marks that copy's SpellContract consumers (0.2.8250), so
   borrowers build the new version at their next meld; objects built from older versions stay alive, so
   agents iterating on one object keep their work while it converges.
   A borrower's copy made active again - by the activate fan-out (`Spellbook._activate_contract_spell`) or the
   index emission (`Spellbook._ensure_contracted_active`), both through `Spellbook._reactivate_contracted_spell` -
   is also registered with the RiskManager for the borrower Book's root conduit, as a first copy is (0.2.8333,
   C9 of GitHub #209): the RiskManager reads that conduit's verdict for the version now active, `unknown` after
   a notch (the seam's `register_index` retires the verdicts held for the version it publishes), so the
   borrower Book's validation flag goes up and its next meld compiles the version through the meld-time gate,
   as the lender's does - also a version the lender staged after conjure and never melded, which the notch
   compiled through Phase 4 only. Since 0.2.8336 (C14 of GitHub #209) the reactivation first announces the copy's
   frame key, and a framed copy's type key, to the borrower Book's collection-dependent watchers, as an added copy
   does, so a borrower consumer refused while the copy was parked resolves it at its next meld.
   Then, still inside the window and before the commit, `_notch_spell` records what the check found (0.2.8335;
   Sequence: Incident Lifecycle): `spell_broken` for a version that failed it, with the NOTCH request id as change
   id and the dependents the seam's marking reached (`_apply_notch` returns the set
   `mark_dependents_for_revalidation` returned) that have an open reason in their own Book, each pinned to its own
   Book; otherwise `validation_required` - for a version that passed, or that `validate=False` did not check -
   unless the version is bound resolvable=False, which owes no full check. `Conduit.notch_spell` passes the NOTCH
   session's request id as `_notch_spell`'s required keyword `change_id`, refused before anything moves when it is
   not a non-empty str. Both of the promoted id's verdict marks stay (`gated` at the spell and the root level): the
   root-level reason is what the version's `validation_required` incident waits on, closed by its full check at its
   next direct meld or through `devops_validate_pending` in a Nexus capability or codegen room
   (`Conduit._validate_pending`; a codegen room's alone at 0.2.8338, the capability room's too since 0.2.8339; the
   public `Conduit.validate_pending()` until 0.2.8338), which the incident's summary names. A recording failure is a
   note on the report step 8 raises, or an ERROR log line when there is none; a no-op notch and an aborted window
   record nothing. The notch's transaction metadata also carries the caller's `change_reason` as its str value, the
   `why` of the notch's change record (Sequence: Change Records).
   EVIDENCE: src/melder/aether/spellbook/spellbook.py:4680-4774 (`_notch_spell`: `change_id` checked first, the
   marked set kept, the recording after the journal), src/melder/aether/spellbook/spellbook.py:5342-5400
   (`_record_notch_incident`), src/melder/aether/spellbook/spellbook.py:4954 and
   src/melder/aether/spellbook/spellbook.py:4998-5026 (`_apply_notch` keeps the marked set, gates both verdicts of
   the promoted id and returns the set) and
   src/melder/aether/conduit/conduit.py:6545, 6577, 6617 (`change_reason` in the metadata, the NOTCH session, the
   change id handed to the Book)
8. The notch commits, then reports a failed check (0.2.8334, C15 of GitHub #209): `_notch_spell` returns the report
   step 6 built, or None, and `Conduit.notch_spell` ends the transaction committed (`end_transaction(success=True)`;
   the structural commit validator compiles nothing for a notch since 0.2.8334 - until then it ran Phases 1-4 for a
   notched member never compiled, and so skipped every member the entry had checked), then raises that report, so
   the caller meets the error with the notch standing; otherwise it returns the Spell it resolved. A commit that
   raises propagates its own error, and the report is not raised. A notch back to the version the broken one
   replaced is checked as any notch is and restores it for the lender and its borrowers. Until 0.2.8333
   `notch_spell` returned the Spellbook's result, the Spell, after the commit.
   EVIDENCE:
   - `src/melder/aether/spellbook/spellbook.py:Spellbook._notch_spell`, `Spellbook._check_notched_version`,
     `Spellbook._notch_broken_line`, `Spellbook._revert_refused_notch` and
     `src/melder/aether/conduit/conduit.py:Conduit.notch_spell` (steps 6-8; 0.2.8334)
   - src/melder/aether/spellbook/spellbook.py:4718-4774 (the check, the fan-out hook, the abort path and the journal
     entry in `_notch_spell`), src/melder/aether/spellbook/spellbook.py:5176-5215 (`_check_notched_version`, which
     skips no version), src/melder/aether/spellbook/spellbook.py:5218-5249 (`_notch_broken_line`) and
     src/melder/aether/conduit/conduit.py:6601-6633 (the window's end: the abort path, the commit and the raise)
   - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:835-864
     (`ChangeControlManager._default_structural_validator`, which compiles nothing; 0.2.8334)
   - src/melder/aether/spellbook/spell_compiler/spell_compiler_system.py:794-845 (`run_structural_phases`: Phases
     1-4 only) and src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_4.py:151-160 (a broken spell's
     lineage set `invalid`)
   - `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py` (the notch stands for a
     broken version: lender, borrowers, Nexus, the journal, the message, a notch back; the fresh check;
     `validate=False`) and
     `tests/component/melder/aether/conduit/test_conduit_component_notch_check_holds_other_melds.py` (a meld on
     another thread waits for the window; 0.2.8334)
   - `src/melder/aether/spellbook/spellbook.py:Spellbook._reactivate_contracted_spell`,
     `Spellbook._register_spell_with_risk_manager` and
     `tests/component/melder/aether/conduit/test_conduit_component_borrower_melds_lender_notched_version.py`
     (step 7's registration, 0.2.8333)
   - src/melder/aether/spellbook/spellbook.py:4776-5174 (`_apply_notch`, `_refuse_unparked_incoming`,
     `_refuse_taken_address`; remeasured 2026-12-16 at 0.2.8336)
   - src/melder/aether/spellbook/spellbook.py:5643-5761
   - src/melder/aether/spellbook/spellbook.py:5961-6093
   - src/melder/aether/aetheric_frame/lookup_container.py:157-201 (`LookupContainer.repoint`)
   - src/melder/aether/conduit/conduit.py:6377-6633
   - src/melder/aether/conduit/conduit.py:6635-6853
   - src/melder/aether/conduit/conduit.py:6855-7086
   - src/melder/aether/conduit/conduit.py:7388-7417
   - src/melder/aether/conduit/conduit.py:7419-7462
   - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py:246-276
   - src/melder/aether/conduit/conduit_ward/conduit_ward.py:2916-3002
   - src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:1189-1477

### Sequence: Change-Control Revalidation
1. `ChangeControlManager.revalidate_dirty_roots(conduit_id, ...)`:
   - Copies dirty roots for the conduit and calls the registered revalidator outside the lock.
   - On success, clears dirty sets and resets monitor state for that conduit.
2. `Meld._gated_validation_required(...)` checks `is_root_dirty(conduit_id, root_id)` and raises `MeldExecutionError` for dirty roots.
3. Survey note (2026-09-26): no shipped path marks roots dirty through `notify_spell_changed`, so this loop is
   mechanically live but unreached; the registry-side gating in `SpellSystemStates` (bind, notch, contract,
   transfer, index destroy) is the live invalidation path.

### Sequence: Incident Lifecycle
Since 0.2.8335 (GitHub #372) melder records what is broken or still owed in a dynamic frame as incidents, kept by
the frame's IncidentManager on the DevOps plane, and resolves them itself; agents read them. An automatic frame
records none, and conjure opens none in either mode: it still raises for a broken spell and makes no conduit.
1. Kinds. Each incident is pinned to a Book (`spellbook_id`) and a lineage (`spell_index_id`):
   - `spell_broken` (severity error): a spell whose own check failed - its root cause (code and text) and either
     the change that surfaced it (`change_id`: a late bind's window or a notch's request id) or the check that found
     it (`found_by`: `meld`, `validate_resolution`);
   - `impacted_by_dependency` (warning): a spell broken only because a spell it depends on is - it points at its
     root (`root_incident_id`), the root lists it (`dependent_incident_ids`), and it resolves with its root;
   - `validation_required` (warning): a version a notch or a late bind made active that was not found broken and
     still owes its full check (every phase, as a meld runs them); none for a version bound resolvable=False;
   - the ownership transfer's per-event kinds, `ownership_transfer_failed` and
     `ownership_transfer_needs_revalidation`, recorded once per failure.
   At most one unresolved incident of the first three kinds per (Book, lineage): a re-detection refreshes it (its
   occurrence count grows), and a failed check converts `validation_required` or `impacted_by_dependency` into
   `spell_broken` in place, keeping its id and change id; a converted dependent leaves its former root's list.
   After a whole check that raises, every dependent of the broken spell waits for a check, so each has an entry
   (0.2.8367, GitHub #535).
   Since 0.2.8407 (GitHub #529, #387) a class refused only for what it is built on points at its cause's `spell_broken`
   incident whoever checks first, and a failed check can turn a `spell_broken` or `validation_required` incident into
   `impacted_by_dependency`. A `cleanup_spell` in a dynamic frame is a producer of `validation_required` for each class
   built directly with the removed version.
2. Producers: P1 the late bind's post-commit compile (Sequence: Bind Spell, step 2); P2 the notch (Sequence:
   SpellIndex Mutation Entry, step 7); P3-P5 the meld gate (Sequence: Meld-Time Validation Gate, step 11); P6 the
   failed ownership transfer (Sequence: Transfer Spell Ownership); P7 `Conduit.validate_resolution()`, whose
   structural run opens `spell_broken` (found by `validate_resolution`) for each broken spell of its error and
   re-raises the same error. Each producer computes its arguments first - the Book (P5: the Book of the Meld whose
   full check failed; the others: the lineage's owner Book, `SpellSystemStates.owner_spellbook_id`, or the
   producer's own Book when the registry records none), the dependents (`SpellSystemStates.dependents_of`, a
   read-only walk of the reverse edges and contract consumers, or at a notch the set its marking returned, each
   paired with its own owner Book and kept only when `RiskManager.lineage_has_open_reason` holds there, so an
   unaffected consumer is never named) and the root cause (`IncidentManager.root_cause_of`: the spell's Phase-4
   errors, else the conduit's recorded ERROR diagnostics, else a fallback code) - then opens, then runs the
   post-open check: when the lineage has no open reason left in that Book the IncidentManager is told it settled,
   so no incident stays open without one, but for one that owes a repair (below, 0.2.8355). The recording is documented
   best-effort: a failure becomes a note on the error the producer raises, or an ERROR log line when it raises nothing,
   and the producer raises or returns exactly what it did before.
3. Resolution, by melder only. The RiskManager announces to its listener - `IncidentManager.on_lineage_settled`,
   registered by DevOpsManager at construction - with its lock released: `(Book, lineage, "validated")` when a
   change leaves the lineage with no open structural, spell-level or root-level reason in that Book after it had
   one; `(Book, lineage, "removed")` when `unregister_spell` leaves no bucket of the Book tracking it (a disposal, a
   transfer out); `(None, lineage, "removed")` when its structural validity becomes `CLEANED` (it left the frame).
   "validated" resolves that Book's unresolved incidents of the lineage except dependents; "removed" resolves that
   Book's, or with no Book every Book's, of every kind; then each `spell_broken` root resolved takes its unresolved
   dependents with it (`resolved_by` "root_resolved"). The first resolution is final; a new failure opens a new
   incident. A listener's error is logged at ERROR by the RiskManager, and the Book's flag was written before.
4. Agents read incidents through a Nexus room's `devops_list_incidents(conduit_id, *, status=None, frame_name=None)`
   (capability and codegen rooms; 0.2.8338, GitHub #380). The command enters its command action and, under the
   command lock, requires the room's `RiftDevOpsSystem`, resolves the frame and the conduit through the room's lookup
   and hands the conduit to `RiftDevOpsSystem.list_incidents`, which takes a status as None, a member of
   `IncidentStatus` or its str value - refusing any other before the conduit is read - and returns the conduit's
   `_list_incidents(member)`: detached, frozen `IncidentRecord` values of the conduit's Book, open first, then
   acknowledged, suppressed and resolved, in opening order within each. From 0.2.8335 to 0.2.8337 the read was the
   public `Conduit.list_incidents(status=None)`. The labels acknowledge and suppress live on the internal
   `Incident`, refuse a resolved incident and change no reason, verdict or flag. The latest 256 resolved incidents
   of a frame are kept (`IncidentManager.RESOLVED_RETENTION`); an unresolved one is never dropped. Meld never reads
   an incident, and the warm meld path writes nothing.
5. Known limits: a fix that does not re-gate a broken spell (disposing one of two competing providers) leaves its
   incident open until `validate_resolution()` - every `spell_broken` summary says so (a re-check on disposal is a
   #209 follow-up); a dependent opened while its lineage had an open reason stays open after its own reasons close,
   until its root resolves or its lineage leaves its Book; and a notched version with no Phase-5 root blueprint of
   its own, whose spell-level verdict a consumer's target pass stamped `valid`, never publishes again at a direct
   meld the root-level verdict its notch gated, so its `validation_required` incident stays open until a capability
   or codegen room's `devops_validate_pending` runs its full check (Sequence: Validate Pending; the capability room's
   since 0.2.8339). The last is pinned by a test that writes the notch's mark itself; that a real notch reaches it
   is UNKNOWN (Unknowns).
   EVIDENCE:
   - src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py:430-845
     (`open_broken_spell_incident`, `open_validation_required_incident`, `on_lineage_settled`),
     src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py:847-974 (`list_records`,
     `root_cause_of`) and src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py:1044-1299
     (open, convert, link, resolve and retention helpers)
   - src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident.py:518-598 (the labels refuse a resolved
     incident; `resolve` is final) and
     src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_record.py:14-198 (`IncidentRecord`)
   - src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:520-635 (`unregister_spell`,
     `on_structural_validity_change`: the "removed" and "validated" announcements),
     src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:839-925 (`lineage_has_open_reason`,
     `add_lineage_settled_listener`) and src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:1380-1424
     (`_announce`)
   - src/melder/aether/aetheric_frame/dev_ops/dev_ops_manager.py:187-197 (the listener wired before SpellSystemStates
     is attached)
   - src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:656-694
     (`owner_spellbook_id`) and
     src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:1244-1396
     (`dependents_of`, `_walk_dependents_locked`)
   - src/melder/aether/spellbook/spellbook.py:7472-7681 (the Spellbook's producers' protocol),
     src/melder/aether/conduit/conduit.py:7724-7808 and :8276-8384 (P7) and
     src/melder/aether/conduit/conduit.py:8386-8433 (`_list_incidents`)
   - src/melder/nexus/rift/command_system/command_system.py:1298-1358 (`devops_list_incidents`),
     src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:174-212 (`RiftDevOpsSystem.list_incidents`)
     and src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:260-294 (`_incident_status_of`)
   - `tests/component/melder/aether/conduit/test_conduit_component_validate_pending.py`
     (`test_the_full_pass_clears_the_case_a_direct_meld_leaves_open`, the known limit)

### Sequence: Change Records
Since 0.2.8335 (GitHub #372; #371 P3) every root transaction that ends, and every `cleanup_spell`, leaves one
`ChangeRecord`, a frozen value record kept by the frame's ChangeControlManager. Four changes leave none (step 3).
1. Every root transaction that ends writes exactly one, through the TransactionMediator's injected
   `record_change_fn` - the ChangeControlManager's bound `record_change` - after the strategy's `on_end`, in a nested
   `finally`, on every exit path: `committed` once the orchestrator committed (also when `on_end` raises after it -
   the change stands), `aborted` once an abort-only session's rollback completed, `failed` when the commit pipeline,
   the strategy's commit delta or the orchestrator commit raised and the session was rolled back, or the abort path
   itself raised. The record reads the session alone: the request id (`tx-` plus a uuid4 hex), the transaction's
   lowercase name, the live submitter identity's `owner_kind` and `owner_id` (None for a session without one), the
   request's Book and conduits, and from the staged metadata the `spell_id`, the `spell_index_id` (or `index_id`)
   and the `change_reason` as `why` - only a non-empty str, so today only the notch names a why.
2. `Conduit.cleanup_spell` runs no transaction and writes its own record once its target resolved: an operation id
   (`op-` plus a uuid4 hex), type `cleanup_spell`, the conduit's identity (None on a lesser conduit), the Book and
   conduit, the spell id, the index id only when the disposal destroyed the index, no why, and `committed` when the
   disposal and the index-destroy emission returned, else `failed` with the disposal's error unchanged. Everything
   but the outcome and the index id, the writer included, is read before the disposal, so a root teardown that lands
   meanwhile cannot stop the record. A call refused before its target resolved writes none.
3. No record: three changes that run no transaction - `create_cluster`, `set_new_policy` and the cleanup of a root
   conduit (run at 9758736c4, GitHub #398) - as well as a refused admission (no session exists), a nested leave, a
   session that never ends, and the checks - a meld, `validate_resolution()`, the owed checks a capability or codegen
   room's `devops_validate_pending` runs (`Conduit._validate_pending`; the capability room's since 0.2.8339) - which run
   no transaction. `delete_cluster` does leave one since 0.2.8370: `cluster_leave`, when a member is still there, beside
   the unelection's when there was a leader (GitHub #527). A late bind's post-commit compile and window end run after
   their session ended and belong to its record.
4. The ChangeControlManager keeps the last 256 records per frame (`CHANGE_RECORD_LIMIT`) in a deque under its own
   leaf lock, oldest dropped; `list_change_records()` returns them oldest first as a detached tuple. Records live in
   memory only; neither writer reads the frame's mode; meld never reads them. A record-write failure propagates -
   from the mediator after `on_end`, chained over an error in flight, and from `cleanup_spell` after the disposal.
   EVIDENCE:
   - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py:1150-1341
     (`_finalize_root_session`, `_write_change_record`, `_change_record_for`, `_metadata_text`)
   - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:249-264 (the queue
     before the mediator, `record_change_fn=self.record_change`) and
     src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:1208-1272
     (`record_change`, `list_change_records`)
   - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_record/change_record.py:5-121
     (`ChangeRecord`)
   - src/melder/aether/conduit/conduit.py:7088-7290 (`cleanup_spell`'s record and `_record_cleanup_change`)

### Sequence: Validate Pending
`devops_validate_pending(conduit_id, *, spell_ids=None, frame_name=None)`, a command of the Nexus capability and
codegen rooms (GitHub #380; the codegen room's alone at 0.2.8338, the capability room's too since 0.2.8339 by the
owner's decision of 2026-12-17, because notches happen there through the live conduits it hands out), runs in one
call the full checks that notches and late binds left owed in one reachable conduit's Book - after a batch of
notches, or a group notch. The check landed at 0.2.8335 as the public `Conduit.validate_pending(*, spell_ids=None)`;
it is unchanged and stays on the conduit as the private `Conduit._validate_pending(spell_ids)`. The static room does
not list the command (nor, at 0.2.8338, did the capability room).
1. The command enters its command action (the room's Rift gate ticket, its hooks, and a memory record on success
   when room memory is on) and, under the command lock, requires the room's `RiftDevOpsSystem` (RuntimeError in a
   room with none), resolves the frame - the room's default runtime frame when `frame_name` is omitted - and the
   conduit through `_get_conduit_by_id_locked` (raw-runtime access, the frame's command enablement, the conduit's
   command ACL: ValueError). It then releases the command lock, keeping its gate ticket, so the room's other commands
   do not wait behind a batch, and hands the conduit to `RiftDevOpsSystem.validate_pending`. That refuses a bad
   `spell_ids` before the conduit is touched (it takes None or a non-str sequence of non-empty str; TypeError for a str,
   a non-sequence or a non-str entry, ValueError for an empty one, each naming
   `devops_validate_pending(spell_ids=...)`) and calls `Conduit._validate_pending(spell_ids)`, which refuses a cleaned
   conduit; an automatic frame returns `()` and reads nothing.
2. The batch: the active version of each lineage with an unresolved `validation_required` incident pinned to the
   conduit's Book, in the order `IncidentManager.list_records` returns them (open, then acknowledged and suppressed,
   each in opening order); a lineage that left the Book and a resolvable=False version are skipped. `spell_ids`
   narrows it to the lineages whose active version the ids name; an id not active in the Book, or with nothing
   pending, is neither checked nor returned.
3. Each check, one at a time, holds one ticket of the conduit's creation gate, as a meld does (it waits out a
   notch's frozen gate and is refused at a closed one): the meld gate (`Meld._ensure_lineage_resolvable`), the
   deferred lane when the spell is flagged `resolution_required`, then `Meld._run_full_target_pass` - the full
   target pass whatever verdicts it reads, under the spell's rebuild window and lock - which also checks the
   version a direct meld cannot clear (Sequence: Incident Lifecycle, step 5). Nothing is built; a spell whose verdict
   was owed runs the target pass twice.
4. A passing check records nothing: its verdicts settle the lineage and the announcement resolves the incident
   "validated". A failing one is recorded by the gate's producer (P3-P5; the incident converts into `spell_broken`
   in place, keeping its change id), and the batch goes on; after it one SpellbookValidationError names every
   failed spell, its first line counts them, and each failure's own message is one note on it. Any other error
   propagates at once, after its ticket is released, leaving the rest pending. The call returns the passed spell
   ids, runs no transaction and writes no change record. The batch error's first line is "devops_validate_pending:
   <n> of <m> pending spells failed their full check; ..." (Failure Modes and Error Paths).
   EVIDENCE: src/melder/nexus/rift/command_system/command_system.py:1360-1428 (`devops_validate_pending`),
   src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:214-257 (`validate_pending`),
   src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:297-334 (`_check_pending_spell_ids`),
   src/melder/aether/conduit/conduit.py:8435-8582 (`_validate_pending`, `_pending_validation_targets`) and
   src/melder/aether/conduit/meld/meld.py:2514-2563 (`_run_full_target_pass`)

### Sequence: SpellSpace Usage
1. `conduit.enter_spellspace()` takes a pooled space, clears its released flag and pushes it on the
   calling thread's stack; `create_spellspace()` takes one for manual use and registers it with the conduit.
2. `SpellSpace.meld(...)` and `purge(...)` refuse a released space with SpellSpaceScopeError, then run
   through the space's own SpellSpaceMeld door. There is no active-scope check, no `reset()` and no version.
3. The block exit pops the space (LIFO-checked), disposes its own store, restores temporary hooks and
   releases it to the pool, which sets the released flag; manual `cleanup()` does the same and unregisters
   it. A disposal failure is raised after the release (0.2.8203). A space released or destroyed inside its
   own block only leaves the stack at exit, and a second cleanup of a released space does nothing.

### Sequence: Cleanup
`Cleanable` defines the idempotent cleanup contract every one of these
implements. THE RECURRING SHAPE IS THAT THE LOGGER GOES LAST - a type tears down
what it owns while it can still report a failure, and only then loses the ability
to report.

1. `Conduit.cleanup()` on a root, and `permanent_cleanup()` on a lesser, fire hooks and tear down
   Meld, ConduitWard (the lesser lineage, and the links: a root severs each of them here; an ending side lets go of
   nothing at that, so step 7 closes its SpellContract consumers, 0.2.8358; at the end of a frame a borrower's root
   ends before its lender's), SpellSpaces and
   Creations, clear hooks, logger last, and
   then raise the collected disposal failures as one ExceptionGroup (0.2.8203). A root first closes every creation
   gate it owns - its own, its lessers' and its Book's indexes' - so a meld that arrives afterwards is refused, and
   gives the melds already inside up to one second (0.2.8331, C10 of GitHub #209; Operational Invariants), which running
   checks share (0.2.8357, GitHub #415); its links end before the ward takes its own lock. A lesser's
   ward also takes the lesser out of its parent's lesser registry, so it does not resolve by
   id (0.2.8319, GitHub #354). On a lesser, `cleanup()` is the pool return of the Create Lesser Conduit sequence.
2. `Spellbook.cleanup()` cleans spells and SpellIndex keys - its parked versions and the indexes only they
   hold included (0.2.8260), each index's creation gate unregistered from the frame's controller and cleaned with it
   (0.2.8331) - and every bind-window record a session that never ended left behind (0.2.8335; its reason leaves
   with the conduit's RiskManager bucket, its marks with the lineages) - then configuration and validators, deletes
   references, logger last. All three ways to end a world - the Book's own cleanup, its frame's end and the Aether's
   end - run it to the end, because it takes the RiskManager from the frame it holds (0.2.8352, GitHub #496; from
   0.2.8344 to 0.2.8351 a frame or Aether teardown stopped it there).
3. `Aether.cleanup()` opens the LoadGate and cleans the aetheric mediator plane first, so parked waiters wake;
   then the frames; then `ReleaseManagedSpell` (the frames' root stores have unregistered their pools) and the
   process-wide `SpellIdRegistry` (the frames' Books have released their spell_ids; 0.2.8327) and
   `InstalledPackages` (0.2.8363); then Crystallizer, MutationResearch, the configuration, Nexus and the utility system.
   It resets singleton state in a `finally`, whatever a child raised, and cleans the logger last.
4. `AetherUtilitySystem.cleanup()` clears the channel-resolver and
   default-logger providers and resets singleton state for tests.
5. `Nexus.cleanup()` first drains every registered Rift's gate (0.2.8301, GitHub #274, step 3): with no Nexus lock
   held it closes them all, so newcomers are refused everywhere at once, then waits for the threads inside under
   ONE deadline shared by all Rifts (`projection_refresh_gate_timeout_seconds`), logging a WARNING for a Rift whose
   threads outstay it and cleaning that Rift anyway; a caller inside a Rift is not waited for. Then it cleans
   registered Rifts, Nexus frame records, logger state, calling each Rift's `cleanup()` under the Nexus lock
   (src_components, Unknowns).
6. `Rift.cleanup()` marks the Rift cleaned under its lock (`_mark_cleaned`) and then, with no Rift lock held
   (`_clean_owned_state`), cleans the one owned space, the owned config snapshot and the owned `RiftGate`, clears
   Rift-local metadata, cleans the projection sets and the engaged `FrameLinkContract` objects, logger last; it
   keeps `_lock` (0.2.8289). The room does the same: `RiftSpace.cleanup()` marks itself under the room lock, then
   cleans its viewer, command system, workstation, event system and memory system. `Nexus.remove_rift`, and since
   0.2.8367 `Rift.cleanup()` through the same step (GitHub #495), first drains the Rift's gate with no Nexus lock held
   (0.2.8301, GitHub #274, step 3): a newcomer at any agent door is refused, the threads inside finish their calls and
   leave, and a drain that runs out of time raises RuntimeError and removes nothing. It then marks the Rift inside its
   registry phase (`Rift._mark_cleaned_for_removal`) and runs `_clean_owned_state` after the Nexus lock (0.2.8291,
   GitHub #274).
7. `Creations.cleanup()` calls each Spell's established methods in list order and may raise
   `ExceptionGroup` - it AGGREGATES failures rather than stopping at the first, so a
   single bad object cannot strand the rest of the scope. Since 0.2.80 that holds per
   method too: every declared method runs even after one fails, and each failure is
   chained from what the method raised. Since 0.2.8203 the Conduit, ConduitWard and
   SpellSpace teardowns above it finish the same way and raise its groups last.
   A root store unregisters its managed pools from `ReleaseManagedSpell`, then cleans them first, newest first -
   their idle objects and the `many` children recorded with every pooled object, out ones included - before its
   disposable registry, because a pool is composed at conjure, before the uniques its objects hold; their failures
   join the same group (0.2.8243). The root's ward (its lesser lineage) and SpellSpaces end before its store, so a
   consumer held there gives a leased object back while the pools still take it; a consumer the root's own store
   holds meets an unregistered pool, and the teardown reports that release's error like any disposal method that
   raises. This follows the owner's rule that a root's teardown cleans only what it holds (Operational Invariants).

## Runtime Type Names (Concrete, No Interface Layer)
The runtime uses CONCRETE types on these surfaces. There is no `I*` interface
layer for them, so type against the concrete classes:
- `RiftEvent` - room-local event record
- `RiftMemory` - room-local memory record
- `CodegenValidationResult` - codegen validation verdict
- `CodegenExecutionResult` - codegen execution outcome
- `CodegenTransactionContext` - per-call codegen transaction context
- `Conduit` - conduit; link targets and rooted-creation returns

`Conduit.link(...)` performs a CONCRETE `isinstance(target_conduit, Conduit)`
check and raises `TypeError("Expected Conduit-compatible object, got {type}")`.
THIS IS NOT A STRUCTURAL CONTRACT AND CANNOT BE SATISFIED BY DUCK TYPING - a
conduit-shaped object that is not a `Conduit` subclass is rejected outright.
  EVIDENCE:
  - src/melder/aether/conduit/conduit.py:6326-6328 (the check and the raise)
  - src/melder/nexus/nexus_frame_builder.py:254 (`create(...) -> Conduit`)
  - src/melder/nexus/rift/rift_space/event_system/rift_event.py
  - src/melder/nexus/rift/rift_space/memory_system/rift_memory.py
  - src/melder/nexus/rift/codegen_system/validation/codegen_validation_result.py
  - src/melder/nexus/rift/codegen_system/execution/codegen_execution_result.py
  - src/melder/nexus/rift/codegen_system/codegen_transaction_context.py

## Extension Points
These are the ARCHITECTURE-LEVEL seams. Per-component extension points live in
each entry in `src_components.md`; this list is the set that crosses components.
- `SpellbookConfiguration` hooks for Conduit lifecycle and the Meld pipeline.
- Logger provider registration through `AetherUtilitySystem` and the hosted
  `InitHelpers` resolution path.
- Spellbook binding hooks (pre / activation / post).
- Dynamic Conduit policies and `ConduitCluster` auto-sharing.
- Validation strategies registered in `SpellValidationSystem`.

## Operational Invariants

### Late bind: it compiles after its commit and stays bound when it fails

- A late bind compiles right after its commit, and one that fails stays bound and broken (0.2.8328, #362, C6 of #209):
  a bind after conjure registers its spell and its window commits; the commit compiles nothing (ChangeControlManager's
  structural validator served notches only until 0.2.8333 and compiles nothing for any transaction since 0.2.8334, C15
  of GitHub #209). Right after the outermost end of a window that committed, in the call
  that bound the spells - `bind`, `bind_inactive`, `ensure_bound`, `scan` or the exit of a `with
  book.transaction("bind")` block - `Spellbook.end_transaction` runs `_finish_bind_window`:
  `_compile_committed_late_binds` takes, under the Book lock, the spells its own window record late-bound that are
  still the Book's active versions (one record per window since 0.2.8335; until 0.2.8334 Book-level lists every
  window shared), runs Phases 1-4 with no Book lock held on those with no Phase-4 result - one the binding
  thread melded inside its window is not compiled again - and raises SpellbookValidationError for each broken one,
  fresh or compiled broken in the window, its first line "'<Name>' (spell_id <id>) is bound but broken: its structural
  check failed after its bind committed and nothing was undone, so its melds raise this error. Fix the cause the
  report below names, or dispose it with cleanup_spell and bind it again." before the report, chained from the phase
  runner's error; in a dynamic frame it records the window's incidents first (Sequence: Incident Lifecycle). Then, in
  a `finally`, `_end_bind_window` clears the window's own marks and closes its own reason (until 0.2.8334: the
  Book-level list and the flag pin), so another thread's meld of a late-bound spell is refused until the compile has
  run (Sequence: Meld-Time Validation Gate, step 10) and meets the verdict after it. Nothing is undone: a broken spell
  stays in every registry with its lineage invalid and its melds raise the report; a retry of the same object meets
  `SpellIdCollisionError` (`ensure_bound` answers it found); fixing the cause makes its next meld check it again and
  build (measured: a HIDDEN_PROVIDER spell whose class was then bound bare), and `cleanup_spell` disposes it. A
  consumer whose plan needs a broken spell is refused at its meld (SpellbookValidationError, "Spellbook validation
  failed. The dependency graph has errors."). A broken spell keeps the Book's validation flag up, so every meld of the
  Book takes the gate until it recovers or is disposed. ChangeControlManager installs no default abort hook. Another
  thread building, inside the window, a consumer the binding thread compiled over a window spell (C6 of #209) builds
  from a spell that stays, since nothing undoes it. Locks: none added; the compile takes the Book lock for its
  snapshot only, after the window's claims are released, so an admitted operation of the Book or a `cleanup_spell` may
  land between the commit and the compile, and a spell it took away is not compiled.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.end_transaction`, `Spellbook._finish_bind_window`,
  `Spellbook._compile_committed_late_binds`, `Spellbook._late_bind_broken_line`, `Spellbook._end_bind_window`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:ChangeControlManager._default_structural_validator`,
  `ChangeControlManager._dispatch_commit_validator` and
  `tests/component/melder/spellbook/test_spellbook_component_failed_late_bind_stays_bound.py`.

### Validation-required flag: only the RiskManager writes it

- A Book's validation-required flag is written only by the RiskManager, under its lock, computed from the open
  reasons at every change (0.2.8335, GitHub #372): after construction (True) the only writer is the RiskManager,
  through the Book's plain setter `_set_spellbook_validation_required` - one store, no lock, no callback - in the lock
  hold of the change that called for it, so two writes for one Book are serialized and the later is computed from
  the later state. The flag is up while any reason of the Book's conduit buckets is open - a structural, spell-level
  or root-level key outside `SpellSystemStates.non_resolvable_index_ids`, any `spell:<id>` key, or an open window -
  and it is computed from the sets, never kept as a count, because the exclusion set changes without a reason event
  of its own. A seeding error in `register_conduit` removes the new bucket and writes the flag True, the safe value,
  before it propagates. Lock order: registry -> RiskManager; the RiskManager never takes the registry lock while
  holding its own, and calls its listeners with it released. The warm meld path is unchanged: it reads only the flag.
  Until 0.2.8334 the RiskManager computed the flag from a copy and called the setter outside every lock, swallowing
  its error, and the setter ORed in the Book's late-bind pin.
  EVIDENCE: src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:1214-1263
  (`_validation_required_locked`, `_write_flag_locked`),
  src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:374-456 (`register_conduit`: the seeding
  fail-safe) and src/melder/aether/spellbook/spellbook.py:9610-9641
  (`_set_spellbook_validation_required`).

### Bind window: it owns its record, reason and marks

- A bind window owns its record, its reason and its marks, and nothing of it outlives its end (0.2.8335; closes C16 of
  GitHub #209): one `BindWindow` per root bind session, created at its start and popped once at its outermost end on
  its thread, whichever end - typed or untyped - finishes it; its late binds open only its own reason (keyed by its
  request id) before the mark and the maps publish the spell, and its end compiles only its own late binds, clears
  only its own marks and closes only its own reason. Two windows on one Book never overlap, but they meet in the gap
  between the first one's session end and its last step; there a second window now creates, compiles, clears and
  closes only its own (until 0.2.8334 its start emptied the shared lists, so the first window's late bind was never
  compiled and its mark never cleared). A reason that fails to open fails the late bind before the mark and the maps;
  one that fails to close is logged at ERROR and holds the flag up (slow melds, no refusals: the marks are cleared
  first). A session that never ends keeps its record until the Book's cleanup and its reason until its conduit's
  bucket goes. Its end commits unless an error is in flight or the session was marked abort-only: `end_transaction`'s
  `success` decides nothing for a bind window, typed or untyped (documented since 0.2.8344, GitHub #209; the Book's
  `end_transaction` reads the error in flight, and the Conduit's hands a bind window to it), and nothing a bind
  registered is undone either way. Before conjure commit and abort differ only in the change record's outcome;
  after conjure a commit announces the window's bound keys to the Book's waiting consumers and compiles its late
  binds, and an abort does neither, so an agent that fixes and rebinds after a failed window runs
  `validate_resolution()` (the owner's ruling of 2026-12-20).
  EVIDENCE: src/melder/aether/spellbook/spellbook.py:6561-6580, src/melder/aether/spellbook/spellbook.py:6949-7173,
  src/melder/aether/spellbook/spellbook.py:8904-8919,
  `tests/component/melder/spellbook/test_spellbook_component_bind_window_per_request.py` (the C16 interleaving) and
  `tests/component/melder/aether/conduit/test_conduit_component_untyped_bind_end.py`; `success`:
  src/melder/aether/spellbook/spellbook.py:6622-6750 and src/melder/aether/conduit/conduit.py:3903-3978.

### Incidents: what is broken or owed

- Incidents are melder's own record of what is broken or owed (0.2.8335, GitHub #372; Sequence: Incident Lifecycle):
  every incident opens with an open reason in its Book - each producer runs the post-open check, and a dependent is
  named only while its lineage has an open reason in its own Book - so a Book with an open incident has its flag up,
  with two exceptions. An `ownership_transfer_failed` incident of an incomplete undo (`Incident.repair_owed`,
  0.2.8355, GitHub #475) is passed over by a passed check and stays open until the spell leaves its Book. And an
  `impacted_by_dependency` incident whose own reasons close before its root resolves stays open with its Book's flag
  down, since "validated" passes dependents over and a dependent resolves with its root
  (Sequence: Incident Lifecycle, steps 3 and 5; `_settled_incidents_locked`,
  src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py:1181-1207); only melder opens and
  resolves them, and an agent's labels change no reason, verdict or flag; at most one
  unresolved `spell_broken`, `impacted_by_dependency` or `validation_required` incident per (Book, lineage); no
  incident opens in an automatic frame, and conjure still raises in both modes; meld never reads an incident or a
  change record. The IncidentManager's lock is a leaf: it calls nothing outside itself and its incidents, so a
  producer may call it under a spell's window and lock and the RiskManager's announcement can never deadlock.
  EVIDENCE: src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py:24-132 (the contract and
  threading), src/melder/aether/spellbook/spellbook.py:7611-7643 (`_settle_incident_if_nothing_left_to_check`) and
  src/melder/aether/conduit/meld/meld.py:2726-2772 (the meld's pin, dependents filter and post-open check).

### Change records: one per root transaction

- Every root transaction that ends leaves exactly one change record, and a check leaves none (0.2.8335, GitHub #372;
  Sequence: Change Records, which also names the four changes that run no transaction and leave none): the
  TransactionMediator writes one at every root end, on every exit path, after the strategy's `on_end`; `cleanup_spell`
  writes its own once its target resolved; `validate_resolution()` runs a `VALIDATE` transaction and writes no record
  (0.2.8395, #531); a meld and the owed checks of a capability or codegen room's `devops_validate_pending`
  (`Conduit._validate_pending`; the capability room's since 0.2.8339; `validate_pending()` until 0.2.8338) run no
  transaction and write none. The frame keeps the last 256.
  EVIDENCE:
  src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py:1150-1224
  and `tests/integration/melder/aether/test_aether_integration_change_records.py`.

### Verdict paths: no error is swallowed

- No error is swallowed on the verdict paths (0.2.8335, GitHub #372): the seven verdict publishers of
  `SpellSystemState` and `ConduitResolutionState` call the RiskManager with no try/except - a bulk publish stops at
  the first entry that raises - the RiskManager's seeding and selected-id read propagate, and Phase 6's verdict
  recorder (`SpellSystemValidationSystem._record_conduit_resolution_state`) propagates its first failing call out of
  `validate`, to conjure, `validate_resolution()` or the meld that ran it. The documented best-effort clauses left
  are the RiskManager's announcement to its listeners (an error logged at ERROR), each producer's incident recording
  (a note on its own error, or an ERROR line) and a bind window's end (its mark clearing and reason closing, each
  logged at ERROR, never raised over an error in flight). Since 0.2.8343 (GitHub #209) `SpellSystemStates`
  swallows nothing either: its `cleanup`, `set_risk_manager` and `drop_conduit_resolution_state` raise a child's
  failing cleanup or RiskManager attach, where until then each wrapped its children in `except Exception: pass`.
  Since 0.2.8345 (GitHub #209) neither does `WeakRefNode`, the element of every weak container: both of its firing
  paths run every callback and then raise the failures as one ExceptionGroup - to the container that fired the
  node, which finishes its own work before it raises, or, on the GC path, where no caller exists, through
  `sys.unraisablehook` - where until then each callback ran inside `except Exception: pass`.
  EVIDENCE: src/melder/aether/aetheric_frame/dev_ops/spell_system_states/conduit_resolution_state.py:280-568 (the four
  resolution publishers), src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py:383-457
  and src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py:513-552 (`set_validity`,
  `_republish_validity`) and src/melder/aether/spellbook/spell_compiler/system/spell_system_validation_system.py:235-322
  (the recorder); src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:256-342,
  :1675-1712 and :1714-1737 (`cleanup`, `set_risk_manager`, `drop_conduit_resolution_state`);
  src/melder/utilities/data_structures/weak_data_structures/weak_ref_node.py:160-246 and :574-610
  (`_weakref_callback`, `_run_callbacks`, `fire_callbacks`).

### Local topology: shared, never cleaned when replaced

- A local topology is shared, and never cleaned when replaced or dropped (0.2.8345, GitHub #209; the owner's
  decision of 2026-12-20). `SpellSystemStates` hands its Phase 3 topologies out by reference, and their readers -
  the meld's planned-dependency walk, the site-graph build, Phase 5-6 strategies, Nexus publication, error
  rendering - read them with no lock, so the registry owns its map entries, not the objects: a topology replaced
  by a later Phase 3 run, or dropped with its lineage, is left to its readers, and the registry's teardown cleans
  only what its map still holds. Its public reads of every lineage and every topology (`adjacency_rows`,
  `local_topologies_by_spell_id`) are taken under its lock. EVIDENCE:
  src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:2375-2448 and :2524-2590.

### Resolution run: what a whole-Book run builds belongs to that run

- What a whole-Book resolution run builds for the Book belongs to that run, and a spell owns its own parts only
  (0.2.8346, GitHub #384; the owner's rule of 2026-12-22: a spell owns its own parts, and a Spellbook owns its
  spells). Conjure and `validate_resolution()` run phases 5-7 over every visible spell through one
  `SpellCompilerSystem`, which owns one `ResolutionRunArtifacts`. Phase 5 stores two things in it before any spell is
  given anything: the map of every root's `RootResolutionBlueprint` and the one `SpellSystemIndex`. Each owned
  constructed spell then takes its own blueprint out (`take_blueprint`, one `dict.pop`) - a spell that is no root has
  one built for it - and owns it until its own cleanup. Phases 6 and 7 read the map and the index there, and the
  system's cleanup, in the run's `finally`, cleans the index and every blueprint no spell took (an existing object's,
  a borrowed spell's). So no spell holds what another one reads: a `cleanup_spell`, or a second run over the same
  Book, ends nothing another uses. A target-local pass builds its map and index for its target alone and leaves them on
  that spell, as its own parts; the ids it can mark are the target and what the target's own blueprint reaches, and its
  one root is the target. A blueprint a later run replaces on a spell is dropped uncleaned, because another thread may
  still read it. Until 0.2.8346 the map stayed on the Book's first spell and the index on every owned spell, and a
  spell's cleanup cleaned both as its own: once the first-bound spell was cleaned up, the next recheck of a root raised
  "RootResolutionBlueprint has already been cleaned.", and a meld after that could run a plan over a removed class.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/system/resolution_run_artifacts.py:ResolutionRunArtifacts`,
  `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_5.py:CompilerPhase5.run_frame_wide`,
  `CompilerPhase5._attach_phase5_artifacts_for_snapshot` and `CompilerPhase5.run_local`,
  `src/melder/aether/spellbook/spell_compiler/spell_compiler_system.py:SpellCompilerSystem.cleanup`,
  `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.run_resolution_phases_for_conduit`
  and `SpellbookCreationSystem._collect_target_resolution_scope`, and
  `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_leaves_other_spells_working.py`.

### Spell-id registry: one Book owns a spell_id

- One registry decides which Book owns a spell_id (0.2.8327, #361 under epic #359): a `SpellIdRegistry` maps each
  spell_id to the Spellbook that owns it within one uniqueness scope - one the Aether owns and every frame borrows
  under process-wide unique spell ids (the default), one each frame owns under per-frame ones, picked when the frame
  is born from the regime flag (`AethericFrame.spell_id_registry`), which the process's first frame seals, whichever
  creator inserts it - `_ensure_frame`, or Nexus's `_create_frame` since 0.2.8336 (C13 of #209; until then a first
  frame born through Nexus sealed nothing). A Book claims an id at the duplicate spell-ID guard of `bind`
  and `bind_inactive`, before conjure as after (`Spellbook._claim_spell_id_or_refuse`): one `dict.setdefault` with an
  entry tuple of its own, so of several Books claiming one free id at once exactly one call stores its entry, and
  every other learns which Book holds it and refuses its bind with `SpellIdCollisionError`. So a Book binding an
  object another Book of its scope holds is refused at that bind, conjured or not. The registry names a Book for an id
  exactly while the id is in that Book's `_spell_ids`: a bind that fails before its id joins the set gives the claim
  back (`_release_claim_not_yet_owned`), and every point that drops an id releases it - `_unregister_owned_spell_id`
  (the retirement of an active version), the parked branch of `_dispose_spell`, `_refresh_local_spell_ids` and the
  Book's teardown (`_cleanup_components`). An ownership transfer moves each member's entry to the target Book before
  the source gives the id up (`SpellIdRegistry.move`), so the id is registered the whole time, and the target's
  owned-id set receives the active member's id; the rollbacks move it back. The duplicate check is one lookup:
  `Spellbook._spell_id_registered` - and through it `registered_spell_id`, `check_if_bound` and `ensure_bound`'s first
  test - reads `owner_of`, and `Aether._check_for_spell` returns a bool from the named frame's registry. Measured on
  3.14t with the GIL off, it costs 0.16-0.19 us at 1 and at 300 conjured Books and at 1 and at 50 frames.
  `ensure_bound` answers a race lost to another Book as found, never `SpellIdCollisionError`. The frame keeps no link
  to a Book's spell ids - `register_conduit_spells` takes a root's index set alone - and conjure runs no spell-id
  integrity check. The transaction mediator's late claims arbitrate: `ChangeControlEmbargoManager.extend_embargoes`
  refuses, recording nothing, a key another request holds, so no key is held exclusively twice. Kept: the frame's
  address claims, its index registry and their readers (`find_index_for_spell`, `find_conduit_id_for_spell`, ownership
  transfer); `cleanup_spell` stays outside the mediator (#273). Locks: a claim and a read take none; `release`, `move`
  and `cleanup` serialize on the registry's leaf lock, taken under the Book lock (Book -> registry) and calling
  nothing under it, so no lock-order edge is added.
  EVIDENCE: `src/melder/aether/aetheric_frame/spell_id_registry.py:SpellIdRegistry`,
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.spell_id_registry`,
  `src/melder/aether/aether.py:Aether._check_for_spell`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._claim_spell_id_or_refuse`,
  `Spellbook._release_claim_not_yet_owned`, `Spellbook._spell_id_registered`, `Spellbook._unregister_owned_spell_id`,
  `Spellbook._dispose_spell`, `Spellbook._refresh_local_spell_ids`, `Spellbook._cleanup_components`,
  `Spellbook.ensure_bound`,
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._flip_registry_and_spellbooks`,
  `TransferOfOwnership._migrate_inactive_members`, `TransferOfOwnership._rollback_spellbook_move`,
  `TransferOfOwnership._rollback_inactive_members`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/embargo_manager/embargo_manager.py:ChangeControlEmbargoManager.extend_embargoes`
  and `tests/component/melder/spellbook/test_spellbook_component_spell_id_registry.py`.

### Ensure bound: bind or find in one step

- An object is bound or found in one step (0.2.8325, #358): `Spellbook.ensure_bound(spell=..., ...)` and
  `Conduit.ensure_bound(...)` take `bind`'s arguments and return `(spell_id, bound)`. They refuse a frame posture that
  refuses binding first, then run the duplicate spell-ID guard's own test (`Spellbook._spell_id_registered`) on the id
  bind would give the target - from the Book's memoized digest (`Bind.spell_id_for`) - and return `(spell_id, False)`
  for a hit, with nothing built, no registration callback run and nothing logged; otherwise they open a bind window,
  test again inside it and bind there, returning `(spell_id, True)`. Registered is where bind would refuse: the
  spell-id registry of the Book's uniqueness scope, which every Book of the scope writes at its bind, so a hit in
  another Book - conjured or not - returns that spell's id too. `check_if_bound(target)`, on the Spellbook and the
  Conduit, is `registered_spell_id(target) is not None`, and `Spellbook.process_wide_unique_spell_ids` reads
  `Aether.process_wide_unique_spell_ids` through on every call. Locks: none added. Every bind-family transaction of a
  Book claims the Book's bind transaction-owner scope exclusively, and its root conduit's scope once conjured, so the
  second test and the bind see no other bind of the Book in between: threads racing to ensure one object bind it once
  and every other call gets its spell_id with False (measured on 3.14t with the GIL off: eight threads racing a naive
  check-then-bind collided in 50 of 50 rounds, `ensure_bound` in 0 of 50). A hit is answered before the window opens -
  a registration leaves only through `cleanup_spell`, which no window orders - and costs 39 us against 110-162 us
  inside a window; a miss costs about 60-90 us more than a plain bind (medians of 300, classes with eight methods).
  Between Books the registry's atomic claim decides: a race lost to another Book returns `(spell_id, False)`.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.ensure_bound`, `Spellbook.check_if_bound`,
  `Spellbook.process_wide_unique_spell_ids`, `src/melder/aether/conduit/conduit.py:Conduit.ensure_bound`,
  `Conduit.check_if_bound`, `src/melder/aether/spellbook/bind/bind.py:Bind.spell_id_for` and
  `tests/component/melder/spellbook/test_spellbook_component_ensure_bound.py`.

### Spell-ID collision: its type and the registration question

- A spell-ID collision has a type, and the question has an answer (0.2.8324, #356): the duplicate spell-ID guard of
  `Spellbook.bind` and `bind_inactive` raises `SpellIdCollisionError` - a `RuntimeError` subclass from
  `melder.utilities.custom_exceptions.spell_id_collision_error`, exported from the package root, carrying the
  colliding `spell_id`. `Spellbook.registered_spell_id(target)` returns the spell_id bind would give `target` when the
  guard would refuse it - the spell-id registry of the Book's uniqueness scope names a Book for it - and None
  otherwise. Both read one private test, `Spellbook._spell_id_registered`, so the answer is not None exactly when bind
  would refuse at the moment of the read. The lookup registers nothing and takes no Book lock, so a bind on another
  thread can make its answer stale and the refusal stays the authority; another Book's spell counts from that Book's
  bind, and a version retired by `cleanup_spell` stops counting. Locks: none added.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.registered_spell_id`,
  `Spellbook._spell_id_registered`,
  `src/melder/utilities/custom_exceptions/spell_id_collision_error.py:SpellIdCollisionError.already_registered`
  and `tests/component/melder/spellbook/test_spellbook_component_spell_id_collision_and_registered_lookup.py`.

### Unions in Melder's annotations: Optional and Union

- Melder's own annotations spell unions with `Optional` and `Union` (0.2.8323, #357): no annotation in src/melder - of
  a parameter, a return or an annotated assignment, quoted or not - spells a union with PEP 604's `|`, no comment
  holds `type: ignore`, and no module imports `annotations` from `__future__`; `test_source_follows_the_code_rules.py`
  reads src/melder with `ast` and `tokenize` and fails the suite on any of the three. On 3.14 `Optional[X]`, `Union[A,
  B]` and the `|` forms evaluate to equal `typing.Union` objects. Two readers see the spelling. The room command
  catalog renders signatures with `annotationlib.Format.STRING`, so `meld`'s `override` reads `Optional[Union[dict,
  list, tuple]]` in `describe_command` and `describe_commands` (`tool_definitions()` is not affected, measured). The
  spell_id digest reads the annotations' code of every non-standard-library class in a target's MRO, so a user class
  that subclasses a Melder class carries the spelling in its spell_id, as it carries any of a Melder base's code.
  `ULID_Factory.is_ulid` answers a non-str False before decoding. `|` in docstrings is not covered (left for later by
  the owner).
  EVIDENCE: `tests/unit/architecture_and_design/test_source_follows_the_code_rules.py:SourceTypingRules`,
  `src/melder/aether/spellbook/bind/spell_code_digest.py:SpellCodeDigest._read_class`,
  `SpellCodeDigest._read_function`,
  `src/melder/nexus/rift/command_system/command_catalog.py:CommandCatalog._read_text_signature` and
  `src/melder/utilities/helpers/ulid_factory.py:ULID_Factory.is_ulid`.

### Elastic managed binding: its pool retention

- An elastic managed binding chooses its pool's retention (0.2.8322, #351): `Spellbook.bind` / `bind_inactive`, the
  Conduit facades, `SpellBinder.as_managed_spell_quantity` and `scan_bind` take five keyword-only settings of an
  `elastic` managed binding - the parameters of the kernel pools' elastic retention (the elastic pool retention entry
  below) under the `managed_spell_` prefix: `managed_spell_baseline_idle` (the idle floor, an int from 0 to the limit;
  default min(20, limit)), `managed_spell_stretch_percent` (headroom added when the pool stretches under pressure, an
  int >= 0; default 0), `managed_spell_settle_time_seconds` (how long after a miss the pool counts as under pressure,
  a finite number >= 0; default 1800), `managed_spell_decay_percent_per_interval` (an int from 0 to 100; default 10)
  and `managed_spell_decay_interval_seconds` (a finite number > 0; default 600). None keeps the default.
  `Bind._normalize_managed_options` checks them after the mode and the limit (`_normalize_elastic_retention`), before
  a Spell exists: on `limited_quantity` and `queue`, which keep every idle object up to their limit and never stretch
  or decay, and on any other existence they are a ValueError naming them and the remedy; a bool or another type is a
  TypeError; a value out of range is a ValueError naming its range and what the setting is. Seconds are kept as
  floats, the rest as ints. The Spell exposes them read-only and its binding manifest records them, hashing a
  setting's line only when it is set: a binding that sets none keeps its binding hash, and with it every
  creation-cache bundle and record identity, while a set one is another binding (another store key). They are binding
  settings, never part of the spell_id. `ManagedSpellQuantity._retention_for` gives `__init__` and `_rebind_spell` one
  sizing - the setting where bound, else the default, the limit as the ceiling - so a rebind under the same spell_id
  (`cleanup_spell`, then `bind`) with other settings re-sizes the band, restarts the target at the new baseline and
  destroys nothing, and equal settings re-point only. The SpellCrystal records each set one (record 5.1.0, additive: a
  5.0 record replays them unset), and restore and graft bind with them (`SpellCrystal.managed_bind_options`). Locks:
  none added; Bind validates under its own lock, and the pool writes its retention fields under its leaf lock.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._normalize_managed_options`,
  `Bind._normalize_elastic_retention`, `Bind._checked_retention_int`, `Bind._checked_retention_seconds`,
  `src/melder/aether/spellbook/bind/binding_manifest.py:BindingManifest.binding_hash`,
  `src/melder/aether/conduit/creations/managed_spell_quantity.py:ManagedSpellQuantity._retention_for`,
  `ManagedSpellQuantity._rebind_spell`,
  `src/melder/crystallizer/crystals/spell_crystal.py:SpellCrystal.managed_bind_options`,
  `src/melder/crystallizer/persistence/record_version.py:RecordVersion.CURRENT` and
  `tests/component/melder/aether/conduit/test_conduit_component_managed_elastic_retention.py`.

### ULID minting: per-thread state

- `new_ulid()` mints from per-thread state (0.2.8326, #360): each minting thread keeps a `_ThreadMint`, reached
  through one read of a module-level `threading.local()` - a batch of 256 random 16-character suffixes cut from one
  `os.urandom(4096)` draw (each byte's low 5 bits pick one Crockford character, and every character has exactly 8 of
  the 256 byte values, so a suffix is 80 uniformly random bits), the 10 characters of the last millisecond it encoded,
  and its own copy of the pair table. A call takes the next suffix and joins it to its millisecond's characters; a
  call in a new millisecond encodes them again from the thread's copy. Ids from different milliseconds sort by mint
  time and ids from one millisecond are not ordered. No two calls hand out one suffix: only its own thread steps a
  batch, one C-level `next` a call, and a process created by `fork` drops the batch its forking thread inherited
  (`_forget_thread_mint`, the `after_in_child` hook registered at import where `os.register_at_fork` exists).
  Per-thread state keeps minting threads off the shared pair table's reference count - immortal strings in a mortal
  tuple - and off a per-call `os.urandom`. Measured on 3.14t with the GIL off: 316 ns a call on one thread and 509 ns
  on each of 16 threads in the millisecond of the thread's previous call, about 760 and 1,630 ns in a new millisecond;
  a thread's first call 26-41 us, once; about 30 KB a minting thread, released when it ends. The module-level
  per-thread state and the import-time fork hook are a deliberate exception to the codebase's no-module-state rule,
  accepted by the owner on 2026-12-09. The pair encoding underneath (0.2.8320, #355): lookups of a module-level,
  interned table of the 1,024 Crockford character pairs, read with small-int shifts and masks, so the timestamp
  characters are byte for byte the per-character encoding's - as is the whole id, read as the timestamp above the
  80-bit value of its 16 random characters. Small ints are immortal on 3.14t; an int constant above 256 is immortal
  only when its module is loaded from bytecode, so the encoding loads none. The table costs about 0.2 ms at import.
  EVIDENCE: `src/melder/utilities/helpers/ulid_factory.py:new_ulid`, `_ThreadMint`, `_forget_thread_mint` and
  `tests/unit/melder/utilities/helpers/test_ulid_factory.py`.

### Lesser registry: a lesser torn down for good leaves it

- A lesser torn down for good leaves its parent's lesser registry (0.2.8319, #354): `ConduitWard.cleanup()` - which
  `permanent_cleanup()` runs through `Conduit._cleanup_lesser_conduit` - pops its conduit from the parent ward's
  `_lesser_conduits` after cleaning its own children and before it deletes its parent pointer, as a pool return does
  (`_detach_for_pool`), so the id walk behind `Aether.get_conduit_by_id` (`ConduitWard._get_lesser_conduit`) never
  answers a cleaned conduit and a live parent keeps no dead shells. `cleanup_all_lesser_conduits()` walks a snapshot,
  because each child leaves the registry while the walk runs. A parent deletes its ward only after that ward has
  cleaned every attached child, so the parent's ward is live whenever an attached child is cleaned; a root ward has no
  parent and skips the step. Locks: the pop runs under the child ward's lock, the lock `_detach_for_pool` pops under;
  no lock or lock-order edge is added.
  EVIDENCE: `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard.cleanup`,
  `ConduitWard.cleanup_all_lesser_conduits`, `ConduitWard._get_lesser_conduit`,
  `src/melder/aether/aether.py:Aether.get_conduit_by_id` and
  `tests/component/melder/aether/conduit/test_conduit_component_hard_retired_lesser_leaves_id_lookup.py`.

### Spell cleanup route: one route retires a spell

- One route retires a spell (0.2.8318, #343, C1-C3 of #209): its two ways in are `Conduit.cleanup_spell`, the agents',
  and `Spellbook.cleanup_spell`, the Book's, which goes through the root conduit's once the Book is conjured. A direct
  `Spell.cleanup()` of a live spell enters `Spellbook.cleanup_spell(spell=self)`, under the spell's removal lock, so
  it releases the version from every contract, tells the index-link borrowers of an index it ends, disposes a parked
  version and refuses with `cleanup_spell`'s texts. Every step that retires a version is private to the route:
  `Spellbook._dispose_spell` decides, releases the contracts, invalidates an active version - only once the Book is
  conjured, since nothing is stamped or compiled before - and hands an active last version to
  `_cleanup_and_remove_spell`, which takes the spell's crystal out of the record, its RiskManager entry, its id maps
  and its Nexus record, ends its lineage in `_destroy_spell_index` and cleans the spell last, after its index.
  `_destroy_spell_index` is the one routine every lineage end runs - the active last version's, a lone parked
  version's disposal, a `bind_inactive` fold, an index move that empties its source - and it ends the index
  completely: the Book maps and route, the frame claim by spell_id, the index's frame registration through the
  single-index verb (`Aether._remove_single_spell_index`), the lineage state (`SpellSystemStates.unregister_index`),
  the index's creation gate - unregistered from the frame's controller and cleaned once the Book is conjured
  (`_release_unwound_gate`, a no-op when none is registered, as in an automatic world) - the index crystal and the
  index. The frame's spell registry has one owner per lifetime: a root's entry - its index set - is made at conjure
  (`AethericFrame.register_conduit_spells`) and dropped only, and always, at the root's teardown
  (`Spellbook._unregister_conduit_spells_from_aether` -> `Aether._remove_spells_from_aether(conduit_id,
  aetheric_frame_name)` -> `AethericFrame.unregister_conduit_spells(conduit_id)`, whatever the set holds); an index
  joins and leaves through `register_spell_index` / `unregister_spell_index`. A version's creation gate follows its
  index: `_apply_add_to_index` (a merge, and the fold of a post-conjure `bind_inactive`) and
  `_apply_remove_from_index` (a split) call `Spell._repoint_creation_gate()` after their Book-locked move - for add,
  before an emptied source ends - so a stamped version is admitted on the gate registered under its current index id
  (registered there when absent; None in automatic mode); a version never stamped, or cleaned meanwhile, is left as it
  is. `cleanup_spell` and `_dispose_spell` re-check under the Book lock a Book torn down while they waited for it: a
  spell the teardown cleaned returns, anything else raises the cleaned-Book RuntimeError. Posture (the owner's
  decisions, 2026-11-30): cleanup follows binding - a spell is retired one at a time only in a dynamic frame and only
  where a spell can be bound, bind's own posture check (`Spellbook._bind_family_disabled_for_current_posture`)
  deciding. An automatic frame, before and after conjure, and a dynamic frame that refuses binding - `disable_bind`,
  before and after conjure, or `disable_all_transactions_after_conjure`, after it - keep their spells until their Book
  goes: its `cleanup()`, or the root conduit's teardown. `Conduit.cleanup_spell` refuses an automatic frame
  (`__dynamic_environment__` False) with RuntimeError "Dynamic environment is not enabled. cleanup_spell requires
  dynamic mode: ..." and then a frame that refuses binding (`Spellbook._refuse_spell_cleanup_where_bind_is_refused`)
  with RuntimeError "cleanup_spell is disabled for the current frame posture: ..."; before conjure
  `Spellbook.cleanup_spell` refuses the same two, the automatic posture through `_is_dynamic_posture()`. Each reads
  the posture with no Book lock held, as bind does, and refuses before the disposal decides anything, so nothing
  changes. Only then does `Conduit.cleanup_spell` resolve the version it is given - its Spell object or, since
  0.2.8332, its spell_id - as the index moves do (the notch target entry below); the Book's own door passes the
  Spell. Locks: the removal lock is still taken alone and the route takes the Book, ward, contract and frame locks
  under it - nothing else takes the removal lock, so no cycle runs through it; the active last version's lineage state
  is unregistered after its id maps, in `_destroy_spell_index`; the gate release takes no Book or frame lock; the
  re-point takes the spell's own lock alone, with no Book lock held; no lock-order edge is added. `cleanup_spell` is
  not admitted through a transaction (#273).
  Since 0.2.8351 (GitHub #391; commit 61b0dc489) the route waits for checks that are already running in the frame,
  because a check walks copies of the Book's maps and the spells in them are the live ones. `_dispose_spell` first
  lets a running check of the whole Book end, before the spell leaves any list; after the spell has left the lists
  it waits for every check that was running then, before the version is taken apart, active or parked. Both waits
  share `RunningChecks.WAIT_SECONDS` (10 s), after which the cleanup goes on with a warning. It holds no Book lock
  while it waits, a thread doesn't wait for its own checks, a check that starts later isn't waited for, and no check
  ever waits for a cleanup. Not covered: a check of the whole Book that begins while a cleanup is taking its spell
  off the lists, and another change to the Book during such a check (#392). EVIDENCE:
  `src/melder/utilities/synchronization/running_checks.py:RunningChecks`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._wait_for_running_checks`.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.cleanup_spell`, `Spellbook._dispose_spell`,
  `Spellbook._cleanup_and_remove_spell`, `Spellbook._destroy_spell_index`, `Spellbook._release_unwound_gate`,
  `Spellbook._apply_add_to_index`, `Spellbook._apply_remove_from_index`,
  `Spellbook._unregister_conduit_spells_from_aether`, `Spellbook._refuse_spell_cleanup_where_bind_is_refused`,
  `Spellbook._bind_family_disabled_for_current_posture`, `src/melder/aether/spellbook/spell.py:Spell.cleanup`,
  `Spell._repoint_creation_gate`, `src/melder/aether/conduit/conduit.py:Conduit.cleanup_spell`,
  `src/melder/aether/aether.py:Aether._remove_spells_from_aether`, `Aether._check_for_spell`,
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.unregister_conduit_spells`,
  `AethericFrame.unregister_spell_index` and
  `tests/component/melder/spellbook/test_spellbook_component_spell_cleanup_route.py`.

### Meld by SpellIndex id

- A meld names its target by SpellIndex id (0.2.8317, #346, C8 of #209): `Conduit.meld`, `SpellSpace.meld` and
  `Conduit.managed_spell_meld` take a keyword-only `spell_index_id=` beside `spell_id=`. The conduit's Spellbook
  answers the id with the spell_id of the version the index has active - `Spellbook._selected_spell_id_for_index_id`
  reads `_spell_indexes_by_id`, the Book's own indexes with an active version (exactly the keys of `_spells`), then
  `_contracted_indexes`, the indexes it borrows through an index link - and the door melds that spell_id in its id
  lane, warm doors included, so a meld by index id builds what a meld by the index's selected spell_id builds and
  follows a notch. A version grant shares a version, not its index, so a granted version's index is not answered; that
  version is melded by its spell_id. `spell_index_id` takes no other selector - `spell`, `spell_id`, `spellframe` or
  `binding_name` beside it is a ValueError naming them, a non-str id a TypeError, one check for the three doors
  (`Meld._check_spell_index_id_call`) - and an id the Book cannot answer raises KeyError: "[MELD] No SpellIndex found
  with spell_index_id: <id>. ..." naming what an index id may name, or, for an index holding only the Book's parked
  versions (one `remove_from_spell_index` minted), "[MELD] SpellIndex <id> has no active version to meld: it holds
  only parked versions of this Spellbook (...)", naming them and how to make one active. A spell_id meld that misses a
  version the Book can see parked - its own or a borrowed copy - keeps its KeyError's first words and adds "'<Name>'
  (spell_id <id>) is a parked version of SpellIndex <index id>, and a meld builds only an active version." with the
  remedy (`Meld._missing_spell_id_error`): meld `spell_index_id='<index id>'`, notch the version active, or, for a
  granted copy, wait for the lender's notch back. The map is written beside every `_spells` write, in the same
  Book-locked section - bind, `_reactivate_owned_spell`, `_deactivate_owned_spell`, `_destroy_spell_index` (which pops
  both for `_cleanup_and_remove_spell`) and `_cleanup_components`, and the ownership transfer's flip and rollback,
  which hold both Books' locks - and deleted with `_spells` at the Book's cleanup. Cost, measured on 3.14t with the
  GIL off: the keyword-only parameter costs each warm automatic meld of the other forms 6 to 11 ns, since CPython
  fills every keyword-only parameter a call leaves out from `__kwdefaults__`; the owner accepted it, and the SPEED
  NOTE in `Conduit.meld` records the split that would win it back - `spell_id` and `spell_index_id` moved into a
  `specialized_meld`, an estimated 12 to 22 ns a call. The index form costs 468 ns a warm automatic meld and 739 ns a
  dynamic one. Locks: the resolver's reads take none; a dynamic `Conduit.meld` holds its creation-gate ticket across
  the read, which a notch drains first, while an automatic conduit, a spell space of an automatic world and
  `managed_spell_meld` read without it, so a read racing a notch's park and promotion can miss the index, as a name meld
  misses its address. A spell space of a dynamic world holds a ticket at its root conduit's gate from before the read
  until the meld returns, as a conduit does, so no notch lands between (0.2.8357, GitHub #481); the error paths read a
  parked version's index under that version's own lock. No lock or lock-order edge is added. An index-link borrower
  melds a version its lender staged after conjure and notched to, in every meld form and before the lender has melded it
  (0.2.8333, C9 of GitHub #209): the notch makes the borrower's copy of it active and registers that copy with the
  RiskManager, so the borrower's first meld compiles the version through the meld-time gate (Data Flows and Sequences,
  step 7 of the SpellIndex mutation entry; Failure Modes and Error Paths).
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.meld`, `Conduit._meld_by_spell_index_id`,
  `Conduit.managed_spell_meld`, `src/melder/aether/conduit/spell_space/spell_space.py:SpellSpace.meld`,
  `SpellSpace._meld_by_spell_index_id`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._selected_spell_id_for_index_id`,
  `Spellbook._unknown_spell_index_id_error`, `src/melder/aether/conduit/meld/meld.py:Meld._check_spell_index_id_call`,
  `Meld._missing_spell_id_error`,
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._flip_registry_and_spellbooks`,
  `TransferOfOwnership._rollback_spellbook_move`,
  `tests/component/melder/aether/conduit/test_conduit_component_meld_by_spell_index_id.py` and, for the borrower
  of a notched version (0.2.8333),
  `src/melder/aether/spellbook/spellbook.py:Spellbook._reactivate_contracted_spell` and
  `tests/component/melder/aether/conduit/test_conduit_component_borrower_melds_lender_notched_version.py`.

### Notch seam-check: the incoming version is checked first

- A notch's seam checks its incoming version before anything moves (0.2.8285, #254): `Spellbook._apply_notch`, under
  the Book lock, right after its no-op return for the active version and before the address claim moves (its step 0a),
  runs `_refuse_unparked_incoming`. The incoming version must be the one `_inactive_spells` holds under its spell_id,
  its index - read through `Spell._spell_index_unless_cleaned`, so a cleaned version reads None instead of raising -
  must be the index passed, and no `cleanup_spell` may be disposing it (its spell_id in `_disposing_spell_ids`).
  Otherwise the seam logs at ERROR and raises RuntimeError, nothing moved: "notch_spell refused: spell_id '<id>' is
  not a version parked in this Spellbook - it was disposed, is active, or was never staged here - so the notch did not
  happen and nothing moved; '<name>' (spell_id <id>) is still the active version of the index. Stage the version on
  this index with bind_inactive, which returns the spell_id to pass, and notch again." ("...; the index still has no
  active version." on an index with none); "notch_spell refused: '<name>' (spell_id <id>) is being disposed by
  cleanup_spell, so the notch did not happen and nothing moved; <the same tail>." (no remedy to offer); or
  "notch_spell refused: '<name>' (spell_id <id>) is parked in SpellIndex <other>, not in SpellIndex <index>, so the
  notch did not happen and nothing moved; <the same tail>. Notch it through its own index, or move it into this one
  with add_to_spell_index first." `Conduit.notch_spell` checks its target before the transaction and again inside the
  window (`_owned_notch_target`, 0.2.8249), but `cleanup_spell` is not admitted through a transaction, so a disposal
  of the target can overlap the notch. `_dispose_spell` marks the version in `_disposing_spell_ids` in its Book-locked
  decision, releases it from the contracts with no Book lock held - the version still parked - and only then pops it
  from `_inactive_spells` and the index and cleans it; a cleaned Spell keeps its spell_id. So the seam refuses, by
  name, a target whose disposal has decided or popped it, and a disposal that decides after the seam's section finds
  the version active. The refusal raises before `_notch_spell`'s `try`, as `_refuse_taken_address`'s does, so no
  reversal runs and `Conduit.notch_spell` ends the transaction as failed with no borrower fan-out. A notch to the
  active version is a no-op, and the seam's compensation - the claim given back when the park or the promotion raises -
  covers only an unexpected error from those two; `_reactivate_owned_spell` keeps its checks for its other callers.
  `cleanup_spell` stays outside the transaction mediator, so a disposal of the OUTGOING version while the incoming
  one's structural check runs is not ordered against the notch; by the owner's decision of 2026-12-12 (GitHub #273)
  that collision is the callers' to coordinate, and Melder's part is to leave it reported. Measured on 0.2.8330 with
  the GIL off, the disposal forced inside the check: a sound incoming version's notch stands without the outgoing
  version, and its index-link borrowers follow it. A failing one could not be undone on that tree:
  `_revert_refused_notch`'s RuntimeError ("... could not put the index back to ... This is a Melder bug ...")
  reached the caller, the index kept the refused version with its lineage `invalid`, and every meld of it raised
  SpellbookValidationError until a notch to a sound version recovered the index. The refused version kept its failed
  Phase-4 result while parked, so a later notch back to it skipped the check in `_check_notched_version` and stood,
  and its first meld refused it instead. An index-linked borrower was left with no active copy, and a consumer of it
  that melded then stayed on a stale UnresolvedInputError after the lender recovered, while a consumer bound later
  resolved (C14 of GitHub #209: the recovery reactivated the borrower's parked copy, and a reactivation did not wake
  a consumer Phase 4 had refused until 0.2.8336 - Failure Modes, the borrower reactivation entry). Since 0.2.8334
  (C15 of GitHub #209) a check that finds the version broken
  runs no reversal - the notch stands, the version active and broken, and the borrower fan-out runs - so that
  RuntimeError no longer comes from a check's verdict, and every notch with `validate` True checks its version
  fresh, a remembered failed result included. Measured again on 0.2.8335 (C14's re-check, GitHub #209), the GIL
  off: with the disposal forced inside a failing check the notch stands, the borrower follows the broken version, its
  consumer's meld raises that version's error with an incident, and it melds again once the lender notches to a
  sound version. Locks: no
  lock or lock-order edge is added - the spell's own lock is taken under the Book lock, the order Book teardown and
  conjure's ownership stamping take.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._apply_notch`, `Spellbook._refuse_unparked_incoming`,
  `Spellbook._dispose_spell`, `Spellbook._revert_refused_notch`, `Spellbook._check_notched_version`,
  `src/melder/aether/spellbook/spell.py:Spell._spell_index_unless_cleaned`,
  `src/melder/aether/conduit/conduit.py:Conduit.notch_spell`, `Conduit.cleanup_spell`,
  `src/melder/aether/conduit/meld/meld.py:Meld._ensure_lineage_resolvable` and
  `tests/component/melder/spellbook/test_spellbook_component_notch_seam_checks_incoming_first.py` (the overlapping
  disposal: `test_notch_landing_while_cleanup_spell_disposes_its_target_is_refused`).

### Hidden provider: a class lookup that cannot reach its class refuses the consumer

- A class lookup that finds its class only where it cannot reach refuses its consumer and says where (0.2.8281,
  HIDDEN_PROVIDER, #245): Phase 3 resolves as it would without them - no socket gains a target, no NORMAL socket
  changes kind - and when a class lookup (a class annotation, the type part of a single string annotation,
  `Optional[Class]` without a default, `list[Class]`, `SpellMap(spell=Class)` without a spellframe) comes back empty,
  the miss branch of `_build_local_frame_dag` (`_record_unresolved_miss`) also records the spells of that class the
  lookup cannot reach, its hidden candidates. One predicate decides them, `CompilerPhase3._hidden_type_key`: the type
  key of a spell bound under a spellframe or a binding name, None for a spell that answers a class lookup and for a
  Protocol's own definition. It is read on the index path from the pass-scoped index's fifth bucket `by_hidden_type`
  and on the scan path over the pool (`_hidden_class_candidates`), so both name the same spells, one per SpellIndex
  under its selected id. They land on the socket's descriptor as `SpellSocketDescriptor.hidden_spell_ids` (sorted) and
  `hidden_frame_keys` (their sorted address frame keys): a single socket stays UNRESOLVED_INPUT, drops method and
  lambda spells and keeps non-resolvable framed definitions; a required `list[Class]` keeps its NORMAL socket,
  resolvable spells only and no frame keys; a Protocol annotation and a string collection record none. A
  `SpellMap(spell=X)` miss with X registered elsewhere does not raise in Phase 3: `_resolve_spellmap_default`, given
  `hidden_out`, returns empty and the socket becomes UNRESOLVED_INPUT with X's registrations (a direct caller without
  `hidden_out` still gets the RuntimeError, with one sentence naming where X is bound); several candidates raise, and
  X bound nowhere and a frame-named miss return empty too and wait as UNRESOLVED_INPUT sockets with no hidden
  candidates (0.2.8303, #329). Phase 4's `HiddenProviderStrategy`, registered right after `AmbiguousProviderStrategy`,
  emits one error HIDDEN_PROVIDER per UNRESOLVED_INPUT socket with hidden candidates - "Parameter 'greeter' on spell
  'Host' expects English, but a class lookup reaches English only where it is bound bare (no spellframe, the default
  binding), and English is bound only under a spellframe: English at (spellframe='Greeter', binding_name='english') -
  use SpellMap(spellframe=Greeter, binding_name='english'). Ask for it where it is bound - the SpellMap shown, as the
  parameter's default, or a Greeter annotation while that spell is the only one bound under Greeter - or bind English
  bare.", or for a SpellMap default "Parameter 'greeter' on spell 'Host' has the default SpellMap(English), a class
  lookup that reaches English only where it is bound bare under the default binding, but English is bound only where
  that lookup does not reach: <entries>. Point the SpellMap at the address it means, as shown, or bind English bare." -
  and `RequiredHolesStrategy` skips those sockets, so no UNRESOLVED_INPUT warning says nothing provides them. The
  error is an ordinary user-fixable one (not internal, gating, restating or superseded) and marks the spell broken:
  conjure raises SpellbookValidationError; a late bind into a dynamic world raises it and stays bound and broken
  (0.2.8328); every meld of a registered spell refused so, one compiled before its class arrived hidden, raises the
  same report at the meld gate, with or without an override. Every report renders a candidate through
  `HiddenProviderReport` as "<Name> at (spellframe=..., binding_name=...) - use <lookup>", in address order; a
  candidate the Book owns or borrows renders alike (`HiddenProviderStrategy._find_candidate`:
  `Spellbook.find_spell_by_spell_id`, then the borrowed copies peer by peer through
  `Spellbook._find_contracted_spell_by_id`, lock-free), and an id neither finds renders `spell id <id>` with no
  lookup. The closing sentence counts the SpellMaps the entries show (`HiddenProviderReport.described_count`): the
  annotation form reads "the SpellMap shown" for one, "the SpellMap of the one it needs" for several and "Ask for it
  where it is bound, or bind English bare." for none; the SpellMap form reads "as shown" for one or more and "Point
  the SpellMap at the address it means, or bind English bare." for none. A spell bound under a spellframe or a binding
  name announces its type key beside its frame key - the commit's `ChangeControlManager._default_dirty_marker` for
  bind, notch and link commits (`_hidden_type_keys_for_staged`, in the same single `mark_collection_dependents_dirty`
  call), `Spellbook._add_contracted_spell` for contract grants and, since 0.2.8336,
  `Spellbook._reactivate_contracted_spell` for a borrowed copy a notch makes active again (C14 of GitHub #209). So a
  consumer that compiled with its class
  unresolved, waiting under the class name, is re-gated and refused at its next meld, as its twin bound afterwards is
  refused at bind (one answer, the owner's D1); a bare spell adds nothing (its frame key is its type key) and still
  wakes such a consumer into NORMAL. `SpellSystemStates._extract_collection_frame_keys` also watches an
  UNRESOLVED_INPUT socket under its `hidden_frame_keys`, so a change announced at a hidden candidate's address
  re-gates the refused consumer: a notch of that index to a class of another name releases it to UNRESOLVED_INPUT.
  Phase 6's `collection_socket_no_providers` names the hidden candidates of an empty required `list[Class]` at its
  usual severity - ERROR when the Book is not dynamic ("Spell 'Host' parameter 'greeters' is a required list[...]
  dependency, but no provider is wired into it: list[English] gathers English only where it is bound bare (no
  spellframe, the default binding), and English is bound only under a spellframe: English at (spellframe='Greeter',
  binding_name='english') - use list[Greeter]. Gather it where it is bound, as shown, bind English bare, or make the
  parameter optional."), WARNING with `[]` injected when it is ("... An empty list will be injected at construction;
  gather it where it is bound, as shown, or bind English bare to populate it.", the owner's D3); without candidates
  neither text names a binding. `UnresolvedInputError` looks the candidates up live in the consumer's Book pool on its
  failure path (a socket that recorded them never reaches a meld) and names them - "Host.greeter expects English, but
  this meld did not supply it and a class lookup reaches English only where it is bound bare (no spellframe, the
  default binding), while English is bound only under a spellframe: <entries>. Supply it with override={'greeter':
  ...} when melding Host, a path key ending in '>greeter' (or '**greeter') when Host is built as a dependency, ask for
  it where it is bound, as shown, or bind English bare.", carrying their ids as `hidden_spell_ids`. AMBIGUOUS_PROVIDER
  offers no meld override (the owner's D4): "... Select one with a SpellMap default on the parameter
  (SpellMap(spellframe=..., binding_name=...)), or bind only one provider of this type." The structural snapshot's
  socket rows carry the two fields (12 fields, `PAYLOAD_FORMAT` 3). Locks: none added - the predicate reads bind-time
  fields only, the bucket lives in the pass-scoped resolution cache with the other four, the announcers resolve the
  staged spells with the helpers the structural validator used until 0.2.8333 (`_resolve_spellbook_for_staged`,
  `_resolve_spells_for_binding_keys`; the Book lock taken briefly; the validator compiles nothing since 0.2.8334) and
  still make one mark call per commit and per grant, and the watch keys are computed at topology registration. Open
  LIVE != FRESH
  gaps, each pinned by a strict xfail on EPIC-2026-10-25-dependency_watchers_listen_for_names (GitHub #210): a
  transfer that brings a framed provider of the class into the consumer's root announces only its frame key, and
  that to the source Book, so nothing in the target is marked (corrected 2026-12-24; cell H2
  of the epic's S1 matrix), so the waiting consumer melds as UNRESOLVED_INPUT (its UnresolvedInputError names where
  the class is bound) while a fresh twin is refused; three contract and link departures -
  `remove_spell_from_contract`, `remove_index_from_contract` and `sever_link` - mark no collection dependents, so a
  borrower refused because of a lent copy keeps a refusal its fresh twin no longer gives; and a dependent melded while
  its dependency was refused stays invalid after the refusal lifts, until a whole check runs: one of its own Spellbook,
  or since 0.2.8367 one of the Spellbook that owns the dependency (GitHub #535) ("No validation error was recorded for
  this spell; ..."). That last gap holds for AMBIGUOUS_PROVIDER too, measured in both GIL modes: nothing but a whole
  check re-gates such a dependent once the refusal lifts. Not a gap: a refused consumer whose hidden provider is
  disposed by `cleanup_spell` - in the consumer's own Book, or by a lender of a granted provider - also keeps its
  refusal, and that is accepted behaviour under the owner's ruling (2026-11-07): the errors a consumer meets after its
  provider's `cleanup_spell` are the caller's to handle. His direction of 2026-12-21, that a cleanup flags what it
  affects, isn't built yet (GitHub #386).
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._hidden_type_key`,
  `CompilerPhase3._build_candidate_index`, `CompilerPhase3._hidden_class_candidates`,
  `CompilerPhase3._record_unresolved_miss`, `CompilerPhase3._resolve_spellmap_default`,
  `CompilerPhase3._build_local_topology`,
  `src/melder/aether/spellbook/spell_compiler/topology/spell_local_topology.py:SpellSocketDescriptor`,
  `src/melder/aether/spellbook/spell_compiler/validation/strategies/hidden_provider_strategy.py:HiddenProviderStrategy.validate`,
  `src/melder/aether/spellbook/spell_compiler/validation/hidden_provider_report.py:HiddenProviderReport`,
  `src/melder/aether/spellbook/spell_compiler/validation/strategies/required_holes_strategy.py:RequiredHolesStrategy.validate`,
  `src/melder/aether/spellbook/spell_compiler/validation/strategies/ambiguous_provider_strategy.py:AmbiguousProviderStrategy.validate`,
  `src/melder/aether/spellbook/spell_compiler/system/validation/empty_collection_strategy.py:EmptyCollectionStrategy._diagnostic_for`,
  `src/melder/utilities/custom_exceptions/unresolved_input_error.py:UnresolvedInputError._hidden_candidates`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:ChangeControlManager._hidden_type_keys_for_staged`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._add_contracted_spell`,
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates._extract_collection_frame_keys`,
  `src/melder/aether/spellbook/spell_compiler/structural_snapshot/structural_snapshot.py:StructuralSnapshot.PAYLOAD_FORMAT`,
  `src/melder/utilities/caching_system/caching_system.py:CachingSystem.CACHE_VERSION_HISTORY` and
  `tests/integration/melder/spellbook/test_class_lookup_hidden_by_a_frame_is_refused_integration.py`.

### Stewardship: it stays inside one aetheric frame

- A spell's stewardship stays inside one aetheric frame, as its links do (0.2.8280; the owner's ruling of 2026-11-07):
  `Conduit.transfer_spell_ownership` refuses a target conduit whose aetheric frame is not this conduit's, as
  `ConduitWard._link` refuses a cross-frame peer, with RuntimeError "Cannot transfer spell ownership across different
  AethericFrames: <source> != <target>. ..." naming the remedy (bind the spell in a Spellbook of the target frame),
  logged at ERROR. The check runs after the cleaned, normal-root, frame-posture and dynamic-mode checks and before the
  `TRANSFER_OWNERSHIP` transaction opens - before `_build_transfer_transaction_metadata` and its read-only
  `TransferOfOwnership` preflight, which would otherwise read the target against a foreign frame - so a refusal starts
  nothing: no transaction, no preflight footprint, no move. A frame is a world with its own addresses, links and
  contracts, so a spell's stewardship, links and contracts stay inside one frame, and one active spell per address per
  frame (the 0.2.8273 notch rule and the frame-wide claim) holds through every transfer. Locks: none - the check
  compares the two conduits' `_aetheric_frame_name`, fixed at construction, and takes no lock, as `_link` does.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.transfer_spell_ownership`,
  `Conduit._build_transfer_transaction_metadata` and
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._link`.

### Class lookup: it reaches only a spell bound bare

- The class is not its name (0.2.8384, GitHub #408): a lookup by class (an annotation, a `list[...]`, `meld(TheClass)`,
  `purge`, `has_live_creation`) takes a spell only when its index has served the class asked for, by module and
  qualified name. Still by name: a differently named class reached under a string frame spelled like the asked class,
  and `SpellContract(spellframe=...)`.

- A class lookup reaches only a spell bound bare (0.2.8278; the owner's ruling of 2026-11-07): a class lookup - a
  class annotation on a single or a `list[...]` socket, the type part of a single string annotation (a `TYPE_CHECKING`
  name) and `SpellMap(spell=X)` without a spellframe - reaches a spell only when it is bound bare, with no spellframe
  and a binding name that normalizes to the default binding (`CompilerPhase3._answers_class_lookup`); an existing
  object answers through its class the same way. This is Autofac's rule that a declared service hides the component's
  own type: a spellframe is the spell's interface - Melder's interface dict, keyed by binding name - so a spell bound
  under one is reached through the frame (a Protocol annotation, `list[Protocol]`, `list["label"]`,
  `SpellMap(spellframe=F, binding_name=b)`, `meld(spellframe=F, binding_name=b)`), and a bare spell bound under a
  binding name through that name (`SpellMap(X, binding_name=b)`, `meld(X, binding_name=b)`). In Phase 3's matching
  table a spell offers its type key only when it answers a class lookup, so a class annotation and `list[Class]` skip
  a framed or named spell; a single string annotation still reaches such a spell through the Protocol it records (its
  contract keys), and a Protocol's own definition through its definition key whatever its binding - a name may stand
  for a contract. `_build_candidate_index` files only answering spells in `by_type` and the index path reads
  `by_type`, `by_contract` and `by_definition` for a single-socket name, so the scan and the index paths read one
  predicate and keep equal membership. `_resolve_spellmap_default`'s explicit-spell branch without a spellframe skips
  an X bound under any spellframe and, with no binding_name given, an X bound under a binding name; `SpellMap(X,
  binding_name=b)` reaches X bound bare under b; `SpellMap(X, spellframe=F, ...)` and the frame-only form reach X
  through the frame. A single socket left with no candidate compiles UNRESOLVED_INPUT, like any missing provider -
  refused with HIDDEN_PROVIDER when its class is bound under a spellframe or a binding name (its entry above); a
  required `list[Class]` left empty meets the empty-collection rule; a SpellMap that finds none is an UNRESOLVED_INPUT
  socket at its address (0.2.8303). A class annotation's watch key (`_dependency_key_for_dep`: its name and the
  default binding) is now the address of every provider it can match, so a waiting consumer and an announced bind,
  notch or grant agree by construction. Kept, as dict behaviour: `meld(spellframe=F)` with no binding name reads the
  frame's default slot (KeyError when every member is named) while an `F` annotation selects the frame's single
  implementation; ambiguity stays an error (AMBIGUOUS_PROVIDER); there is no AsSelf-style option; a conjure-time error
  naming where a hidden class is bound is HIDDEN_PROVIDER (its entry above). The meld doors look a spell up by address -
  `meld(X)` reads X's name and the default binding, the address a bare X holds and also the address of an X bound
  under a string category spelled as X's own name, which a class annotation does not reach; SpellContract matches
  through `canonical_key`. Locks: none added - the predicate reads only bind-time fields (spellframe, binding name),
  which are pass-invariant, and takes no lock; the candidate index stays pass-scoped in the resolution pass cache. A
  matching-rule change moves neither a structural payload's key nor the world stamp, so it bumps the creation-cache
  generation (26 for this rule), as the earlier matching rules did.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._answers_class_lookup`,
  `CompilerPhase3._spell_keys_for`, `CompilerPhase3._build_candidate_index`, `CompilerPhase3._index_buckets_for`,
  `CompilerPhase3._resolve_spellmap_default`, `CompilerPhase3._dependency_key_for_dep`,
  `src/melder/aether/conduit/meld/meld.py:Meld._resolve_spell`,
  `src/melder/aether/spellbook/spell_compiler/structural_snapshot/structural_snapshot.py:StructuralSnapshot.structural_key`,
  `StructuralSnapshot.world_stamp` and
  `src/melder/utilities/caching_system/caching_system.py:CachingSystem.CACHE_VERSION_HISTORY`.

### String-backed enums: Rift modes, SpellframeKind, research enums

- String-backed enum compatibility: the five Nexus/Rift modes, SpellframeKind and the three
  research lane/transition enums retain their existing names and string values as StrEnum members.
  String and same-valued cross-family equality is intentional. Nexus and Rift configuration reject
  foreign enum families at their typed boundaries; Nexus records plain member names, and research
  payload readers preserve their established foreign-family failure or fallback behavior.
  ParticipationState, OutcomePolicy, SessionStatus and ScopePrefix have uppercase name-matching
  values. Exact former lowercase values remain readable by value and old pickle. Participant rows,
  session descriptions/errors and scope-key builders retain their historical lowercase strings;
  frame-create claims still conflict on the existing world key. The fallback rejects foreign enum
  families for old values; ordinary enum lookup still handles equal canonical values. Other selected
  enums, including formerly numeric ones, now use exact member-name strings. Tested historical inputs
  remain readable; SocketKind projects historical integer compiler rows. DevOps bind, posture and contract
  checks recognize legacy, canonical and member forms. The structural-commit check did too until 0.2.8333 - only the
  actual NOTCH member took the compiled-member shortcut, raw notch spellings the historical string path - and since
  0.2.8334 (C15 of GitHub #209) it compiles nothing for any spelling of any transaction type.
  Its session describe returns the stored request type, so an enum renders uppercase while a raw
  lowercase input stays lowercase. Bind now
  rejects foreign managed-mode enums; SpellSystemState ignores non-family flag writes and returns
  false for non-family probes. These are intentional input-boundary changes.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/dag/socket_kind.py:SocketKind._legacy_code`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_request/transaction_request.py:ChangeTransactionType._comparison_token`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.begin_transaction`,
  `src/melder/aether/conduit/conduit.py:Conduit._require_link_transaction_for_contract`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:ChangeControlManager._default_structural_validator`,
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_session.py:TransactionSession.describe`,
  `src/melder/aether/spellbook/bind/bind.py:Bind._normalize_managed_mode` and
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py:SpellSystemState.update_flags`.
  EVIDENCE: `src/melder/nexus/configuration/nexus_configuration.py:NexusConfiguration._convert_property_value_if_needed`,
  `src/melder/mutation_research/research_set/research_lane.py:ResearchLane.from_payload`,
  `src/melder/mutation_research/research_set/transition_entry.py:TransitionEntry.from_payload`,
  `src/melder/aether/aetheric_mediator/information_registry.py:InformationRegistry._render_participant_locked`,
  `src/melder/aether/aetheric_mediator/transaction_session.py:TransactionSession.describe` and
  `src/melder/aether/aetheric_mediator/scope_keys.py:ScopeKey`.

### Terminal enum attributes: CLEANED

- Terminal Python attributes are `SpellValidity.CLEANED`, `ConduitState.CLEANED` and
  `RecordedUnitState.CLEANED` (0.2.8276), with no lowercase Python aliases. Names and order stay;
  values now match member names. Historical numeric validity/conduit values and the recorded
  lowercase `"cleaned"` value remain readable.
  Native declared-name lookup is case-insensitive, includes aliases, keeps an existing lowercase-key
  answer first and rejects foreign enums even after an equal raw string warmed its type-sensitive
  bounded cache. Conduit string rendering stays lowercase. Nexus/MR cleanup emits the canonical
  member; the passive profile records and captures its name. Both restore drivers recognize final
  `"CLEANED"` and legacy `"cleaned"`, report the existing shortfall and skip reconstruction before
  configuration. Raw later-wins chronology, disabled replay, public verbs and major-5 admission stay.
  EVIDENCE: `src/melder/utilities/helpers/general_helpers.py:EnumHelpers.convert_enum_and_check`,
  `src/melder/crystallizer/persistence/persistence_profile.py:PersistenceProfile.record_nexus_state`,
  `PersistenceProfile.record_mutation_research_state`, `PersistenceProfile.capture_whole`,
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._replay_nexus` and
  `RestoreEngine._replay_mutation_research`.

### Creation stores: one shelf per spell_id

- A store files each binding's objects apart, on one shelf per spell_id (0.2.8274): a Creations store files an object,
  its disposal record and its build guard under the Spell's store key, `Spell.store_key` -
  `<spell_id>:<binding_hash>`, built right after the binding manifest and kept after cleanup - so each binding of one
  object (its existence, disposal order and every other binding-manifest field) has a slot, a record and a shape of
  its own. The store also keeps one shelf per spell_id: the store keys filed under it, in first-filing order, each
  with its slot's shape (one object, or a `many` list), noted under the store lock before the key's first value
  (`Creations._note_slot`) and kept for the store's life - across `clear_all` and the pool resets, like the slot
  guards - until its cleanup. A meld reads and writes only its own binding's slot: the emitted site plans, doors, solo
  templates and opt-in specializer bind the store key as a constant, and the no-disposal slotted publish calls
  `Creations.register_slot`, which notes a key's first filing; a warm meld reads no shelf. Everything that acts on the
  spell walks its shelf in the store the door selects: `purge` (by spell_id or any selector) retires every slot of it,
  counting each by its recorded shape - a `many` slot its length, any other slot one - and disposing each with its own
  record; `has_live_creation` and `describe_live_creation_status` count every binding's objects
  (`Creations.count_spell_creations`); and an ownership transfer, a contract invalidation and a lesser upgrade, which
  extract and restore by spell_id, move the whole shelf, each row carrying its key. So a class bound again under
  another binding after `cleanup_spell` starts with an empty slot: its meld builds anew and never receives the removed
  definition's object, list or disposal methods, while the removed definition's objects stay in their slot until their
  store ends or a purge retires them, and are disposed with their own methods (Melder disposes nothing because a
  definition was removed: the owner's rule, 2026-10-14). Bound again the same way, it gets the same key and meets its
  slot. Managed pools stay keyed by spell_id. Two consequences: until the new binding builds, `has_live_creation`
  answers True for the old binding's object while `meld_existing_spell`, which reads the asking binding's slot, raises
  "not live"; and an existing object bound again under another binding while its first filing is alive is filed under
  both keys (nothing is called on it at the end: it has no disposal methods, GitHub #456). Locks: no new lock and no
  lock-order edge -
  noting runs under the store lock, a leaf, and takes nothing under it; purge takes the asking definition's build lock
  (`Spell._lock` for `unique`, `slot_guard(store_key)` for the other slotted existences, none for `many`), then the
  store lock, and the shelf's other bindings' slots detach under the store lock alone, so a removed definition's build
  still in flight publishes after the purge and stays. Cost on 3.14t, the GIL off and on: warm melds pay nothing
  measurable; a spellspace cycle that builds and publishes a `unique_per_spell_space` object pays 13 to 15 ns (about 2
  percent) for the publish's call and shelf check.
  EVIDENCE: `src/melder/aether/spellbook/spell.py:Spell.__init__`,
  `src/melder/aether/conduit/creations/creations.py:Creations._note_slot`, `Creations.register_slot`,
  `Creations.add_creation`, `Creations.register_many`, `Creations.count_spell_creations`, `Creations.purge`,
  `Creations._detach_purge_entries`, `Creations.extract_spell_creations`, `Creations.restore_spell_creations`,
  `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanEmission._emit_miss`,
  `src/melder/aether/conduit/meld/conduit_meld.py:ConduitMeld._describe_spell_live_creation_status`,
  `ConduitMeld.meld_existing_spell`, `src/melder/aether/conduit/conduit.py:Conduit._register_to_creations` and
  `src/melder/utilities/caching_system/caching_system.py:CachingSystem.CACHE_VERSION_HISTORY`.

### Index binding: every version is bound as the first

- Every version of a SpellIndex is bound the way its first version was (0.2.8273): an index keeps the binding of the
  version it was built for - the kind of its spellframe (none, a string category, a Protocol) and the address that
  gives (frame key and binding key, case-insensitive) - as `SpellIndex.binding_signature`, written once by
  `SpellIndex.for_binding` (Bind's, for every index it creates; `remove_from_spell_index`'s, from the moved version's
  binding) and kept after cleanup. `SpellIndex.check_admits` refuses any other binding with a ValueError naming both
  bindings and the remedy - stage an edited class with the index's spellframe and binding_name; a renamed class or a
  new binding name is a new spell - and the Book runs it at the way in: `bind_inactive` right after its collision
  check, after the target index's liveness and ownership (RuntimeError "bind_inactive: target index <id> is not owned
  by this spellbook; ..."), before the hooks and any registration, so a refusal leaves nothing registered and a retry
  is not refused as a collision; `add_to_spell_index` before it moves anything. The kind is part of the binding: a
  string category spelled like a bare class's name is another binding at the same address, and two Protocols of one
  name give one binding, as they give one address. So an index's address never moves: a notch changes which version
  serves it, and every caller that names the address follows the notch. The notch moves the address's frame claim
  first (`Spellbook._apply_notch`, under the Book lock, before the park) by one compare-and-set,
  `AethericFrame.repoint_lookup` over `LookupContainer.repoint`, from the outgoing version - or from no one, on an
  index with no active version - to the incoming one. Any other holder is another spell - another index's active
  version in this Book (a version split off with `remove_from_spell_index` while its source still serves the address)
  or another Book's spell - and the notch is refused with a RuntimeError naming the holder and the remedy
  (`_refuse_taken_address`), nothing moved; a park or promotion that raises gives the claim back before the error
  propagates. One active spell per address per frame therefore holds through every notch. Every record reader refuses
  a record major below 5 (`RecordVersion.OLDEST_READABLE_MAJOR`), unstamped records included, naming the remedy -
  record the world again - since an older record could hold an index whose versions are bound at different addresses;
  a graft's merge member bound another way than the merge target is a shortfall
  (`member_binding_differs_from_merge_target`), never parked. `_restore_binding_key` serves an index with no active
  version. Locks: the binding is write-once and read without a lock; the claim move is one call into the frame
  lookup's leaf lock under the Book lock, inside the held notch window (the Book, the acting conduit, the conduits
  linked to it and the binding key EXCLUSIVE), so no admitted operation of the frame moves the claim between its read
  and the compare-and-set; no lock or lock-order edge is added.
  EVIDENCE: `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.for_binding`, `SpellIndex.signature_of`,
  `SpellIndex.binding_signature`, `SpellIndex.check_admits`,
  `src/melder/aether/spellbook/bind/bind.py:Bind._bind_logic`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.bind_inactive`, `Spellbook._apply_add_to_index`,
  `Spellbook._apply_notch`, `Spellbook._refuse_taken_address`, `Spellbook._apply_remove_from_index`,
  `Spellbook._revert_refused_notch`, `src/melder/aether/aetheric_frame/lookup_container.py:LookupContainer.repoint`,
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.repoint_lookup`,
  `src/melder/crystallizer/persistence/record_version.py:RecordVersion.check_readable`,
  `src/melder/utilities/caching_system/caching_system.py:CachingSystem.CACHE_VERSION_HISTORY` and
  `src/melder/crystallizer/crystal_loader_system/graft_runner.py:GraftRunner._merge_members`.

### spell_id reaches every version where nothing is built

- A spell_id reaches every version in the doors that build nothing (0.2.8269): `Conduit.purge(spell_id=...)`,
  `Conduit.has_live_creation(spell=<spell_id>)`, `Conduit.describe_live_creation_status(spell=<spell_id>)` and
  `SpellSpace.purge(spell_id=...)` - on a root, a lesser and a SpellSpace's door - resolve a spell_id to the exact
  version the conduit can see: its Book's own version, active or parked, or a borrowed copy, active or parked. A
  spell_id names one version (the owner's rule, 2026-10-17), and a version keeps its objects while a notch has it
  parked, under its own spell_id in the creation stores, so these doors check or retire an old version's objects
  without a notch back. Store selection and purge authority come from the version's existence and owner stamp, which a
  park does not change: a parked `unique` is purged only by its owner root, a lineage version by its root, a cluster
  version by the elected leader, a `many` or per-conduit version from the caller's store, a spellspace lifetime only
  through its spellspace, and a managed version's purge returns 0 while its probe reads that version's pool. Every
  other selector - a name, a class, spellframe and binding name, an instance - names the version an index has active,
  as meld does, and every door that builds or hands out an object (`meld`, `meld_existing_spell`,
  `managed_spell_meld`, `SpellSpace.meld`, the Rift rooms) reaches active versions only. A spell_id no visible version
  carries - unknown, disposed, another Book's and not borrowed - raises KeyError, and purge refuses a `unique` version
  with no owner store (its owner stamp failed at conjure) with a RuntimeError naming the remedy. Locks: the active
  read stays lock-free; a spell_id it misses is read once more under the Book lock alone
  (`Spellbook._find_visible_version`), for dict reads, released before purge takes a slot, spell or store lock; every
  writer of the Book's four id maps moves a version inside one Book-locked section, so a probe or purge racing a notch
  to or from its version finds it. No lock-order edge is added.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._resolve_probe_target`,
  `Meld._resolve_visible_version_by_id`, `Meld._resolve_purge_spell`,
  `src/melder/aether/conduit/meld/conduit_meld.py:ConduitMeld._get_purge_creations`,
  `ConduitMeld.describe_live_creation_status`,
  `src/melder/aether/conduit/meld/spellspace_meld.py:SpellSpaceMeld.describe_live_creation_status`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._find_visible_version`,
  `src/melder/aether/conduit/conduit.py:Conduit.purge` and
  `src/melder/aether/conduit/spell_space/spell_space.py:SpellSpace.purge`.

### Codegen presets: file posture

- Codegen presets hold their file posture (0.2.8270, defect D-10): the safe, hybrid and precision codegen presets - a
  frame's profile, or precision as its overlay - deny the builtins of one tuple, `SAFE_DENIED_BUILTIN_NAMES`, and
  `open` is on it. Room code under those presets that calls `open` is refused at validation by the builtin gate
  ("Builtin 'open' is not allowed in this codegen mode."), code that only names it is refused by name resolution
  ("Name 'open' is not available in the codegen namespace."), and the room's runtime `__builtins__` leaves it out, so
  a form the static gates miss fails when it runs. A request naming a frame the room holds no codegen projection for
  runs under the engine's default posture, which denies `__import__` plus that same tuple, read from the preset module
  rather than copied, so the default cannot fall behind safe. Permissive and full_access keep `open`: their file
  posture is open by design. The other file routes follow the import lists: safe refuses every import, and `io`, `os`
  and `pathlib` are permissive extras that no other preset's list admits - `pathlib` is not on the common list hybrid
  uses, so hybrid refuses `import pathlib`, path arithmetic included. Each preset's docstring states its file posture.
  The compiled deny list is the union of the denies of the preset, the precision overlay and the frame's codegen
  capability override, minus the union of their allows, so a `builtin_names` allow rule in a frame's override still
  re-allows `open` for that frame. This is policy checked in the room's own process - defence in depth, not isolation.
  Nothing persisted, cached or recorded reads the deny or import lists (each projection compiles its own). Locks: none
  added; the tuples are immutable module values read at each compile and at each no-projection request.
  EVIDENCE: `src/melder/nexus/acl/configurations/profiles/codegen/stdlib_import_sets.py:SAFE_DENIED_BUILTIN_NAMES`,
  `_PERMISSIVE_EXTRA_IMPORT_MODULE_ROOTS`,
  `src/melder/nexus/acl/frame_acl_compiler.py:FrameACLCompiler._compile_codegen_builtin_controls`,
  `src/melder/nexus/rift/codegen_system/codegen_system.py:CodegenSystem._build_default_namespace_configuration`,
  `CodegenSystem._try_get_codegen_projection`,
  `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_builtin_policy_strategy.py:CodegenBuiltinPolicyStrategy.validate`,
  `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_name_resolution_strategy.py:CodegenNameResolutionStrategy.validate`
  and `src/melder/nexus/rift/codegen_system/namespace/strategies/codegen_builtins_strategy.py:CodegenBuiltinsStrategy.build_namespace_entries`.

### Codegen dynamic imports: the import gate

- Dynamic imports answer to the codegen import gate (0.2.8271, defect D-11): wherever a codegen preset enables imports
  with an allow or deny list - hybrid, the precision overlay and permissive - a `__import__` call or bare reference is
  refused at validation, and the room's runtime `__import__` is a wrapper that checks each import's root against the
  compiled roots. A (static): the compiler puts the `__import__` name in a new `static_only_denied_builtin_names` set
  on the compiled surface when imports are on and a list applies; the builtin gate refuses a call of a name in
  `denied_builtin_names` united with that set ("Builtin '__import__' is not allowed in this codegen mode."), and name
  resolution refuses a bare reference ("Name '__import__' is not available in the codegen namespace."). The
  static-only set is never removed from the runtime builtins, because an import statement needs `__import__` present.
  B (runtime): `CodegenBuiltinsStrategy` strips `denied_builtin_names`, then, when imports are on and a list applies,
  replaces `__builtins__['__import__']` with a wrapper whose root-denial rule matches the import gate's (denied when
  the root is in the denied set, or the allow set is non-empty and the root is not in it) and which raises ImportError
  naming the root; an import statement of an allowed root delegates to the real import. full_access carries no list,
  so it denies no name and installs no wrapper - `__import__` stays usable there; safe keeps imports off, so
  `__import__` is already a denied builtin (the no-projection default posture too). A `__import__` call is refused for
  every root under a listed preset, allowed roots included (the owner's A denies the name, not the argument); allowed
  roots are reached through import statements. This is policy checked in the room's own process - defence in depth,
  not isolation. Nothing persisted, cached or recorded reads the new field (each projection compiles its own). Locks:
  none added; the wrapper closes over two immutable root sets and the real import, and is rebuilt per namespace build.
  EVIDENCE: `src/melder/nexus/acl/frame_acl_compiler.py:FrameACLCompiler._compile_codegen_static_import_name_control`,
  `src/melder/nexus/acl/frame_acl_compiled_access_surface.py:CompiledFrameACLAccessSurface.static_only_denied_builtin_names`,
  `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_builtin_policy_strategy.py:CodegenBuiltinPolicyStrategy.validate`,
  `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_name_resolution_strategy.py:CodegenNameResolutionStrategy._collect_allowed_builtin_names`,
  `src/melder/nexus/rift/codegen_system/namespace/strategies/codegen_builtins_strategy.py:CodegenBuiltinsStrategy._install_import_guard`,
  `CodegenBuiltinsStrategy._build_guarded_import` and
  `src/melder/nexus/rift/codegen_system/codegen_system.py:CodegenSystem._build_default_namespace_configuration`.

### A room is live

- Since 0.2.8396 (GitHub #594) a room shows and allows what is published now: what is bound, linked or ended in its
  world is seen at the next read, in static rooms too, with no refresh. The lists are made when read and judged by the
  rules compiled at the link or the last rule change; something new is judged as something that was there. Details:
  src_components, Nexus Descriptor And ACL Managers.

### Codegen room code: the contract from the agent's side

- Codegen room code's contract from the agent's side (0.2.8311-0.2.8313, #337). Name resolution counts every Python
  binding form: besides assignment-style stores, definitions, parameters and import aliases, also `except ... as` and
  `except* ... as`, the match captures and PEP 695 type parameters (0.2.8311), so valid code binding a name those ways
  passes, while a name nothing binds is refused. `execute_codegen` captures room code's `print` per request into the
  payload's `output` key, as the owning Rift's configuration sets - `codegen_output_capture` on by default,
  `codegen_output_limit` 65,536 characters by default, then one truncation line - also on a run that raised, and
  nothing reaches the host's stdout (0.2.8312); a materialized module keeps the interpreter's `print`, and `print(...,
  file=x)` writes to `x`. A codegen preset binds room code through its capability rules only: its frame, conduit and
  spell rules compile into the published `allowed_commands`, which no room command checks, and room code holding a
  live object can call any of its methods (documented 0.2.8313; enforcement is GitHub #338). Policy in the room's own
  process - defence in depth, not isolation. Nothing persisted, cached or recorded reads these settings. Locks: the
  capture holds one RLock per request; none other added.
  EVIDENCE: `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_name_resolution_strategy.py:CodegenNameResolutionStrategy._collect_locally_assigned_names`,
  `CodegenNameResolutionStrategy._collect_local_parameter_names`,
  `src/melder/nexus/rift/codegen_system/namespace/codegen_output_capture.py:CodegenOutputCapture`,
  `src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_builder.py:CodegenNamespaceBuilder.build`,
  `src/melder/nexus/configuration/rift_configuration.py:RiftConfiguration.with_codegen_output_capture` and
  `src/melder/nexus/acl/frame_acl_compiler.py:FrameACLCompiler._compile_allowed_commands`.

### Room command line: failed codegen room code

- A room's command line, and where codegen room code failed (0.2.8314-0.2.8315, #339). Every room's `CommandSystem`
  serves its commands as a command line read from their live signatures and docstrings through the stateless kernel
  class `CommandCatalog` (0.2.8314): `describe_commands()` (`command`, `signature` and `summary` per listed command)
  and `describe_command(name)` (its argument rows and full docstring) end every room's command list;
  `run_command(name, arguments)` dispatches only a name in that list - each room's override of
  `_list_supported_command_methods_tuple()`, which `list_supported_command_methods()` returns - answers a refusal
  payload (`accepted` False, `command`, `reason`, `message`, then `supported_commands`, or `missing_arguments` and
  `unknown_arguments`) for an unlisted name or arguments that do not bind, returns the command's own value otherwise
  and never catches what it raises; and `tool_definitions()` gives one `{name, description, input_schema}` per listed
  command, the JSON Schema built from the signature. `run_command` and `tool_definitions` serve the caller and are not
  in the list; annotations are read as forward references or source text, never evaluated. `validate_codegen`,
  `execute_codegen` and `materialize_codegen` take `frame_name` optional, the room's default runtime frame when
  omitted (0.2.8314). Every execute payload carries `run_id` - the transaction id the room memory record already
  carries - and a runtime failure in room code adds `runtime_error_line`, `runtime_error_run_id` and
  `runtime_error_line_text`: the innermost room-code frame of the traceback, which may lie in a function an earlier
  run left on the workstation, quoted from the sources the room's `CodegenSystem` keeps for each accepted run until
  the room is removed (0.2.8315). No reach is added: a dispatched command runs its own gates, so a room allows what it
  allowed. Locks: none added; `run_command` takes no lock or gate ticket of its own, and the kept sources are written
  and read under the engine lock.
  EVIDENCE: `src/melder/nexus/rift/command_system/command_system.py:CommandSystem.run_command`,
  `CommandSystem.tool_definitions`, `src/melder/nexus/rift/command_system/command_catalog.py:CommandCatalog`,
  `src/melder/nexus/rift/codegen_system/codegen_system.py:CodegenSystem.execute_codegen_request` and
  `src/melder/nexus/rift/codegen_system/execution/codegen_executor.py:CodegenExecutor._locate_room_code_failure`.

### Room DevOps commands

- A room's DevOps commands (0.2.8338, GitHub #380; patch devops_room_commands_2026_12_17). The base `CommandSystem`
  carries `devops_list_incidents` and `devops_validate_pending` and their name group, `_DEVOPS_COMMAND_METHOD_NAMES`.
  The capability and codegen rooms' lists add both, in that order, right before `describe_commands` and
  `describe_command`, which stay last; the static room's list and the base list add neither, and `run_command`
  refuses an unlisted one (`command_not_supported`) as it refuses any unlisted name. At 0.2.8338 the capability
  room's list added only the read, from a second group, `_DEVOPS_READ_COMMAND_METHOD_NAMES`; 0.2.8339 (the owner's
  decision of 2026-12-17) gave it both, because notches happen there through the live conduits it hands out, and
  removed that group. Each capability and codegen room builds one `RiftDevOpsSystem` for its Rift and room ids after its
  base initialization, attaches it to its command system (`attach_devops_system`, which refuses None with TypeError) and
  cleans it before its base teardown cleans the command system, which only drops its reference. The static room builds
  none, so either command called directly on its command system raises RuntimeError "This room has no DevOps system:
  DevOps commands are served by capability and codegen rooms." A command runs its command action - the Rift gate ticket
  first, the hooks, a memory record on success when room memory is on - and, under the command lock, requires the DevOps
  system, resolves the frame and resolves the conduit through `_get_conduit_by_id_locked` (raw-runtime access, the
  frame's command enablement, the conduit's command ACL) before the DevOps system or the conduit is asked.
  `devops_list_incidents` reads under the command lock; `devops_validate_pending` releases it before the checks run, its
  gate ticket still held, so another command of the room can run meanwhile and a removal of the Rift waits for the
  batch; each check holds one creation-gate ticket of the conduit, as before, and no lock is added. `RiftDevOpsSystem`
  checks no access: it holds the argument contracts (`status` None, an `IncidentStatus` member or its str value;
  `spell_ids` None or a non-str sequence of non-empty str), refuses a bad argument before the conduit is touched, in the
  command's words, and returns what the conduit's `_list_incidents` or `_validate_pending` returns - detached
  `IncidentRecord` values, spell-id tuples. Its own `RLock` guards only its idempotent cleanup, after which every method
  refuses. The annotations give the tool schema: `status: Optional[Literal["open", "acknowledged", "resolved",
  "suppressed"]]` is an enum, `spell_ids: Optional[List[str]]` an array of strings, and `conduit_id` the one required
  property.
  EVIDENCE:
  - `src/melder/nexus/rift/command_system/command_system.py:162-166` (the name group), `:218-247` (`cleanup`),
    `:273-324` (`attach_devops_system`, `_require_devops_system`), `:1298-1428` (`devops_list_incidents`,
    `devops_validate_pending`)
  - `src/melder/nexus/rift/command_system/capability_command_system.py:1726-1749`,
    `src/melder/nexus/rift/command_system/codegen_command_system.py:2335-2361` and
    `src/melder/nexus/rift/command_system/static_command_system.py:771-791` (the three lists)
  - `src/melder/nexus/rift/rift_space/capability_rift_space.py:129-133`, `:135-154` and
    `src/melder/nexus/rift/rift_space/codegen_rift_space.py:129-133`, `:171-188` (built, attached, cleaned)
  - `src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:14-334` (`RiftDevOpsSystem`)
  - `tests/unit/melder/aether/test_command_system_devops_commands.py`,
    `tests/unit/melder/aether/test_rift_devops_system.py` and
    `tests/component/melder/aether/test_rift_devops_commands_component.py`

### A pull's links and loans are saved

- Since 0.2.8388 (GitHub #579) a borrow with its dependencies records the links and loans it made, so a saved world
  holds them; a load makes a missing link for a saved loan instead of failing. Details: src_components, ConduitWard
  Contract Graph.

### What a lender blocks and whitelists

- Since 0.2.8389 (GitHub #569) the owner of a spell can block or whitelist it, or its whole SpellIndex, at any time; the
  narrower setting wins over the conduit's policy. A block holds the borrowers' copies back with the loans kept, so an
  unblock returns them. Breaking: `whitelist_all` no longer lends a blocked spell. Details: src_components, ConduitWard
  and Contracts.

### A borrowed class is judged when it arrives

- Since 0.2.8398 (GitHub #592) a borrowed class that is compiled and whose whole build the borrower holds is judged for
  the borrower after the change that brought it has committed, so a loan that was never melded doesn't slow the
  borrower's other melds. Behavior doesn't change. Details: src_components, ConduitWard and Contracts.

### A borrower holds every part it builds with

- Since 0.2.8401 (GitHub #602, #600) a borrow brings the parts the borrower doesn't hold, and a meld of a borrowed class
  is refused, naming the part, when its Book lacks one, unless the object is stored already or the parameter is passed
  by name; a blocked part refuses the borrow. The structure is still rechecked in the owner's Book. Details:
  src_components, ConduitWard and Contracts and Meld Resolution Runtime.

### A room's research stays in its worlds, and record paths in the source roots

- Since 0.2.8410 a room's research commands answer only for versions that a linked world holds. Checking a saved record
  opens a recorded path only under the program's `user_source_root_paths` (or the working directory). Loading one
  (restore and graft) still asks whether a local recorded path exists, since a live file wins, and never contacts a
  network share outside those roots: a record is data from elsewhere, and on Windows even asking whether a share's path
  exists contacts that host. Details: src_components, the room command systems and the Crystallizer's drift checks.

### A cluster carries every change, by index or by spell id

- Since 0.2.8409 (GitHub #599, #610, #607, #582) what a cluster shares by itself follows its members' later versions,
  binds, blocks and transfers. A cluster shares by SpellIndex, the default, or by spell id, and a save records which
  (record 6.5.0; a save without it loads by index). A transfer moves or ends an index link with no version lent, and
  records every link it makes. Details: src_components, ConduitCluster Auto-Sharing and Ownership Transfer.

### A transfer keeps why each version was borrowed

- Since 0.2.8408 (GitHub #612) a transfer that keeps loans keeps what was borrowed by hand or for a pulled class as
  borrowed for that reason, also beside an index link. Details: src_components, Ownership Transfer.

### What was built stays usable after a loan ends

- Since 0.2.8406 (GitHub #604, #606) a loan that ends takes the means to make new objects, not the ones already made: a
  conduit's stored objects are still handed out, also after a cluster that shares everything or through a
  `SpellContract`. Unlinking an index takes only what the index alone brought. Details: src_components, ConduitWard and
  Contracts.

### Borrow all, and no blocked version over a link

- Since 0.2.8385 (GitHub #565, #568) a borrower can borrow all from a linked conduit, by SpellIndex or by spell id, also
  what the lender gets later; the borrower asks, and it is saved with the world. A link hands over no version the lender
  blocks, at the borrow, later or at a notch; `whitelist_all` lends everything that isn't blocked. Details:
  src_components, ConduitWard and Contracts.

### Lender's notch: borrowers move inside its frozen window

- A lender's notch moves its borrowers inside its frozen window (0.2.8275; the owner's design 2, undo on failure).
  `Conduit.notch_spell` passes the lineage roots of its ward links as `linked_root_conduit_ids`;
  `NotchTransactionStrategy.build_start_plan` adds them to the conduits it seals EXCLUSIVE and quiesces, so every
  lineage the fan-out moves is parked while it runs. The fan-out (`_deactivate_borrowed_spell`,
  `_activate_borrowed_spell`, `ConduitWard._emit_index_notch`) runs as `Spellbook._notch_spell`'s `after_switch` hook,
  after `_check_notched_version` (when `validate` is True) and before the promotion is journaled; an error from it
  takes `_revert_refused_notch`, then `Conduit._undo_borrower_fan_out` emits the index notch back and flips the peers
  back, and the transaction ends failed. A notch therefore stands with every borrower moved, or leaves the lender
  index, the borrowers' contracted members and the contracts' selected ids as they were. Since 0.2.8334 (C15 of
  GitHub #209) the hook runs whatever the check found, and after no check with `validate=False`, so the borrowers
  follow a version that stays active and broken; until then a failed check undid the switch before the hook ran.
  Locks: the hook runs with no Book lock
  held, and the emission keeps ward -> contract -> borrower Book, sever's order; links, binds and transfers on the
  borrowers wait for a lender's notch, and borrower melds park for it. EVIDENCE:
  `src/melder/aether/conduit/conduit.py:Conduit.notch_spell`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._notch_spell` and
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py:NotchTransactionStrategy.build_start_plan`.

### materialize_codegen: it never replaces a live module

- `materialize_codegen` never replaces a live module and gives back what it touched (0.2.8272, defect D-20; the
  owner's decisions of 2026-10-25). After validation accepts and before anything is registered or published, the verb
  refuses, under every posture, a name already in `sys.modules`, a name under the protected core root `melder`, a
  standard-library root (`sys.stdlib_module_names`) or an installed top-level import name
  (`importlib.metadata.packages_distributions()`); then, from the frame's compiled surface, a name under a denied
  generation root and - when the frame declares a `materialize_modules` allow rule - a name under none of its roots. A
  refusal answers `materialized` False with `refusal` naming the module name. With no rule (and for the no-projection
  default) any new name that passes those hard refusals materializes. The module runs with the room's filtered
  builtins (`CodegenSystem.build_materialize_builtins`: denied builtins stripped, the D-11 import wrapper installed).
  A failed materialize cleans the module and every parent shell the call created, deepest first, so `sys.modules` and
  the parent attributes are as before. SyntheticModule publication records a displaced non-synthetic module and parent
  attribute and gives them back on unpublish, detach and cleanup; a displaced SyntheticModule is crystallizer world
  state and is not restored. A successful dotted materialize under a new root leaves its parent shell after the
  module's own cleanup (shells are shared package structure). Policy in the room's own process - defence in depth, not
  isolation. Nothing persisted, cached or recorded reads the new compiled fields. Locks: none added.
  EVIDENCE: `src/melder/nexus/rift/command_system/codegen_command_system.py:CodegenCommandSystem._refuse_materialize_name`,
  `CodegenCommandSystem.materialize_codegen`,
  `src/melder/crystallizer/synthetic_module.py:SyntheticModule._release_sys_modules_slot`,
  `SyntheticModule._detach_from_parent_package`,
  `src/melder/nexus/acl/frame_acl_compiler.py:FrameACLCompiler._compile_codegen_generation_controls` and
  `src/melder/nexus/rift/codegen_system/codegen_system.py:CodegenSystem.build_materialize_builtins`.

### A many belongs to the scope that built it

- A `many` belongs to the scope that built it (0.2.8267; the owner's decision of 2026-10-24, after Autofac): every
  disposal-bearing `many` a site plan builds - a `many` root, the `many` child of a `many`, or one built inside a
  slotted holder's first build (`_miss{i}`) - registers through `many_store`, the meld's innermost scope (the
  spellspace store, else the melding conduit's); a function that registers one selects that store first
  (`_many_store_prologue`: the plan at its top, a miss after its unresolved-input check), and a `many` without
  disposal methods is recorded nowhere. Nothing records a child with the holder it was passed to: a store keeps two
  disposal shapes, a unique's `(object, methods)` tuple - a slotted holder's included - and a `ManyDisposalBucket` per
  `many` key. So cleaning up a holder - a purge of it or its store's end - runs only the holder's own disposal
  methods, and what the holder does with what it holds is its own dispose rule's business (as in Autofac, where a
  component is disposed by the scope that resolved it and nothing cascades from an object to its dependencies). The
  scope that built a child disposes it when that scope ends, even while the holder lives on - a lesser's pool return,
  a spellspace exit, a borrowing root's or a cluster member's teardown - and raises a failing child's disposal there;
  a lost cold race's children stay in the loser's innermost scope like any `many`; a `many` purge or live-creation
  probe of the child's spell counts every child its scope recorded; an ownership transfer moves a holder's entry and
  leaves its children where they were recorded (`include_dependencies` moves the child's spell, and its bucket, too).
  Managed pools keep their recorded children (a leasing miss appends them to `kids{i}` and the pool adopts them with
  the object), and the opt-in singleton specializer declines graphs that feed a `many` step into a non-`many` step
  (its straight-line body would build a holder's `many` on every warm call); extract/restore holder rows carry no
  `children` list. Locks: the children are built before the holder's build lock and `register_many` is the store
  lock's leaf call; no lock or lock-order edge is added.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanEmission._emit_context`,
  `SitePlanEmission._emit_many`, `SitePlanEmission._emit_miss`, `SitePlanEmission._many_store_prologue` and
  `src/melder/aether/conduit/creations/creations.py:Creations.register_many`, `Creations._dispose_disposable_registry`,
  `Creations._dispose_entry`, `Creations.purge`, `Creations.extract_spell_creations`,
  `Creations.restore_spell_creations`.

### Cache saves: best-effort

- Cache saves are best-effort (0.2.8266): a creation-cache bundle is an accelerator - a missing or unreadable one
  already only made the cache cold - so a save the operating system refuses does not fail the call that triggered it.
  `CachingSystem.emit()` returns True when the bundle was written and False when the folder, the temp write or the
  rename raised OSError; it never raises one. A refused save removes the temp file it started (one it cannot remove is
  logged with its path), leaves the bundle on disk as it was, keeps every staged payload in memory and logs the
  refusal - at WARNING the first time for that bundle, with the path, the error and the remedies (a writable cache
  folder; on Windows an exclusion from real-time scanning; or `with_system_caching_enabled(False)` for the frame), at
  DEBUG after. Each writer saves through its own temp file, `<conduit>.meldercache.<pid>.<thread id>.tmp`, so
  processes sharing a frame and root name never share one. On Windows only (`RETRY_REFUSED_RENAME`) a rename refused
  with PermissionError - [WinError 5] while another handle, such as an on-access scanner, holds the bundle open - is
  retried: five attempts within about 100 ms. POSIX renames do not refuse for sharing, so elsewhere the first refusal
  is final. `Spellbook._emit_cache_file_if_required`, which every meld door, the end of conjure and the explicit save
  call, returns what `emit()` returned and leaves its save flag cleared after a refusal: no meld retries the save or
  waits on it, and the next staging or conjure saves what is still staged. Any other error of a save restores the flag
  and propagates (the end of conjure logs it). `Spell.emit_cache_file()` returns False for a refused save. Locks: the
  save runs under the CachingSystem's RLock and the Book lock is taken only around the flag; a Windows retry sleeps
  under the CachingSystem's lock, delaying only that Book's cache calls; no lock or lock-order edge is added.
  EVIDENCE: `src/melder/utilities/caching_system/caching_system.py:CachingSystem.emit`,
  `CachingSystem._write_current_cache_to_disk_locked`, `CachingSystem._replace_bundle_locked`,
  `CachingSystem._log_refused_save_locked`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._emit_cache_file_if_required` and
  `src/melder/aether/spellbook/spell.py:Spell.emit_cache_file`.

### A cluster that shares everything

- Since 0.2.8393 (GitHub #584) a cluster made with `share_everything=True` has its members borrow all of each other by
  index over links, which the cluster makes where none is there; a leave takes back only what it brought. A borrowed
  second provider makes the consumer's next meld raise, whatever brought the copy (#581). Details: src_components,
  ConduitCluster Auto-Sharing.

### Several clusters, and who holds a link

- Since 0.2.8400 (GitHub #598, #601) a conduit can be in several clusters, at most one with a leader. A link is severed
  only when its last holder has let go and nothing is on it: the program's own `link()` holds it until `sever_link()`.
  So a give-back or a leave no longer severs a link the program made, and `block_all` needs `sever_link()` first.
  Details: src_components, ConduitWard and Contracts.

### Cluster admission: one conduit at a time

- Cluster admission checks registered membership and pending joins under the Cloud lock and marks the join as pending
  (0.2.8265). Since 0.2.8404 (GitHub #591, #611) the join's own change adds the member (`ConduitCluster.handle_join`),
  not the cloud before it, so a join is one change that a deletion waits for; recording callbacks and the sharing run
  there, without the Cloud lock. The mark is discarded in a finally. Since 0.2.8400 (GitHub #598) a conduit can be
  admitted to several clusters; competing calls for one cluster still admit one. At most one of a conduit's clusters has
  a leader: a join checks and marks that in `ConduitCloud._add_conduit_to_cluster`, an election in `_leadership_claim`,
  both under the Cloud lock. A failure before registration leaves admission available for retry.
  EVIDENCE: `src/melder/aether/aetheric_frame/conduit_cloud.py:ConduitCloud.add_conduit_to_cluster`.

### Binding signatures: parked version moves keep other spells'

- Staging, moving or disposing a parked version keeps every other spell's binding signature (0.2.8263):
  `Spellbook._destroy_spell_index` destroys an index a PARKED member just left empty - the index Bind mints for every
  `bind_inactive` (folded off by `_apply_add_to_index`), a source index an index move emptied, or the index a lone
  parked version is disposed out of (`_dispose_spell`) - and touches no other spell's signature: the Book route
  `_lookup_spells[key]` goes only when it routes the key to that index, and the frame claim is released by the
  departing member's spell_id (`release_lookup_by_spell_id`), a no-op when it holds none, as a parked version claims
  no signature. Both callers pass the departing member's spell_id. A parked member shares its key with the active
  version it was staged beside, or with an active spell of another Book of the frame, so a release by key would take
  that version's claim and route while it still serves. Restores and grafts stage through `bind_inactive` and keep the
  active version's signature with it. Locks: the route check stays under the Book lock the pop took; the release is
  the frame container's leaf call, by spell_id; no lock or lock-order edge is added. `_destroy_spell_index` ends every
  lineage - an active last version's index too, for `_cleanup_and_remove_spell`, which releases the version's claim
  there - and takes the index's creation gate with it (the spell cleanup route entry above).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._destroy_spell_index`,
  `Spellbook._apply_add_to_index`, `Spellbook._dispose_spell`, `Spellbook.bind_inactive`,
  `Spellbook._cleanup_and_remove_spell` and
  `src/melder/aether/aetheric_frame/lookup_container.py:LookupContainer.release_by_spell_id`.

### Notch and compile: compiling never undoes a notch

- Compiling never undoes a notch (0.2.8334, C15 of GitHub #209; the late bind's approach, #362): a notch to a version
  that fails its structural check stands, the version active and broken. `Spellbook._notch_spell`, inside the
  conduit's held window, reads the before-state under the Book lock - the index's active version, its selected
  spell_id, the Book lookup and the frame claim of the incoming version's key - then whether SpellSystemStates tracks
  the lineage, its direct dependencies and the outgoing version's registered topology; runs the seam (`_apply_notch`);
  and, when `validate` is True (the default), checks the incoming version (`_check_notched_version`: phases 1-4 when
  the Book is conjured, every time, fresh, while the version is active, so it is in the pool Phase 3 resolves
  against). The check runs inside the window, whose frozen creation gates keep every other meld of the sealed
  conduits waiting, so no meld runs at the same time as it (as since 0.2.8262). A version that passes, or is not
  checked, is journaled to the research record and the notch stands; a notch to the active version is a no-op that
  checks and journals nothing. With `validate=False` (`Conduit.notch_spell`'s keyword-only parameter, 0.2.8334) no
  Phases 1-4 run, at the notch or at its commit - the structural commit validator compiles nothing since 0.2.8334 -
  so the version is active unchecked, its lineage gated by the seam as after any notch, and its first meld or
  `Conduit.validate_resolution()` checks it; the call never raises for a broken version. A version that fails stays
  active, selected, claimed, routed and published, with its Phase 1-4 result kept and its lineage `invalid`, so its
  melds raise SpellbookValidationError and the Book's validation flag stays up; the borrower fan-out runs (the entry
  on a lender's notch above), the promotion is journaled, and `_notch_spell` returns a SpellbookValidationError whose
  preface is `_notch_broken_line` - the version is now active and broken, and the version to notch back to, or that
  the index had no active version before it - built while the Phase-4 result it renders from is on the version and
  chained from the check's error (`__cause__`). `Conduit.notch_spell` ends the transaction committed and then raises
  it. Since 0.2.8335 a notch that stands records, before its commit, what its check found - `spell_broken` with the
  NOTCH request id and the dependents its marking reached, or `validation_required` for a version that passed or was
  not checked (Sequence: SpellIndex Mutation Entry, step 7); an aborted window records nothing. Mapping a change
  ahead and rolling it back is the caller's: a notch back to the version it replaced, checked as
  any notch is, restores it. A remembered result is never trusted, since it goes out of date in either direction: a
  broken version notched away and notched in again is checked again and raises again; one whose cause was removed
  since its failed check (a second provider disposed) passes its next notch; and one broken since its passed check (a
  second provider bound) raises on its next notch. Any other error in the guarded section - the borrower fan-out
  failing, or the check failing to run - aborts the window (`_revert_refused_notch`): the seam runs back toward the
  outgoing version (change reason `mutation_rolled_back`), which is active, selected, claimed and routed by its key
  again, registered with SpellSystemStates and the RiskManager and published to Nexus, the incoming version parked
  with its creation context cleaned; the lineage's dependencies (`update_dependencies`) and the outgoing version's
  topology (`register_local_topology`) are registered again, since the check's Phase 3 wrote the incoming version's on
  the lineage; and the seam's reverse run moves the address claim back by its compare-and-set (every version of an
  index shares its key, 0.2.8273). On an index with no active version (one `remove_from_spell_index` minted)
  `_revert_refused_activation` parks the incoming version again, puts the selection back, unregisters a lineage
  SpellSystemStates did not track (with the RiskManager entry the seam added for it) and removes the Nexus record the
  seam published, and the key is set back. Last the incoming version's Phase 1-4 artifacts are reset. The error is
  re-raised as it is after the reversal; the conduit moves the borrowers back when the fan-out had started
  (`Conduit._undo_borrower_fan_out`) and ends the transaction as failed; a reversal that fails raises RuntimeError
  naming both versions (a Melder bug). Not restored, by design: the restored version's creation context and its
  per-conduit verdicts - it is left `gated`, as after any notch, so its next meld revalidates it (the owner's ask,
  2026-10-19) - the marks the switch left on dependents (mark only), the Crystallizer's twins (they take the switch,
  then its reversal) and the incoming version's own topology under its spell_id (nothing reads it while it is
  parked). From 0.2.8262 to 0.2.8333 a notch either stood or left the structure as it was: only a version never
  compiled - neither a Phase-4 result nor a Phase-5 root blueprint, the structural commit validator's own test then -
  was checked, so a version with a remembered result was not checked again; a version that failed took that reversal
  before the error left the window, and the error was SpellbookValidationError with the refusal line as its preface
  (`_notch_refusal_line`, "notch_spell refused: ... failed its structural check, so the notch did not happen; ..."),
  chained from the check's; the borrowers were untouched, since the fan-out ran only once the check passed; the
  transaction ended as failed; and a retry was checked, and refused, again. Locks: the check and the reversal run on
  the notch thread inside the window - the Book, the acting conduit and the conduits linked to it EXCLUSIVE, their
  creation gates frozen - and take the locks a notch commit took; no lock or lock-order edge is added. A notch that
  stands runs the same steps, its journal entry after the check and the fan-out.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._notch_spell`, `Spellbook._check_notched_version`,
  `Spellbook._notch_broken_line` (`Spellbook._notch_refusal_line` until 0.2.8333), `Spellbook._revert_refused_notch`,
  `Spellbook._revert_refused_activation`, `Spellbook._restore_binding_key`, `Spellbook._apply_notch`,
  `src/melder/aether/conduit/conduit.py:Conduit.notch_spell`,
  `src/melder/utilities/custom_exceptions/spellbook_validation_error.py:SpellbookValidationError._check_preface`,
  src/melder/aether/spellbook/spellbook.py:4552-4774 (`_notch_spell`),
  src/melder/aether/spellbook/spellbook.py:5176-5215 (`_check_notched_version`),
  src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:835-864
  (`_default_structural_validator`), src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_4.py:151-160
  (a broken spell's lineage set `invalid`),
  `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py` and
  `tests/component/melder/aether/conduit/test_conduit_component_notch_check_holds_other_melds.py`.

### Disposed version: it leaves every contract first

- A disposed version leaves every contract first (0.2.8261): every `cleanup_spell` door - `Conduit.cleanup_spell` on the
  root conduit or a lesser of its lineage, and `Spellbook.cleanup_spell`, which a conjured Book routes through its root
  conduit's - runs `Spellbook._dispose_spell` with `release_contracts`, the `_emit_spell_disposed` of the Book's ROOT
  conduit ward (a lesser's ward holds no contracts). `_dispose_spell` calls it once with the spell_id, after its
  Book-locked decision and its refusals and before anything is invalidated or disposed: for every contract whose
  owner-side Detail map holds the version - an index link's member Detail or a version grant -
  `_uncontract_member_spell` drops the Detail and has the borrower Book remove its entry, active or parked, and its
  borrowed id (`Spellbook._remove_contracted_spell`, whose active branch marks the borrower's contract consumers, rule
  2), and the contract's record is emitted again. When the index went with the version, `_emit_index_destroy(index_id,
  ())` drops its index links after the disposal, with no member id. A refused call touches no contract; a raise from the
  release (a borrower Book holding no entry under an owner-side Detail) ends the call with nothing disposed and the
  in-flight mark cleared, so a retry repeats it; an unconjured Book holds no contract and disposes directly. Locks: the
  release runs with no Book lock held and takes ward -> contract -> borrower Book, the order sever and the index
  emissions take; no lock-order edge is added. `cleanup_spell` takes no transaction; since 0.2.8431 (GitHub #627) the
  ward's lending methods run registered with the frame's running checks, the cleanup waits for those under way before it
  releases and before it disposes, and a later link or grant lends nothing of a version being cleaned. A direct
  `Spell.cleanup()` enters `cleanup_spell` (the spell cleanup route entry above), so it releases the version the same
  way. A grant of a parked version adds every member id of its index to the borrower's borrowed ids while its removal
  drops only its own (`_add_inactive_contracted_spell`).
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.cleanup_spell`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.cleanup_spell`, `Spellbook._dispose_spell`,
  `Spellbook._remove_contracted_spell`,
  `Spellbook._add_inactive_contracted_spell` and
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._emit_spell_disposed`,
  `ConduitWard._uncontract_member_spell`, `ConduitWard._emit_index_destroy`.

### Book teardown: it retires its parked versions

- A Book's teardown retires its parked versions (0.2.8260): `Spellbook._cleanup_spells`, after its loop over the
  active versions (unregister each index from SpellSystemStates, clean the Spell, clean its index), walks
  `_inactive_spells`. For each parked version it reads the version's index while the version is live and notes the
  index when no active member holds it, then retires the version locally - `_spellbook_cleanup` set, then
  `Spell.cleanup()`, the teardown the parked branch of `_dispose_spell` runs - and last it cleans every noted index,
  one `remove_from_spell_index` minted (a shared index was cleaned with its active member). Every step is best-effort
  and logged, as in the active loop. A parked version holds no lineage registration, resolution-map entry or frame
  lookup of its own, and the root's teardown has already unregistered its index from the frame (0.2.8259; an
  unconjured Book registered none), so nothing else is owed: the Book's record subtree leaves with the Book
  (`emit_spellbook_removed`) and the root's store unregisters a parked managed version's pool with the rest. After the
  teardown every version the Book owned reads cleaned and its own `cleanup()` returns. Locks: the loop runs under the
  Book lock and takes each spell's and index's lock under it, the order the active loop and conjure's ownership
  stamping already take; no new edge, no user code.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._cleanup_spells`, `Spellbook._cleanup_components`,
  `Spellbook._dispose_spell`, `src/melder/aether/spellbook/spell.py:Spell.cleanup` and
  `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.cleanup`.

### Root teardown: it cleans only what the root holds

- A root's teardown cleans only what the root holds (the owner's rule, 2026-10-18): what its stores record and what
  its managed pools keep - their idle objects and the `many` children recorded with their objects, objects still out
  included, since the pool holds those children (`_children_by_object`). An object a holder leased from a pool is the
  holder's: Melder keeps no reference to it, never disposes it at teardown, and a release of it after the teardown no
  longer reaches that root's pool (Failure Modes and Error Paths). The order: `Conduit._cleanup_normal_conduit` tears
  down the cluster facade, the Meld, the ward (the lesser lineage) and the SpellSpaces before the root's own store, so
  a consumer held by a lesser conduit or a spellspace gives its leased object back while the root's pools still take
  it; then `Creations.cleanup` detaches its maps under the store lock, unregisters every pool from
  `ReleaseManagedSpell`, cleans the pools newest first and disposes its registry newest first, raising one group;
  `ManagedSpellQuantity.cleanup` disposes each idle object, newest first, with its recorded children, then the
  children recorded for objects still out, then the orphaned records. A consumer the root's own store holds whose
  disposal method gives its leased object back therefore meets a pool already unregistered: the release raises the
  not-managed ValueError inside that method, the store collects it as that method's failure, and once everything else
  is disposed the teardown raises ExceptionGroup "Conduit torn down with disposal failures."; the leased object, which
  the root does not hold, is not disposed. Neither is a defect (the owner's review, 2026-10-19): the pool holds the
  children of its objects, so the root disposes them; resets run only when an object is given back and teardown runs
  only disposal methods; a disposal method that raises is reported. Measured on 0.2.8258 (3.14t, the GIL off and on):
  a root-held `many` handler whose `finish` releases its pooled connection makes the teardown raise and leaves the
  connection open, the same handler in a lesser conduit gives it back cleanly, and an out session's `many` cursor
  closes at teardown while the session stays open.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._cleanup_normal_conduit`, `Conduit._permanent_cleanup`,
  `src/melder/aether/conduit/creations/creations.py:Creations.cleanup`, `Creations._unregister_managed_quantities`,
  `Creations._cleanup_managed_quantities`, `Creations._dispose_disposable_registry`,
  `src/melder/aether/conduit/creations/managed_spell_quantity.py:ManagedSpellQuantity.cleanup`,
  `ManagedSpellQuantity.put_back` and
  `src/melder/aether/conduit/creations/release_managed_spell.py:ReleaseManagedSpell.release`,
  `ReleaseManagedSpell._resolve_pool`.

### Moved version: its frame knows its new index

- A version moved into an index of its own is known to its frame (0.2.8259; the owner's rule of 2026-10-18 that it
  follow bind's index creation and registration): `Spellbook._apply_remove_from_index` mints the fresh index as Bind
  creates one (`SpellIndex(initial_id=spell_id)`) and, right after its Book-locked move, registers it in the frame's
  spell registry the way a post-conjure `bind` registers the index it creates - bind's guard (the Book is conjured)
  and call (`Aether._register_single_spell_index` under the Book's root conduit). Every walk of that registry then
  finds the version, parked there or notched active: `find_index_for_spell` and `find_conduit_id_for_spell`, and
  through them the Conduit's spell_id lookups, a grant and an ownership transfer by spell_id, and MutationResearch
  residency; bind's collision guard reads the spell-id registry, which knows the version from its bind. The index
  leaves the registry when it empties (`_destroy_spell_index`, as an index bind created does) or with its root: the
  root's teardown drops the root's whole entry (`AethericFrame.unregister_conduit_spells(conduit_id)`) without reading
  the Book, so it takes no Book or spell lock, and the frame keeps no entry for a torn-down root. Residency calls a
  version active only when its index selects it and the frame's lineage registry tracks it as that index's current
  version (`SpellSystemStates.get_by_index_id(...).current_spell_id`): the minted index selects its parked member
  (activation takes a notch; the owner's ruling, 2026-10-17) and no lineage tracks that member until a notch registers
  it, so it reads parked. Locks: the registration takes the frame lock alone after the Book lock is released (bind's
  order); residency takes the lineage registry's lock, then the state's, each alone.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._apply_remove_from_index`,
  `Spellbook._unregister_conduit_spells_from_aether`, `Spellbook._destroy_spell_index`,
  `src/melder/aether/aether.py:Aether._register_single_spell_index`, `Aether._check_for_spell`,
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.find_index_for_spell`,
  `AethericFrame.unregister_conduit_spells`, `src/melder/aether/conduit/conduit.py:Conduit._cleanup_normal_conduit`,
  `src/melder/mutation_research/mutation_research.py:MutationResearch._locate_live_membership` and
  `src/melder/aether/spellbook/spell.py:Spell._spell_index_unless_cleaned`.

### The spell_id is the code; the binding is a manifest

- A spell_id is the object's code; its binding is a manifest (0.2.8257-0.2.8258; the owner's rule that any change to the
  code is a change of identity): `Bind._bind_logic` takes the spell_id from `SpellCodeDigest.spell_id(target)`, the
  SHA256 of `v5-code`, the interpreter's cache tag and the target's encoding. A class encodes as its module, qualname,
  metaclass and bases and, for itself and every class of its MRO outside the standard library, its namespace: each
  function by its code - the instruction stream with the constants it loads, argument counts, flags, name tables (so a
  renamed local counts) and exception table, never line numbers, a docstring or a comment - its defaults, annotations,
  closure values and type parameters, and every class-level value. An existing object is its class's code plus its slots
  and `__dict__` by value. Installed third-party code is named by qualified name and distribution version, never
  digested (decision B). Nothing from the bind call enters it: spellframe, binding name, existence, disposal names,
  resolvable and the managed settings are the binding manifest (`BindingManifest`, built last in `Spell.__init__`),
  whose SHA256 is `Spell.binding_hash`. Code-object digests are memoized per Bind (weakly keyed by code object) and
  cleared at the end of the conjure and of each later bind window (`Bind.forget_code_memory`, 0.2.8374); Since 0.2.8378
  (GitHub #561) a function cached with `functools.cache` or `lru_cache` counts by the function it wraps and its
  `maxsize` and `typed` (`SpellCodeDigest._cached_text`), bound itself or held by a class, a container or an object; a
  cached function that is itself a spell is recorded as a callable object, which a load reports and leaves out. Since
  0.2.8379 `partialmethod`, `singledispatchmethod`, `DynamicClassAttribute` and `enum.property` count by what they keep
  (`SpellCodeDigest._wrapper_text`, `_is_kept_wrapper`, `_registrations`); a program's own subclass of them, and the
  `enum.property` that `enum` makes for a member called `name` or `value`, are read as before. Since 0.2.8374 (GitHub
  #409, #411, #554, #555) each thing is read once (`bind/code_walk.py:CodeWalk`), one after the other, so there is no
  limit to the depth for data, enum members, descriptors, partials and type parameters; a circle is written `circle:` by
  its wiring (`CircleShape`), not `cycle:`, so two different circles get two ids; `__slotnames__` doesn't count; and at
  Python's recursion limit an id still falls back to the type and repr. classes and objects are encoded at each bind, as
  they are then; no target code runs but `repr()` of a target with no Python-visible state, of a value type's object or
  of an installed third-party object. The same code is the same spell_id in every process, hash seed and GIL mode; and
  the duplicate-id refusals are the one-object rule - an object bound again under any binding, or in another Book where
  spell_ids are unique, is refused at bind or bind_inactive (the spell-id registry entry above), whose texts name the
  rule and the remedies (share it; `cleanup_spell` and bind again to change its binding; a changed method is a new
  spell_id to stage and notch). Both creation-cache tiers key on the binding hash beside the spell_id (structural key
  format 2; the world stamp hashes `<spell_id>=<binding_hash>` per pool and borrowed spell; generation 23; since
  generation 28 with what its parameters mean), so a binding changed under one spell_id never replays a plan or row
  built for another (an installed class's package name and version come from `InstalledPackages`, 0.2.8363); the
  SpellCrystal records the binding hash (RecordVersion 4.3.0) and a restore reports each binding it rebuilt differently
  (`RestoreReport.describe()["binding_changes"]`), never a shortfall. `Bind.spell_id_inspector(spell)` takes the target
  alone and equals bind's id, so `Spellbook.inspect_spell`'s stage 3 finds any registered object by its code. Locks: the
  digest takes none; Bind calls it under its own lock, `spell_id_inspector` builds a fresh one per call, and it keeps no
  strong reference to a target. Cost: 37 to 55 us a bind on the gauntlet and on 200 generated classes; conjure and melds
  pay nothing. Parity: one release's builds and GIL modes give one spell_id (3.14.7's free-threaded build with the GIL
  off and on and its GIL build: 788 targets byte-identical); -O is an input wherever the code the digest reads holds an
  `assert` - `Nexus.__new__`, and the standard library's `typing._namedtuple_mro_entries`, which every
  `typing.NamedTuple` class holds through `__orig_bases__` - and two patch releases are UNKNOWN (see Unknowns). Open:
  S3's binding-change verb and revalidation marks are parked (STORY-2026-10-18-revalidate_on_binding_change). EVIDENCE:
  `src/melder/aether/spellbook/bind/spell_code_digest.py:SpellCodeDigest.spell_id`, `SpellCodeDigest._target_encoding`,
  `SpellCodeDigest._read_class`, `SpellCodeDigest._code_digest`,
  `src/melder/aether/spellbook/bind/binding_manifest.py:BindingManifest.build`,
  `src/melder/aether/spellbook/bind/bind.py:Bind._bind_logic`, `Bind.spell_id_inspector`,
  `src/melder/aether/spellbook/spell.py:Spell.binding_hash`,
  `src/melder/aether/spellbook/spell_compiler/structural_snapshot/structural_snapshot.py:StructuralSnapshot.world_stamp`,
  `src/melder/crystallizer/crystals/spell_crystal.py:SpellCrystal.binding_hash` and
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._record_binding_change`.

### Active version: an index keeps one while it holds parked ones

- An index keeps an active version while it holds parked ones (0.2.8256; the owner's choice of 2026-10-18):
  `cleanup_spell` - and a direct `Spell.cleanup()`, which enters it - refuses the active member of an index that also
  holds parked versions before anything is unregistered, and changes nothing; the sole member of an index is removed
  with its index. Retiring an active version while parked ones remain is the agent's order, and Melder picks no
  version: (a) notch the index to a parked version, then `cleanup_spell` the old one, now parked; (b) `cleanup_spell`
  the parked versions, then the active one alone, and its index goes; (c) `remove_from_spell_index` each parked
  version (each move mints an index of its own, the version parked in it), then the active one. The check is
  `SpellIndex.is_sole_member`, read under the index lock inside `_dispose_spell`'s Book-locked decision (Spellbook ->
  index), and `_cleanup_and_remove_spell` repeats it to guard its own step, so no lock or lock-order edge is added.
  Book teardown never meets it: `_cleanup_spells` and the parked disposal set `_spellbook_cleanup` before they clean a
  spell, so its `cleanup()` does not route to the Book. `cleanup_spell` takes no transaction and decides and removes
  in two Book-locked sections, so a version staged onto the index between them meets the check after the spell was
  invalidated, and the call raises with nothing removed.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._cleanup_and_remove_spell`,
  `Spellbook._dispose_spell`, `Spellbook.cleanup_spell`, `Spellbook._cleanup_spells`,
  `src/melder/aether/spellbook/spell.py:Spell.cleanup`, `Spell._direct_removal_route` and
  `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.is_sole_member`.

### Managed settings: not part of the spell_id

- A managed spell's settings are not part of its spell_id (0.2.8254; the spell_id is the code alone since 0.2.8257,
  the spell_id entry above): one class bound managed has one spell_id whatever its mode, limit, queue timeout, reset
  methods or retention settings. A settings-only re-stage therefore meets the collision refusal, and a rebind under
  the same spell_id (`cleanup_spell`, then `bind`) meets the pool the earlier definition left in the owner store:
  `Creations.ensure_managed_quantity` finds it under the store lock, releases that lock and calls
  `ManagedSpellQuantity._rebind_spell`, which under the pool lock re-points the Spell, its class and its disposal list
  and, when a setting differs, takes the new mode, limit, timeout and reset names, sizes the retention band as a fresh
  pool of those settings (`ManagedSpellQuantity._retention_for`: elastic from the binding's retention settings where
  set, else baseline min(20, limit) and maximum the limit; limited_quantity and queue: both the limit; the target back
  at the baseline) and wakes every waiter to re-check. Equal settings (an ownership transfer's restamp) are a pure
  re-point that keeps the band. Nothing is destroyed: the count stays the objects alive, even above a lower limit, and
  the pool settles as objects are released. No emitted plan reads a managed setting. Locks: the store lock stays a
  leaf (the rebind runs after it is released), the pool lock stays a leaf taken under the Spell lock as owner stamping
  takes it, and no user code runs under either.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind.spell_id_inspector`,
  `Bind._bind_logic`,
  `src/melder/aether/conduit/creations/managed_spell_quantity.py:ManagedSpellQuantity._rebind_spell`,
  `ManagedSpellQuantity._retention_for` and
  `src/melder/aether/conduit/creations/creations.py:Creations.ensure_managed_quantity`.

### Lookup by spell_id is exact

- Lookup by spell_id is exact (0.2.8253; the owner's rule of 2026-10-17: a spell_id - the SHA256 `bind` and
  `bind_inactive` return - and a SpellIndex - its ULID - are separate things; sharing an index follows whatever spell it
  has active, sharing a spell by spell_id is exactly that spell, and a spell_id lookup never answers with the spell its
  index has active): `Spellbook.find_spell_by_spell_id(spell_id)` returns the Spell bound under the spell_id - one read
  of `_spells_by_id` (active versions), else one of `_inactive_spells` (parked) - or None, and reads no index.
  `Conduit.get_spell_by_spell_id` returns what the owner Book's lookup returns (Aether names the owner conduit;
  `Spellbook._get_spell_by_id_via_aether`), and `Conduit.get_spell_permissions` the permissions that version was bound
  with. A caller that needs the spell an index has active takes an explicit index step: it finds the member by spell_id,
  reads its index (`Spell._spell_index_unless_cleaned`) and asks for the index's active spell - the owner Book's
  `_find_spell` in the contract dependency walk and its preflight (`ConduitWard._link_spell_dependencies`,
  `_preflight_contract_dependency_collisions`), the conduit's `get_spell_by_index_id` in
  `Conduit._resolve_transfer_spell` and `ConduitWard._transfer_spell_ownership`, the source Book's `_spells` under its
  lock in `TransferOfOwnership._resolve_spell` and `_transfer_owned_dependencies`, the member's own Book in
  `_deps_resolvable_on_target`. So a transfer, a dependency grant and their checks answer with the index's active
  version, and a parked Spell object never reaches a transfer. To reach the version an index has active from a spell_id,
  ask the index: `conduit.get_spell_by_index_id(conduit.get_spell_by_spell_id(spell_id).spell_index.id)`. The grant
  check (`ConduitWard._check_spell_id_and_spell`) resolves exactly, so a grant or ungrant by a parked spell_id proceeds
  (a grant parks the copy on the borrower), and the outbound half of a contract listing names each granted version's own
  Spell. The Rift rooms follow: a lookup by spell_id or by a source id answers that spell - a capability or codegen room
  through the owner Book's lookup (`CommandSystem._get_spell_by_record_locked` for a source id), a static room by
  melding only the records published for that spell_id (`StaticCommandSystem._meld_live_spell_from_records_locked`,
  which the index path shares) - and only a lookup by spell index id answers what the index has active. Nexus publishes
  the version an index has active, so a room refuses a parked version's spell_id or source id rather than answering
  another version. Locks: the lookup takes none - two single-key dict reads, so a disposal racing it returns the Spell
  it read, borrowed, or misses once the spell_id has left the map - by design: conjure holds the Book lock while phase-4
  workers (the ambiguity report calls the lookup) and conduit hooks run, and both may call it from other threads; an
  explicit index step reads the member's index under the member's own spell lock, releases it, then takes one Book lock
  alone, at a call site that holds no other lock, so no lock-order edge is added. Nothing persisted, cached or emitted
  reads the lookups. Since 0.2.8380 (GitHub #558) the borrowed side is exact too:
  `Spellbook._find_contracted_spell_by_id`, `ConduitWard._get_spell_in_contracts`, `_get_all_spells_in_contracts` and
  `_validate_contracts_and_define` answer the version asked for, parked ones too. Open with the owner: the contract row
  `Detail` and `Meld._current_in_pool` still resolve a spell_id through its index, and three paths file a borrowed copy
  under `spell_index.selected_spell_id`.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.find_spell_by_spell_id`,
  `Spellbook._get_spell_by_id_via_aether`, `src/melder/aether/conduit/conduit.py:Conduit.get_spell_by_spell_id`,
  `Conduit.get_spell_permissions`, `Conduit._resolve_transfer_spell`,
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._link_spell_dependencies`,
  `ConduitWard._preflight_contract_dependency_collisions`, `ConduitWard._transfer_spell_ownership`,
  `ConduitWard._check_spell_id_and_spell`, `ConduitWard._get_spells_in_contract_by_conduit`,
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._resolve_spell`,
  `TransferOfOwnership._deps_resolvable_on_target`, `TransferOfOwnership._transfer_owned_dependencies`,
  `src/melder/aether/spellbook/spell.py:Spell._spell_index_unless_cleaned`,
  `src/melder/nexus/rift/command_system/command_system.py:CommandSystem._get_spell_by_record_locked`,
  `CommandSystem.get_spell_by_spell_id` and
  `src/melder/nexus/rift/command_system/static_command_system.py:StaticCommandSystem._meld_live_spell_from_records_locked`.

### One version, one copy

- One version, one copy (0.2.8251; the owner's rule of 2026-10-16): a borrower Book holds each borrowed copy, by
  spell_id, either among its active contracted copies or among its parked ones, and
  `Spellbook._remove_contracted_spell` removes exactly the copy of the spell_id it is given - the active copy only
  when that copy's own spell_id is it, otherwise the parked copy - and raises RuntimeError "Spell version <id> not
  found for conduit ID <peer>." with nothing changed when it holds neither. It never reads the index's member set, so
  every caller gets the copy it names: an index unlink, destroy or member removal
  (`ConduitWard._uncontract_member_spell`, once per member, in the member set's order), a root's dependency fallout
  (`_remove_root_from_contracts`) and a version uncontract (`_remove_spell_from_contract`). Rule 2's mark stays on an
  active removal; the set of borrowed spell_ids keeps its per-index handling (an active removal drops every member id
  of a live index, a parked one its own id). Locks: the walk and the pops run under the Book lock, the mark and the
  RiskManager call after it.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._remove_contracted_spell` and
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._uncontract_member_spell`,
  `ConduitWard._remove_index_from_contract`, `ConduitWard._remove_root_from_contracts` and
  `ConduitWard._remove_spell_from_contract`.

### Provider change: contract consumers and dependents follow

- Contract consumers and dependents follow a provider change (0.2.8250; rule 2 of the owner's direction of 2026-10-15):
  a satisfied SpellContract is not checked on every meld, and a change of what a spell resolves marks it for
  revalidation instead. Every change of a conjured Book's ACTIVE contracted copy - added, parked, reactivated, removed,
  cleared, by `_add_contracted_spell`, `_deactivate_contracted_spell`, `_reactivate_contracted_spell`,
  `_remove_contracted_spell` (its active branch) and `_clear_contracted_spells_for_conduit` - marks the Book's consumers
  of the copy's key `gated` + `contract_unvalidated` through `Spellbook._mark_contract_dependents_dirty`, after the map
  change is published and the Book lock released; a parked copy's change, and any change before conjure, marks nothing.
  Every path that changes an active copy ends in those five: a grant and its dependency copies, an index link and its
  members, a lender's notch on its linked peers and on its index-link receivers, a member's removal, an index destroy,
  an uncontract, a remove-all, a root's dependency fallout and an ownership transfer; a sever marks each side that
  borrowed through `ConduitWard._invalidate_contract_consumers`, and there only the consumers of what left with the link
  (0.2.8358, #405). A version grant's copy is active exactly while its version is the lineage's active member: a notch
  away parks it on every linked peer, and a notch to it - back, or to a version granted while parked - makes it active
  again (`Conduit._activate_borrowed_spell`, after the deactivate fan-out and before the index emission; D3). A notch
  also marks everything downstream of the notched lineage (`SpellSystemStates.mark_dependents_for_revalidation`, D2): a
  lineage reached by a registry edge (frame-wide, so through borrowed spells too) goes `gated` +
  `impacted_by_dependency`, transitively dirty; a consumer, in any Book, of the binding key of a lineage reached gets
  the contract mark - `register_index(binding_key=...)` records one key per lineage, `Spell._key`, the normalization
  `SpellContract.canonical_key` uses; the walk goes on from each, visits each lineage once and marks no seed, and every
  contract mark walks on the same way. Mark only: nothing is built, disposed or extracted, and objects already built
  keep what they were built with. A marked lineage's next meld enters the gate (its mark raises the Book flag): the
  catch-up first refreshes every stale lineage the plan will expand (phases 1-4 with its owner Book under its window and
  lock, then its own plan reset), then the structural branch reruns the spell - Phase 4's presence check, a warning only
  since 0.2.8367 - and a `valid` result gates the verdict, so phases 5-11 rebuild once; the CreationContext is per
  spell, so one rebuild serves every conduit. A warm meld whose lineage and verdict are `valid` reads no signature and
  walks nothing: on 3.14t a borrower's contract consumer costs 2.6 us a warm meld with the GIL off and 2.7 us with it
  on; a provider change costs one more structural rerun (0.8-1.1 ms) and a notch's walk 0.2-0.5 ms more at 200
  dependents. Locks: every mark runs with the Book lock free (registry -> state, then RiskManager under the registry
  lock); callers may hold a ward lock (the index emissions), a contract lock (`_remove_root_from_contracts`) or the
  notch window, and nothing under the registry, state or RiskManager lock takes a ward, contract, conduit or Book lock,
  so no cycle closes; the catch-up holds no lock while it walks and one dependency's window and lock at a time, before
  the melded spell's own. Since 0.2.8367 a Book that contracts or loses a provider also marks what it builds on a
  borrowed consumer (#532). Melds in flight when a notch fans out wait for the notch's window (the entry on a lender's
  notch above).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._mark_contract_dependents_dirty`,
  `Spellbook._deactivate_contracted_spell`, `Spellbook._reactivate_contracted_spell`,
  `Spellbook._add_contracted_spell`, `Spellbook._remove_contracted_spell`,
  `Spellbook._clear_contracted_spells_for_conduit`, `Spellbook._apply_notch`,
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates.mark_dependents_for_revalidation`,
  `SpellSystemStates._mark_dependents_locked`, `SpellSystemStates.mark_contract_dependents_dirty`,
  `SpellSystemStates.register_index`, `src/melder/aether/conduit/meld/meld.py:Meld._ensure_lineage_resolvable`,
  `Meld._may_compile`, `Meld._refresh_stale_dependencies`, `Meld._iter_planned_dependencies`,
  `Meld._refresh_dependency_structure`, `Meld._ensure_runtime_resolution_ready` and
  `src/melder/aether/conduit/conduit.py:Conduit._activate_borrowed_spell`.

### Notch target: named and checked

- The notch names its target and checks it (0.2.8249): `Conduit.notch_spell(*, spell_index, spell=None, spell_id=None,
  change_reason=...)` takes exactly one of `spell_id` and `spell`. `_resolve_notch_target` refuses both or neither
  (ValueError) and a non-str spell_id or a str given as `spell` (TypeError); `_owned_notch_target` resolves the
  spell_id through `Spellbook._get_owned_spell` - a read of `_spells_by_id`, then of `_inactive_spells`, under the
  Book lock alone, released before it returns - and refuses a version that call does not return, a `spell` that is not
  the object it returns (a disposed, rebound or another Book's version; a cleaned Spell keeps its spell_id, so it is
  refused before its deleted `spell_index` is read), and a version whose `spell_index` is not the index passed.
  `notch_spell` runs the checks before `start_transaction`, so a refusal starts nothing (no seal, no gate freeze), and
  again first inside the held window, where the notch strategy holds the Book, the acting conduit and the conduits
  linked to it EXCLUSIVE: no bind, transfer or other index operation on the Book is admitted between that check and
  the switch, and a refusal there ends the transaction as failed (its `on_end` reopens the frozen gates) before
  `Spellbook._notch_spell` runs. The resolved Spell is rebound to `spell`, so the transaction metadata, the seam and
  the fan-out read one object; a notch to the active version is a no-op. `Conduit.cleanup_spell` is not admitted
  through a transaction, so a disposal of the target can land between the in-window check and the seam's Book lock;
  the seam checks the incoming version again and refuses it with nothing moved (the seam-check entry above). No lock
  or lock-order edge is added: `_get_owned_spell` takes the Book lock alone and the identity reads take none.
  `add_to_spell_index` and `remove_from_spell_index` take the same two forms (0.2.8249): `_resolve_spell_to_move` runs
  the shared `_check_spell_argument` - its messages name the verb - and resolves a spell_id through
  `_owned_spell_by_id` (`_get_owned_spell`), refusing one the Book does not own before the transaction; a resolved or
  given Spell then meets the seams' checks - owned, parked, and for add a target index the Book owns, for remove a
  member of the source index and not its only member - so nothing new is checked inside the window, and a seam's
  refusal there ends the transaction as failed before anything moves.
  `Conduit.cleanup_spell(*, spell=None, spell_id=None)` takes the same two forms (0.2.8332; the owner's go of
  2026-12-13, with C11 of GitHub #209): after its posture refusals it runs `_resolve_spell_to_move` with its own name
  in the messages, so a spell_id names the version this conduit's Spellbook owns, active or parked, a refused
  argument changes nothing, and a Spell object is handed on for the Book to check as before. The spell_id
  lookup takes the Book lock alone and releases it before `_dispose_spell` takes it again, so a version another call
  disposes in between is refused there as already disposed. It is the repair a failed transfer's incident names for a
  parked version left in the target Book (the failed transfer entry below).
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.notch_spell`, `Conduit._resolve_notch_target`,
  `Conduit._owned_notch_target`, `Conduit._check_spell_argument`, `Conduit._resolve_spell_to_move`,
  `Conduit._owned_spell_by_id`, `Conduit.cleanup_spell` (0.2.8332),
  `src/melder/aether/spellbook/spellbook.py:Spellbook._get_owned_spell`,
  `Spellbook._apply_notch`, `Spellbook._refuse_unparked_incoming` (0.2.8285), `Spellbook._reactivate_owned_spell`,
  `Spellbook._apply_add_to_index`, `Spellbook._apply_remove_from_index` and
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py:NotchTransactionStrategy._seal_scope_keys`.

### Parked versions: wired at conjure

- Parked versions are wired at conjure (0.2.8248): after conjure every version a Book owns carries the owner stamp -
  `Spell._add_owned_conduit` with the root's id, name and store, its dynamic flag and gate controller and the Book's
  caching posture, which configures the version's CreationContextFactory and, for a managed version, composes its pool
  in the root's store and registers it with `ReleaseManagedSpell`. `define_conduit_into_spells` stamps the active
  versions (each also has its resolution flag cleared and an existing object registered in the root's store), then,
  under the same Book lock, every version in `_inactive_spells` with the same arguments and nothing else, which is
  what a post-conjure `bind_inactive` gives a version it parks. A parked version stays off resolution until a notch
  promotes it - a meld of its id raises KeyError "No spell found with spell_id" - and a parked existing object is not
  registered as live; no disposal is lost by that, because Bind resolves disposal names only for a class binding
  profile, so an existing-object spell carries none. A stamp that raises is logged per version and the loop goes on,
  the active loop's policy. Locks: Book -> spell -> store leaf -> registry leaf, the order every stamp takes; no new
  edge. A notch stamps nothing (`_apply_notch`), so conjure must: `bind_inactive` behaves the same before and after
  conjure (owner ruling, 2026-10-16). Restore and graft stage members after conjure through `conduit.bind_inactive`.
  EVIDENCE: `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.define_conduit_into_spells`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.bind_inactive`, `Spellbook._apply_notch`,
  `src/melder/aether/spellbook/spell.py:Spell._add_owned_conduit`,
  `src/melder/aether/spellbook/bind/bind.py:Bind._bind_logic` and
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._bind_one_staged`.

### Non-resolvable definitions: no Book flag

- Non-resolvable definitions hold no Book flag (0.2.8247): `SpellState.non_resolvable` is the capability flag on the
  explanation axis, set exactly while a lineage's registered selected version was bound resolvable=False.
  `SpellSystemStates.register_index(..., *, resolvable=None)` writes it from the caller's `Spell.resolvable` - bind
  and `_apply_notch` pass it, as do the ownership transfer's flip and its rollback; the transfer's disable step passes
  none - under the registry lock and before `mark_structural_change` publishes: False sets it, True clears it, None
  keeps it only while the index still selects the version the state tracked (a new state or another selection clears
  it), and a non-bool raises TypeError before anything is registered. Validation never clears it and it changes no
  validity, verdict or other flag. In the same locked section the registry mirrors the flagged lineages into
  `non_resolvable_index_ids`, a frozenset replaced whole (never mutated) and read without a lock; `unregister_index`
  takes a lineage out, and cleanup leaves an empty set as the tombstone for lock-free readers. RiskManager's risk sets
  track every risky lineage; only the flag's computation leaves a flagged lineage out (`_validation_required_locked`
  under the manager lock since 0.2.8335; `_refresh_spellbook_flag` until 0.2.8334), with one subset test of the
  conduit's risky keys against that set (`_has_unexcluded_risk`; a `spell:` key, a removed lineage or an open window
  is never excluded), so the Book flag does not stay up for a definition that owes no verdict, and a notch back to a
  resolvable
  version counts the lineage again with the risk the sets kept. When the capability write changes the flag on a
  lineage already `gated` - a repeat notch, since until 0.2.8333 a notch ran phases 1-4 only for a member never
  compiled (since 0.2.8334 one with `validate` True checks every time and one with `validate=False` runs none, C15 of
  GitHub #209) - the gate publishes nothing, so `register_index` re-publishes the current validity
  (`SpellSystemState._republish_validity`) and every conduit holding the lineage refreshes, an index-linked borrower
  whose copy came back by reactivation included; since 0.2.8333 that reactivation also registers the copy with the
  RiskManager itself (`Spellbook._reactivate_contracted_spell`, C9 of GitHub #209), as a borrower's first copy and a
  lender's promoted version are registered. `register_conduit` seeds every visible spell and writes the flag once.
  No meld path reads the flag; the lock order stays registry -> state, the registry calls RiskManager under its lock,
  and RiskManager takes the registry lock only with its own released. Measured on 3.14t with the GIL off: a warm
  meld in a Book holding one Protocol definition costs 0.26 us (automatic) and 0.73 us (dynamic), as in a Book
  without one.
  EVIDENCE: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates.register_index`,
  `SpellSystemStates._record_selected_capability`, `SpellSystemStates._publish_non_resolvable_membership_locked`,
  `SpellSystemStates.non_resolvable_index_ids`, `SpellSystemStates.unregister_index`,
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py:SpellSystemState.update_flags`,
  `SpellSystemState._republish_validity`,
  `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:RiskManager._validation_required_locked`,
  `RiskManager._has_unexcluded_risk` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook._reactivate_contracted_spell` (0.2.8333).

### Managed pools follow an ownership transfer

- Managed pools follow an ownership transfer's owner stamps (0.2.8246): a spell version's owner stamp - root id, name
  and store, dynamic flag, gate controller and the Book's caching posture, written by `Spell._add_owned_conduit` -
  follows the transfer's lineage both ways. The flip stamps the active member and `_migrate_inactive_members` every
  parked member that carries a stamp, through `TransferOfOwnership._restamp`, which registers the stamp-back to the
  source before stamping and, for a managed version whose pool the target store did not hold, the discard of the pool
  its stamp composed (`Creations.discard_managed_quantity`: an identity-checked pop under the store lock, unregistered
  after it, never cleaned there). Rollback runs newest first, so the rows go back before the stamps; a discarded pool
  is empty because the lineage is disabled for the whole transfer. A notch never re-stamps (`_apply_notch`), so the
  stamp must follow the transfer. Conjure stamps every member, parked ones included (0.2.8248); only one whose stamp
  raised at conjure (logged) carries none and moves unstamped. Stamps run under both conduit locks and outside the
  Book locks (conduit -> spell -> store leaf -> registry leaf); rollbacks take no conduit lock.
  EVIDENCE: `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._restamp`,
  `TransferOfOwnership._stamp_owner`, `TransferOfOwnership._discard_composed_pool`,
  `TransferOfOwnership._migrate_inactive_members` and
  `src/melder/aether/conduit/creations/creations.py:Creations.discard_managed_quantity`.

### Managed leases in emitted plans

- Managed leases in emitted plans (0.2.8245): a managed site is per path - both sharedness predicates answer False for
  it, as for `many` - so each injection is its own lease. A LEASING site (no winning override key on its own
  parameters) is placed like a shared site and feeds exactly one consumer. Its value is an inline pop of the pool's
  idle deque - a plan constant when the owner is automatic, its store set and the pool present at emission, else a
  per-creation read of `spells[i]._owner_creations._managed_quantities[sid]` that raises the missing-pool
  MeldExecutionError - and only an empty pool calls its `_miss{i}`, which checks unresolved inputs, reserves a place
  (`reserve()` may serve an idle object at once), builds the children and the object inside a `try` whose handler
  gives the place back and disposes the children built (`abandon`), then records the object's disposal-bearing `many`
  children with it (`adopt`). A FRESH site (winning keys on its own parameters) is built like a `many` step and never
  pooled, counted or registered. Every lease taken for a consumer goes back to its pool when anything between the
  first lease and the consumer's construction - its guard, recheck and publication for a shared consumer - raises, and
  a shared consumer that loses its cold race returns its unused leases. Route "managed" maps onto the `many` door
  templates (so `created` is True on every lease and the activation hooks run for reused objects), solo discovery
  declines a managed model, the generalized manifest takes the route key and the singleton specializer keeps the plain
  door for any graph with a managed row. Plans are emitted at hydration; a codegen change bumps the creation-cache
  generation, by the owner's ruling (21 for this one). The warm path takes no lock.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanEmission._emit_leased_region`,
  `SitePlanEmission._emit_leasing_miss`, `SitePlanEmission._managed_pool_constant`,
  `SitePlanRuntimeHelpers.return_leases`,
  `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/strategies/generalized/compilers/generalized_manifest_no_overrides_compiler.py:rows_contain_managed_step`
  and `src/melder/aether/conduit/conduit.py:Conduit.managed_spell_meld`.

### ReleaseManagedSpell

- ReleaseManagedSpell (0.2.8244): a process singleton with the hosted roots' shape - a double-checked `__new__` under
  a class lock, a once-only `__init__(*, aether=...)` that refuses a first construction without its host, `cleanup()`
  and `_reset_singleton_for_tests()` - built last by `Aether.__init__` and cleaned by `Aether.cleanup` right after the
  frames. It keeps two copy-on-write maps, `_pools_by_class` (class object -> tuple of pools) and `_registrations`
  (`id(pool)` -> class and holding root id), republished whole under a leaf lock and read without it. Creations
  registers a pool when a store takes it (ensure, restore) and unregisters it when the store gives it up (extract,
  discard, cleanup), outside the store lock, so the registry holds exactly the pools live root stores hold.
  `release(obj)` is one dict get by `type(obj)` and `put_back` when exactly one pool matches and no filter is given;
  otherwise the cold resolver filters by `spell_id` and by `conduit`'s root, prefers the version its index selects and
  raises a ValueError naming every candidate when one pool does not remain. Releasing needs neither a conduit nor
  Aether. `ManagedSpellLease` releases once; its `with` releases on exit and never suppresses.
  EVIDENCE: `src/melder/aether/conduit/creations/release_managed_spell.py:ReleaseManagedSpell.release`,
  `ReleaseManagedSpell._resolve_pool`, `ReleaseManagedSpell.register`, `ReleaseManagedSpell.unregister`,
  `src/melder/aether/conduit/creations/managed_spell_lease.py:ManagedSpellLease` and
  `src/melder/aether/aether.py:Aether.__init__`.

### Managed spell pools

- Managed spell pools (0.2.8241-0.2.8243): `Existence.managed_spell_quantity` (the seventh member, appended, so the
  six keep their values) binds classes only and ranks 0 with `unique` in Phase 6 (it may depend on unique, managed and
  many spells; any holder may depend on it). Its bind options are normalized once in
  `Bind._normalize_managed_options`; they are settings, not identity (the managed settings entry above), and
  binding-manifest fields; the crystal records them and restore and graft replay them. Every stamped managed version
  owns one `ManagedSpellQuantity` (an `AbstractElasticPool`) in its owner root's Creations, in `_managed_quantities`
  beside `_creations`, so resolution, the live probes and purge never read a pool as an object; conduit purge returns
  0 for a managed spell and a spellspace refuses it. elastic keeps a baseline of min(20, limit) idle and at most the
  limit, with the kernel pools' stretch and decay (each tunable per binding since 0.2.8322: the elastic retention
  entry above); limited_quantity and queue are fixed at their limit, and `count` (built and alive, changed only under
  the pool lock) never exceeds it. The pool keeps no reference to an object that is out. A release runs the reset
  names outside every lock and appends; disposal runs only when the pool destroys an object (an elastic trim, a
  raising reset, teardown). `Creations.cleanup` cleans its pools before its disposable registry, and extract/restore
  carry a pool as a `managed` row.
  EVIDENCE: `src/melder/aether/conduit/creations/managed_spell_quantity.py:ManagedSpellQuantity`,
  `src/melder/aether/conduit/creations/creations.py:Creations.ensure_managed_quantity`, `Creations.cleanup`,
  `src/melder/aether/spellbook/bind/bind.py:Bind._normalize_managed_options` and
  `src/melder/aether/spellbook/spell_compiler/system/validation/scope_ordering_strategy.py:ScopeOrderingStrategy`.

### Ownership transfer: it moves by default and disposes nothing

- Ownership transfer moves by default and disposes nothing (0.2.8239-0.2.8240, owner ruling):
  `Conduit.transfer_spell_ownership` and `ConduitWard._transfer_spell_ownership` default to `move_creations=True`, so
  `TransferOfOwnership._move_creations` extracts every index member's entries from the source root's store and
  restores them into the target's - a `unique` stays one object; a holder's row carries the holder alone (0.2.8267) -
  while `move_creations=False` (`_teardown_creations`) takes the active member's entries out and keeps them only for
  the transfer's rollback; it is refused while an object of a managed spell is out (0.2.8360, #519, D74). A moved entry
  replaces nothing (0.2.8358, #458, D71): the target's `many` objects stay, and a taken place is refused before the
  transaction; lineage instances stay where they were resolved; spellspace and cluster instances are not in a conduit
  store. No step of a transfer disposes anything (one exception, a managed pool that was left behind: src_components,
  Managed Spell Pools), and it hands over stewardship, not a working setup: the spells the transferred one depends on
  stay with the source unless `include_dependencies` moves the direct ones, so once the source tears down the target
  purges what it does not want, binds what it needs and melds its own version. `TransferOfOwnership`'s own constructor
  keeps `move_creations=False`; the public verbs always pass the value.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.transfer_spell_ownership`,
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._transfer_spell_ownership`,
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership.execute`,
  `TransferOfOwnership._move_creations` and `TransferOfOwnership._teardown_creations`.

### Failed transfer: its own error and what rollback left

- A failed ownership transfer re-raises its own error and reports what its rollback could not undo (0.2.8332, C11 of
  GitHub #209; the owner's go of 2026-12-12). The rollback stays best-effort: `TransferOfOwnership.execute`'s failure
  path runs `_rollback()`, which pops and runs every registered undo step, newest first, whatever the steps before it
  raised - since 0.2.8355 the steps that give borrowers their shares back run after all others: the spell to its old
  owner, then each link from the side that had made it, then each share with its own permission and reason
  (`_describe_share`, `_give_share_back`) - then restores the preflight's cluster shares when there were any; each step
  that raises becomes one line of the list it returns, "<step>: <ErrorType>: <message>", the step named by
  `_describe_rollback_step` (a partial's function, or the callable's own qualified name). An undo helper does what it
  still can before it raises: `_rollback_inactive_members` moves each parked member back under its own SafeGuard of both
  Book locks, goes on past one that fails and then raises RuntimeError naming the members left in the target Book;
  `_rollback_creations_move` restores the source store's entries even when taking them out of the target store failed,
  then raises naming the spell_id; `_restore_cluster_shares` restores each share on its own and raises naming the
  clusters it could not; `_restore_contract_entry_with_fallback` and `_rollback_spellbook_move`'s owner-id write raise
  what they could not restore. The disable step's undo (`_restore_disabled_validity`, the owner's go of 2026-12-13)
  leaves alone a lineage state the flip's `unregister_index` cleaned and restores a live one, so a transfer that failed
  after the flip reports nothing for it. Then `_lift_disable(gated=True)` leaves the index gated and
  `_versions_left_in_target` reads, under the target Book's lock alone, which of the index's versions that Book still
  owns, each {"spell_id", "state": "parked" | "active"}; a failure of that read is one more line. When a line or a
  version came back, `_report_incomplete_rollback` adds one note to the original error - the steps that failed, the
  versions left in the target Book and, for a parked one, the repair (`_parked_repair`) - and logs the same text at
  ERROR through the source conduit's SafeLogger, which the transfer borrows and never cleans; a logger that fails adds a
  second note instead ("The ERROR line could not be logged: <ErrorType>: <message>"). `_record_incident` gives the
  `ownership_transfer_failed` incident `details["rollback_failures"]` and `details["left_in_target"]` on every failed
  transfer, empty when the rollback completed; with a version left behind its severity is critical, else error; with
  anything to report its summary ends "(rollback incomplete: <n> undo step(s) failed, <m> version(s) left in the target
  Book)"; for a parked version `details["repair"]` names `Conduit.cleanup_spell(spell_id=<its spell_id>)` through the
  target conduit. An incident manager that fails adds a note too ("The ownership_transfer_failed incident could not be
  recorded: ..."); since 0.2.8335 so does a failure to record the revalidation reminder after it, to read the incidents'
  Book and change, or to run their post-open check (until 0.2.8335 the reminder's failure was swallowed), and both
  incidents carry the Book, conduits, change id and root cause (Sequence: Transfer Spell Ownership). The error raised is
  always the original object, of its own type; a completed rollback adds no note of its own and no ERROR line. Until
  0.2.8332 every undo failure was dropped and the parked members' rollback stopped at the first that failed, so a parked
  version could stay in the target Book unreported and the target's teardown later cleaned the index the source still
  used (Failure Modes and Error Paths). Locks: the rollback takes no conduit lock; `_rollback_inactive_members` takes
  both Book locks per member, in the forward move's order; the left-behind read takes the target Book's lock alone; the
  note, the ERROR line and the incident are made with no Book or conduit lock held. No lock-order edge is added.
  EVIDENCE: `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership.execute`,
  `TransferOfOwnership._rollback`, `TransferOfOwnership._describe_rollback_step`,
  `TransferOfOwnership._rollback_inactive_members`, `TransferOfOwnership._rollback_creations_move`,
  `TransferOfOwnership._restore_cluster_shares`, `TransferOfOwnership._restore_contract_entry_with_fallback`,
  `TransferOfOwnership._restore_disabled_validity`, `TransferOfOwnership._versions_left_in_target`,
  `TransferOfOwnership._report_incomplete_rollback`, `TransferOfOwnership._record_incident`,
  `TransferOfOwnership._record_revalidation_reminder` (0.2.8335) and
  `tests/component/melder/aether/conduit/test_conduit_component_failed_transfer_rollback_reports.py`.
- An undo step toward a root that is ending or has ended does nothing, and is no failed step; a failed look-up of who is
  concerned takes the spell back before the dependencies have moved (0.2.8369, GitHub #545, #546).

### Cluster team store

- A cluster ends itself since 0.2.8367 (GitHub #494): `ConduitCluster.cleanup()` unelects, takes back what it lent
  (0.2.8370, GitHub #527), leaves the cloud's maps, then ends its state and store; a refused unelect leaves everything
  as it was; one thread ends it.
- The cluster owns its team store (0.2.8237): `ConduitCluster._team_store` is a `Creations` the cluster owns (owner
  and scope id the cluster id). `bind_elected_leader` binds every member root's `ClusterCreations` facade to it with
  the elected leader's id, which is the purge authority (`ConduitMeld._get_purge_creations`), and a root that joins
  while a leader is elected is bound the same way (`bind_member`); unelect, a leader's leave and a leader's teardown
  unbind the facades and keep the store, so the next election serves the same instances. The cluster's cleanup -
  `ConduitCloud.delete_cluster`, or the cloud's cleanup in frame teardown - disposes the store once; `delete_cluster`
  raises its disposal failures after the cluster is deleted, and frame teardown logs them. While no leader is elected
  `resolved_store()` raises.
  EVIDENCE: `src/melder/aether/conduit/conduit_cluster.py:ConduitCluster.bind_elected_leader`,
  `ConduitCluster.bind_member`, `ConduitCluster.cleanup`,
  `src/melder/aether/conduit/creations/cluster_creations.py:ClusterCreations.resolved_store`,
  `src/melder/aether/aetheric_frame/conduit_cloud.py:ConduitCloud.delete_cluster` and
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame._cleanup_data_structures`.

### Root teardown: it leaves its cluster

- A root's teardown leaves its cluster (0.2.8236): `Conduit._cleanup_normal_conduit` first calls
  `_leave_cluster_for_teardown`, which finds the root's clusters through the frame's DevOps conduit->cluster index
  (several since 0.2.8400) and, while the frame is live, runs `ConduitCluster.release_member`: unelect first when the
  root leads, then one CLUSTER_LEAVE transaction that leaves `members` and gives back by the cluster's mark over all
  links (0.2.8370), then `remove_member`; links end by the link rule (0.2.8400: severed only when nothing and nobody
  holds them). During frame teardown, when no transaction can start, or when the exit raises (logged),
  `ConduitCluster.drop_member` makes the same changes without transactions (unbind the leader's facades, remove the
  membership, unbind its own facade; the ward's cleanup severs its contracts).
  `ConduitCloud.remove_conduit_from_cluster` takes the same ordered exit, so a leaver's shared roots do not stay
  contracted to the remaining members, and `get_clusters_for_conduit` answers from the membership index through the
  cloud's `_cluster_names_by_id` map. EVIDENCE:
  `src/melder/aether/conduit/conduit.py:Conduit._leave_cluster_for_teardown`, `Conduit._cleanup_normal_conduit`,
  `src/melder/aether/conduit/conduit_cluster.py:ConduitCluster.release_member`, `ConduitCluster.drop_member`,
  `src/melder/aether/aetheric_frame/conduit_cloud.py:ConduitCloud.remove_conduit_from_cluster` and
  `ConduitCloud.get_clusters_for_conduit`.
- Since 0.2.8380 (GitHub #549) a root that ends while its cluster is being deleted waits for that deletion, at most the
  frame's claim limit (`ConduitCluster._release_ending_root`), instead of being refused.

### Changes and running melds: a thread that is inside gets in again

- A notch and a cluster's `unelect_leader` close the gates of every lineage they touch in one call
  (`close_and_drain_conduit_lineages`): it marks them all as its own, closes them, and only then waits, with one limit
  for all and a look every millisecond (0.2.8357, GitHub #473). `upgrade_to_normal` and a new Spellbook for an existing
  conduit drain only their conduit's one gate (`CreationGate.close_and_drain`, every 100 ms, no mark). A transfer,
  `add_to_spell_index` and `remove_from_spell_index` close no gate (GitHub #410 for the transfer). A thread that holds a
  ticket at one of them gets into any of them again, so a constructor that melds goes on while another thread's notch
  waits for it. Each door notes its gate in a local variable `entered_gate`, and only a thread that would have to wait
  looks for it; only the thread itself counts. A terminal close refuses it like any other.
- A change that would wait for its own meld raises RuntimeError at once, before it claims anything: `notch_spell`,
  `upgrade_to_normal`, a cluster's `unelect_leader`, and a new Spellbook for an existing conduit.
- A transaction ends as failed after any BaseException, at its start and its commit too, and the interrupt goes on
  (GitHub #483). A gate that has ended is passed over, so no other gate of the lineage stays closed (#479).
- Not covered: a constructor that binds or links while another thread's notch waits for its meld still waits the 30 s
  (GitHub #516), and so does one that lets another thread meld and waits for it (#473).
  EVIDENCE: `src/melder/utilities/synchronization/creation_gate.py:CreationGate`,
  `src/melder/utilities/synchronization/creation_gate_controller.py:CreationGateController.close_and_drain_conduit_lineages`
  and `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py`.

### Teardown closes creation gates first

- A root's teardown closes its creation gates before anything else ends, and its Book's teardown ends its indexes'
  gates (0.2.8331, C10 of GitHub #209; the owner's decisions of 2026-12-12). Right after it leaves its cluster and its
  Nexus record, `Conduit._cleanup_normal_conduit` runs `_close_gates_for_teardown`: it reads the ids of the indexes
  its own Book's versions belong to - active members' and parked versions', never a contracted copy, so a lender's
  gates stay open (`Spellbook._own_spell_index_ids`, under the Book lock) - and calls
  `CreationGateController.close_for_teardown`, which closes the gates of the root's lineage (its own and its lessers')
  and those index gates terminally (`CreationGate.close_terminally`) before it waits on any. From then on a meld that
  reaches one of them - at a lesser, or at one of the indexes through another Book that borrows it - is refused with
  RuntimeError "CreationGate is closed." and none parks (`CreationGate.admit_ticket`); a meld through the root itself
  is refused by its cleaned flag (`Conduit.meld`). The teardown then waits, under one deadline of
  `Conduit._TEARDOWN_DRAIN_SECONDS` (one second), for the melds already inside, and goes on either way, logging the
  gates still held at WARNING with their ticket counts. Later the Book's teardown (`Spellbook._cleanup_spells`)
  unregisters and cleans the gate of every index it ends - each active index after its SpellSystemStates
  unregistration, each parked-only index before its cleanup - through `_release_unwound_gate`, the release
  `_destroy_spell_index` runs at one lineage end. Until 0.2.8331 those gates stayed registered with the frame's
  controller until the frame ended, one per index of every torn-down root (measured on 0.2.8330: 3, 6, 9, 12 and 15
  after five roots of three spells each; none on 0.2.8331), and the root's own gate was cleaned at once, with melds
  possibly inside. The notch's freeze (`close_and_drain`), which parks newcomers, is a different close and is
  unchanged. Locks: the teardown holds the conduit lock, which no meld takes; it takes the Book lock under it to read
  the ids, the order the Book's teardown already takes; each gate's lock guards its own close, and the wait reads
  ticket counts without a lock. A teardown started from inside a meld of the same root waits the whole second on that
  meld's ticket, then goes on.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._close_gates_for_teardown`,
  `Conduit._cleanup_normal_conduit`, `Conduit.cleanup`, `Conduit.meld`,
  `src/melder/utilities/synchronization/creation_gate_controller.py:CreationGateController.close_for_teardown`,
  `src/melder/utilities/synchronization/creation_gate.py:CreationGate.close_terminally`, `CreationGate.admit_ticket`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._own_spell_index_ids`, `Spellbook._cleanup_spells`,
  `Spellbook._release_index_gate_for_teardown`, `Spellbook._release_unwound_gate` and
  `tests/component/melder/aether/conduit/test_conduit_component_root_teardown_gates.py`.

### Elastic pool retention

- Elastic pool retention (0.2.8234): the kernel pools keep what demand needed and let it go when demand falls. Every
  conduit's `SpellSpacePool` and every normal root's `ConduitPool` are built with `baseline_idle` 20 and `max_idle`
  256. A miss always builds (live objects are never capped) and records pressure (`_note_miss`); a return that leaves
  at most 20 idle is one append and one compare, with no clock read and no lock. Above that, `_rebalance_after_return`
  reads the clock: under pressure (a miss within the settle time, 30 minutes) the target rises to the idle count a
  return observes, up to 256, and only shells above 256 are trimmed, so a burst is kept whole even while its returns
  race and its repeat builds nothing; once settled, the target falls by 10% of its stretched value every 10 minutes,
  with the steps of a quiet period applied together at the next return, never below 20, and the oldest idle shells are
  trimmed one decay step per return and destroyed outside the pool lock. A destroy that raises propagates from that
  return and the shells detached after it go back to the pool. A pool built with `max_idle == baseline_idle` keeps the
  one-eviction return with no clock read. There is no timer thread: a pool that sees no return keeps its shells.
  EVIDENCE: `src/melder/utilities/general_base/abstract_elastic_pool.py:AbstractElasticPool._note_miss`,
  `AbstractElasticPool._rebalance_after_return`, `AbstractElasticPool._rebalance_locked`,
  `src/melder/aether/conduit/spell_space/spell_space_pool.py:SpellSpacePool.release`,
  `src/melder/aether/conduit/conduit_pool.py:ConduitPool.return_lesser_conduit` and
  `src/melder/aether/conduit/conduit.py:Conduit.__init__`.

### Direct spell cleanup

- Direct spell cleanup (0.2.8233): `Spell.cleanup()` never holds the spell lock while it waits for or holds the Book,
  frame or Nexus locks. A direct call on a live spell (its Book is not driving the cleanup) decides under the spell
  lock (`Spell._direct_removal_route`), leaves it, and runs `Spellbook.cleanup_spell` - the spell cleanup route -
  under the spell's own removal lock (`_removal_lock`, created on first use), which nothing else takes; the Book's
  call back with `_spellbook_cleanup` set runs the local teardown under the spell lock. Book teardown
  (`_cleanup_spells`, reached from root and frame teardown) and conjure, which holds the Book lock across its creation
  system (the structural hydration and `define_conduit_into_spells`), take spell locks under the Book lock, so a
  removal that held the spell lock would hang against them; two direct cleanups of one spell serialize on the removal
  lock. The removal re-checks the Book under its lock: a Book torn down while the call waited returns for a Spell the
  teardown cleaned and raises the cleaned-Book RuntimeError otherwise. A teardown that starts after its first locked
  section is not ordered against the rest of the removal (callers quiesce removals before tearing a Book down).
  Because it goes through the route, a direct call waits for running checks too (0.2.8351, GitHub #391).
  EVIDENCE: `src/melder/aether/spellbook/spell.py:Spell.cleanup`, `Spell._direct_removal_route`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.cleanup_spell`, `Spellbook._cleanup_spells` and
  `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.define_conduit_into_spells`.

### Lock residuals: contracted lookups and others

- Lock residuals (0.2.8232): `Conduit.find_contracted_spell` takes no lock and walks a one-call copy of the Book's
  contracted peer ids, which a link or sever the peer starts writes under the Book lock while holding the peer's
  conduit lock, not this one; each peer is answered by the keyed, lock-free `_find_contracted_spell_by_id`.
  `Spellbook.inspect_spell` holds its Book lock only while it walks its own spells and `Conduit.inspect_spell` takes
  no conduit lock: the registry confirmation (`Aether._check_for_spell`) is one spell-id registry lookup, and frame
  teardown takes frame -> conduit -> Book (`AethericFrame._cleanup_data_structures` -> `Conduit.permanent_cleanup` ->
  `Spellbook.cleanup`), so holding either lock there could hang; the frame-wide walk reads a one-call copy of the
  frame's conduit map. `Spellbook._dispose_spell` marks the spell id in `_disposing_spell_ids` in the Book-locked
  section that decides ownership and clears it under the Book lock when the disposal ends, so two `cleanup_spell`
  calls of one spell never both dispose it. The spell lock is never held across a disposal: Book teardown
  (`_cleanup_spells`) and frame teardown take spell locks under the Book and frame locks the disposal needs. A direct
  `Spell.cleanup()` follows the same rule (the direct spell cleanup entry above).
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.find_contracted_spell`, `Conduit.inspect_spell`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.inspect_spell`, `Spellbook._dispose_spell`,
  `Spellbook._cleanup_spells` and `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.cleanup`.

### Cross-object locks

- Cross-object locks (0.2.8231): a reader and a writer of one map take the same lock, or the reader takes a view its
  writers publish whole. The owner-side index emissions (`ConduitWard._emit_index_notch`, `_emit_index_destroy`,
  `_emit_index_member_added`, `_emit_index_member_removed`) walk the ward's contract registry under the ward lock, the
  lock link and sever write it under - at the end of a linked root too, which since 0.2.8357 ends each link under both
  wards' locks (`_sever_all_linked_conduits`, GitHub #415). Since 0.2.8416 (GitHub #623) `bind_inactive` and the index
  moves walk inside their transaction, and a notch inside its window, so an unlink can't cross them; a failed hand-over
  is raised after the transaction has ended. `Conduit.cleanup_spell` walks with no transaction, where the ward lock
  alone orders it against a link or sever. Contract detail maps are read and written under the contract lock
  (`_contract_member_spell` included); the borrower reads answer by key first, and the contract listing resolves ids
  through the Book (`_find_contracted_spell_by_id`, `find_spell_by_spell_id`), never through the Conduit lookups, whose
  conduit lock taken under the ward lock deadlocked with link and sever (conduit lock, then ward locks).
  `Conduit.cleanup_spell` emits the index destroy that `Spellbook._dispose_spell` reports from its decision under the
  Book lock; it first releases the version from every contract of the Book's root ward (`_emit_spell_disposed`, under
  the ward lock). Lock orders: ward -> contract -> Book (as sever), ward -> Book (as link), frame -> SpellIndex; nothing
  these walks run under a ward lock takes a conduit, frame or Aether lock, so frame teardown (frame -> conduit -> ward)
  closes no cycle with them, and links are same-frame only.
- Since 0.2.8369 (GitHub #545) `ConduitWard._emit_contract_record` takes its snapshot under the contract's lock and
  emits it without, and writes nothing for an ended contract; `SpellSystemStates.mark_conduit_dirty` looks a state up
  and marks it under one hold of the registry's lock, under which `drop_conduit_resolution_state` ends it.
  EVIDENCE: `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._emit_index_destroy`,
  `ConduitWard._get_spells_in_contract_by_conduit`, `src/melder/aether/conduit/conduit.py:Conduit.cleanup_spell`
  and `src/melder/aether/spellbook/spellbook.py:Spellbook._dispose_spell`.

### Spell-map walks

- Spell-map walks (0.2.8230): every writer of `Spellbook._spells`, `_lookup_spells`, `_spells_by_id` and
  `_spell_id_pool` holds the Book lock - bind publishes all four inside one `with self._lock` block (its frame lookup
  claim and its callbacks stay outside), as removal, notch, index destruction and ownership transfer do - so a walk
  that holds the Book lock never meets a resize. A walk that cannot hold it iterates a one-call snapshot (`list(...)`,
  exact under concurrent writers on 3.14t, where a comprehension or `next(iter(...))` over the live view is not): the
  book-wide phase factories and the resolution cleanup pass, which public `Conduit.validate_resolution` runs with no
  Book lock, `inspect_spell` over another Book, the contracted-spell lookup and the transfer impact walk.
  `Conduit.get_spell_permissions` and `CommandSystem.get_spell_by_spell_id` resolve through
  `Spellbook.find_spell_by_spell_id` instead of walking. `SpellIndex.has_spell` repeats its cleaned check under the
  index lock, so a racing cleanup raises the documented RuntimeError, never AttributeError; walks over indexes the
  caller neither owns nor locks (contracted maps, contract details) probe with `SpellIndex._has_spell_unless_cleaned`,
  which answers False for a cleaned index. Readers take no Book lock (conjure holds that lock while phase workers and
  hooks run).
  A snapshot holds live spells, so a walk that reads their fields is also registered as a running check of the frame
  (0.2.8351, GitHub #391): the late bind's and the notch's check, a first meld's full check and plan-only run, the
  meld gate's reruns, `validate_resolution()` (as a check of the whole Book), `inspect_spell` over other Books and
  the look-up behind `UnresolvedInputError`. A cleanup waits for them (the spell cleanup route).
- Since 0.2.8369 (GitHub #545) the transfer's two walks over the owner's contracts, and `Aether.list_root_conduit_ids`
  and `list_root_conduit_names`, take their copy with `list(...)`; `tuple(d.keys())` alone isn't one step.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.bind`, `Spellbook._find_contracted_spell_by_id`,
  `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.has_spell`, `SpellIndex._has_spell_unless_cleaned`,
  `src/melder/aether/conduit/conduit_ward/contract/details.py:Detail.has_spell`, `IndexDetail.has_spell` and
  `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.cleanup_phase_artifacts_after_resolution`.

### Scan declarations

- Scan declarations (0.2.8228): a module scan registers what the module's source declares, through the one bind
  pipeline. `scan_bind` takes every target option `Spellbook.bind` takes - `resolvable`, per-target
  `disposal_method_names` and keyword application metadata, with bind's defaults (`permissions` stays required);
  `Scan.scan_module` replays them into `Spellbook.bind`, so a scanned registration matches a direct bind of the same
  target with the same options, and Bind alone validates them (the strict bool check, the Protocol rule, the Book's
  disposal overlap and priority). A declaration is checked at decoration and immutable after it: hook and disposal
  groups must be lists or tuples of the right element type, and the 24 keys the bind chain takes natively are refused
  as metadata keys; metadata values are borrowed by identity and every bind gets a fresh dict, so a Spell's cleanup
  never empties the declaration a later scan replays. Eligibility is the object's OWN `__dict__` - an inherited,
  instance-level, metaclass or `__getattr__` answer does not count - and each object binds once per scan (by identity;
  the first name in module order), while distinct targets sharing a binding key and rescans still raise. A scan is not
  atomic against a bind that raises: a window body that raises unregisters nothing, so a failed scan keeps the targets
  it bound before the failure. After conjure, every target stays bound when the compile after the window's commit
  fails one, and the error names the broken ones (0.2.8328).
  EVIDENCE: `src/melder/aether/spellbook/bind/scan.py:scan_bind`, `ScanBindMetadata.to_bind_kwargs`,
  `Scan._own_scan_bind_metadata`, `Scan.scan_module` and `src/melder/aether/spellbook/spellbook.py:Spellbook.scan`.

### Descriptor binding names

- Descriptor binding names (0.2.8226): `SpellMap` and `SpellContract` keep `binding_name` exactly as written, as Bind
  keeps a spell's, and every match goes through the normalized address key bind registers and meld resolves by. Phase
  3 compares a SpellMap default's binding name by `normalize_binding_name` on both sides (None and "" are the default
  binding) and string spellframes by `normalize_frame_key` (class and Protocol frames stay identity matches);
  SpellContract matches through `canonical_key`. So "ScanProfile", "scanprofile" and "SCANPROFILE" select one provider
  on every surface. A non-string name raises TypeError at construction.
  EVIDENCE: `src/melder/aether/conduit/meld/contracts/spell_map.py:SpellMap.__init__`,
  `src/melder/aether/conduit/meld/contracts/spell_contract.py:SpellContract.__init__`,
  `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._resolve_spellmap_default`,
  `CompilerPhase3._spellmap_frame_matches` and
  `src/melder/aether/spellbook/spell_compiler/spell_requirements_finder/spell_parameter_requirements.py:SpellParameterRequirement._descriptor_meaning`.

### Annotation matching by kind

- Since 0.2.8384 (GitHub #408) the kinds below pick candidates by name, and a class or Protocol candidate must also have
  served that class ("Class lookup" above).

- Annotation matching by kind (0.2.8222): a spellframe is a string category or a `typing.Protocol` contract and
  nothing else: `Bind._classify_spellframe` records the kind (`SpellframeKind.none` / `category` / `contract`) and the
  Protocol on the Spell (`spellframe_kind`, `implemented_protocols`) and raises `TypeError` for a concrete class or
  any other object. Phase 3 reads the annotation's kind: a class annotation selects spells of that type bound bare (no
  spellframe, the default binding), an existing object of that class included (the class-lookup entry above); a
  Protocol annotation selects the spells recording it as their contract plus the Protocol's own descriptive definition
  (bound `resolvable=False`), with the resolvable preference choosing an implementer; a `TYPE_CHECKING` string selects
  a type or a contract by name and never a string category - its type part only a bare spell, a Protocol's own
  definition through its definition key; `list[...]` gathers the group the kind names (type / implementers / frame-key
  members). One predicate (`_matches_annotation`) serves the scan and the candidate index (`by_type`, which files only
  bare spells, `by_label`, `by_contract` and `by_definition`, beside HIDDEN_PROVIDER's `by_hidden_type`), so a
  category that shares a class's name never produces an ambiguity for that class. The crystal records
  `spellframe_kind` and the Protocol's module coordinates; restore and graft re-import the Protocol or, when they
  cannot, bind the recorded name as a category and file a `spell_crystal` shortfall.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._classify_spellframe`,
  `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._annotation_kind`,
  `CompilerPhase3._spell_keys_for`, `CompilerPhase3._matches_annotation`, `CompilerPhase3._build_candidate_index`,
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._hydrate_spellframe` and
  `src/melder/crystallizer/crystal_loader_system/graft_runner.py:GraftRunner._hydrate_spellframe`.

### Per-conduit verdicts retire with their definition

- Per-conduit verdicts retire with their definition (0.2.8219): a spell id that no registered `SpellSystemState`
  carries has no resolution verdict in any `ConduitResolutionState` of the frame, and a version id that
  `register_index` publishes starts with none. A spell_id is the object's code, so a rebind of the same class after
  `cleanup_spell` mints the same spell_id for a new Spell; without the retirement the removed definition's `valid`
  verdict would be read as current. Every retirement is reported to the RiskManager with its lineage, once per call
  and under the registry lock, also when no conduit held a verdict (0.2.8335): every conduit tracking the lineage
  returns to "waiting for a check", instead of keeping the clean key of a verdict it no longer holds until it is
  registered again. The retirement and its lock order are in src_components (Subcomponents:
  SpellSystemStates Registry, Conduit Resolution State). The surviving product of a removed definition is deliberately
  left alive in its scope (owner ruling 2026-10-03). A replacement bound the same way files under the same store key:
  for a slotted existence (`unique_per_conduit` and kin) its first meld there returns that object, and an override
  against it is refused as against any stored shared instance. A replacement bound another way - another existence,
  other disposal names - files under another store key and builds anew, and the removed definition's objects keep
  their own slot until their store ends (0.2.8274; the store-slots entry above). For `many` the replacement builds
  anew either way.
  EVIDENCE: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates.register_index`,
  `SpellSystemStates.unregister_index`, `SpellSystemStates._forget_resolution_verdicts_locked`,
  `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:RiskManager.on_resolution_verdicts_retired`
  (0.2.8335) and
  `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/conduit_resolution_state.py:ConduitResolutionState.forget_spell`.

### Root configuration guards for hosts

- Root configuration guards for hosts (0.2.8209-0.2.8212): a host that embeds Melder next to another Melder user gets
  root configuration it can trust. While any frame exists, the installed Aether configuration's
  `process_wide_unique_spell_ids` equals the regime sealed at the first frame: `Aether.configure` and
  `Aether.activate` refuse a configuration saying otherwise and install nothing, under the lock frame birth holds. An
  active Nexus keeps its policy object: `configure`, and `activate` handed another object (identity, not values),
  refuse until `deactivate()` - the rule Crystallizer and MutationResearch follow; a load that brings a Nexus or a
  MutationResearch while it is active is refused before the first stage (0.2.8359, GitHub #499), so no restore stage
  changes an active one. A dynamic conjure
  refused by the active-Crystallizer configuration discipline is refused on the PREDICTED effective mode before the
  frame posture is settled, and checked again on the settled mode in the transaction window, because another Book can
  settle the shared frame in between. The four root configurations expose `get_configuration_dictionary()`, a
  lock-guarded snapshot of the properties they hold (values by reference; it never freezes or validates). Until
  0.2.8336 the first claim failed when Nexus created the first frame (`Aether._create_frame`), which sealed nothing;
  since 0.2.8336 that path seals the first frame as `_ensure_frame` does (Failure Modes, C13 of #209).
  EVIDENCE: `src/melder/aether/aether.py:Aether._refuse_regime_change_while_frames_exist`,
  `src/melder/nexus/nexus.py:Nexus.configure`, `Nexus.activate`,
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._replay_nexus`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._effective_conjure_mode`,
  `Spellbook._refuse_recorded_conjure_after_mutable_binds` and
  `src/melder/aether/aether_configuration.py:AetherConfiguration.get_configuration_dictionary`.

### Frame lookups never create a frame

- Frame lookups never create a frame (0.2.8208). `find_frame`, `get_frame` and `list_frame_names` read the frame
  registry and nothing else: an absent frame - "default" included - is None (ValueError from `get_frame`), no plane
  claim is taken, and the Aether configuration is neither installed nor frozen. Every other frame-scoped call (the
  conduit lookups, `get_conduit_cloud`) resolves "default" through the lazy creation path, so on a world with no
  frames it creates "default", seals the spell-id regime and freezes the Aether configuration. Only `_ensure_frame`
  and `_create_frame` create frames. A lookup takes no Aether lock - one `dict.get`, or one `dict.copy()` for the
  listing - which keeps it off the Aether -> Nexus lock order that detaching a cleaned frame takes; a frame that reads
  `cleaned` but is not yet detached counts as absent; the reference is borrowed with no lease, so its owner may clean
  it at any time and a later frame may reuse the name (compare with `is`). The five accessors read state that already
  exists: the two `frozen` flags under their object's lock, `shared_spellbook_configuration` only while the posture
  shares the rich configuration (None before a Book binds one), `aether_frame` as fixed at construction and
  `Conduit.spellbook` borrowed. None adds a lock, a lock-order edge or meld-path work.
  EVIDENCE: `src/melder/aether/aether.py:Aether.find_frame`, `Aether.get_frame`, `Aether.list_frame_names`,
  `Aether._find_registered_frame`, `Aether.get_conduit_cloud`, `Aether._collapse_configuration_on_first_frame`,
  `Aether._detach_cleaned_frame` and
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.shared_spellbook_configuration`.

### Plane load claims: a load holds its claim for its whole span

- A crystallizer load holds its Aetheric Mediator claim for its whole span, and a frame birth through either of
  Aether's doors takes FRAME_CREATE unless the active load admits its thread with no plane session of its own -
  nested, since 0.2.8341, under the session its thread already holds (0.2.8340, GitHub #209; patch
  plane_load_claims_2026_12_17; the owner's decisions of 2026-12-19; nesting since 0.2.8341, GitHub #382, patch
  aetheric_mediator_nested_transactions_2026_12_19). Inside the loader lock,
  `CrystalLoaderSystem._held_plane_claim` opens the load's plane session before `acquire_load_authority` (the
  LoadGate, then the drain) and ends it after `release_load_authority`: `leave()`, then at depth 0 `commit` on
  success or `fail` with the error on any exception, so the claim is released on every path. `load_checkpoint`
  holds CHECKPOINT_LOAD (`world` EXCLUSIVE); `restore_formation_record` holds FORMATION_LOAD with its
  `target_frame_name` as metadata - `world` INTENT plus `frame:<target>` EXCLUSIVE, or `world` EXCLUSIVE when no
  target is given, so a formation restored into its recorded frame claims the whole world. Every load submits under
  the loader's one owned `Identity` (`_plane_identity`, created in `__init__`, cleaned in `cleanup`), so a nested
  load on the holding thread joins the open session, the LoadGate refuses it as before ("LoadGate is already held
  ..."), and its `leave()` returns 1, leaving the outer claim in place. Since 0.2.8341 that join first claims the
  nested load's plan into the session: a plan the outer claim covers (a checkpoint load in a checkpoint load) adds
  nothing, a grantable one stays added until the outer load ends, and one needing an upgrade - a checkpoint load's
  `world` EXCLUSIVE inside a targeted formation load's INTENT - is refused by the plane at once, before the LoadGate
  (read in the code and probed on a bare plane on 2026-12-19; no test pins it). Without an Aether host a load takes
  neither claim. On the frame side, `Aether._ensure_frame` looks the name up under the Aether lock first
  (`_existing_frame_locked`) and returns an existing frame with no claim - a lookup never waits on the plane; a birth
  opens FRAME_CREATE (`world` INTENT plus `frame:<name>` EXCLUSIVE) with the Aether lock released, and
  `_ensure_frame_locked` re-checks the name after admission. `Aether._create_frame`, Nexus's door, refuses a live
  name at once (ValueError), then takes FRAME_CREATE the same way and runs `_create_frame_locked`, which re-checks.
  Neither door opens a claim on a thread that
  `_frame_creation_is_already_admitted` covers: with the plane cleaned, or - since 0.2.8340 - on a thread
  the active load admits and that holds no plane session, a restore worker it enrolled
  (`LoadGate.admits_calling_thread()`, which reads the holder and the cohort under the gate's lock and never
  waits). At 0.2.8340 a thread with a plane session already open - the loading thread, which also holds the gate -
  was covered too and took no claim. Since 0.2.8341 the check answers False there, and the birth nests under that
  session: `_frame_creation_transaction` passes `Mediator.get_active_session()`'s request id as
  `begin(existing_request_id=...)`, the birth's plan is claimed into the load's identity at once - `world` INTENT
  covered by the load's claim, a free `frame:<name>` added and held until the load's session ends, a `frame:<name>`
  another identity holds refused at once (possible beside a targeted formation load) - and the birth's `leave()`
  never ends the load's session. Plane sessions belong to one thread, so the parallel restore driver's workers, which
  birth the recorded frames, hold none; the load's claim covers them, and a claim of their own would wait on it. So
  a frame birth that starts on any other thread while a load holds its claim waits for it - for a formation load
  with a target, only a birth of that frame - up to the plane's wait limit (30 s, the `Mediator` default Aether
  constructs it with); the load's own births never wait; and a load asking for its claim waits, up to the same
  limit, for the frame births whose claims are held. Every root FRAME_CREATE claims under Aether's one identity,
  whatever its thread, so concurrent births share their claims and the first to end releases them all: a birth still
  inserting then holds none, and a load can be admitted beside it (Failure Modes, the shared frame-birth claims
  entry; known, not fixed); a nested birth's claim is its load's. Until 0.2.8340 a load held only the LoadGate, which
  parks root transactions inside frames but not frame births; `_ensure_frame` opened FRAME_CREATE on every call not
  already inside a plane session, existing frame or not, and `_create_frame` took no claim (Failure Modes, the plane
  load claims entries).
  EVIDENCE:
  - src/melder/crystallizer/crystal_loader_system/crystal_loader_system.py:315-385
    (`CrystalLoaderSystem._held_plane_claim`), :387-462 (`load_checkpoint`), :464-561 (`restore_formation_record`),
    :148-157 and :197-202 (the owned identity's construction and cleanup)
  - src/melder/aether/aether.py:1321-1413 (`Aether._ensure_frame`)
  - src/melder/aether/aether.py:1462-1490 (`Aether._existing_frame_locked`)
  - src/melder/aether/aether.py:1492-1530 (`Aether._frame_creation_is_already_admitted`)
  - src/melder/aether/aether.py:1532-1594 (`Aether._frame_creation_transaction`: Aether's identity, built per birth,
    and the nested `begin`)
  - src/melder/aether/aether.py:1596-1713 (`Aether._create_frame` and `Aether._create_frame_locked`)
  - src/melder/utilities/synchronization/load_gate.py:485-518 (`LoadGate.admits_calling_thread`)
  - src/melder/aether/aetheric_mediator/strategies/checkpoint_load_transaction_strategy.py:95-120,
    src/melder/aether/aetheric_mediator/strategies/formation_load_transaction_strategy.py:103-139 and
    src/melder/aether/aetheric_mediator/strategies/frame_create_transaction_strategy.py:117-151 (the claim sets)
  - src/melder/aether/aetheric_mediator/mediator.py:462-641 (`Mediator.begin`: the same-thread join, the nested path
    since 0.2.8341, the bounded admission), :643-809 (`commit` and `fail` release the claims on every path),
    :847-886 (`get_active_session`, the calling thread's sessions only; `has_any_active_session` until 0.2.8341)
    and :127 (`max_wait_seconds`, 30.0, the default src/melder/aether/aether.py:255 constructs the plane with)
  - src/melder/aether/aetheric_mediator/nested_transaction_joiner.py:116-168 (`NestedTransactionJoiner.join`) and
    src/melder/aether/aetheric_mediator/claim_table.py:426-485 (`ClaimTable.try_extend`)
  - src/melder/crystallizer/crystal_loader_system/restore_engine.py:1227-1323 (`RestoreEngine._level_factory`: the
    parallel driver's frame units run on the pool's workers)
  - `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py` and
    `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`

### Nested transactions

- The Aetheric Mediator plane nests a transaction begun inside another on the same thread (0.2.8341, GitHub #382, a
  story under #209; patch aetheric_mediator_nested_transactions_2026_12_19; the owner's direction of 2026-12-19 to
  model it on the frame-level DevOps mediator, `TransactionMediator`, each responsibility in its own class).
  `Mediator.begin` joins the open session `existing_request_id` names - any identity's, on the calling thread - or
  else the caller identity's own open session on the thread, whatever its type, or else opens a root as before.
  `NestedTransactionJoiner.join` plans the joined call through its own strategy (KeyError for an unregistered type,
  before anything changes), raises the session's depth (`TransactionSession.join`, which refuses another thread and
  any status but OPEN) and claims the plan into the session's identity under the admission lock
  (`AdmissionOrchestrator.extend` -> `ClaimTable.try_extend`): all or nothing, covered scopes - held EXCLUSIVE or in
  the requested mode - skipped, free scopes added, and another holder's incompatible claim or an upgrade of the
  session's own claim refused at once with the blocking evidence, the depth put back; the depth is put back too when
  the extension itself raises (a plane torn down meanwhile), so the session can still end at depth 0. An extension
  never waits, so a session holding claims never parks asking for more. A joined call runs no strategy hook and keeps
  the session's outcome policy; its added claims stay with the session's identity until the session's end releases
  them all; and it never ends the session - its `leave()` returns the remaining depth, and only the call that brings
  it to 0 commits or fails. Until 0.2.8341 a join claimed nothing and no call could nest under another identity's
  session. `Mediator.get_active_session()` answers the calling thread's newest OPEN session of any identity, as the
  frame-level `TransactionMediator.get_active_session` answers the top of the thread's stack; it replaced
  `has_any_active_session`, which answered only whether one existed. By design, as the joiner's docstring states,
  the plane differs from the frame-level mediator in four ways: a claim belongs to the identity, not the request; a
  stronger mode on a scope the session already holds is refused, where the frame level's `extend_embargoes` skips a
  scope its request already holds, whatever the mode (and its acquisition adds a stronger record when the request is
  the key's sole holder); every join claims its plan, where at the frame level only an explicit
  `existing_request_id` join extends and a same-identity, same-type join claims nothing; and a same-identity join
  does not need the same transaction type (src_components, Component: Aetheric Mediator Plane, has the counterparts
  side by side).
  EVIDENCE:
  - src/melder/aether/aetheric_mediator/mediator.py:462-533 (`Mediator.begin`), :697-702 (`commit` refuses a depth
    above 0) and :847-886 (`get_active_session`)
  - src/melder/aether/aetheric_mediator/nested_transaction_joiner.py:21-168 (`NestedTransactionJoiner`)
  - src/melder/aether/aetheric_mediator/transaction_session.py:644-701 (`join`, `leave`)
  - src/melder/aether/aetheric_mediator/admission_orchestrator.py:227-272 (`extend`) and
    src/melder/aether/aetheric_mediator/claim_table.py:426-485 (`try_extend`)
  - src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py:408-555,
    :642-700, :1078-1102 and :1525-1569, and
    src/melder/aether/aetheric_frame/dev_ops/change_control_manager/embargo_manager/embargo_manager.py:385-487 and
    :607-680 (the frame-level counterparts)
  - `tests/unit/melder/aether/aetheric_mediator/test_claim_table_extend_unit.py` and
    `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_nested_transactions_component.py`

### Qualified spell identity

- Qualified spell identity (2026-09-28): Phase 4 checks the normalized `(frame_key, binding_key)` that
  registration and Meld use. Same-named classes at distinct frames or bindings can coexist, including
  discoverable and contracted registrations. Case/default normalization and frame-wide address ownership
  remain enforced; no global uniqueness of display names or class-identity lookup change is introduced.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/validation/strategies/duplicate_spell_name_strategy.py:DuplicateSpellNameStrategy.validate`.

### Scope exits: finish, then raise

- Scope exits finish, then raise (0.2.8203): `with conduit:` disposes - `Conduit.__enter__` returns the conduit and
  takes no lock, `__exit__` calls `cleanup()` - so a lesser returns to its root's pool and a root is torn down;
  Spellbook, Aether, AethericFrame, ConduitWard and SpellIndex keep `with` as a lock. Every scope exit (SpellSpace
  managed exit and manual cleanup, lesser pool return, permanent teardown) runs all its steps when a disposal method
  raises, then raises the collected failures as one ExceptionGroup. That is safe because Creations swaps a store empty
  before any disposal method runs, so a failed method leaves nothing behind to retry. A lesser's pool return disposes
  descendants, then SpellSpaces, then its own store - the order permanent teardown already used; a descendant still
  attached after failing, or a failed named retirement, keeps the lesser attached and out of the pool for retry. Soft
  cleanup of a pooled lesser or a released SpellSpace is a no-op, so no scope is pooled twice and two acquisitions
  never share one object. A SpellSpace carries one lease flag: pool release sets it, acquisition clears it, and a
  released space refuses meld and purge. A pooled lesser handle is not checked on `Conduit.meld`, the hottest door:
  using a scope after cleanup stays a caller contract violation there.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.__exit__`, `Conduit._prepare_for_pool`,
  `Conduit._permanent_cleanup`, `src/melder/aether/conduit/spell_space/spell_space.py:SpellSpace.__exit__`,
  `SpellSpace.cleanup`, `src/melder/aether/conduit/spell_space/spell_space_pool.py:SpellSpacePool.release`
  and `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._cleanup_children_for_pool`.

### Disposal failures

- Disposal failures (0.2.80): Creations runs every declared disposal method of every object, in declared order, even
  after one raises. Each failing method is one `RuntimeError` in the `ExceptionGroup` that cleanup, clear_all and
  purge raise, chained from the exception the method raised; a refused late publication chains its errors the same
  way. The error text never trusts the object's `__str__`, so one failing object cannot strand the rest of a scope.
  EVIDENCE: `src/melder/aether/conduit/creations/creations.py:Creations._attempt_cleanup` and
  `Creations._describe_for_disposal_error`.

### Shared context rebuild windows

- Shared context rebuild windows (2026-09-26): a dynamic spell's CreationContext and phase-11 plan are shared by every
  conduit that melds it, and a conduit-local rebuild (structural 1-4, resolution 5-11, deferred 8-11) replaces them.
  Each such rebuild runs inside a CreationContextRebuild window that freezes and drains the spell-index gate BEFORE the
  phases touch the plan or context, and publishes the rebuilt context before reopening; a dynamic meld holds one index
  ticket from before its context read until its executor returns. So no meld builds from the gap between Phase 5
  clearing the plan and Phase 11 republishing it, and none uses a context that is cleaned under it. The window is
  entered before `spell._lock` because an `Existence.unique` build holds the spell lock while its meld holds a ticket.
  The warm read and the automatic-mode doors take no window. Resets outside windows (ownership restamp, notch, teardown,
  transfer) do not drain. Since 0.2.8395 (#531) the route waits for running checks before the gate is released, and
  `validate_resolution()` judges each class through the meld's own gates. A failed context build releases its pending
  claim and records its cause, so waiting callers raise instead of hanging.
  EVIDENCE: `src/melder/aether/conduit/meld/creation_context/creation_context_rebuild.py:CreationContextRebuild`,
  `src/melder/aether/conduit/meld/meld.py:Meld._rebuild_window`, `Meld._execute_admitted` and
  `src/melder/aether/conduit/meld/creation_context/creation_context_factory.py:CreationContextFactory.get_or_build_for_spell`.

### Phase 1 decides injection

- Phase 1 decides injection (2026-09-26): only a single class-like annotation or `list[T]` is injected; a set,
  frozenset, dict or tuple parameter, and `typing.Any`, never are. A name that can't be resolved counts as a dependency,
  also when it reads "Any". A constructor's names are resolved where it is written (0.2.8381, GitHub #390;
  src_components, Requirements Extraction (Phase 1)). Phase-4 validation judges only what Phase 1 decided and never
  breaks a spell over a caller input: such parameters are REQUIRED_HOLE warnings (for containers of user classes the
  message names list-only collection injection) and the caller supplies them through meld overrides. Only a `*args` or
  `**kwargs` annotated with an injectable type is refused (VARIADIC_DI_UNSUPPORTED).
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/validation/strategies/annotation_shape_guard_strategy.py:AnnotationShapeGuardStrategy`
  and `src/melder/aether/spellbook/spell_compiler/validation/strategies/required_holes_strategy.py:RequiredHolesStrategy`.

### Annotation reflection

- Annotation reflection (2026-09-26): Melder reads user and library annotations without evaluating
  names that are unbound at runtime (a `TYPE_CHECKING`-only import; Python 3.14 evaluates annotations
  when they are read). Code that needs only parameters or defaults reads signatures in
  `annotationlib.Format.FORWARDREF`; code that renders them goes through `SignatureReflection`, which
  matches the VALUE-format text whenever every name resolves and otherwise shows the unavailable name as
  source text, never a ForwardRef owner or a memory address. The class binding profile reads class-level
  annotations the same way. Every annotation in `src/melder` evaluates once its `TYPE_CHECKING` imports are
  bound, enforced by a unit guard.
  EVIDENCE: `src/melder/utilities/helpers/signature_reflection.py:SignatureReflection`,
  `src/melder/aether/spellbook/spell_compiler/spell_examiner/strategies/binding_profile_strategy.py:BindingProfileStrategy._read_class_annotations`
  and `tests/unit/melder/test_annotation_integrity.py`.

### Creation build locks

- Creation build locks (2026-09-25): build-once exclusion is per SLOT (a store key - one binding of a spell id,
  since 0.2.8274 - whose Existence promises one object in a store). unique_per_conduit, unique_per_spell_space,
  lineage and cluster slots use the target store's slot guard; unique uses its Spell lock (its one slot is
  the owner store); many has none. Doors and plan steps hold the build lock across recheck, construction and
  publication. The store lock is a LEAF around dict work only - never held while taking another lock
  or running user code. Build locks follow the acyclic dependency graph consumer-first, so resolution
  cannot form a wait cycle. Purge takes the asking definition's build lock before the store lock; since
  0.2.8274 the slots of the spell id's other bindings detach under the store lock alone. Warm meld paths take
  no lock.
  EVIDENCE: `src/melder/aether/conduit/creations/creations.py:Creations.slot_guard`,
  `Creations.add_creation`, `Creations.purge` and
  `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/creation_runtime_door_compiler.py:_build_no_overrides_lines`.

### Named lesser scopes

- Named lesser scopes (2026-09-23): create_lesser_conduit(logger=None, *, name=None) names only the
  current use. Exact nonempty names are frame-wide unique across roots and active lessers, in both
  automatic and dynamic mode. Cloud owns a named directory separate from frame-owned normal-root
  maps; naming does not create a Book, grant root operations or change Existence-based stores.
  Promotion reserves its destination, exchanges aliases for the same ID at normal-root registration
  and preserves the original lesser on pre-attachment rollback. Borrowed discovery grants no lease.
  EVIDENCE: `src/melder/aether/aetheric_frame/conduit_cloud.py:ConduitCloud`,
  `src/melder/aether/conduit/conduit.py:Conduit._link_new_lesser_under_lock`,
  `Conduit._prepare_named_for_pool` and `Conduit.upgrade_to_normal`.

### Conduit lookups: what they cover

- Conduit lookup coverage (0.2.79): Aether's lookups name what they cover. The `*_root_*` family reads the frame's
  root maps only; `get_conduit_by_name` reads the frame Cloud's named directory, so a live named lesser resolves by
  name at any depth and returns the same object as the Cloud; `get_conduit_by_id` reads the root map, then every root
  ward's lineage, so anonymous lessers resolve by id. Scopes returned to their pool or cleaned do not resolve. Lookups
  are frame-scoped (`aetheric_frame_name: str = "default"`, a non-string raises TypeError), grant no lease and read
  snapshots (`dict.copy()` of the root map and of each ward's child map), because links and pool returns write a
  ward's child map under two different locks. Ownership stays root-only: spell-owner resolution and the transfer
  impact sweep use the root lookups.
  EVIDENCE: `src/melder/aether/aether.py:Aether.get_conduit_by_name`, `Aether.get_conduit_by_id`,
  `Aether._find_live_conduit` and
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._get_lesser_conduit`.

### Native registration capability

- Native registration capability (S2 foundation, 2026-09-19): bind/bind_inactive default to
  resolvable=True and retain the bool on each Spell version, independently of active/parked state.
  Since 0.2.8258 resolvable is a binding-manifest field and no part of the spell_id. Application
  Protocol definitions may be registered only with False; other admission and lifetime rules remain.
  Compiler consumers separate required supplied inputs from executable dependencies. Direct runtime
  resolution and reuse refuse False before validation or execution. Ordinary supplied inputs use
  existing override execution and Python constructor errors, including cached lanes; no new preflight.
  Nexus publishes capability and typed references, and Crystallizer preserves the bool on replay.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind` and
  `src/melder/aether/spellbook/spell.py:Spell.resolvable`.

### Unresolved inputs

- Unresolved inputs (2026-09-26): only Phase 3 creates an UNRESOLVED_INPUT socket, for a SINGLE_BY_ANNOTATION
  parameter of a resolvable spell that no registration a lookup reaches provides; ambiguity still fails. The socket
  adds no DAG edge, dependency id or construction step and keeps its frame key for the existing watcher; for a class
  annotation that key (its name, the default binding) is the address of every provider that can match it (0.2.8278).
  The parameter is omitted unless the call supplies it, by identity, with None counting as supplied. A later matching
  bind re-resolves it into a NORMAL edge. Since 0.2.8367 (GitHub #532) an open SpellContract is one too, a
  SPELL_CONTRACT socket without a dependency in the plan: an `override` that fills it is allowed everywhere, also on
  the class itself, and what a parent hands down with a SpellMap or SpellContract override counts as supplied (#536).
  The named error is decided before constructing the object that owns the socket (key-set plans and the solo call
  target); a stored object never demands the input, including a consumer stored before its provider's spell was cleaned
  up (owner decision). Conjure does not refuse a parameter whose class is registered nowhere. A class registered only
  under a spellframe or a binding name is no match for a class annotation, so its consumer compiles this socket too,
  carrying the class's hidden candidates (`hidden_spell_ids`, `hidden_frame_keys`), and Phase 4 refuses its spell at
  conjure, a late bind and every meld, override or not (HIDDEN_PROVIDER, its entry above); a `SpellMap(X)` socket that
  misses an X registered elsewhere is refused the same way, and such a socket is also watched under its
  `hidden_frame_keys`.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._build_local_frame_dag`
  and `src/melder/utilities/custom_exceptions/unresolved_input_error.py:UnresolvedInputError.for_unsupplied`.

### Parameter defaults suppress inferred DI

- Ordinary Python parameter defaults suppress inferred DI: the constructor retains its chosen
  value even when a matching provider is registered. Phase 1 classifies these parameters as PLAIN.
  Explicit SpellMap/SpellContract defaults retain their descriptor semantics; annotations without
  defaults retain existing DI inference.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/spell_requirements_finder/spell_requirements_finder.py:SpellRequirementsFinder._classify_parameter`.

### Aether is a process singleton

- Aether is a process singleton enforced in `__new__` under a double-checked
  class-level guard on `_instance`, so concurrent first construction on a
  free-threaded interpreter yields one object rather than a race. Construction
  failure rolls the bookkeeping back under the class lock, IDENTITY-CHECKED: the
  slot is cleared only when `Aether._instance is self`. Teardown is not:
  `cleanup()` resets `_instance` and `_initialized` in a `finally` whatever its
  children raised (BUG-149), so a failed teardown never leaves the cleaned
  instance published. A stale instance cannot unseat a live successor because
  its `cleanup()` returns at the `_cleaned` check before that reset. A program can therefore end the world with
  `Aether().cleanup()` and begin again with `Aether()`; a test also resets it that way. Each Spellbook keeps the
  Aether that was live when it was built, and the static room's viewer asks for `Aether()` on each call; only
  `CommandSystem` still holds a class-level reference, renewed by each new room (0.2.8352, GitHub #496).
  EVIDENCE:
  - src/melder/aether/aether.py:137 (`_instance` class slot)
  - src/melder/aether/aether.py:151-155 (double-checked construction)
  - src/melder/aether/aether.py:283-289 (identity-checked rollback when construction fails)
  - src/melder/aether/aether.py:329-333, 379-388 (cleanup's `_cleaned` return; the unconditional reset)

### One root Conduit per Spellbook

- A Spellbook conjures ONE root Conduit for its lifetime, tracked by the
  `_conjured` flag rather than by a lock, and read again at the Conduit
  ownership checks. The flag is deleted in `cleanup` along with the other
  slots, which is why a cleaned Spellbook cannot be re-conjured rather than
  merely refusing to be: the state that would answer the question is gone.
  EVIDENCE:
  - src/melder/aether/spellbook/spellbook.py:298 (`_conjured` initialised)
  - src/melder/aether/spellbook/spellbook.py:945 (ownership check reads it)
  - src/melder/aether/spellbook/spellbook.py:987 (deleted on cleanup)

### SpellbookConfiguration is frozen before a Conduit exists

- `SpellbookConfiguration` must be frozen before Conduit creation.
  EVIDENCE:
  `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem._prepare_spellbook_for_conjure` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook._validate_and_freeze_configuration`.

### Disposal order is set at bind

- Disposal order is established at bind: both groups contribute and book order owns shared
  names. `enforce_priority_disposal_methods=False` puts the book block last; True puts it first.
  Runtime carriers retain the established list; persisted crystals retain ordered values.
  No post-bind mutation protocol or disposal-time configuration matching is introduced.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._bind_logic`.

### Supplied objects: unique existence and the Protocol check

- Existing-object spells must use `Existence.unique` for Creations registration.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._validate_binding`.
- A supplied object declared under a Protocol must pass Bind's public-member presence/callability
  check, the parent Protocols' members included (0.2.8363), as class providers do. The check inspects the actual value,
  preserving instance-only members and rejecting non-callable shadows. Successful injection returns the supplied
  reference without construction. Annotation-only fields and signatures remain unchecked.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._bind_logic` and `Bind._structurally_implements_protocol`.

### SpellIndex identity is immutable

- SpellIndex identity (ULID) is immutable; the active selected spell it targets can change, and a superseded
  version stays a member of its index, parked in its Book. MutationResearch records the versions' history.
  EVIDENCE: `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.id`, `SpellIndex.update`,
  `SpellIndex.__hash__`, `src/melder/aether/spellbook/spellbook.py:Spellbook._record_research_world_entry` and
  `Spellbook._record_research_promotion`.

### Automatic conjure allows only Policies.default

- `dynamic=False` conjure only allows `Policies.default`.
  EVIDENCE: `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem.check_system_state`.

### Settle then inherit: the conduit takes the world's mode

- SETTLE-THEN-INHERIT: THE CONDUIT INHERITS THE WORLD'S MODE. Conjure does not
  police the `dynamic` flag against the frame posture.
  - UNSETTLED world (frame posture still the unfrozen birth default):
    `conjure(dynamic=True)` SETTLES the world dynamic through the canonical
    `bind_frame_configuration` lifecycle, where the first bind freezes.
  - SETTLED world (posture frozen/explicit): every conjure INHERITS the world's
    mode and the flag is ignored. Dynamic-only operations (link, sever,
    transfer, upgrade, clusters) then fail at their OWN gates with their own
    errors, on purpose - that is where the constraint properly lives.
  - Settlement mutates the RETAINED frame-owned posture object in place
    (`with_system_state(dynamic)`) and rebinds the SAME object. It must never
    mint a parallel posture object: when `bind_frame_configuration` is handed a
    DIFFERENT object while the existing posture is unfrozen, it copies FOURTEEN
    attempted values onto the canonical posture - system_state, ai_native,
    rift_enabled, shared_framewide_spellbook_configuration, the two caching
    settings, all seven `disable_*` flags, and
    max_transaction_wait_time_in_seconds - and then calls
    `cleanup()` on the object it was handed. A fresh posture's default-`False`
    disable flags would therefore bulldoze every flag staged before conjure,
    and the donor object would be destroyed. Binding the SAME object skips that
    copy block entirely and goes straight to `freeze(..., origin_frame_name)`.
  - The gate is `SpellbookCreationSystem.check_system_state(spellbook, policy,
    dynamic)` - a STATIC method on the creation system, not on `Spellbook`. It
    still refuses when the frame posture is missing (RuntimeError naming policy
    and dynamic), and it still enforces that a NON-dynamic effective mode
    admits only `Policies.default`. Only the flag-vs-posture mismatch throw is
    gone, because the `dynamic` argument reaching it is now the EFFECTIVE mode
    resolved from the posture, which makes a mismatch structurally impossible.
  EVIDENCE:
  - src/melder/aether/spellbook/spellbook.py:10499-10542
    (`Spellbook._settle_or_inherit_conjure_mode`; in-place settle :10529-10541,
    effective-mode return :10542; remeasured 2026-12-16 at 0.2.8336)
  - src/melder/aether/spellbook/spellbook.py:10761
    (`conjure` resolves the effective mode as it enters the transaction window,
    passing `dynamic=self._settle_or_inherit_conjure_mode(dynamic)`)
  - src/melder/aether/aetheric_frame/aetheric_frame.py:829-890
    (`bind_frame_configuration` unfrozen branch: the fourteen-value copy plus
    `frame_configuration.cleanup()` on the donor, then freeze with
    `origin_frame_name`)
  - src/melder/aether/spellbook/spellbook_creation_system.py:1300-1347
    (`SpellbookCreationSystem.check_system_state`: missing-posture refusal and
    the non-dynamic default-policy-only rule)

### SpellSpace: it melds and purges only while leased

- A SpellSpace melds and purges only while leased: a space released to its pool refuses both with
  SpellSpaceScopeError, and a destroyed one raises the cleaned RuntimeError. There is no active-scope
  check - a leased space melds whether or not it is the top of its thread's stack.
  EVIDENCE: `src/melder/aether/conduit/spell_space/spell_space.py:SpellSpace.meld` and
  `SpellSpace._refuse_released`.

### Dynamic posture gates four operations

- FOUR OPERATIONS ARE GATED ON DYNAMIC POSTURE AS A SET, not individually:
  linking, severing, ownership transfer, and lesser-to-normal upgrade. They
  share one rationale - an `automatic` world promises ONE SELF-CONTAINED GRAPH
  FIXED AT CONJURE, and each of these four rewires the graph after that point.
  Reading them as four unrelated rules invites "fixing" one in isolation, which
  breaks the promise the posture makes.
  THE FRAME IS THE ENFORCEMENT POINT, NOT THE SPELLBOOK. This is the ordering
  consequence that explains the boot sequence: frames are created BEFORE books
  precisely because the frame owns the dynamic gate that conjure's
  `check_system_state` reads. It is also why a restore must posture a frame
  before rebuilding its books, and why the crystallizer warns when a book's
  frame twin is missing from a bundle - without the frame there is nothing to
  ask.
  EVIDENCE:
  - src/melder/aether/spellbook/configuration/system_state.py:SystemState
  - src/melder/aether/spellbook/spellbook_creation_system.py:1300-1347

### Method and lambda spells are unique

- Method/lambda spells must use `Existence.unique`, because a method or lambda
  has no stable identity to share: two resolutions of a non-unique existence
  would have to return the same object, and there is no object to return until
  it is bound to an instance.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._validate_binding`.

### Rift target attachment: what it requires

- Bare Rift creation does not require an initial target frame.
  EVIDENCE: `src/melder/nexus/nexus.py:Nexus.create_rift`.
- Rift target attachment requires descriptor truth before the frame is accepted
  into the Rift frame contract.
  EVIDENCE: `src/melder/nexus/rift/rift.py:Rift._create_frame_link` and
  `src/melder/nexus/nexus.py:Nexus._get_required_frame_descriptor`.
- Static target attachment requires target-frame configuration with
  `rift_enabled=True`.
  EVIDENCE: `src/melder/nexus/nexus.py:Nexus._validate_target_frame_runtime_requirements`.
- Codegen target attachment additionally requires `ai_native_enabled=True` and `system_state=dynamic`, and a
  frame that declares `ai_native_enabled=True` must be dynamic for every room type (`RiftSpaceType` has no
  `dynamic` member).
  EVIDENCE: `src/melder/nexus/nexus.py:Nexus._validate_target_frame_runtime_requirements` and
  `src/melder/nexus/configuration/rift_space_type.py:RiftSpaceType`.

### Rift rooms: the capability posture and the event system

- `RiftSpaceType.capability` is a real broad-manual room posture.
  EVIDENCE: `src/melder/nexus/configuration/rift_space_type.py:RiftSpaceType` and
  `src/melder/nexus/rift/rift_space/capability_rift_space.py:CapabilityRiftSpace`.
- `RiftSpace.event_system` is the room-local `RiftEvent` publication surface,
  not the same thing as a Rift-level event orchestrator.
  EVIDENCE: `src/melder/nexus/rift/rift_space/rift_space.py:RiftSpace.event_system` and
  `src/melder/nexus/rift/rift_space/event_system/rift_event_system.py:RiftEventSystem`.

### Rift teardown: it waits for the threads inside its doors

- `Nexus.remove_rift` and `Nexus.cleanup` tear a Rift down only after the threads inside its agent doors have left
  (0.2.8301, GitHub #274, step 3). The doors are every public `Workstation` method, every viewer read (one place,
  `FrameViewer._entered_view_action`, covers every viewer method and the helpers it builds; the static room's own
  `clone` and `list_spell_source_ids_for_frame` too since 0.2.8355, GitHub #420), every room command,
  the room's hook registration methods and seven Rift methods (`get_frame_link_contract`, `create_frame_link`,
  `get_frame_viewer`, `get_nexus_frame`, `create_nexus_frame`, `list_accessible_nexus_frame_names`,
  `list_accessible_non_nexus_frame_names`). Each holds the calling thread's ticket on the Rift's `RiftGate` while it
  runs: a command from before its action-hook scope until after its memory record and post-hooks, `call_target`
  and `cleanup_target` across the agent code. The gate keeps ONE ticket per thread inside - a thread-local depth
  counts its nested calls - so a thread already inside passes again even while an ACL refresh has disabled the
  gate or a removal has closed it, and a drain never waits for the draining thread's own ticket. A removal closes
  the gate and waits before its registry phase; `Nexus.cleanup` closes every gate first and waits under one shared
  deadline; both wait without the Nexus lock, bounded by `projection_refresh_gate_timeout_seconds`. A removal that
  runs out of time removes nothing (the gate stays closed; retry), a cleanup that runs out logs a WARNING and cleans
  up anyway, and since 0.2.8367 a direct `Rift.cleanup` drains as a removal does (GitHub #495). Untagged on purpose,
  because Nexus calls them while it refreshes, registers or removes the Rift with the gate disabled or closed:
  `list_assigned_frame_names`, `get_selected_contract_names`, `refresh_runtime_projections`, `mark_registered` /
  `mark_active` / `mark_inactive`, `on_nexus_frame_disposed` and the properties; internal paths use the untagged
  `_get_frame_link_contract` and `_create_frame_link`.
  EVIDENCE:
  - `src/melder/nexus/rift/rift_gate/rift_gate.py:9-65` (`RiftGateDrainTimeoutError`, `_RiftGateHolder`),
    `:317-469` (`admit_ticket`, `register_ticket`, `unregister_ticket`), `:507-633` (`close_terminally`,
    `wait_until_free`, `close_and_wait_until_free`)
  - `src/melder/nexus/rift/rift.py:79-126` (the class Threading), `:1453-1479` (`_entered_door`)
  - `src/melder/nexus/nexus.py:319-487` (`cleanup`, `_drain_rift_gates_before_cleanup`), `:1372-1591`
    (`remove_rift`, `_drain_rift_gate_for_removal`)
  - `src/melder/nexus/rift/command_system/command_system.py:1653-1787` (`_entered_command_action`,
    `_begin_command_action`, `_finish_command_action`)
  - `src/melder/nexus/rift/frame_viewer/frame_viewer.py:6671-6718` (`_entered_view_action`)
  - `src/melder/nexus/rift/rift_space/workstation.py:763-793` (`_entered_door`)
  - `src/melder/nexus/rift/rift_space/rift_space.py:774-888` (`_entered_door`, `_entered_action_hook_scope`)

### Rift rooms: agents share them and teardown does not freeze them

- Agents share a Rift's room, and its teardown does not freeze against them (0.2.8288-0.2.8291, #271 and #274).
  Agent code runs outside Melder's locks: `Workstation.call_target` resolves its target through `get_target` under
  the workstation lock and calls it holding none, binding a requested result through `_bind`, which raises the
  cleaned RuntimeError when a teardown cleaned the workstation meanwhile; `cleanup_target` takes the selected name,
  store and target under the lock, runs the cleanup methods without it, returns when the workstation was cleaned
  meanwhile, and clears the selection only while it still names the binding it cleaned; the three target commands
  (`get_target_attribute`, `get_target_method`, `execute_target_method`) keep the room's action-hook scope and their
  `RiftGate` ticket but take no command lock; `CodegenCommandSystem.execute_codegen` reads the attached engine
  under the command lock and runs the request after releasing it; and `devops_validate_pending` resolves its
  conduit under the command lock and runs the owed checks after releasing it (0.2.8338, GitHub #380). One
  workstation serves its room's agents, who coordinate the shared target and names themselves; whether a target's
  methods are safe from several threads is the target's business (the owner, 2026-11-08). A teardown marks, then
  cleans unlocked: `RiftSpace.cleanup` sets
  `_cleaned` under the room lock and cleans its children after releasing it; `Rift.cleanup` is `_mark_cleaned` (the
  Rift lock, once; the caller that marks owns the teardown) followed by `_clean_owned_state` with no Rift lock held:
  the room, the configuration snapshot, the gate, the metadata, the projection sets and the frame-link contracts,
  the logger last, every field deleted but `_lock`; and `Nexus.remove_rift` marks the Rift inside its registry
  phase (the Nexus lock, then the Rift lock, the order `Nexus.cleanup` takes) through
  `Rift._mark_cleaned_for_removal`, decrements exactly the frames attached at the mark, disposes the orphaned
  Nexus-managed frames after the Nexus lock, then runs `_clean_owned_state`. Attach and refresh race a removal
  safely: `Rift.create_frame_link` reserves its frame in Nexus's target-frame budget without the Rift lock, which
  Nexus forbids holding across the reservation, then publishes its `FrameLinkContract` under the Rift lock with a
  re-check, and an attach that finds the frame published, or the Rift cleaned, publishes nothing and gives its
  reservation back through `Nexus._release_target_frame` (the losing attach of a live Rift returns as a repeat
  attach does); `Rift._apply_projection_sets` checks `_cleaned` under its lock and, on a cleaned Rift, cleans the
  incoming sets before it raises. The Rift keeps `_lock` after cleanup for these checks, the documented exception
  to `Cleanable`'s lock rule; `FrameLinkContract` keeps its lock as a tombstone too, so a second concurrent
  `cleanup()` returns and its four locked reads raise the cleaned RuntimeError, while `FrameLink.cleanup()` deletes
  its lock last.
  EVIDENCE:
  - `src/melder/nexus/rift/rift_space/workstation.py:Workstation.call_target`, `Workstation.cleanup_target`,
    `Workstation._bind`
  - `src/melder/nexus/rift/command_system/command_system.py:CommandSystem.get_target_attribute`,
    `CommandSystem.execute_target_method`
  - `src/melder/nexus/rift/command_system/codegen_command_system.py:CodegenCommandSystem.execute_codegen` and
    `src/melder/nexus/rift/command_system/command_system.py:CommandSystem.devops_validate_pending`
  - `src/melder/nexus/rift/rift_space/rift_space.py:RiftSpace.cleanup`
  - `src/melder/nexus/rift/rift.py:Rift.cleanup`, `Rift._mark_cleaned_for_removal`, `Rift._clean_owned_state`,
    `Rift.create_frame_link`, `Rift._apply_projection_sets`
  - `src/melder/nexus/nexus.py:Nexus.remove_rift`, `Nexus._release_target_frame`
  - `src/melder/nexus/rift/frame_link/frame_link_contract.py:FrameLinkContract.cleanup`
  - `src/melder/nexus/rift/frame_link/frame_link.py:FrameLink.cleanup`
  - `tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py`,
    `tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py` and
    `tests/unit/melder/aether/test_frame_link_contract_profiles.py`

### Where component mechanics live

- Component mechanics live in their src_components entries, not here: the creation-cache envelope (generations 9, 12,
  15 and 19 - release admission, complete bundles, the structural snapshot, the executor world stamp) in Component:
  Spellbook Core (Binding and Conjure); site-plan emission (the key-set plan runtime, door-held roots, lazy
  `instance_results`, owner-store constants, deterministic codegen signatures, compiler pool reads, Phase-5
  publication, OVERRIDE_REQUIRED sockets, the selector watcher) in Component: SpellCompiler and Validation Pipeline;
  `many` registration, slot guards and purge in Component: Creations and SpellSpace and Component: Meld Resolution
  Runtime, which also carries the injected-dependency flag and pooled Meld hooks; hook baselines, pool return,
  bind-hook stages and graduation in Component: Conduit Runtime (Normal and Lesser) and Component: Spellbook Core
  (Binding and Conjure); custody keys, per-frame record replay, named-scope recording and the native-capability record
  in Component: Crystallizer Root, Persistence Record, And Module-World Surfaces; the named-record lifecycle and
  published capability links in Component: Nexus Descriptor And ACL Managers; the document-view key map in Component:
  Packaged Hardcopy Documents And Public Helper Exports.

## Failure Modes and Error Paths
- A late bind whose Phases 1-4 fail stays bound and broken (0.2.8328, #362): `bind`, `bind_inactive`, `ensure_bound`,
  `scan` and the exit of a bind block raise SpellbookValidationError whose first line is "'<Name>' (spell_id <id>) is
  bound but broken: its structural check failed after its bind committed and nothing was undone, so its melds raise
  this error. Fix the cause the report below names, or dispose it with cleanup_spell and bind it again." - for
  several, "'<A>' (spell_id <a>), '<B>' (spell_id <b>) are bound but broken: their structural checks failed ..." -
  then the report. The spell stays registered and broken: its melds raise the report, a retry of the same object
  raises SpellIdCollisionError and `ensure_bound` answers it found, and every other spell of the window stays bound.
  Remedy: fix the cause the report names (the spell's next meld checks it again), or `cleanup_spell` it and bind the
  corrected class. Since 0.2.8335 an untyped `end_transaction()` of the window raises it too, and in a dynamic frame
  the spell's `spell_broken` incident is open, its change id the window's request id (a room's
  `devops_list_incidents`; `Conduit.list_incidents()` until 0.2.8338).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._compile_committed_late_binds` and
  `tests/component/melder/spellbook/test_spellbook_component_failed_late_bind_stays_bound.py`.
- A failed check of the meld gate names its incident (0.2.8335, GitHub #372): in a dynamic frame the meld's
  SpellbookValidationError gains a first line before the report - "'<Name>' (spell_id <id>) failed its structural
  check at this meld; incident inc-<n> is open for it on Spellbook <id> (devops_list_incidents in a Nexus capability
  or codegen room)." (it ended "(Conduit.list_incidents())." until 0.2.8338); for a dependency the catch-up
  refreshed, "Cannot meld '<Consumer>': its dependency '<Name>' (spell_id <id>) failed its structural check; incident
  ..."; for a full check that failed at resolution, "'<Name>' (spell_id <id>) failed its full check at this meld;
  incident ...". The incident's summary names the way out: fix the cause and meld again, and after a fix that does
  not re-gate the spell (such as disposing one of two competing providers) run `validate_resolution()`. Exception
  types are unchanged, and an automatic frame's errors carry no such line.
  EVIDENCE: src/melder/aether/conduit/meld/meld.py:2891-2937 (`_broken_spell_texts`) and
  src/melder/aether/conduit/meld/meld.py:2565-2655 (`_report_broken_spell`).
- An incident that cannot be recorded never replaces the producer's own error (0.2.8335, GitHub #372): the late bind,
  the notch, the meld gate and `validate_resolution()` add the note "The incident for '<Name>' (spell_id <id>) could
  not be recorded: <ErrorType>: <message>" to the error they raise, and raise it as before; a late bind or notch that
  raises nothing logs that line at ERROR, with its traceback, through the Book's logger. The ownership transfer keeps
  its own notes ("The ownership_transfer_failed incident could not be recorded: ...", and since 0.2.8335 the same for
  the reminder and the post-open check). A lineage-settled listener that raises is logged by the RiskManager at ERROR -
  "Lineage-settled listener <listener> failed for lineage <id> in Book <id> (<outcome>); the Book's validation flag is
  unaffected." - and the next listener runs.
  EVIDENCE: src/melder/aether/spellbook/spellbook.py:7645-7681 (`_report_incident_failure`),
  src/melder/aether/conduit/meld/meld.py:2629-2645, src/melder/aether/conduit/conduit.py:8380-8384 and
  src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:1393-1424 (`_announce`).
- Verdict-recording and seeding errors propagate (0.2.8335, GitHub #372): an error a verdict publisher's RiskManager
  callback raises, or a cleaned registry or conduit state that Phase 6's recorder meets, now raises out of the check
  that published it - conjure, `validate_resolution()`, the meld's target pass, the owed checks of
  `devops_validate_pending` (`validate_pending()` until 0.2.8338) - where until
  0.2.8334 it was swallowed and the verdict silently lost; a bulk publish stops at the entry that raised. A seeding
  error in `RiskManager.register_conduit` removes the new bucket, writes the Book's flag True and propagates, out of
  conjure too since 0.2.8344 (GitHub #209): until then the Spellbook's registration wrapper logged it at ERROR
  ("RiskManager registration failed: ...") and conjure returned a Book whose every meld took the gate. Every
  RiskManager call the Book makes - its conduit's and its spells' registrations and removals - reaches the frame's
  RiskManager through `_get_required_devops_manager` and lets its errors through, except the Book's cleanup, which
  takes it from the frame the Book holds (0.2.8352, GitHub #496); `_get_risk_manager`, which
  returned None on any lookup error, is gone. Orderly teardown publishes nothing after the
  managers are cleaned, so these raise on a bug or a race with teardown; whether any path publishes a verdict for an
  old spell id of a removed lineage, which would now raise AttributeError, is UNKNOWN (Unknowns).
  EVIDENCE: src/melder/aether/spellbook/spell_compiler/system/spell_system_validation_system.py:235-322,
  src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:438-449 and
  src/melder/aether/spellbook/spellbook.py:9642-9762 (the four RiskManager helpers).
- A change record that cannot be written propagates (0.2.8335, GitHub #372): from the TransactionMediator after the
  strategy's `on_end` ran, chained over an error already in flight, the transaction's own outcome standing; from
  `cleanup_spell` after the disposal, as RuntimeError when the frame's ChangeControlManager was cleaned.
  EVIDENCE:
  src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py:1216-1266
  and src/melder/aether/conduit/conduit.py:7293-7356.
- `devops_validate_pending` raises once for the batch (0.2.8335 as `Conduit.validate_pending()`, GitHub #372; a codegen
  room command at 0.2.8338 and a capability and codegen room command since 0.2.8339, GitHub #380): after checking every
  pending spell it raises SpellbookValidationError naming each that failed, its first line "devops_validate_pending: <n>
  of <m> pending spells failed their full check; each failure's own error is a note below, and devops_list_incidents
  shows what melder recorded for it.", each failure's message one note (until 0.2.8338 the line began
  "validate_pending:" and named `Conduit.list_incidents()`). Another error - MeldExecutionError for another thread's
  late bind or a dirty root, RuntimeError for a cleaned object or a closed creation gate - propagates at once and leaves
  the spells after it pending. The argument refusals come from the room's `RiftDevOpsSystem`, before the conduit is
  touched, in the command's words: `spell_ids` that is a str or not a sequence raises TypeError
  "devops_validate_pending(spell_ids=...) takes None or a sequence of spell ids (a list or tuple of str); got <type>.",
  one holding a non-str TypeError "... takes spell ids as str; got <type> (<value>).", and an empty id ValueError "...
  got an empty spell id; pass the spell_id bind, bind_inactive or notch_spell named.";
  `devops_list_incidents(status=...)` refuses a str other than the four values (ValueError naming them and the value)
  and another type (TypeError naming it). Until 0.2.8338 the same refusals came from the Conduit methods, worded
  `validate_pending(spell_ids=...)` and `list_incidents(status=...)`.
  EVIDENCE: src/melder/aether/conduit/conduit.py:8497-8535 (the batch and its error) and
  src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:260-334 (`_incident_status_of`,
  `_check_pending_spell_ids`).
- A DevOps command its room does not serve, or a conduit outside the room's reach, is refused before the DevOps system
  or the conduit is asked (0.2.8338, GitHub #380): either command called directly on the static room's command system
  raises RuntimeError "This room has no DevOps system: DevOps commands are served by capability and codegen rooms.";
  `run_command` answers a DevOps command the room does not list - either in a static room, and at 0.2.8338
  `devops_validate_pending` in a capability room, which lists it since 0.2.8339 - with its refusal payload (`accepted`
  False, `reason` `command_not_supported`); a conduit id the frame's command ACL does not enable raises ValueError
  "Command access to conduit '<id>' is disabled in frame '<frame>'.", a frame closed to commands ValueError "Command
  access is disabled for frame '<frame>'.", and an id not live in the frame ValueError "Conduit id '<id>' was not found
  in frame '<frame>'."; a cleaned DevOps system raises RuntimeError "RiftDevOpsSystem has already been cleaned. ".
  EVIDENCE: src/melder/nexus/rift/command_system/command_system.py:305-380 (`_require_devops_system`,
  `_get_conduit_by_id_locked`), src/melder/nexus/rift/command_system/command_system.py:1934-1986 (the frame and
  conduit ACL checks) and `tests/unit/melder/aether/test_command_system_devops_commands.py`.
- A Book that binds an object another Book of its uniqueness scope already holds - in the same frame, or in any frame
  under process-wide unique spell ids - is refused at that bind, conjured or not (0.2.8327): `bind` and
  `bind_inactive` raise `SpellIdCollisionError` (a RuntimeError carrying `spell_id`) "Spell ID collision detected:
  this object is already registered as spell_id <id>. ...", and nothing is registered. `ensure_bound` answers such an
  object as found, `registered_spell_id` and `check_if_bound` see it from the first Book's bind, and a Book keeps its
  spell_ids claimed until `cleanup_spell` or its own teardown releases them. Remedy: share the object (one Book binds
  it; others reach it through links and contracts), clean the first Book up, or bind a distinct class in each Book.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._claim_spell_id_or_refuse` and
  `tests/component/melder/spellbook/test_spellbook_component_spell_id_registry.py`.
- An extension of a transaction's scope into a key another request holds is refused (0.2.8327):
  `ChangeControlEmbargoManager.extend_embargoes` raises RuntimeError "extend_embargoes refused: scope key '<key>' is
  held by request(s) <ids>, and request <id> cannot claim it exclusively beside them, so nothing was recorded. ..."
  and records none of the new keys; the window that widened its scope fails. A bind window meets it only when a
  `cleanup_spell`, which takes no transaction (#273), frees an address while another window holds its key.
  EVIDENCE:
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/embargo_manager/embargo_manager.py:ChangeControlEmbargoManager.extend_embargoes`.
- Fixed at 0.2.8336 (C13 of #209; the owner's go of 2026-12-16): a first frame that Nexus created was not sealed, so
  a spell-id regime installed before it was reported but not applied. `Aether._create_frame` - the strict path
  `NexusFrameManager._create_configuration` takes for `NexusFrameManager.create`, `create_dynamic_frame` and
  `create_frame_for_rift` - inserted the frame without `_collapse_configuration_on_first_frame`, which only
  `_ensure_frame_locked` ran, and the Spellbook that conjures the frame's root then found a frame and skipped the
  seal too, so `_process_wide_unique_spell_ids` kept its constructor default, True. Measured on 0.2.8327 and again on
  0.2.8335 with `process_wide_unique_spell_ids=False` installed through `Aether.configure` before Nexus created the
  first frame: `Aether.process_wide_unique_spell_ids` answered True; the installed configuration still said False and
  was not frozen; every frame borrowed the Aether's spell-id registry, so one class bound in two frames was refused at
  the second bind with `SpellIdCollisionError`; and `configure` with per-frame ids was then refused as a change of the
  sealed regime. With nothing installed no configuration was installed or frozen. Since 0.2.8336 `_create_frame` runs
  the seal in its lock hold, after its existing-name check and before the insert, so the first frame seals whichever
  creator inserts it and later frames seal nothing. Until 0.2.8340 `_create_frame` took no FRAME_CREATE plane claim,
  which `_ensure_frame` took, and whether that mattered during a checkpoint load was UNKNOWN until it was probed on
  0.2.8339 - it did (the next entry); since 0.2.8340 its birth takes one, and its check, seal and insert run in
  `_create_frame_locked` (the plane load claims entries below).
  EVIDENCE: src/melder/aether/aether.py:1596-1713 (`Aether._create_frame` and `Aether._create_frame_locked`),
  `Aether._ensure_frame_locked`, `Aether._collapse_configuration_on_first_frame`,
  `src/melder/nexus/nexus_frame_manager.py:NexusFrameManager._create_configuration`,
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.__init__` and
  `tests/component/melder/aether/test_aether_component_configuration_collapse_on_first_frame.py`
  (`test_component_a_first_frame_born_from_nexus_seals_the_callers_choice`).
- Fixed at 0.2.8340 (point 1 of the two the C13 and C14 fixes left out, GitHub #209; the owner's decisions of
  2026-12-19): a frame born on another thread inside a crystallizer load's span could decide the restored world,
  because a load held only the LoadGate, which parks root transactions inside frames but not frame births. Probed on
  0.2.8339 (#209 notes 7816235598 and 7822155699): a first frame born right after the load took authority sealed the
  default, process-wide spell-id regime before the load's `aether_configuration` stage - the first stage in both
  restore drivers - so a record binding one class in two frames under per-frame ids refused ("binds one spell id in
  two frames") where the same load alone completes; and Nexus's `create_dynamic_frame` of a recorded frame name,
  called on another thread right after the load took authority, created the frame and froze Nexus's posture on it
  before the frames stage, so the restored root was built under Nexus's posture (AI-native, rift and caching on) and
  Nexus then added its own root to the frame. A frame frozen under another posture before the load was kept
  silently: `AethericFrame.bind_frame_configuration` keeps a frozen conflicting posture and only logs it, and the
  report said complete. Since 0.2.8340 the load holds its plane claim for its span and both frame doors take
  FRAME_CREATE (Operational Invariants, the plane load claims entry), so such a birth, started on another thread
  while the load holds its claim, waits for the load: the load installs the recorded regime and completes, and
  Nexus's create then meets the restored frame ("already exists"); the restore reports the frozen case (the next
  entry). A birth already admitted before the load whose claims a sibling birth's end released can still land inside
  the span (the shared frame-birth claims entry below; known, not fixed).
  EVIDENCE:
  - src/melder/crystallizer/crystal_loader_system/crystal_loader_system.py:315-385
    (`CrystalLoaderSystem._held_plane_claim`)
  - src/melder/aether/aether.py:1321-1413 (`Aether._ensure_frame`) and :1596-1673 (`Aether._create_frame`)
  - src/melder/crystallizer/crystal_loader_system/restore_engine.py:970-1026 and :1152-1225 (both drivers run
    `aether_configuration` first) and :1628-1719 (`RestoreEngine._replay_aether_configuration`, the refusal)
  - src/melder/aether/aetheric_frame/aetheric_frame.py:892-908 (a frozen conflicting posture kept and logged)
  - `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`
    (`test_a_per_frame_record_loads_complete_although_another_thread_births_a_frame_during_it`,
    `test_nexus_creating_a_recorded_frame_during_a_load_waits_then_finds_it_restored`)
- A recorded frame posture a load does not apply is reported, and the live one is kept (0.2.8340, GitHub #209; the
  owner's decision of 2026-12-19; since 0.2.8359 this meets a saved conduit loaded into a live frame only, because the
  frame of a checkpoint and of a saved frame has to be free): when the live frame of a recorded name already holds a
  frozen posture that does not match the recorded one (`AethericFrameConfiguration.matches_posture`),
  `RestoreEngine._posture_frame` files the shortfall `{"kind": "frame", "key": <frame name>, "reason":
  "live_frame_posture_kept_recorded_posture_skipped"}` before the bind, which keeps the live posture and cleans the
  attempted one; the load still completes, as the Aether stage reports a configured root whose recorded payload it
  skipped (`live_aether_already_configured_recorded_payload_skipped`).
  EVIDENCE: src/melder/crystallizer/crystal_loader_system/restore_engine.py:2211-2263 (`RestoreEngine._posture_frame`)
  and :1628-1719 (`RestoreEngine._replay_aether_configuration`),
  src/melder/aether/aetheric_frame/aetheric_frame.py:892-908 (`AethericFrame.bind_frame_configuration`'s conflicting
  branch) and `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`
  (`test_a_recorded_frame_posture_the_load_cannot_apply_is_reported`).
- A frame birth that starts on a thread outside an active crystallizer load waits for the load (0.2.8340, GitHub
  #209; the owner's decision of 2026-12-19): `_ensure_frame` of a new name - a Spellbook built for a new frame, for
  one - and `_create_frame` - Nexus's `create`, `create_dynamic_frame` and `create_frame_for_rift` - wait for the
  load's claim up to the plane's wait limit (30 s), then raise the plane's RuntimeError "transaction <request> was
  refused: refused [scope_contended, wait_timeout]: <evidence>", the evidence naming each blocking scope, its holder
  and both modes, and create nothing. A `_create_frame` that waited and is then admitted raises ValueError
  "AethericFrame '<name>' already exists." when the load (or another creator) made the frame meanwhile; one called
  for a live name raises it at once, with no wait. A lookup of an existing frame never waits on the plane. A load
  whose own admission is refused - a scope another transaction holds past the plane's wait - raises that RuntimeError
  from `load_checkpoint` or `restore_formation_record` before load authority is taken, so nothing is built. A load
  that fails ends its session through `fail`, so a birth that waited on it proceeds at once. A nested load on the
  holding thread raises the LoadGate's RuntimeError ("LoadGate is already held by load ...") and leaves the outer
  load's claim in place - since 0.2.8341 when the outer claim covers or can take its plan; a checkpoint load nested
  in a targeted formation load is refused first by the plane, at once, as an upgrade ("nested CHECKPOINT_LOAD by
  crystallizer:<id> (crystallizer:load) inside request <id> was refused: refused [scope_contended]: world held ix by
  crystallizer:<id> (crystallizer:load) (requested x)"), the outer claim unchanged (probed on a bare plane on
  2026-12-19; no test pins it). A birth on the load's own thread (since 0.2.8341, nested under the load's session)
  never waits: when another identity holds its `frame:<name>` - possible beside a targeted formation load's `world`
  INTENT; beside a checkpoint load's `world` EXCLUSIVE no live family holds a frame scope - it raises at once
  ("nested FRAME_CREATE by aether:<id> (aether:frame_create) inside request <id> was refused: refused
  [scope_contended]: frame:<name> held x by <holder> (requested x)") and creates nothing.
  EVIDENCE:
  - src/melder/aether/aether.py:1532-1594 (`Aether._frame_creation_transaction`) and :1596-1713 (`_create_frame`,
    `_create_frame_locked`: the check before the claim and the re-check after it)
  - src/melder/aether/aetheric_mediator/mediator.py:462-641 (`Mediator.begin`: the refusal message) and :1055-1132
    (`Mediator._admit_with_wait`: the timeout verdict),
    src/melder/aether/aetheric_mediator/admission_result.py:324-340 (`AdmissionResult.describe`) and
    src/melder/aether/aetheric_mediator/claim_table.py:189-210 (`ClaimBlock.describe`)
  - src/melder/aether/aetheric_mediator/nested_transaction_joiner.py:144-168 (the nested refusal, since 0.2.8341)
    and src/melder/aether/aetheric_mediator/claim_table.py:464-485 (`ClaimTable.try_extend`'s blocks)
  - src/melder/utilities/synchronization/load_gate.py:222-266 (`LoadGate.acquire`: the nested load's refusal)
  - src/melder/nexus/nexus_frame_manager.py:278-361 (`NexusFrameManager._create_configuration`, Nexus's three
    creates' path to `_create_frame`)
  - `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py` and
    `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`
    (`test_a_failed_load_releases_its_plane_claim`,
    `test_a_nested_load_on_the_holding_thread_is_refused_and_leaves_the_outer_claim`)
- Known, not fixed: concurrent frame births share their plane claims, so a birth can land inside a load's span
  (0.2.8340, GitHub #209 notes 7873616043 and 7874824768; the owner's decision of 2026-12-19, note 7875102239,
  keeps the frame-creation identity as it is). `Aether._frame_creation_transaction` claims every FRAME_CREATE under
  Aether's own identity (kind `aether`, Aether's id), built afresh per birth on whatever thread runs it, and
  identities compare on kind and id alone. The claim table never blocks a holder on its own claims
  (`ClaimTable._collect_blocks`), and a session's end releases every claim its identity holds
  (`AdmissionOrchestrator.release` -> `ClaimTable.release_holder`). So two births on two threads are not serialized
  against each other on the plane - for one name only the Aether lock's re-check keeps a single frame - and the
  first to end frees the other's claims while it is still in progress. A crystallizer load asking for `world`
  EXCLUSIVE in that window is admitted, and the birth still in progress inserts its frame inside the load's span:
  the race the plane load claims close for every birth that starts while the load holds its claim. Measured on
  0.2.8340 (note 7874824768; re-run 2026-12-19): with one birth paused before its insert and a second birth on
  another thread ended, the claim table was empty, a CHECKPOINT_LOAD was admitted at once and the paused frame was
  inserted while the load held `world` EXCLUSIVE; with the paused birth alone, the load waited for it. The
  `Identity` contract says two threads never share an identity (0.2.8340); Aether's frame doors do. Story #382
  (nested transactions on the plane, landed at 0.2.8341) left claim ownership and the frame-creation identity out of
  its scope; a birth it nests under a plane session - a load's own thread - claims under that session's identity
  instead, so the race concerns root births only.
  EVIDENCE:
  - src/melder/aether/aether.py:1532-1594 (`Aether._frame_creation_transaction`)
  - src/melder/aether/aetheric_mediator/identity.py:31-52 (the contract) and :292-336 (`__eq__`, `__hash__`)
  - src/melder/aether/aetheric_mediator/claim_table.py:711-748 (`ClaimTable._collect_blocks`) and :573-607
    (`ClaimTable.release_holder`)
  - src/melder/aether/aetheric_mediator/admission_orchestrator.py:274-309 (`AdmissionOrchestrator.release`)
- Fixed in 0.2.8395 (GitHub #392, #502, #503): `Conduit.validate_resolution()` runs in the Book's `VALIDATE`
  transaction, claims the Book's check scope beside late binds and holds each class as a meld does, so it no longer
  fails beside another check or leaves a meld waiting. Known, not fixed: a lender that shuts down can fail a borrower's
  check of one of its classes with an internal error, when the check is still running after the shutdown's one-second
  wait (GitHub #415, #596).
- Fixed at 0.2.8341 (GitHub #382; the first side finding of #209 note 7875804514): a frame birth the plane
  refused, its `begin` raising after the plane's wait, left its frame-creation `Identity` uncleaned, because
  `Aether._frame_creation_transaction` called `begin` before the `try` whose `finally` cleans it (since 2026-08-03).
  `begin` now runs inside that `try`, so the identity is cleaned on every path.
  EVIDENCE: src/melder/aether/aether.py:1570-1594 (`Aether._frame_creation_transaction`) and
  `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py`
  (`test_a_refused_birth_still_cleans_its_frame_creation_identity`).
- A nested call on the Aetheric Mediator plane is refused at once, never waiting (0.2.8341, GitHub #382): a joined
  call whose plan meets another holder's incompatible claim, or needs an upgrade of its session's own claim, raises
  RuntimeError "nested <TYPE> by <submitter> inside request <id> was refused: refused [scope_contended]:
  <evidence>", one "<scope> held <mode> by <holder> (requested <mode>)" per block; the session's depth goes back and
  nothing is claimed. An extension that itself raises (a plane torn down meanwhile) puts the depth back too and
  re-raises. `begin(existing_request_id=...)` naming no open session raises RuntimeError "no open session for request
  '<id>' to nest <TYPE> under: it has ended or never began."; naming another thread's session, or one not OPEN, it
  raises `TransactionSession.join`'s RuntimeError; an empty or non-str id raises ValueError from
  `get_session_by_request_id`, which `begin`'s docstring lists; and an unregistered type raises KeyError before the
  depth changes.
  EVIDENCE:
  - src/melder/aether/aetheric_mediator/mediator.py:510-515 (`begin`'s Raises), :517-533 and :974-976
  - src/melder/aether/aetheric_mediator/nested_transaction_joiner.py:144-168
  - src/melder/aether/aetheric_mediator/transaction_session.py:660-677
  - src/melder/aether/aetheric_mediator/claim_table.py:464-485 and :189-210 (`ClaimBlock.describe`)
  - `tests/unit/melder/aether/aetheric_mediator/test_claim_table_extend_unit.py` and
    `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_nested_transactions_component.py`
    (`test_a_nested_call_whose_extension_raises_puts_the_outer_depth_back` among them)
- An elastic retention setting a binding cannot take is refused before anything is registered (0.2.8322, GitHub
  #351): on `limited_quantity` and `queue` ValueError "<names> only apply to managed_spell_mode 'elastic'; '<mode>'
  keeps every idle object up to its limit and never stretches or decays. Remove it, or bind '<Name>' with
  managed_spell_mode='elastic'."; on another existence the managed options' ValueError "<names> only apply to
  Existence.managed_spell_quantity, but '<Name>' is bound as Existence.<name>. ..."; TypeError "<name> must be an
  int, got <type>." or "<name> must be a number of seconds (int or float), got <type>." for a bool or another type;
  ValueError "<name> must be between <low> and <high>, got <value>: it is <what the setting is>." (or "at least 0")
  for an int out of range - the baseline's range ends at the limit - and "<name> must be a number of seconds finite
  and >= 0, got <value>: ..." ("> 0" for the decay interval) for a negative, infinite or NaN number of seconds, or a
  decay interval of 0.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._normalize_elastic_retention`,
  `Bind._checked_retention_int` and `Bind._checked_retention_seconds`.
- Spell cleanup refuses a posture that retires no spell one at a time (0.2.8318; Operational Invariants, the spell
  cleanup route): `Conduit.cleanup_spell` and `Spellbook.cleanup_spell` - and so a direct `Spell.cleanup()` of a live
  spell - raise RuntimeError "Dynamic environment is not enabled. cleanup_spell requires dynamic mode: ..." in an
  automatic frame, before and after conjure, and RuntimeError "cleanup_spell is disabled for the current frame
  posture: ..." in a dynamic frame that refuses binding (`disable_bind`, or `disable_all_transactions_after_conjure`
  once conjured). Nothing is read or changed, the spell stays live, and the frame's spells go with their Spellbook -
  its `cleanup()`, or the root conduit's teardown. A direct cleanup's other refusals are `cleanup_spell`'s:
  "cleanup_spell: spell <id> is the active member of a multi-member index, ...", "... is already being disposed by
  another call.", a foreign spell, a cleaned Book that did not clean it.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.cleanup_spell`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook.cleanup_spell`,
  `Spellbook._refuse_spell_cleanup_where_bind_is_refused` and `src/melder/aether/spellbook/spell.py:Spell.cleanup`.
- A meld by index id refuses before anything is read (0.2.8317): ValueError "meld accepts `spell_index_id` alone, but
  `<selector>` was also given. ..." when `spell`, `spell_id`, `spellframe` or `binding_name` comes with it
  (`managed_spell_meld` names itself), and TypeError "meld `spell_index_id` must be a string; got <type>.". An id the
  conduit's Spellbook neither owns with an active version nor borrows through an index link raises KeyError "[MELD]
  No SpellIndex found with spell_index_id: <id>. A meld by spell_index_id names an index this conduit's Spellbook
  owns, or borrows through an index link (add_index_to_contract), that has an active version: ..."; an index that
  holds only the Book's parked versions raises KeyError "[MELD] SpellIndex <id> has no active version to meld: it
  holds only parked versions of this Spellbook (...)" with the way to make one active.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._check_spell_index_id_call` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook._unknown_spell_index_id_error`.
- A meld of a parked version's spell_id - one a notch parked, one split off by `remove_from_spell_index`, or a
  borrowed copy its lender's notch parked - raises KeyError "[MELD] No spell found with spell_id: <id>. '<Name>'
  (spell_id <id>) is a parked version of SpellIndex <index id>, and a meld builds only an active version." followed by
  the remedy (meld `spell_index_id='<index id>'`, notch it active first, or, for a granted copy, wait for the lender's
  notch back) (0.2.8317). A spell_id no visible version carries raises the first sentence alone.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._missing_spell_id_error`.
- A borrower's meld of the version its lender notched to compiles it through the meld-time gate (0.2.8333, C9 of
  GitHub #209; the owner's go of 2026-12-13). A notch compiles a version staged after conjure and never melded through
  Phase 4 only (`Spellbook._check_notched_version`; with `validate=False`, since 0.2.8334, not at all); Phases 5-11
  run at its first meld, inside the gate, which a meld
  enters only while its Book's validation-required flag is up. On the lender's side `Spellbook._apply_notch`
  registers the promoted version with the RiskManager and writes the lender conduit's verdict for it `gated`; on a
  borrower's side the copy the notch makes active - reactivated by `Spellbook._reactivate_contracted_spell`, or added
  by `_add_contracted_spell` for an index-link receiver that never held it - is registered with the RiskManager for
  the borrower's root conduit, whose verdict for the version is `unknown` (the notch's `register_index` retired the
  verdicts held for it), so the borrower's flag goes up and its first meld, by spell_id, class, name or index id,
  compiles and builds the version. Until 0.2.8333 the reactivation registered nothing: once the notch's own check
  left the index valid the borrower's flag stayed down, its meld skipped the gate, and `CreationContextBuilder.build`
  raised RuntimeError "Cannot build CreationContext before spell_codegen_creation exists. Run analyzer -> processor
  -> planner -> codegen creation first." in every meld form, for an index link or a version grant of the parked
  version alike, until the lender melded the version (measured on 0.2.8332 with the GIL off). Since 0.2.8336 (C14 of
  GitHub #209; the owner's go of 2026-12-16) the reactivation also announces the copy's frame key, and a framed copy's
  type key, to the borrower Book's collection-dependent watchers, as an added copy does: a borrower consumer that
  Phase 4 refused while the copy was parked ("nothing registered provides it") waits under those keys, not as a
  SpellContract consumer of the copy, so until 0.2.8336 it kept that refusal after a notch made the copy active again
  - measured on 0.2.8335 with a version grant notched away and back - while a consumer bound fresh resolved the copy.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._reactivate_contracted_spell`,
  `Spellbook._register_spell_with_risk_manager`, `Spellbook._apply_notch`, `Spellbook._check_notched_version`,
  `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py:RiskManager.register_spell`,
  `RiskManager._write_flag_locked` (until 0.2.8334 `_refresh_spellbook_flag`),
  `src/melder/aether/conduit/meld/creation_context/creation_context_builder.py:CreationContextBuilder.build` and
  `tests/component/melder/aether/conduit/test_conduit_component_borrower_melds_lender_notched_version.py`.
- Rift teardown refuses newcomers and waits for the agents inside (0.2.8301, #274): a call at any agent door of a Rift
  whose gate a removal or a Nexus cleanup has closed raises RuntimeError "RiftGate is closed." at once, while a thread
  already inside passes until it leaves. A removal whose drain outlasts `projection_refresh_gate_timeout_seconds` logs
  a WARNING and raises `RiftGateDrainTimeoutError` - a RuntimeError carrying `threads_inside` - naming the Rift and
  the threads still inside; nothing is removed and the gate stays closed, so the removal can be retried
  (`Nexus.close_and_wait_rift` raises it too). A Nexus cleanup past its shared deadline logs a WARNING and cleans up
  anyway. An agent removing its own Rift from inside one of its calls is not waited for, and its call returns normally
  on the cleaned room: the room's action-hook scope skips its depth bookkeeping and post-hooks, and a command skips
  its memory record. A release after the gate's cleanup is a no-op. An attach that publishes after a removal marked
  the Rift gives its target-frame reservation back and raises RuntimeError "Rift has already been cleaned. ", as a
  projection refresh does after cleaning the sets it was handed (0.2.8289-0.2.8291); a `FrameLinkContract` read that
  its cleanup overtakes raises RuntimeError "FrameLinkContract has already been cleaned. " (0.2.8288).
  EVIDENCE:
  - `src/melder/nexus/rift/rift_gate/rift_gate.py:RiftGateDrainTimeoutError`, `RiftGate.close_and_wait_until_free`
  - `src/melder/nexus/nexus.py:Nexus.remove_rift`, `Nexus.cleanup`, `Nexus.close_and_wait_rift`
  - `src/melder/nexus/rift/rift.py:Rift._entered_door`, `Rift.create_frame_link`, `Rift._apply_projection_sets`
  - `src/melder/nexus/rift/frame_link/frame_link_contract.py:FrameLinkContract.describe`
  - `tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py` and
    `tests/unit/melder/aether/test_rift_gate_thread_tickets.py`
- Known, not fixed: Rift and room concurrency (GitHub #274, #284 and #285; read from the code): a release racing a
  teardown that runs with threads still inside - a `Nexus.cleanup` past its drain deadline, or, until 0.2.8366, a direct
  `Rift.cleanup` - can raise AttributeError; the projection refresh Nexus drives takes no gate ticket, so a removal does
  not wait for it and it still meets the Rift's unlocked reads (R2, R5); a frame link's refresh, or an ACL refresh with
  `projection_refresh_gate_enabled` off, can replace a projection under a viewer read, which raises the cleaned
  RuntimeError of the projection it read, and a retry reads the new one (V1); the unlocked property reads of `FrameLink`
  and `FrameLinkContract`, `FrameLink.clone` and `Rift.get_selected_contract_names` are not ordered against
  `Rift.cleanup` (L6, R2); an ACL change made from inside a door of the same Rift waits on its own ticket until the
  refresh times out (#284); the room's action hooks count their depth per room and category, not per thread, so
  concurrent agents' commands suppress each other's pre- and post-hooks (#285); and a room's scripts run one at a time -
  `CodegenSystem.execute_codegen_request` holds the engine lock for the whole request and `CodegenExecutor.execute` its
  own across the `exec` - while `materialize_codegen` executes the new module under the command lock, and capability
  `meld` runs `Conduit.meld`, which constructs spells, under it. UNKNOWN: whether `Nexus.cleanup`, which drains every
  gate before it takes the Nexus lock, can freeze against an attaching agent that holds the command lock and outstays
  the drain deadline (not probed).
  EVIDENCE:
  - `src/melder/nexus/nexus.py:Nexus.cleanup`, `Nexus._refresh_rift_projection_sets_for_frames`
  - `src/melder/nexus/rift/frame_viewer/frame_viewer.py:FrameViewer._entered_view_action`
  - `src/melder/nexus/rift/rift_space/rift_space.py:RiftSpace._entered_action_hook_scope`
  - `src/melder/nexus/rift/codegen_system/codegen_system.py:CodegenSystem.execute_codegen_request`
  - `src/melder/nexus/rift/command_system/codegen_command_system.py:CodegenCommandSystem.materialize_codegen`
- A notch whose target a `cleanup_spell` disposes meanwhile, or a version parked in another index, is refused before
  anything moves (0.2.8285): `Conduit.notch_spell` checks its target before the transaction and again inside the
  window, but `cleanup_spell` takes no transaction, so the seam checks once more. It raises RuntimeError "notch_spell
  refused: spell_id '<id>' is not a version parked in this Spellbook - it was disposed, is active, or was never staged
  here - so the notch did not happen and nothing moved; '<name>' (spell_id <id>) is still the active version of the
  index. Stage the version on this index with bind_inactive, which returns the spell_id to pass, and notch again.",
  "notch_spell refused: '<name>' (spell_id <id>) is being disposed by cleanup_spell, so the notch did not happen and
  nothing moved; '<name>' (spell_id <id>) is still the active version of the index." or "notch_spell refused: '<name>'
  (spell_id <id>) is parked in SpellIndex <other>, not in SpellIndex <index>, so the notch did not happen and nothing
  moved; ... Notch it through its own index, or move it into this one with add_to_spell_index first." The transaction
  ends as failed, no borrower fan-out runs, the index keeps its active version, claim and routes, and a disposal in
  flight completes. A `cleanup_spell` of the outgoing version while the incoming one's structural check runs is
  left to the callers (the owner's decision, 2026-12-12; GitHub #273); what it leaves is recorded under
  Operational Invariants (a notch's seam checks its incoming version before anything moves).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._apply_notch`, `Spellbook._refuse_unparked_incoming`
  and `tests/component/melder/spellbook/test_spellbook_component_notch_seam_checks_incoming_first.py`
  (`test_notch_whose_target_is_disposed_after_the_conduits_check_keeps_the_active_version`,
  `test_notch_landing_while_cleanup_spell_disposes_its_target_is_refused`).
- A consumer whose class lookup - a class annotation, a single string annotation's type part, `Optional[Class]`
  without a default, `SpellMap(Class)` or `SpellMap(Class, binding_name=b)` - finds no spell bound bare while its
  class is bound under a spellframe or a binding name is refused with the Phase 4 error HIDDEN_PROVIDER (0.2.8281).
  Conjure raises SpellbookValidationError, the block reading " - Parameter 'greeter' on spell 'Host' expects English,
  but a class lookup reaches English only where it is bound bare (no spellframe, the default binding), and English is
  bound only under a spellframe: English at (spellframe='Greeter', binding_name='english') - use
  SpellMap(spellframe=Greeter, binding_name='english'). Ask for it where it is bound - the SpellMap shown, as the
  parameter's default, or a Greeter annotation while that spell is the only one bound under Greeter - or bind English
  bare. [HIDDEN_PROVIDER]"; a late bind into a dynamic world raises the same report and stays bound and broken
  (0.2.8328); a consumer compiled before such a class was bound under a frame is refused at its next meld, with or
  without an override. Remedy: ask for the class where it is bound - the SpellMap the message shows, as the
  parameter's default, or a Protocol annotation while the spell is its frame's only implementation - bind the class
  bare, or give the parameter an ordinary Python default (a PLAIN parameter is never looked up). An empty required
  `list[Class]` keeps `collection_socket_no_providers` (an error that refuses conjure when the Book is not dynamic, a
  warning with `[]` injected when it is), its text naming the bindings and the `list[...]` that gathers each;
  `UnresolvedInputError` names them too when it still arises; AMBIGUOUS_PROVIDER's text offers no meld override.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/validation/strategies/hidden_provider_strategy.py:HiddenProviderStrategy.validate`,
  `src/melder/aether/spellbook/spell_compiler/validation/hidden_provider_report.py:HiddenProviderReport.annotation_message`,
  `HiddenProviderReport.spellmap_message`,
  `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._record_unresolved_miss` and
  `tests/integration/melder/spellbook/test_class_lookup_hidden_by_a_frame_is_refused_integration.py`.
- `Conduit.transfer_spell_ownership` to a conduit of another aetheric frame raises RuntimeError "Cannot transfer spell
  ownership across different AethericFrames: <source> != <target>. An aetheric frame is a world with its own
  addresses, links and contracts, so a spell's stewardship moves only between conduits of one frame, as links do. To
  use the spell in the other frame, bind it in a Spellbook of that frame." before the `TRANSFER_OWNERSHIP` transaction
  opens, and nothing starts: the source keeps the spell and still melds it, and the target frame is untouched
  (0.2.8280). Remedy: transfer only between conduits of one frame; to use the spell in another frame, bind it in a
  Spellbook of that frame.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.transfer_spell_ownership`.
- A class annotation reaches only a spell bound bare (0.2.8278): for `greeter: English`, `list[English]` or a single
  string annotation naming the class (a `TYPE_CHECKING` import), only an English bound with no spellframe and the
  default binding answers, an existing object alike. A single socket whose class is registered nowhere compiles
  UNRESOLVED_INPUT: conjure succeeds (the socket is listed only by `conjure(validation_warnings=True)`), and melding
  the consumer raises UnresolvedInputError (a MeldExecutionError) unless the meld supplies the parameter - "[MELD]
  Execution failed for spell 'Host' (<spell_id>) at node <spell_id> (parameter 'greeter'): Host.greeter expects
  English, but nothing registered provides it and this meld did not supply it. Supply it with override={'greeter':
  ...} when melding Host, ... or bind a provider for English."; a class registered only under a spellframe or a
  binding name is refused with HIDDEN_PROVIDER (its entry above). A required `list[English]` left with no member
  refuses its spell at conjure in an automatic world with SpellbookValidationError "... is a required list[...]
  dependency, but no provider is wired into it. ... [collection_socket_no_providers]" and injects `[]` in a dynamic
  one. `SpellMap(English)` - no spellframe - reaches only an English bound bare under the default binding, and
  `SpellMap(English, binding_name="v1")` only an English bound bare under "v1". To reach English where it is bound:
  (1) under a Protocol, annotate the Protocol (`greeter: Greeter`) or use `SpellMap(spellframe=Greeter,
  binding_name="english")`; (2) under a string category spelled as its own name (`spellframe="English"`), drop the
  spellframe: a bare class is addressed by its own name, so its address does not change; (3) bare with a binding name,
  use `SpellMap(English, binding_name="v1")` or drop the binding name; (4) for `SpellMap(English)` aimed at a framed
  or named English, add its `spellframe` and `binding_name`.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._answers_class_lookup`,
  `CompilerPhase3._resolve_spellmap_default`,
  `src/melder/utilities/custom_exceptions/unresolved_input_error.py:UnresolvedInputError.for_unsupplied` and
  `src/melder/aether/spellbook/spell_compiler/system/validation/empty_collection_strategy.py:EmptyCollectionStrategy.run`.
- A class bound again under another binding after `cleanup_spell` - another existence, other disposal names, any other
  binding field - meets none of the removed definition's objects in a store (0.2.8274): its first meld builds a new
  object, disposed with its own methods, while the removed definition's objects stay in their slot until their store
  ends or a purge of the spell retires them, and are disposed with their own methods. A class bound again the same way
  meets its slot. Until the new binding builds, `has_live_creation` answers True for the old object while
  `meld_existing_spell` raises ValueError "Spell '<spell_id>' is not live.". An existing object bound again under
  another binding while its first filing is alive is filed under both keys. Nothing is called on it when the store
  ends, because disposal names are matched on a class only (GitHub #456).
  EVIDENCE: `src/melder/aether/conduit/creations/creations.py:Creations._note_slot`,
  `src/melder/aether/conduit/meld/conduit_meld.py:ConduitMeld.meld_existing_spell` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook.bind`.
- `bind_inactive` refuses a version bound another way than its index - a renamed class bound bare, another binding
  name, another kind of spellframe - with ValueError "bind_inactive refused: SpellIndex <id> keeps the binding its
  first version was bound with - <the index's binding> - and '<name>' (spell_id <id>) is bound with <the version's
  binding>. Every version of an index is bound the same way, so a notch never moves its address: stage an edited class
  with the index's spellframe and binding_name. A renamed class or a new binding name is a new spell: bind it on its
  own." and nothing registered (0.2.8273); `add_to_spell_index` refuses such a version with the same text opened by
  its own name, nothing moved. A binding reads "the Protocol spellframe Greeter and binding_name 'english'", "the
  string spellframe 'Reports' and binding_name 'Main'" or "no spellframe (bare, addressed by its own name 'Report')
  and the default binding name". When versions will carry different class names, bind them all under one spellframe
  category from the first version on. `bind_inactive` onto another Book's index raises RuntimeError "bind_inactive:
  target index <id> is not owned by this spellbook; stage a version only onto an index this Spellbook owns (call
  bind_inactive through the conduit of the Spellbook that owns the index)." before anything is registered.
  EVIDENCE: `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.check_admits` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook.bind_inactive`.
- `notch_spell` refuses an index whose address another spell holds (0.2.8273), with RuntimeError "notch_spell refused:
  the address of SpellIndex <id> - <its binding> - is held by spell_id '<holder>' ..." and nothing moved: for another
  index's active version of this Book it goes on "('<name>'), the active version of another index of this Spellbook,
  so the notch did not happen and nothing moved. A version split off with remove_from_spell_index goes active only
  once its address is free: move it back into that index with add_to_spell_index and notch there, or dispose that
  index's versions with cleanup_spell first."; for another Book's spell ", an active spell of another Spellbook of
  this frame, ... There is one active spell per address per frame: notch once that spell is disposed, or bind this
  class as a new spell at another address.". The transaction ends as failed and no borrower fan-out runs. A
  never-compiled version is refused so for the taken address, before any structural check.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._apply_notch` and `Spellbook._refuse_taken_address`.
- Every reader of a durable record - a cached checkpoint, a formation, an index graft - refuses one of record version
  4 or older, an unstamped one included, with ValueError "<label> was written by record version <v>, older than the
  oldest this melder reads (5.0.0). Since record version 5.0.0 every version of a SpellIndex is bound the way its
  first version was, and a record made before cannot promise that, so it is not read. Record the world again with this
  melder - a new checkpoint, formation or index graft - to keep it." (0.2.8273).
  EVIDENCE: `src/melder/crystallizer/persistence/record_version.py:RecordVersion.check_readable` and
  `src/melder/utilities/caching_system/caching_system.py:CachingSystem.CACHE_VERSION_HISTORY`.
- A graft into an existing index (`merge_into_index`) files a member bound another way than the target as a shortfall,
  "member_binding_differs_from_merge_target: '<name>' was recorded with <its binding>, but every version of the merge
  target is bound with <the target's binding>. Graft without merge_into_index to give it an index of its own, or merge
  it into an index bound that way.", and parks the other members; an adopted selection whose member was not parked
  files `recorded_selection_not_grafted_not_adopted` (0.2.8273).
  EVIDENCE: `src/melder/crystallizer/crystal_loader_system/graft_runner.py:GraftRunner._merge_members`.
- A parked version's spell_id is answered by purge and the live-creation probes (0.2.8269): for a spell_id of a
  version a notch parked, of one split off by `remove_from_spell_index` or of a borrowed copy its lender's notch
  parked, `Conduit.purge(spell_id=...)`, `Conduit.has_live_creation(spell=...)`,
  `Conduit.describe_live_creation_status(spell=...)` and `SpellSpace.purge(spell_id=...)` answer for that version, and
  purge disposes its entries in the authorized store and returns the count. The meld doors raise KeyError "[MELD] No
  spell found with spell_id: <id>" for a parked version, and every door raises it for a spell_id no version the
  conduit can see carries.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._resolve_visible_version_by_id`.
- Purge of a `unique` version with no owner store - its owner stamp failed when its Book was conjured, which the
  conjure logged - raises RuntimeError "Cannot purge spell '<name>' (<id>): it has no owner store, so nothing was ever
  stored for it. Its owner stamp failed when its Book was conjured (the conjure logged the error). Dispose it with
  cleanup_spell and bind it again." (0.2.8269), and its probe reports it not live.
  EVIDENCE: `src/melder/aether/conduit/meld/conduit_meld.py:ConduitMeld._get_purge_creations`.
- `materialize_codegen` under any codegen posture answers `materialized` False with a `refusal` for a name already in
  `sys.modules`, a name under the protected core root `melder`, a standard-library root (`sys.stdlib_module_names`) or
  an installed top-level import name (`importlib.metadata.packages_distributions()`) - "Module name 'csv' is already
  loaded; materialize_codegen does not replace a live module.", "Module name 'melder.injected_probe' is under the
  protected core root 'melder'." - and nothing is registered or published; under a frame's `materialize_modules` rules
  also for a name under a denied root or outside the declared roots (0.2.8272). Materialized code runs with the room's
  filtered builtins, so a builtin the room denies (`open` under safe, hybrid and precision) is absent from it.
  EVIDENCE: `src/melder/nexus/rift/command_system/codegen_command_system.py:CodegenCommandSystem._refuse_materialize_name`.
- Code run in a codegen room under the safe, hybrid or precision preset, under permissive, or in any room for a
  request naming a frame the room holds no codegen projection for, that calls or names `__import__` is refused at
  validation: `validate_codegen` and `execute_codegen` answer `accepted` False with "Builtin '__import__' is not
  allowed in this codegen mode." for a call (`loaded = __import__('subprocess')`), or "Name '__import__' is not
  available in the codegen namespace." for a bare reference (`imp = __import__`), and nothing runs - for every root,
  allowed roots included, since allowed roots are reached through import statements rather than `__import__`. At run
  time, under a listed preset, the room's `__builtins__['__import__']` is a wrapper that raises ImportError "Import
  root '<root>' is not allowed in this codegen mode." for a denied or unlisted root (0.2.8271). full_access keeps
  `__import__` usable (it carries no import list).
  EVIDENCE: `src/melder/nexus/acl/frame_acl_compiler.py:FrameACLCompiler._compile_codegen_static_import_name_control`
  and `src/melder/nexus/rift/codegen_system/namespace/strategies/codegen_builtins_strategy.py:CodegenBuiltinsStrategy._build_guarded_import`.
- Code run in a codegen room under the safe, hybrid or precision preset - or in any room, for a request naming a frame
  the room holds no codegen projection for - that calls `open` is refused at validation: `validate_codegen` and
  `execute_codegen` answer `accepted` False with "Builtin 'open' is not allowed in this codegen mode.", or with "Name
  'open' is not available in the codegen namespace." for a bare reference (`reader = open`), and nothing runs; `open`
  is gone from the room's runtime builtins. Under hybrid `import pathlib` is refused too, with "Import root 'pathlib'
  is not allowed in this codegen mode." (0.2.8270). Code that must use files runs under the permissive or full_access
  preset.
  EVIDENCE: `src/melder/nexus/acl/configurations/profiles/codegen/stdlib_import_sets.py:SAFE_DENIED_BUILTIN_NAMES`,
  `_PERMISSIVE_EXTRA_IMPORT_MODULE_ROOTS` and
  `src/melder/nexus/rift/codegen_system/codegen_system.py:CodegenSystem._build_default_namespace_configuration`.
- A scope that builds a holder's disposal-bearing `many` dependency disposes it when that scope ends, even while the
  holder lives on (0.2.8267, the owner's decision). A `unique` holder first melded through a lesser, in a root
  spellspace or in a lesser's spellspace (also as the dependency of a per-conduit consumer melded in a lesser, and by
  an override meld through a lesser), a `unique_per_conduit` holder first melded in a spellspace, a lineage holder
  first melded through a lesser or in a root spellspace, a borrowed `unique` first melded by its borrower and a
  cluster holder first melded by a member each keep handing out the `many` object that scope disposed when it ended
  (pool return, spellspace exit, borrower or member teardown). That is the holder's business: meld the holder first in
  the scope it lives in, so that scope builds its `many` and disposes it when it ends, or leave the dependency without
  disposal methods (no per-bind or Book disposal names it has) and let the holder's own disposal close it.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanEmission._emit_context`
  and `tests/component/melder/aether/conduit/test_conduit_component_many_child_belongs_to_the_scope_that_built_it.py`.
- Cleaning up a slotted holder runs only the holder's own disposal methods (0.2.8267): a purge of the holder does not
  dispose the `many` objects built for it, or raise their disposal failures with its own; they are disposed when the
  store that recorded them ends, and their failures are raised there. An ownership move carries the holder alone; its
  `many` objects stay in the store that built them, which disposes them when it ends. A `many` purge or live-creation
  probe of the child's spell counts every child its store recorded, a live holder's included.
  EVIDENCE: `src/melder/aether/conduit/creations/creations.py:Creations.purge`, `Creations.extract_spell_creations` and
  `tests/integration/melder/conduit/test_conduit_integration_holder_cleanup_leaves_its_many_children.py`.
- A creation-cache save the operating system refuses does not fail the meld that triggered it (0.2.8266): every meld
  door saves the bundle after building its object when the meld staged new cache - a spell compiled at its first meld,
  one bound after conjure for example - and a refusal (on Windows PermissionError [WinError 5] from the rename while
  another handle holds the bundle; on any platform a read-only cache folder or a full disk) leaves the meld's object
  returned and a lease's place kept; the save logs one WARNING per bundle and removes its temp file.
  EVIDENCE: `src/melder/utilities/caching_system/caching_system.py:CachingSystem.emit` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook._emit_cache_file_if_required`.
- `Spell.emit_cache_file()` returns False when the operating system refuses the save (the Book's cache utility logs
  it) (0.2.8266); True means the bundle was written, and False also covers caching off and nothing staged since the
  last save.
  EVIDENCE: `src/melder/aether/spellbook/spell.py:Spell.emit_cache_file`.
- A notch whose incoming version fails its structural check stands, active and broken (0.2.8334, C15 of GitHub #209):
  `notch_spell` raises, after the notch has committed, SpellbookValidationError whose first line reads "notch_spell:
  '<name>' (spell_id <id>) is now the active version of the index but failed its structural check, so it stays active
  and broken; notch back to '<name>' (spell_id <id>) to restore the version it replaced." ("...; the index had no
  active version before it." for an index with none), the validation report after it, chained from the check's
  error. The lender and its borrowers select the broken version and its melds raise SpellbookValidationError. Remedy:
  notch back to the version it replaced, as the message says, or fix the cause the report names; every notch checks
  its version fresh, so a notch to it after the fix passes. `notch_spell(..., validate=False)` raises nothing for a
  broken version: its first meld, or `validate_resolution()`, raises SpellbookValidationError. A `validate` that is
  not a bool raises TypeError "notch_spell(validate=...) takes a bool; got <type>. Pass True to check the version the
  notch makes active (the default) or False to leave the check to its first meld." before anything starts.
  From 0.2.8262 to 0.2.8333 such a notch was refused with nothing moved:
  SpellbookValidationError whose first line read "notch_spell refused: '<name>' (spell_id <id>) failed its structural
  check, so the notch did not happen; '<name>' (spell_id <id>) is still the active version of the index." ("...; the
  index still has no active version." for an index with none), the validation report after it.
  `SpellbookValidationError` takes a keyword-only `preface=`, one line placed before the report (without it the
  message is the report alone; a non-str, empty or multi-line preface raises TypeError). A reversal of an aborted
  notch - its borrower fan-out failed, or its check failed to run - that fails raises RuntimeError "notch_spell
  refused '<name>' (spell_id <id>) but could not put the index back to ...: <error>. ... This is a Melder bug; please
  report it with this message." (until 0.2.8333 a refused notch's reversal too).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._notch_spell`, `Spellbook._notch_broken_line`,
  `Spellbook._check_notched_version`, `Spellbook._revert_refused_notch`,
  `src/melder/aether/conduit/conduit.py:Conduit.notch_spell` (the TypeError:
  src/melder/aether/conduit/conduit.py:6527-6531),
  `src/melder/utilities/custom_exceptions/spellbook_validation_error.py:SpellbookValidationError._check_preface` and
  `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py`.
- A borrower's meld of a version its lender disposed with `cleanup_spell` raises KeyError "[MELD] No spell found with
  spell_id: <id>", as for a version it never held (0.2.8261): every index-link and version-grant borrower drops the
  version before it is disposed, through whichever `cleanup_spell` door - the root conduit's, a lesser's of its
  lineage, or the Spellbook's.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.cleanup_spell` and
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._emit_spell_disposed`.
- A second registration of one object is refused (0.2.8257-0.2.8258): `bind` and `bind_inactive` raise
  `SpellIdCollisionError` (a RuntimeError carrying `spell_id`, 0.2.8324) "Spell ID collision detected: this object is
  already registered as spell_id <id>. A spell_id is the SHA256 of the object's code (its methods, constructor,
  class-level values and base classes, or an existing object's class and data), and one object is one spell:
  registering it again ... is refused. Use the spell already registered ..., or cleanup_spell it and bind it again to
  change how it is bound. A changed method, constructor, class-level value or base class is a new spell_id: stage it
  with bind_inactive and notch to it." - in this Book or in another Book of its uniqueness scope (0.2.8327, the
  cross-Book collision entry above). An edited class staged with `bind_inactive` is a new version.
  `Bind.spell_id_inspector(spell)` takes the target alone (TypeError for a binding keyword). A restore under another
  receiving policy (another disposal order) keeps the spell_id and reports the binding change in `binding_changes`.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.bind`, `Spellbook.bind_inactive`,
  `src/melder/aether/spellbook/bind/bind.py:Bind.spell_id_inspector` and
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreReport.record_binding_change`.
- `cleanup_spell` - and a direct `Spell.cleanup()`, which enters it - refuses the active version of an index that also
  holds parked versions with RuntimeError "cleanup_spell: spell <id> is the active member of a multi-member index,
  ..." naming the remedies - notch the index to one of them, dispose them with cleanup_spell, or move them out with
  remove_from_spell_index first - and changes nothing (0.2.8256); the private `_cleanup_and_remove_spell` guards its
  own step with "Spellbook cannot remove spell <id>: it is the active member of a multi-member index, ...". The sole
  member of an index is removed with its index.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._cleanup_and_remove_spell` and
  `Spellbook._dispose_spell`.
- A grant or ungrant by a parked spell_id proceeds (0.2.8253): `add_spell_to_contract(spell_id=...)` parks the copy on
  the borrower, as a grant of the Spell object does. Known, not fixed (pending with the owner): the inbound half of a
  contract listing answers a parked grant through its index (`Spellbook._find_contracted_spell_by_id`: the index's
  active copy, or nothing).
  EVIDENCE: `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._check_spell_id_and_spell` and
  `ConduitWard._get_spells_in_contract_by_conduit`.
- An ownership transfer handed a spell_id moves the index the spell_id belongs to, resolved to the version the index
  has active on the source (0.2.8253). A spell_id the source conduit cannot resolve to an active spell of that index -
  another conduit's spell whose index the source neither owns nor borrows - refuses at resolution: RuntimeError
  "[CONDUIT] Transfer-ownership could not resolve the source spell on this conduit." (`Conduit`) or "Could not resolve
  spell for ownership transfer." (`ConduitWard`). `TransferOfOwnership` constructed with a spell_id it cannot resolve
  raises RuntimeError "Unable to resolve spell for transfer: the source conduit's Spellbook has no active spell in the
  index of spell_id '<id>'." from its preflight.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._resolve_transfer_spell`,
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._transfer_spell_ownership` and
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._resolve_spell`.
- A failed ownership transfer whose rollback could not undo everything says so (0.2.8332, C11 of GitHub #209): the
  error it re-raises - the original object, of its own type - carries the note "Ownership transfer of the SpellIndex
  of spell_id <id> from conduit <source> to <target> failed and its rollback was incomplete. Versions left in the
  target Book: <spell_id> (parked), .... Undo steps that failed: <step>: <ErrorType>: <message>; ...." and, for a
  parked version, "Repair: retire each parked version left in the target Book through the target conduit <id> -
  Conduit.cleanup_spell(spell_id=<its spell_id>) - for [...]; until then the target Book's teardown cleans the
  SpellIndex the source still uses."; the source conduit's logger has one ERROR line with the same text; and the
  `ownership_transfer_failed` incident is critical when a version stayed behind, its summary ending "(rollback
  incomplete: ...)" and its details listing `rollback_failures`, `left_in_target` and `repair`. A parked version left
  there belongs to the target Book while its index stays the source's: the target root's teardown counts that index
  as one of its own (`Spellbook._own_spell_index_ids`) and closes its creation gate, and the target Book's teardown
  releases the gate and cleans the index as one only its parked versions hold (`Spellbook._cleanup_spells`), so the
  source's later melds of it fail (measured by the C11 probe on 0.2.8330 to 0.2.8332: AttributeError "... has no
  attribute '_selected_spell_id'"). Remedy, before the target is torn down: the repair the note and the incident
  name, which takes the version out of the target Book and leaves the index, its other versions and the source's
  melds alone. An active version left behind is reported with no repair named (Unknowns).
  EVIDENCE:
  `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:TransferOfOwnership._parked_repair`,
  `TransferOfOwnership._report_incomplete_rollback`, `TransferOfOwnership._record_incident`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._own_spell_index_ids`, `Spellbook._cleanup_spells` and
  `tests/component/melder/aether/conduit/test_conduit_component_failed_transfer_rollback_reports.py`.
- A static Rift room names what was asked when a spell_id or source-id lookup refuses (0.2.8253): ValueError "Spell id
  '<id>' uses unsupported static existence '<name>'." and "Spell id '<id>' is not live in frame '<frame>'.", and
  "Spell '<source_id>' ..." for a source id, while the index path says "Spell index '<index id>' ...". The base room's
  source-id lookup raises "Spell '<source_id>' has no owner conduit in frame '<frame>'." and "Spell '<source_id>' was
  not found in the owner spellbook for frame '<frame>'.".
  EVIDENCE:
  - `src/melder/nexus/rift/command_system/static_command_system.py:StaticCommandSystem._meld_live_spell_from_records_locked`
  - `src/melder/nexus/rift/command_system/command_system.py:CommandSystem._get_spell_by_record_locked`
- A meld of a SpellContract consumer whose provider is gone - an index destroy or unlink, a version grant parked by a
  notch away, an uncontract, a remove-all - compiles, and its plan raises UnresolvedInputError (a MeldExecutionError)
  when a meld needs the value and nobody supplies it, naming the class, the parameter, the contract and the ways out
  (0.2.8367, GitHub #532; until then the gate raised SpellbookValidationError). After a link was cut, an object that
  exists already is handed out at once.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_4.py:CompilerPhase4.run`,
  `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanEmission._unsupplied_unresolved`
  and `src/melder/utilities/custom_exceptions/unresolved_input_error.py:UnresolvedInputError.for_unsupplied`.
- A spell that depends on a notched one - by annotation or through a SpellContract, directly or through others, in its
  Book or another - builds the version now active at its next meld, or raises that meld's error (0.2.8250):
  UnresolvedInputError naming the parameter when the new version no longer resolves it, SpellbookValidationError
  naming a dependency whose refreshed structure is broken or not valid. A class annotation, or a single string
  annotation's type part, selects every version of a bare index - all carry the class's name - and no version of a
  framed or named one, since every version of an index is bound the way its first version was (0.2.8273); a string's
  contract part reads the Protocol every version of a framed index records alike.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._apply_notch` and
  `src/melder/aether/conduit/meld/meld.py:Meld._refresh_stale_dependencies`.
- `Conduit.notch_spell` refuses its target before anything moves (0.2.8249): ValueError "notch_spell accepts either
  `spell` or `spell_id`, not both." and "notch_spell needs a spell: pass spell_id=<the spell_id bind or bind_inactive
  returned>, or spell=<its Spell object>."; TypeError "notch_spell `spell_id` must be a string; got <type>." and, for
  a str given as `spell`, one that names `spell_id=`; ValueError "notch_spell: spell_id '<id>' is not owned by this
  conduit's Spellbook. ..." (remedy: notch through the conduit of the Spellbook that owns it, or stage the class on
  this index with bind_inactive, which returns the spell_id to pass) and "notch_spell: spell_id '<id>' belongs to
  another SpellIndex, not the one passed. ..." (remedy: pass `conduit.get_spell_by_spell_id('<id>').spell_index`, or
  move it with add_to_spell_index first). A refusal before the transaction changes nothing; one inside the window
  (another operation moved the target after the first check) ends the transaction as failed, and the Spellbook is
  never called.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._check_spell_argument` and `Conduit._owned_notch_target`.
- `Conduit.add_to_spell_index` and `remove_from_spell_index` refuse before anything starts (0.2.8249): the same
  argument refusals worded for the verb ("<verb> accepts either `spell` or `spell_id`, not both.", "<verb> needs a
  spell: ...", the two TypeErrors) and ValueError "<verb>: spell_id '<id>' is not owned by this conduit's Spellbook.
  Call <verb> through the conduit of the Spellbook that owns it." Past that the Spellbook refuses inside the window
  (RuntimeError; the transaction ends as failed and nothing moves): a spell another Book owns, an active spell ("...
  is active in its index; notch away from it before moving it."), a target index the Book does not own (add), a spell
  outside the source index or its only member (remove; "... use cleanup_spell to dispose it instead.").
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._resolve_spell_to_move`, `Conduit._owned_spell_by_id`,
  `src/melder/aether/spellbook/spellbook.py:Spellbook._apply_add_to_index` and
  `Spellbook._apply_remove_from_index`.
- `Conduit.cleanup_spell` refuses the argument naming its version before the Book decides anything, so nothing
  changes (0.2.8332; the owner's go of 2026-12-13, with C11 of GitHub #209), after its posture refusals: ValueError
  "cleanup_spell accepts either `spell` or `spell_id`, not both." and "cleanup_spell needs a spell: pass
  spell_id=<the spell_id bind or bind_inactive returned>, or spell=<its Spell object>."; TypeError "cleanup_spell
  `spell_id` must be a string; got <type>." and "cleanup_spell `spell` takes a Spell object; to name a spell by its
  spell_id, pass spell_id='<id>'." for a str given as `spell`; ValueError "cleanup_spell: spell_id '<id>' is not
  owned by this conduit's Spellbook. Call cleanup_spell through the conduit of the Spellbook that owns it." for an
  unknown or disposed spell_id, or another Book's. Until 0.2.8332 a spell_id given as `spell` failed inside the
  Spellbook with a bare AttributeError.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.cleanup_spell`, `Conduit._resolve_spell_to_move` and
  `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_by_spell_id.py`.
- `SpellSystemStates.register_index` raises TypeError for a `resolvable` that is neither None nor a bool (0.2.8247).
  EVIDENCE: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py:SpellSystemStates.register_index`.
- A managed meld can refuse (0.2.8243-0.2.8245): `ManagedSpellExhaustedError`, a `MeldExecutionError` exported at the
  package root, before anything is built - limited_quantity "Managed spell '<name>' (limited_quantity, limit <N>) has
  all <N> objects out. Release one with ReleaseManagedSpell().release(obj) before melding another, or bind it with a
  higher managed_spell_limit."; queue, after waiting its timeout, "Managed spell '<name>' (queue, limit <N>) had no
  object free within <T> s. ...". A version with no pool to lease from - its owner root torn down, or its owner store
  holding no pool for it - raises MeldExecutionError "Managed spell '<name>' has no pool to lease from: its owner root
  was torn down, or its owner store holds no pool for this version. Meld it through a live root that owns it."
  (0.2.8248). `Conduit.managed_spell_meld` of another existence raises ValueError "managed_spell_meld leases a managed
  spell; '<name>' is <existence>. ..." before melding anything.
  EVIDENCE: `src/melder/utilities/custom_exceptions/managed_spell_exhausted_error.py:ManagedSpellExhaustedError`,
  `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanRuntimeHelpers.raise_missing_managed_pool`
  and `src/melder/aether/conduit/conduit.py:Conduit.managed_spell_meld`.
- `ReleaseManagedSpell().release(obj)` raises ValueError "<Type> is not a managed spell class in any live root: ..."
  for a class no live root pools; ValueError "<Type> is managed by <k> pools: ... Pass spell_id=... or conduit=... to
  pick one." when several pools match (two binding names, two roots or frames, or a parked version notched in on the
  new owner after a no-move transfer); ValueError "No pool of managed class <Type> matches ..." for filters no pool
  matches; and TypeError for a filter of the wrong type (0.2.8244). A release after the pool's root was torn down
  raises the not-managed ValueError only when no other live root pools the class (the root's store unregisters its
  pools before it cleans them); otherwise the object goes into that root's pool. RuntimeError "The pool of managed spell
  '<name>' was torn down with its root conduit; the object is yours to dispose." comes from the pool itself: a
  `ManagedSpellLease.release` after the teardown, or a release that resolved the pool before the teardown cleaned it. A
  reset that raises destroys the object (its disposal methods and recorded children run), frees its place and propagates
  (an ExceptionGroup when the disposal failed too). A release racing a transfer of its spell can meet the gap between
  extract and restore and raises the not-managed ValueError for that call.
  EVIDENCE: `src/melder/aether/conduit/creations/release_managed_spell.py:ReleaseManagedSpell._resolve_pool`,
  `src/melder/aether/conduit/creations/managed_spell_quantity.py:ManagedSpellQuantity.put_back`,
  `src/melder/aether/conduit/creations/creations.py:Creations.cleanup` and
  `src/melder/aether/conduit/creations/managed_spell_lease.py:ManagedSpellLease.release`.
- A root's teardown raises ExceptionGroup "Conduit torn down with disposal failures." when a consumer its own store
  holds gives a leased object back in its disposal method. The store has already unregistered and cleaned its pools,
  so the release raises ValueError "<Type> is not a managed spell class in any live root: ..." inside that method
  (when no other live root pools the class), collected as RuntimeError "Failed to dispose object ... using method
  '<name>': ..." chained from it. It is reported like any disposal method that raises, after the teardown has disposed
  everything the root holds; the leased object, which the root does not hold, is not disposed. A consumer held by a
  lesser conduit or a spellspace gives the object back cleanly, because those scopes end before the root's store. To
  keep the teardown quiet, give such objects back before the root ends, or hold their consumers in a lesser conduit
  (Operational Invariants: a root's teardown cleans only what it holds).
  EVIDENCE: `src/melder/aether/conduit/creations/creations.py:Creations.cleanup`,
  `src/melder/aether/conduit/conduit.py:Conduit._cleanup_normal_conduit` and
  `src/melder/aether/conduit/creations/release_managed_spell.py:ReleaseManagedSpell._resolve_pool`.
- During a root's teardown, a meld that reaches one of its creation gates after the teardown has closed them - at one
  of its lesser conduits, or at one of its Book's indexes through another Book that borrows it - raises RuntimeError
  "CreationGate is closed." at once (0.2.8331, C10 of GitHub #209); a caller parked at one of those gates when they
  close wakes with the same refusal. A meld already inside gets up to one second. One still inside after that is
  logged at WARNING ("Root teardown went ahead after 1.0 s with melds still inside: ...", naming each held gate and
  its ticket count) and the teardown goes on, so that meld fails when it leaves, on the cleaned gate or the torn-down
  state it reaches. Finish or stop a root's melds before tearing it down.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._close_gates_for_teardown`,
  `src/melder/utilities/synchronization/creation_gate.py:CreationGate.admit_ticket` and
  `src/melder/utilities/synchronization/creation_gate_controller.py:CreationGateController.close_for_teardown`.
- Bind refuses a managed binding before any registry change (0.2.8242): a `managed_spell_*` option on another
  existence (ValueError); a function, method, lambda or existing object (TypeError: classes only); an unknown mode; a
  limit that is not an int >= 1, or missing for limited_quantity or queue; a timeout given for elastic or
  limited_quantity, or missing or not positive for queue; reset names that are not a list or tuple of names of
  callable attributes of the class (TypeError or ValueError, each message naming the remedy); and an elastic retention
  setting it cannot take (0.2.8322, the elastic retention refusal above).
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._normalize_managed_options`.
- A transfer's new owner can start out broken, by design (0.2.8240): once the source tears down, a moved instance may
  hold dependencies the source disposed, and a meld that must build the spell again without them raises
  `UnresolvedInputError` naming each missing input ("<Spell>.<param> expects <Type>, but nothing registered provides
  it and this meld did not supply it. ... or bind a provider for <Type>."). Bind the providers (or transfer with
  `include_dependencies=True`) and meld again.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.transfer_spell_ownership` and
  `src/melder/utilities/custom_exceptions/unresolved_input_error.py:UnresolvedInputError`.
- A cluster's shared object survives a leader change and is disposed once, by the cluster's deletion or its frame's
  teardown (0.2.8237); `delete_cluster` raises ExceptionGroup "Conduit cluster cleaned with disposal failures." after
  deleting the cluster.
  EVIDENCE: `src/melder/aether/conduit/conduit_cluster.py:ConduitCluster.cleanup` and
  `src/melder/aether/aetheric_frame/conduit_cloud.py:ConduitCloud.delete_cluster`.
- A direct `Spell.cleanup()` racing its Book's teardown returns once the teardown has cleaned the spell, or raises
  RuntimeError "Spellbook has already been cleaned. " (0.2.8233); `cleanup_spell` waiting on a Book torn down
  meanwhile raises that error, or returns for a spell the teardown cleaned.
  EVIDENCE: `src/melder/aether/spellbook/spell.py:Spell.cleanup` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook.cleanup_spell`.
- A `cleanup_spell` that overlaps another of the same spell raises RuntimeError "cleanup_spell: spell <id> is already
  being disposed by another call." (0.2.8232).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._dispose_spell`.
- A second `cleanup_spell` of a disposed spell raises RuntimeError "cleanup_spell: spell <id> has already been
  disposed." (0.2.8231).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook._dispose_spell`.
- `SpellIndex.has_spell` racing the index's cleanup raises RuntimeError "SpellIndex has already been cleaned.", and a
  contract detail over an index its owner cleaned answers False (0.2.8230).
  EVIDENCE: `src/melder/aether/spellbook/bind/spell_index.py:SpellIndex.has_spell` and
  `SpellIndex._has_spell_unless_cleaned`.
- `Conduit.get_spell_by_spell_id` and `Conduit.get_conduit_by_spell_id` raise ValueError "Spell version <id> not found
  in any conduit." for an id no conduit in the frame claims - unknown or removed, bound in another frame, its owner
  cleaned, or a lineage between owners while an ownership transfer runs - and "Aetheric frame '<name>' does not
  exist." for an unknown frame. A `get_*` lookup raises on a miss and a `find_*` lookup returns None (owner decision
  2026-10-11).
  EVIDENCE: `src/melder/aether/aether.py:Aether._get_conduit_by_spell_id` and
  `src/melder/aether/spellbook/spellbook.py:Spellbook._get_conduit_by_spell_id`.
- A module scan registers only objects whose own `__dict__` carries a `scan_bind` declaration (0.2.8228): an
  undecorated subclass of a decorated class (decorate the subclass to register it), a module-level instance of a
  decorated class, a class whose metaclass was decorated and a module object answering every attribute are skipped,
  and one decorated object reached under two module names is bound once.
  EVIDENCE: `src/melder/aether/spellbook/bind/scan.py:Scan._own_scan_bind_metadata` and `Scan.scan_module`.
- `scan_bind(...)` raises TypeError at decoration for a metadata key the bind pipeline takes natively (the message
  names every such key), for a `disposal_method_names` that is not a list or tuple of strings (a bare string included)
  and for hook groups that are not lists or tuples of callables. A non-bool `resolvable`, or a Protocol target left
  resolvable, raises from Bind when the module is scanned (0.2.8228).
  EVIDENCE: `src/melder/aether/spellbook/bind/scan.py:_normalize_disposal_method_names` and
  `_normalize_spell_metadata`.
- A scan that fails part-way keeps the targets it bound before the failure - before conjure and after it, in its own
  bind window or an outer one - and the error propagates. After conjure the compile that follows the window's commit
  keeps every target bound and raises naming the broken ones (0.2.8328).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.scan`.
- A meld that lands inside another thread's late-bind window raises MeldExecutionError (0.2.8316, #330): for the spell
  itself "'<Name>' (spell_id <id>) is being late-bound by another thread: its bind has not finished its structural
  check yet, so nothing is built from it until the bind resolves. Meld again once that bind finishes; if the check
  fails, '<Name>' stays bound and broken, and its melds raise SpellbookValidationError."; for a consumer whose plan
  reaches it "Cannot meld '<Consumer>' now: its plan resolves '<Name>' (spell_id <id>), which is being late-bound by
  another thread ..." - the error's spell is the consumer. The caller retries; there is no wait. The binding thread's
  own melds build.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._refuse_open_late_bind` and `Meld._refuse_planned_late_binds`.
- A meld that races a link sever, an uncontract or an unbind of a spell its resolution pass is planning raises
  SpellbookValidationError, as a meld starting a moment later does, and the next meld resolves against the current
  links and contracts (0.2.8227).
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/artifact_processor/strategies/spell_occurrence_contract_processor_strategy.py:SpellOccurrenceContractProcessorStrategy._compile_contract_overrides_for_occurrence`
  and `src/melder/aether/spellbook/spell_compiler/artifact_processor/strategies/spell_runtime_processor_strategy.py:SpellRuntimeProcessorStrategy.process`.
- `bind(..., spellframe=SomeClass)` with a concrete (non-Protocol) class raises TypeError "spellframe must be a string
  category or a Protocol contract; got the concrete class 'SomeClass'. To group spells under it as a label, pass its
  name (spellframe='SomeClass'); to make it a contract the spell is checked against, declare it as a typing.Protocol."
  (0.2.8222). Any other non-string, non-class object is refused the same way.
  EVIDENCE: `src/melder/aether/spellbook/bind/bind.py:Bind._classify_spellframe`.
- A restore or graft whose recorded Protocol frame cannot be imported binds the spell under the recorded name as a
  category and files one `spell_crystal` shortfall, `spellframe_contract_hydration_failed (<module>.<qualname>):
  <error>; bound as the category '<name>'`; the report still completes and Protocol-typed consumers of that spell
  do not resolve it (0.2.8222).
  EVIDENCE: `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._hydrate_spellframe`.
- A spell bound on a live dynamic root after conjure and first built as a consumer's dependency, whose own full
  target pass leaves it unresolved for the conduit (a visibility failure), makes its first direct meld raise
  SpellbookValidationError, and its flag stays set (0.2.8215).
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._is_left_unresolved`.
- `Aether.configure(configuration)` and `Aether.activate()` raise RuntimeError while frames exist when the
  configuration's `process_wide_unique_spell_ids` differs from the sealed regime; the message names both values
  and the remedy (install it before the first frame, or keep the sealed value).
  EVIDENCE: `src/melder/aether/aether.py:Aether._refuse_regime_change_while_frames_exist`.
- A restore raises "restore failed at stage 'aether_configuration'" (the all-or-nothing wrapper; nothing was
  built) when the record binds one spell id in two frames - possible only under per-frame ids - and the live
  regime is already fixed process-wide by a configured Aether or a live frame; the chained RuntimeError names
  the remedy (restore into an unconfigured Aether with no frame, or configure per-frame ids before the first
  frame; 0.2.8214). A recorded regime the live world cannot take otherwise files a shortfall on
  ("aether", "process_wide_unique_spell_ids"): `recorded_per_frame_ids_restored_under_process_wide_ids` or
  its mirror (0.2.8213).
  EVIDENCE:
  `src/melder/crystallizer/crystal_loader_system/restore_engine.py:RestoreEngine._replay_aether_configuration`.
- Under per-frame spell ids, `Crystallizer.emit_spell_removed` and `emit_spell_activity` raise ValueError without
  `frame_name` while recording (0.2.8214); every Melder call site passes its Book's frame.
  EVIDENCE: `src/melder/crystallizer/crystallizer.py:Crystallizer._custody_key_for`.
- `Nexus.configure(...)`, and `Nexus.activate(...)` handed a configuration other than the installed one, raise
  RuntimeError "Cannot reconfigure Nexus while it is active. Deactivate it first." (0.2.8210).
  EVIDENCE: `src/melder/nexus/nexus.py:Nexus.configure` and `Nexus.activate`.
- A dynamic conjure refused by the active-Crystallizer configuration discipline does not settle its frame
  (0.2.8211).
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.conjure`.
- A context build that raises records its cause on the spell and releases its pending claim; a meld that
  waited on it raises RuntimeError chained from that cause. A rebuild window that cannot drain within 30 s
  raises RuntimeError from the rebuilding meld and leaves the gate open. A constructor that melds its own
  spell through a conduit that must rebuild it drains itself and hits that timeout (2026-09-26).
  EVIDENCE: `src/melder/aether/conduit/meld/creation_context/creation_context_factory.py:CreationContextFactory.get_or_build_for_spell`
  and `src/melder/utilities/synchronization/creation_gate.py:CreationGate.close_and_drain`.
- Reading Melder's own API with the default `inspect.signature` (VALUE format) or `typing.get_type_hints` raises
  NameError for any annotation naming a type imported only under `TYPE_CHECKING` (817 of 7,689 callables, measured
  2026-09-26). This follows from the typing policy and is not a defect to patch per call site: read with
  `inspect.signature(obj, annotation_format=annotationlib.Format.FORWARDREF)`; `help()`/pydoc work unchanged. Melder's
  own readers do not raise on such annotations in user code.
  EVIDENCE: `src/melder/utilities/helpers/signature_reflection.py:SignatureReflection` and
  `tests/unit/melder/test_annotation_integrity.py:test_library_annotations_evaluate_with_type_checking_imports_bound`.
- A build that publishes into a Creations store cleaned during that build is refused with
  RuntimeError after its disposal methods run (2026-09-25). A reusable clear does not wait for
  in-flight builds; such a build publishes into the fresh store. Quiesce melds before cleanup.
  EVIDENCE: `src/melder/aether/conduit/creations/creations.py:Creations._refuse_publish_into_cleaned_store`.
- A conduit lookup given a non-string frame raises TypeError naming the lookup; a not-found lookup raises
  ValueError naming the searched frame, and a missing custom frame keeps "Aetheric frame 'F' does not exist."
  (0.2.79).
  EVIDENCE: `src/melder/aether/aether.py:Aether._resolve_lookup_frame` and `Aether.get_conduit_by_name`.
- `Aether.get_frame(name)` raises ValueError when no live frame has the name; the message starts "Aetheric frame
  '<name>' does not exist." and says that constructing a Spellbook for that frame creates it and that
  `find_frame` tests for it without raising. `find_frame` and `get_frame` raise TypeError naming the call for a
  non-string name, and every lookup and accessor raises RuntimeError once its object is cleaned (0.2.8208).
  EVIDENCE: `src/melder/aether/aether.py:Aether.get_frame` and `Aether._find_registered_frame`.
- Named collision/acquisition failures preserve other directory owners. Soft retirement failures
  retain ownership for retry and never publish idle; a descendant that could not finish its own return
  prevents ancestor return (one that finished but raised disposal failures does not, 0.2.8203).
  Hard teardown logs frame-summary publication failure and continues disposal. Cloud/Nexus reads
  are not one atomic snapshot, and ordinary references do not remain valid through owner cleanup.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._prepare_named_for_pool`,
  `Conduit._cleanup_lesser_conduit` and
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard._cleanup_children_for_pool`.
- Bind callbacks raise HookExecutionError carrying pre_bind, bind_activation or post_bind plus
  callback identity and the original cause. Pre refusal creates no Spell. Activation failure and
  native collisions retire only the unpublished allocation/index. Post failures retain already
  published state and do not promise rollback of application effects. Lessers cannot edit the
  borrowed Book's hooks through Conduit facades. EVIDENCE:
  `src/melder/aether/spellbook/bind/bind.py:Bind._cleanup_unpublished_spell`,
  `src/melder/aether/conduit/conduit.py:Conduit.add_bind_hooks`.
- Direct meld and reuse-only resolution of a non-resolvable registration raise MeldExecutionError
  with its selected name/id and caller-supply guidance. Observational lookup remains available.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._raise_non_resolvable_registration`.
- A meld that would construct a spell without one of its unresolved inputs raises `UnresolvedInputError`, a
  `MeldExecutionError` exported at the package root, before anything under that spell is built and with no `__cause__`
  (2026-09-26). It names the consumer, parameter, expected type and override keys, and lists every missing input. A
  TypeError from a constructor body with every unresolved input supplied keeps the existing error. Conjure does not
  raise for a typed parameter whose class is registered nowhere; two or more providers refuse the spell (next entry),
  and a class registered only under a spellframe or a binding name refuses it with HIDDEN_PROVIDER (its entry above).
  When the error arises with such a class bound - one bound after the consumer compiled and nothing re-gated it - its
  text names where the class is bound and the `SpellMap` that reaches it, and `hidden_spell_ids` lists them.
  EVIDENCE: `src/melder/utilities/custom_exceptions/unresolved_input_error.py:UnresolvedInputError`.
- A single typed parameter that two or more registered resolvable spells a lookup reaches provide - two
  implementations of one Protocol, for instance - refuses its spell through the readable report (0.2.8224): Phase 3
  records an `AMBIGUOUS_INPUT` socket (no target, no edge, the candidates as references) and Phase 4's
  `AmbiguousProviderStrategy` emits `AMBIGUOUS_PROVIDER`, so conjure raises `SpellbookValidationError` - "Parameter
  '<param>' on spell '<Name>' expects <Type>, but <n> registered spells provide it: <Name> at (spellframe=...,
  binding_name=...); ... Select one with a SpellMap default on the parameter (SpellMap(spellframe=...,
  binding_name=...)), or bind only one provider of this type. [AMBIGUOUS_PROVIDER]" - and a consumer late-bound into a
  dynamic world raises it at that bind, stays bound and broken (0.2.8328) and is refused at its melds, override or not
  (the owner's D4). Ambiguity stays an error by owner ruling (2026-10-04): never a warning, never an input the meld
  picks.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._build_local_frame_dag`
  and `src/melder/aether/spellbook/spell_compiler/validation/strategies/ambiguous_provider_strategy.py:AmbiguousProviderStrategy.validate`.
- An override key that names no socket, a UNIQUE key that matches more than one, or equal-rank keys with different
  values raise `MeldExecutionError("Failed to apply overrides.")` chained from the key error; a key that targets a
  stored shared instance raises "already exists". A failed key set is not cached.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_override_runtime.py:SitePlanOverrideRuntime._resolve`,
  `SitePlanOverrideRuntime._compile_arity` and
  `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:SitePlanRuntimeHelpers.raise_existing_override`.
- Duplicate binding keys or spell id collisions raise RuntimeError.
  EVIDENCE: `src/melder/aether/spellbook/spellbook.py:Spellbook.bind`, `Spellbook._claim_spell_id_or_refuse`
  (`SpellIdCollisionError`, a RuntimeError) and
  `src/melder/aether/aetheric_frame/lookup_container.py:LookupContainer.claim`.
- Conjure raises SpellbookValidationError when broken spells exist. The message names each broken spell and lists only
  its errors, each with what to change; the conduit verdict's reasons (scope ordering, visibility, cycles) are
  included, errors that belong to no spell appear as whole-graph errors, warnings are only counted, and Melder's own
  consistency codes are marked [internal] to report. A constructor that takes its own class is refused the same way
  (SELF_DEPENDENCY, naming the parameter). A spell that only needs a cycle is named as its consumer ("cannot be built:
  it needs 'Y' ... 'X' itself is not part of that cycle"), not as a member.
  EVIDENCE: `src/melder/utilities/custom_exceptions/spellbook_validation_error.py:SpellbookValidationError` and
  `src/melder/aether/spellbook/spellbook_creation_system.py:SpellbookCreationSystem._enforce_conduit_resolution_valid`.
- Meld raises SpellbookValidationError when spell validity is invalid/gated/disabled.
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._gated_validation_required` and
  `Meld._ensure_lineage_resolvable`.
- ChangeControl blocks roots marked dirty for the active conduit (`is_root_dirty(conduit_id, root_id)`).
  EVIDENCE: `src/melder/aether/conduit/meld/meld.py:Meld._gated_validation_required` and
  `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:ChangeControlManager.is_root_dirty`.
- SpellSpaceScopeError when a SpellSpace released to its pool is used for meld or purge (0.2.8203), and
  when a managed exit is not the top of the calling thread's stack ("stack corruption"). A space released
  or destroyed inside its own block leaves the stack without error.
  EVIDENCE: `src/melder/aether/conduit/spell_space/spell_space.py:SpellSpace._refuse_released` and
  `src/melder/aether/conduit/spell_space/spell_space_thread_state.py:SpellSpaceThreadState.pop_expected`.
- `Nexus.create_rift(...)` fails when the Rift configuration is invalid; it requires no initial target frame.
  EVIDENCE: `src/melder/nexus/nexus.py:Nexus.create_rift`, `Nexus._require_rift_creation_allowed` and
  `src/melder/nexus/configuration/rift_configuration.py:RiftConfiguration.finalize`.
- `Rift.create_frame_link(...)` rejects target frames that do not satisfy the AR
  eligibility policy for the Rift's chosen room type.
  EVIDENCE: `src/melder/nexus/rift/rift.py:Rift._create_frame_link` and
  `src/melder/nexus/nexus.py:Nexus._validate_target_frame_runtime_requirements`.
- `Rift.create_frame_link(...)` also fails when descriptor truth does not yet exist
  for the requested frame.
  EVIDENCE: `src/melder/nexus/rift/rift.py:Rift._create_frame_link` and
  `src/melder/nexus/nexus.py:Nexus._get_required_frame_descriptor`.
- `Rift.create_frame_link(...)` also fails when a Nexus-managed target frame is
  not accessible to the requesting Rift under the active Nexus frame topology.
  EVIDENCE: `src/melder/nexus/nexus.py:Nexus.authorize_frame_link_for_rift` and
  `src/melder/nexus/nexus_frame_manager.py:NexusFrameManager.authorize_frame_link_for_rift`.
- `Rift.get_nexus_frame(...)` raises when a requested managed frame is
  unavailable under the current Nexus frame mode.
  EVIDENCE: `src/melder/nexus/rift/rift.py:Rift.get_nexus_frame`,
  `src/melder/nexus/nexus_frame_manager.py:NexusFrameManager.get_frame_for_rift` and
  `NexusFrameManager._resolve_frame_name_for_rift`.
- `Rift.create_nexus_frame(...)` raises when the requested managed frame
  already exists or creation is not valid under the current Nexus frame mode.
  EVIDENCE: `src/melder/nexus/rift/rift.py:Rift.create_nexus_frame` and
  `src/melder/nexus/nexus_frame_manager.py:NexusFrameManager.create_frame_for_rift`.
- Cleaning the returned root conduit of a Nexus-managed frame does not dispose the frame: the conduit leaves the
  frame's root registry, the frame stays registered, and `Rift.get_nexus_frame` for it then raises ValueError
  "Nexus managed frame '<name>' has no root conduit.". The frame goes when Nexus's frame manager removes it
  (`Nexus.frame_manager.remove`, refused for an immutable frame or one in active Rift use), when a Rift's
  removal disposes the managed frames it orphans, or with the Aether's teardown; its cleanup detaches it from the
  Aether, which has Nexus drop its manager, descriptor and ACL state.
  EVIDENCE: `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame.unregister_root_conduit`,
  `src/melder/nexus/nexus_frame_manager.py:NexusFrameManager._get_required_root_conduit_for_frame`,
  `NexusFrameManager.remove`, `NexusFrameManager.handle_aether_frame_disposal` and
  `src/melder/aether/aether.py:Aether._detach_cleaned_frame`.
- `SpellExaminer.create_profile(...)` raises `ValueError` when the requested
  profile name is not registered.
  EVIDENCE: `src/melder/aether/spellbook/spell_compiler/spell_examiner/spell_examiner.py:SpellExaminer.create_profile`.
- Disposal failures are raised, not logged (0.2.8203): a scope exit or teardown finishes - the scope is
  pooled or destroyed - and then raises one ExceptionGroup of the Creations groups it collected ("Lesser
  conduit returned to its pool with disposal failures.", "Conduit torn down with disposal failures.",
  "Lesser conduits torn down with disposal failures."); a SpellSpace exit raises its store's group. When the
  `with` block raised too, the group rises with the block's exception as its `__context__`. Other teardown
  errors (gate unregistration, record retirement, Nexus publication, Spellbook and pool cleanup) stay
  logged, and frame teardown logs a failing conduit and keeps going. Each Creations group holds one error
  per failing disposal method, chained from what that method raised (0.2.80).
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit._permanent_cleanup`,
  `src/melder/aether/conduit/conduit_ward/conduit_ward.py:ConduitWard.cleanup` and
  `src/melder/aether/aetheric_frame/aetheric_frame.py:AethericFrame._cleanup_data_structures`.
- The four posture-gated operations all raise `RuntimeError` in automatic mode, each from its own call site:
  `link` and `sever_link` "Dynamic environment is not enabled. Cannot manage link services.",
  `upgrade_to_normal` "Dynamic environment is not enabled. Cannot upgrade to normal conduit." and ownership
  transfer "Ownership transfer requires dynamic mode." (its entry below). A reader diagnosing one should check
  the world's posture before checking the operation: a single posture setting explains all four at once, and it
  is the common cause.
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.link`, `Conduit.sever_link`,
  `Conduit._validate_normal_upgrade` and `Conduit.transfer_spell_ownership`.
- A SpellMap default that resolves to several candidates raises RuntimeError. One that resolves to none is an
  UNRESOLVED_INPUT socket (0.2.8303, #329; the owner's rule that bind order must not matter): conjure and a late bind
  succeed, Phase 4 warns, and the meld raises UnresolvedInputError naming the SpellMap until a spell is bound at its
  address or the value is supplied. A `SpellMap(X)` or `SpellMap(X, binding_name=b)` without a spellframe that misses
  an X registered elsewhere is recorded and refused with HIDDEN_PROVIDER through SpellbookValidationError (0.2.8281,
  the HIDDEN_PROVIDER entry above).
  EVIDENCE:
  `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._resolve_spellmap_default`.
- A non-string `binding_name` on a SpellMap or SpellContract raises TypeError (0.2.8226); a SpellMap default matches
  its provider's binding name and string category in any case.
  EVIDENCE:
  `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py:CompilerPhase3._resolve_spellmap_default`.
- SpellContract requires at least `spell` or `spellframe` (ValueError).
  EVIDENCE: `src/melder/aether/conduit/meld/contracts/spell_contract.py:SpellContract.__init__`.
- Ownership transfer raises RuntimeError when dynamic mode is disabled (same posture gate as linking, severing and
  upgrade), and when the target conduit is in another aetheric frame (0.2.8280, the cross-frame transfer entry above),
  as linking does. Since 0.2.8358 also when the target is a child conduit or the source itself, and when a place that
  an arriving object needs is taken (D71). Since 0.2.8360 also, with `move_creations=False`, while an object of a
  managed spell that stays behind is out (D74).
  EVIDENCE: `src/melder/aether/conduit/conduit.py:Conduit.transfer_spell_ownership`.

## Promoted Patch Decisions (re-absorbed 2026-08-02)

The four sections below are owner-ruled architecture decisions promoted from completed patch lanes between 2026-07-07
and 2026-07-12. RecordVersion is "6.5.0" (0.2.8409; "6.4.0" from 0.2.8393; "6.3.0" from 0.2.8388; "6.1.0" from 0.2.8384;
"6.0.0" from 0.2.8356), and its readers refuse every major below 5 (0.2.8273).

### Persistence & Restore Architecture (promoted from patch restore_engine_2026_07_07 + successor lanes, 2026-07-07)


#### Canonical configuration/boot order (owner-ruled)
Aether|AetherUtilitySystem -> Crystallizer -> MutationResearch -> Nexus ->
AethericFrame -> Spellbook -> Conduit|Ward. The restore engine's stage
machine mirrors this order exactly; frames posture BEFORE books because
frames own the dynamic gate that conjure's check_system_state reads.

#### EMIT model invariants
- The crystallizer is a passive sink: structural units push twins at their
  configuration lock-in and pivotal runtime points; the sink never reaches
  into emitters. Bind owns structural emission; the ONLY sanctioned
  catch-up is the aether root at crystallizer activation (a single root
  emission, never a world walk), because the aether hosts its own recorder
  and legally precedes it.
- R-A covenant: crystallizer-off worlds stay byte-identical; recording
  changes no runtime behavior.
- Every snapshot is self-describing: the recorder's policy twin is in
  every sealed checkpoint.
- Records carry plain values only; callables appear as presence flags
  (logger resolvers, DB handlers) and reload as code-participation
  reports.

#### Restore invariants
- Checkpoint-shaped replay through PUBLIC verbs only - never raw map
  merges; the engine is a driver, not a surface.
- Never-rehydrate-ULIDs: fresh structural identities always; recorded ids live only
  in the report's translation map. A spell's SHA256 id is its code and survives a restore; a
  changed receiving policy moves the binding hash, never the spell_id, and the restore reports each
  such binding in `binding_changes` (0.2.8258).
- All-or-nothing: any stage failure tears down every built unit in
  reverse order and re-raises with the cause chained.
- Re-emission is intended: the rebuilt world re-records itself into the
  fresh active profile as it comes up.
- Honesty ledger: everything unreplayable is a named shortfall (never
  silent) - hook callables, non-hydratable/synthetic bind targets
  (loader-chain M3 pending), cluster leader election, index
  subscriptions, MutationResearch.

#### Durability layering
Ledger (in-process, FIFO at max_persistence_crystals) -> local cache
(a folder for each profile in the data folder, FIFO file cap at the same limit, the oldest being the earliest file
name, a ULID (0.2.8353, GitHub #508)) -> user DB via ExternalPersistenceManager callables (unbounded,
explicitly the user's opt-in and operational responsibility). Boot lane:
CrystallizerBootstrap composes activation, manager attach, cache reload,
remote pull with local re-store, chain-verification gating, and
a restore of the profile's newest checkpoint into one fluent, single-use chain. It reads that one checkpoint, from the
folder or the database, and reads them all only when an older version has saved it (0.2.8356, GitHub #512).

#### Where stored files lie (0.2.8354, GitHub #488, #506, #509)
Melder writes nothing inside its installed package. `StorageFolders` names two folders of the user: a cache folder
(anything in it may be deleted at any time) and a data folder (checkpoints and formations, one for all versions and
environments, a folder for each profile). Usual places: Linux `$XDG_CACHE_HOME` or `~/.cache`, and `$XDG_DATA_HOME`
or `~/.local/share`; macOS `~/Library/Caches/melder` and `~/Library/Application Support/melder`; Windows
`%LOCALAPPDATA%\\melder\\Cache` and `\\Data`. `MELDER_HOME` (an absolute path) moves both, and a program can set the
same with `AetherConfiguration.with_melder_home(path)` before its first world; while a world exists, another home is
refused. A relative `MELDER_HOME` lets the import go on without its cache, and the first world raises. The cache folder
has a folder for each version and in it one for each installed copy; a version's first start deletes the folders of
older versions, never of newer ones. The build plans of all worlds lie in one folder there, at most 100, the one saved
longest ago going first. Files are written whole under another name and then renamed. A refused save of a checkpoint or
formation raises `StorageFolderError`; a refused automatic checkpoint is logged and fails no change; a build plan that
can't be saved fails no conjure and no meld. Checkpoints that 0.2.8353 or older saved under the package aren't found.

#### Whole checkpoints (0.2.8356, GitHub #512)
Each checkpoint holds the whole world that its profile had recorded, so a load needs no other one: the limit, a deleted
file, an hourly checkpoint that was never written or a failed upload takes only that one. In memory, checkpoints share
the payloads of what hasn't changed; nobody may change a payload, and whoever reads a checkpoint gets a copy. A file is
`<id>.json.gz`; plain files of older versions are still read. The newest is the one with the newest id (of one
millisecond: by the time inside, then the number), and one that lies in the folder and in the database is read from the
folder. A damaged newest file stops the start and names itself. `flush_checkpoint()` without an id writes and uploads
only what isn't written and uploaded yet, so another database gets what is in memory once. The record format is 6.5.0,
one number for checkpoints, formations, index grafts and emission envelopes; an older version refuses them.

#### Parts of older versions, and lines of saves (0.2.8354, GitHub #510)
A checkpoint of 0.2.8355 or older holds only what had changed since the one before it. Such parts still load: those of
one line of saves (`line_id`, carried by 0.2.8354 and 0.2.8355; earlier ones of a profile count as one line), up to the
one asked for. `verify_checkpoint_chain` judges their chain; for a whole checkpoint it answers "intact" and names it.
Programs that share a profile still share its folder and limit, and a start that can't build another program's newest
world refuses and says to name a profile. A program in one file is built again by the program of its file name, a
worker process of it included (0.2.8362, GitHub #515; the preflight's hydration row).
EVIDENCE: `src/melder/utilities/storage/storage_folders.py:StorageFolders`,
`src/melder/crystallizer/persistence/persistence_system.py:PersistenceSystem.verify_checkpoint_chain`,
`src/melder/crystallizer/asset_management/asset_management_system.py:AssetManagementSystem.reload_newest_checkpoint`
and `src/melder/crystallizer/crystal_loader_system/bootstrap_loader.py:CrystallizerBootstrap.bootstrap`.


### Persistence Subsystem Topology (promoted from patch crystallizer_decomposition_2026_07_09, 2026-07-10)


The 2026-07-09/10 decomposition replaced the persistence god object with
the V3 subsystem model.

Crystallizer (thin facade, byte-compatible public surface)
├── persistence/PersistenceSystem      THE RECORD - profiles,
│     checkpoint minting/retention, chain verify, feedstock
│     (items_for_writing, detach_profile_chain), the insert sink.
│     In-process truth ONLY; calls nobody; constructs no engines.
├── asset_management/AssetManagementSystem   BYTES AT REST - owns
│     CrystallizerCache + ExternalPersistenceManager; flush =
│     seal-then-ship (cache write, FIFO retention at the record's live
│     cap, lenient upload leg - one feedstock pull, both legs);
│     reloads feed the record's sink; formation files live here.
└── crystal_loader_system/CrystalLoaderSystem   THE UNFOLD - owns
      LoadAdmission (LoadPlan -> gated engine -> scope adjudication;
      renamed from BootMediator 2026-07-11),
      RestoreEngine (refuse_on_blockers at the fold->preflight seam:
      blockers refuse BEFORE any replay, teach-grade), bootstrap_loader
      (thinned; old preflight-gate knob absorbed as a no-op), and
      durable last-load state (describe_last_load).

Shared surfaces: crystallizer/crystals/ is the package-level twin
vocabulary (carrier law: crystals carry results, never analyzers);
crystallizer/crystal_analysis/ is the shared analyzer service (custody
strategies with physical SHA256 fingerprints, fact strategies incl.
export_surface + topological load order, the relocated preflight set) -
consumed by SpellCrystal at bind and by the loader's admission, and
re-runnable over RETAINED payloads (the MutationResearch seam). Since
0.2.8302 (#327) user-source custody never claims a module inside a Python
environment (an interpreter site root or prefix, or a site-packages or
dist-packages directory), whatever the user roots say, and one analysis
pass asks each module question once. Since 0.2.8304 (#331) those answers
are kept between passes in a process-wide cache; since 0.2.8305 a loaded
module is checked by its module object and import spec, never its file,
and a spell whose root module's world is unchanged receives a copy of the
kept result instead of a walk; synthetic modules are never kept. Since
0.2.8306 a new root module's walk takes each import target it meets first
from an edge answer kept across walks (path, custody kind, leaf record)
and picks its load order from a heap. On the research side of the record,
a MutationResearch world entry costs the same however large the research
set is: appends build their own payloads once and mark the undo ring
stale (organizing verbs and ring reads mint it first), and the root emits
the MutationResearchCrystal twin from views of the sets' append-only
parts, materialized when the record reads it (owner decisions 2026-11-17).

Laws: EDGE (acyclic - the record calls nobody; borrowers clean before
the record), LOCK (one-way facade -> subsystem -> record -> profile),
VERDICT (blockers refuse standard, warnings proceed + report; conduit/
frame-scoped loads adjudicate expected frame-posture warnings into the
additive "admission" view without rewriting raw findings). The restore
invariants (all-or-nothing, never-rehydrate-ULIDs, re-emission, shortfall
honesty, R-A covenant) hold.


### V3 Horizon Architecture (promoted 2026-07-12 from six patch dirs; owner-run full-tree green)


- LAZY FRAMES + LOADGATE (Aether substrate): `import melder` builds ZERO
  frames - the first Spellbook births the frame it names; collapsed
  config falls back to a lazily created "default". One Aether-hosted
  LoadGate (constructed before any frame CAN exist, so mid-load-born
  frames inherit coverage) grants a crystallizer load exclusive
  system authority: acquire+drain at load start, mediator
  wait_for_passage at every NEW-ROOT transaction start (the loading
  thread passes free; joins never gate), release in finally. The gate
  reaches mediators via an additive ctor kwarg threaded frame ->
  DevOpsManager -> CCM -> TransactionMediator. Recorded frame postures
  now PROPAGATE their transaction wait bound into the live mediator at
  bind (the disable_* gates were already live-reads). Since 0.2.8340 each
  load verb also holds its Aetheric Mediator claim around that span, so
  a frame birth that starts on another thread waits for the load instead
  of being born inside it, and Aether's frame doors ask the gate (its
  read-only `admits_calling_thread()`) whether a birth's thread belongs to
  the load (Operational Invariants, the plane load claims entry); since
  0.2.8341 a birth on the load's own thread nests under its plane session
  instead. The gate
  still parks root transactions inside frames, which the plane does not see.
- LOAD SCOPES MATURE: saved conduits COMPOSE into live worlds, and no load builds over something that is there
  (0.2.8359, GitHub #499; the owner's decision of 2026-12-29, after the rule for saved frames of 0.2.8347, #416):
  detached-window retargeting (copy-on-write; single-frame law); one look at the live world, `LoadCollisions`, that the
  restore engine asks for every load once the record is folded and before the first stage (a frame, conduit, cluster,
  bound class or address, module with other code, or an active Nexus or MutationResearch refuses, naming each; taken
  conduit and cluster names are "skipped_existing" with skip_existing); engine skip lanes (unnamed conjure fallback;
  cluster reuse). A load that fails takes back what it built, its frames included, and switches Nexus and
  MutationResearch off again with what they held before; the settings that it gave an Aether without any stay (#517).
  Restore units: world, frame slice, conduit slice.
- PHYSICAL CUSTODY (opt-in): user-source TEXT rides the SpellCrystal
  beside the M3 synthetic sources; absent files rebuild through the
  synthetic module lane (live files always win; drift/tamper are
  preflight rows). Fresh pods rebuild user-file spells from the record
  alone.
- IMPACT VIEW: ImpactEngine turns the custody manifests into blast-
  radius answers (transitive reverse-import closure; source-drift
  report) behind one read seam (describe_spell_crystals) and one facade
  (analyze_impact). Read-only by law.
- EXTERNAL MESH: ONE generic callable quartet (store/fetch/list/delete,
  kind-partitioned) carries ANY mesh unit to the user's DB - legacy
  checkpoint handlers bridge to it; formations ship at save; an opt-in
  emission tap streams every recorded twin (payload captured BEFORE
  record - the thread-safety law - shipped after); melder-driven remote
  retention is opt-in via the delete lane. Callables-first stands: the
  record stores presence flags, never code.
- RECORD VERSIONING: RecordVersion ("6.5.0") stamps every durable artifact (cached items, formation records, tap
  envelopes); readers gate on the MAJOR (newer refuses with the upgrade instruction; a major below 5, pre-versioning
  0.0.0 included, refuses with the remedy to record the world again). The twin describe() dict IS the interface: classes
  in, lossless JSON across the boundary.
- MR = BUILD STAGE: checkpointed worlds unfold WITH their research
  (reload verb -> hosted root -> folded-truth activation -> wholesale
  composition rebuild; disabled/cleaned/pre-Phase-B lanes honest;
  world-scope-only with expected_for_scope adjudication on formation
  loads).


### Three-Lane Tail (promoted 2026-07-11; owner-directed finish of the public_cloud_seams, source_drift_preflight, and spell_index_graft lanes)


- PUBLIC CLOUD SEAMS: cross-package cloud access is public-verb-only.
  AethericFrame.conduit_cloud (property) + ConduitCloud.has_cluster_name
  retire the two documented private seams; every crystallizer reader
  repointed; zero behavior change (same objects, same answers).
- SOURCE DRIFT PREFLIGHT (10th default row): every load re-hashes EVERY
  bind-time module fingerprint against disk, retention-agnostic - a
  restore ANNOUNCES working-tree divergence from the sealed world before
  building anything (drift/absent = warnings, never refusal);
  UserSourceIntegrityStrategy narrows to retained-text tamper only.
- SPELL-INDEX GRAFT: restore grain below the conduit slice - ONE index
  (members + custody + selection, parked members included) captured as
  a versioned dict and re-integrated into any LIVE conjured book through
  normal verbs only (bind creates the fresh index; bind_inactive parks;
  resident members refuse or skip - existing indexes are NEVER mutated).
  Since 0.2.8273 the merge lane (an explicit `merge_into_index`) files a member
  bound another way than its target as a shortfall
  (`member_binding_differs_from_merge_target`) and never parks it.
  Retained-text worlds rebuild through the shared user_world_rebuild
  lane the engine also delegates to. Grafts are user-verb activity: no
  LoadGate, emissions re-record freely.



## C1 Code Map (Core Only)
- path: `src/melder/aether/spellbook/spell_compiler/validation/strategies/hidden_provider_strategy.py`
  start_line: 1
  end_line: 261
  loc: 261
  verified_at: 2026-11-07T20:43:01Z
  note: Phase-4 HIDDEN_PROVIDER: refuses a class lookup whose class is bound only under a spellframe or a binding name.
- path: `src/melder/aether/spellbook/spell_compiler/validation/hidden_provider_report.py`
  start_line: 1
  end_line: 551
  loc: 551
  verified_at: 2026-11-07T20:43:01Z
  note: the one renderer of where a class lookup's class is bound, shared by four reports.
- path: `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_request/transaction_request.py`
  start_line: 1
  end_line: 291
  loc: 291
  verified_at: 2026-12-30T16:02:13Z
- path: `src/melder/aether/spellbook/spell_compiler/dag/socket_kind.py`
  start_line: 1
  end_line: 110
  loc: 110
  verified_at: 2026-12-11T12:26:29Z
- path: `src/melder/nexus/configuration/rift_access_mode.py`
  start_line: 1
  end_line: 52
  loc: 52
  verified_at: 2026-11-01T23:23:03Z
- path: `src/melder/nexus/configuration/rift_creation_mode.py`
  start_line: 1
  end_line: 53
  loc: 53
  verified_at: 2026-11-01T23:23:03Z
- path: `src/melder/nexus/configuration/nexus_frame_mode.py`
  start_line: 1
  end_line: 58
  loc: 58
  verified_at: 2026-11-01T23:23:03Z
- path: `src/melder/nexus/configuration/rift_space_type.py`
  start_line: 1
  end_line: 68
  loc: 68
  verified_at: 2026-11-01T23:31:59Z
- path: `src/melder/nexus/configuration/rift_validation_mode.py`
  start_line: 1
  end_line: 53
  loc: 53
  verified_at: 2026-11-01T23:23:03Z
- path: `src/melder/nexus/configuration/nexus_configuration.py`
  start_line: 1
  end_line: 1962
  loc: 1962
  verified_at: 2026-11-01T23:23:03Z
- path: `src/melder/nexus/configuration/rift_configuration.py`
  start_line: 1
  end_line: 742
  loc: 742
  verified_at: 2026-12-11T12:26:29Z
- path: `src/melder/aether/aetheric_mediator/participation.py`
  start_line: 1
  end_line: 245
  loc: 245
  verified_at: 2026-11-01T23:23:03Z
- path: `src/melder/utilities/helpers/general_helpers.py`
  start_line: 1
  end_line: 505
  loc: 505
  verified_at: 2026-12-29T19:41:11Z

- path: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_validity.py`
  start_line: 1
  end_line: 111
  loc: 111
  verified_at: 2026-11-02T12:02:57Z

- path: `src/melder/crystallizer/crystals/recorded_unit_state.py`
  start_line: 1
  end_line: 86
  loc: 86
  verified_at: 2026-11-02T12:02:57Z

Ranges are MEASURED, never estimated: `start_line`/`end_line` are the file's own extent and `loc` is its line count,
read from disk at `verified_at`. A directory is never an entry; it is expanded into its modules. `note` is a short
description of the file beside the five contract fields; what changed in a file is recorded in git history and
the release notes, not in its note.

- path: `src/melder/utilities/ai_native_support_tools/system_document_view.py`
  start_line: 1
  end_line: 1423
  loc: 1423
  verified_at: 2026-10-24T22:31:53Z
  note: package-root query views with complete-state lazy index publication.

- path: `src/melder/aether/spellbook/spell_compiler/validation/strategies/duplicate_spell_name_strategy.py`
  start_line: 1
  end_line: 166
  loc: 166
  verified_at: 2026-10-24T22:31:53Z
  note: Phase-4 lookup-address uniqueness across the visible spell pool.

Package root:

- path: `src/melder/__init__.py`
  start_line: 1
  end_line: 284
  loc: 284
  verified_at: 2026-12-06T12:55:35Z
  note: runtime warnings, version metadata.
- path: `src/melder/_build_assets/_bind_guard/bind_guard.py`
  start_line: 1
  end_line: 96
  loc: 96
  verified_at: 2026-10-24T22:31:53Z
  note: hand-written loader publishing `INTERNAL_MANIFEST`; hydrates the
    committed manifest via an accelerator cache.
- path: `src/melder/_build_assets/_bind_guard/manifest/bind_guard_manifest.py`
  start_line: 1
  end_line: 679
  loc: 679
  verified_at: 2026-12-30T16:02:13Z
  note: GENERATED DURABLE BUILD ASSET holding `ENTRIES`; committed, do not
    edit by hand; 652 entries.
- path: `src/melder/_build_assets/_bind_guard/_builder.py`
  start_line: 1
  end_line: 388
  loc: 388
  verified_at: 2026-12-29T14:13:50Z
  note: package scanner and asset writer; build-time only, never imported at
    runtime.
- path: `src/melder/_build_assets/_build_asset_runner.py`
  start_line: 1
  end_line: 399
  loc: 399
  verified_at: 2026-10-24T22:31:53Z
  note: explicit regeneration entrypoint.
- path: `src/melder/system_document.py`
  start_line: 1
  end_line: 403
  loc: 403
  verified_at: 2026-10-24T22:31:53Z
  note: immutable hardcopy system-document carrier used by package-root
    agent-facing docs.
- path: `src/melder/__architecture__.py`
  start_line: 1
  end_line: 45
  loc: 45
  verified_at: 2026-10-24T22:31:53Z
  note: packaged architecture hardcopy export.
- path: `src/melder/__components__.py`
  start_line: 1
  end_line: 42
  loc: 42
  verified_at: 2026-10-24T22:31:53Z
  note: packaged components hardcopy export.
- path: `src/melder/__graph_network__.py`
  start_line: 1
  end_line: 56
  loc: 56
  verified_at: 2026-10-24T22:31:53Z
  note: packaged graph-network hardcopy export.
- path: `src/melder/__graph_details__.py`
  start_line: 1
  end_line: 49
  loc: 49
  verified_at: 2026-10-24T22:31:53Z
  note: packaged graph-details hardcopy export.

Spellbook and binding:

- path: `src/melder/aether/spellbook/spellbook.py`
  start_line: 1
  end_line: 11110
  loc: 11110
  verified_at: 2026-12-30T19:15:29Z
  note: Spellbook core and conjure pipeline; remeasured for 0.2.8344 (it read 10511).
- path: `src/melder/aether/spellbook/bind_window.py`
  start_line: 1
  end_line: 242
  loc: 242
  verified_at: 2026-12-29T19:41:11Z
  note: one record per bind window of a Spellbook, keyed by its request id (0.2.8335).
- path: `src/melder/aether/spellbook/spellbook_creation_system.py`
  start_line: 1
  end_line: 3607
  loc: 3607
  verified_at: 2026-12-30T10:31:51Z
  note: conjure and target-local resolution orchestration.
- path: `src/melder/aether/spellbook/spellbinder.py`
  start_line: 1
  end_line: 969
  loc: 969
  verified_at: 2026-12-30T16:02:13Z
  note: fluent binding adapter.
- path: `src/melder/aether/spellbook/bind/bind.py`
  start_line: 1
  end_line: 1848
  loc: 1848
  verified_at: 2026-12-30T14:18:53Z
  note: binding pipeline.
- path: `src/melder/aether/spellbook/bind/installed_packages.py`
  start_line: 1
  end_line: 461
  loc: 461
  verified_at: 2026-12-29T19:45:30Z
- path: `src/melder/aether/spellbook/bind/spell_code_digest.py`
  start_line: 1
  end_line: 1662
  loc: 1662
  verified_at: 2026-12-30T14:18:53Z
  note: `SpellCodeDigest`: the spell_id, the SHA256 of a registration target's code and data (0.2.8257).
- path: `src/melder/aether/spellbook/bind/binding_manifest.py`
  start_line: 1
  end_line: 523
  loc: 523
  verified_at: 2026-12-06T10:53:29Z
  note: `BindingManifest`: a spell's binding as a value record and its SHA256, the binding hash (0.2.8258).
- path: `src/melder/aether/spellbook/spellframe_kind/spellframe_kind.py`
  start_line: 1
  end_line: 51
  loc: 51
  verified_at: 2026-11-01T23:23:03Z
  note: `SpellframeKind` - none / category / contract, the kind a binding records (0.2.8222).
- path: `src/melder/aether/spellbook/bind/scan.py`
  start_line: 1
  end_line: 917
  loc: 917
  verified_at: 2026-12-30T16:02:13Z
  note: deferred module scan and `scan_bind` metadata replay.
- path: `src/melder/aether/spellbook/bind/spell_index.py`
  start_line: 1
  end_line: 1047
  loc: 1047
  verified_at: 2026-12-30T16:02:13Z
  note: stable index that categorizes/targets spells and holds the active selected spell.
- path: `src/melder/aether/spellbook/spell.py`
  start_line: 1
  end_line: 2278
  loc: 2278
  verified_at: 2026-12-30T16:02:13Z
  note: spell metadata and hooks.
- path: `src/melder/aether/spellbook/existence/existence.py`
  start_line: 1
  end_line: 192
  loc: 192
  verified_at: 2026-11-08T15:30:59Z
  note: existence modes.
- path: `src/melder/aether/spellbook/existence/managed_spell_mode.py`
  start_line: 1
  end_line: 118
  loc: 118
  verified_at: 2026-12-06T10:53:29Z
  note: `ManagedSpellMode`: elastic, limited_quantity, queue (0.2.8242).
- path: `src/melder/aether/spellbook/spell_types/spell_types.py`
  start_line: 1
  end_line: 135
  loc: 135
  verified_at: 2026-11-02T12:02:57Z
  note: spell type classification.

Configuration and hooks:

- path: `src/melder/aether/aether_configuration.py`
  start_line: 1
  end_line: 1055
  loc: 1055
  verified_at: 2026-12-29T14:13:50Z
  note: root logger-policy configuration for Aether.
- path: `src/melder/aether/aether_configuration_builder.py`
  start_line: 1
  end_line: 320
  loc: 320
  verified_at: 2026-12-29T14:13:50Z
  note: fluent builder for Aether root configuration.
- path: `src/melder/crystallizer/configuration/crystallizer_configuration.py`
  start_line: 1
  end_line: 1101
  loc: 1101
  verified_at: 2026-12-29T19:45:30Z
  note: crystallizer root configuration surface.
- path: `src/melder/crystallizer/configuration/crystallizer_configuration_builder.py`
  start_line: 1
  end_line: 275
  loc: 275
  verified_at: 2026-10-24T22:31:53Z
  note: standalone builder for crystallizer root policy assembly.
- path: `src/melder/mutation_research/mutation_configuration.py`
  start_line: 1
  end_line: 693
  loc: 693
  verified_at: 2026-10-24T22:31:53Z
  note: mutation-research root configuration surface.
- path: `src/melder/mutation_research/mutation_configuration_builder.py`
  start_line: 1
  end_line: 335
  loc: 335
  verified_at: 2026-10-24T22:31:53Z
  note: fluent builder for mutation-research root configuration.
- path: `src/melder/aether/spellbook/configuration/spellbook_configuration.py`
  start_line: 1
  end_line: 1479
  loc: 1479
  verified_at: 2026-10-24T22:31:53Z
  note: properties, hooks, freeze.
- path: `src/melder/aether/spellbook/configuration/system_state.py`
  start_line: 1
  end_line: 76
  loc: 76
  verified_at: 2026-11-02T12:02:57Z
  note: automatic vs dynamic.
- path: `src/melder/aether/aetheric_frame/aetheric_frame_configuration.py`
  start_line: 1
  end_line: 2035
  loc: 2035
  verified_at: 2026-12-29T14:13:50Z
  note: narrow frame posture (system state, AR flags, sharing); `frozen` marks a settled world.

SpellCompiler and validation:

- path: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py`
  start_line: 1
  end_line: 1848
  loc: 1848
  verified_at: 2026-12-30T14:18:53Z
  note: phase 3: resolves each constructor socket to provider spells (annotation matching by kind, the class-lookup
    predicate, SpellMap defaults) and records the local topology, UNRESOLVED_INPUT and AMBIGUOUS_INPUT sockets, and
    the hidden candidates of a class lookup that misses.
- path: `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_5.py`
  start_line: 1
  end_line: 780
  loc: 780
  verified_at: 2026-12-29T15:02:36Z
  note: visible dependency blueprints with publication restricted to the current compilation targets.
- path: `src/melder/aether/spellbook/spell_compiler/spell_compiler.py`
  start_line: 1
  end_line: 706
  loc: 706
  verified_at: 2026-12-22T19:04:55Z
  note: per-spell phase artifacts.
- path: `src/melder/aether/spellbook/spell_compiler/system/resolution_run_artifacts.py`
  start_line: 1
  end_line: 206
  loc: 206
  verified_at: 2026-12-22T19:04:55Z
  note: the root blueprints and system index one whole-Book resolution run builds and owns (0.2.8346).
- path: `src/melder/aether/spellbook/spell_compiler/validation/validation_system.py`
  start_line: 1
  end_line: 361
  loc: 361
  verified_at: 2026-11-07T20:43:01Z
  note: phase 4 validation.
- path: `src/melder/aether/spellbook/spell_compiler/validation/strategies/ambiguous_provider_strategy.py`
  start_line: 1
  end_line: 205
  loc: 205
  verified_at: 2026-12-30T19:15:29Z
  note: Phase-4 refusal of a single typed parameter with several providers.
- path: `src/melder/aether/spellbook/spell_compiler/validation/strategies/contract_provider_presence_strategy.py`
  start_line: 1
  end_line: 266
  loc: 266
  verified_at: 2026-12-29T19:41:11Z
  note: Phase-4 SpellContract presence check, the recheck a marked consumer's next meld runs.
- path: `src/melder/aether/spellbook/spell_compiler/system/spell_system_validation_system.py`
  start_line: 1
  end_line: 303
  loc: 303
  verified_at: 2026-12-15T22:47:30Z
  note: phase 6 validation.
- path: `src/melder/aether/spellbook/spell_compiler/spell_requirements_finder/parameter_di_shape.py`
  start_line: 1
  end_line: 96
  loc: 96
  verified_at: 2026-11-02T12:02:57Z
  note: DI shape classification.
- path: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py`
  start_line: 1
  end_line: 2209
  loc: 2209
  verified_at: 2026-12-30T19:15:29Z
  note: key-set plan lowering: site graph from steps, placement, emission, call shape.
- path: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_override_runtime.py`
  start_line: 1
  end_line: 405
  loc: 405
  verified_at: 2026-10-24T22:31:53Z
  note: per-root site-plan runtime: normal plan and one plan per override key set.
- path: `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/override_key_resolver.py`
  start_line: 1
  end_line: 334
  loc: 334
  verified_at: 2026-10-24T22:31:53Z
  note: override key grammar, ranks, P1 cuts and conflicts over a site graph.

Aether and frames:

- path: `src/melder/aether/aether.py`
  start_line: 1
  end_line: 3190
  loc: 3190
  verified_at: 2026-12-29T22:04:32Z
  note: global singleton, frame registry and the noncreating frame lookups (0.2.8208); the two frame doors' plane
    claims, births only (0.2.8340), a birth inside a plane session nested under it (0.2.8341); its always-present
    fields read with no guard (0.2.8342; it read 3109).
- path: `src/melder/aether/aether_utility_system.py`
  start_line: 1
  end_line: 495
  loc: 495
  verified_at: 2026-10-24T22:31:53Z
  note: process-wide utility/logging provider host.
- path: `src/melder/crystallizer/crystallizer.py`
  start_line: 1
  end_line: 3286
  loc: 3286
  verified_at: 2026-12-30T19:15:29Z
  note: hosted crystallizer root owned by Aether (owns three same-rank
    children since the 2026-07-10 decomposition: the record, the asset system,
    and the loader - see "Persistence Subsystem Topology" below).
- path: `src/melder/crystallizer/crystals/spell_crystal.py`
  start_line: 1
  end_line: 1576
  loc: 1576
  verified_at: 2026-12-30T16:02:13Z
  note: bind-signature CARRIER for one spell version.
- path: `src/melder/crystallizer/persistence/persistence_profile.py`
  start_line: 1
  end_line: 1532
  loc: 1532
  verified_at: 2026-12-29T14:13:50Z
  note: the record: custody keyed by custody key (per frame under per-frame spell ids,
    0.2.8214), recording and checkpoint capture.
- path: `src/melder/crystallizer/crystal_loader_system/restore_engine.py`
  start_line: 1
  end_line: 3817
  loc: 3817
  verified_at: 2026-12-30T19:15:29Z
  note: staged restore driver; reports a recorded frame posture it did not apply (0.2.8340); `_posture_frame` types
    its posture (0.2.8342); remeasured for 0.2.8359 (GitHub #499; it read 3195).
- path: `src/melder/crystallizer/crystal_loader_system/crystal_loader_system.py`
  start_line: 1
  end_line: 552
  loc: 552
  verified_at: 2026-12-29T12:51:58Z
  note: the two load verbs; each holds its Aetheric Mediator claim around its LoadGate span (0.2.8340).
- path: `src/melder/utilities/synchronization/load_gate.py`
  start_line: 1
  end_line: 558
  loc: 558
  verified_at: 2026-12-19T22:08:40Z
  note: the LoadGate: one load's span, its worker cohort, and the read-only admission query (0.2.8340).
- path: `src/melder/crystallizer/crystal_loader_system/graft_runner.py`
  start_line: 1
  end_line: 803
  loc: 803
  verified_at: 2026-12-30T16:02:13Z
  note: spell-index graft driver.
- path: `src/melder/crystallizer/crystal_analysis/conduit_hierarchy.py`
  start_line: 1
  end_line: 264
  loc: 264
  verified_at: 2026-10-24T22:31:53Z
- path: `src/melder/crystallizer/crystal_analysis/preflight/conduit_hierarchy_strategy.py`
  start_line: 1
  end_line: 44
  loc: 44
  verified_at: 2026-10-24T22:31:53Z
- path: `src/melder/crystallizer/synthetic_module.py`
  start_line: 1
  end_line: 1673
  loc: 1673
  verified_at: 2026-10-25T12:02:52Z
  note: live in-memory module embodiment for crystallized code.
- path: `src/melder/mutation_research/mutation_research.py`
  start_line: 1
  end_line: 4049
  loc: 4049
  verified_at: 2026-12-29T19:41:11Z
  note: hosted mutation-research root owned by Aether (ResearchSet registry + composition emission).
- path: `src/melder/mutation_research/research_set/grouped_research_node.py`
  start_line: 1
  end_line: 488
  loc: 488
  verified_at: 2026-10-24T22:31:53Z
  note: `GroupedResearchNode`, the composition node of the formal research record.
- path: `src/melder/mutation_research/research_set/network_versioner.py`
  start_line: 1
  end_line: 519
  loc: 519
  verified_at: 2026-11-17T12:30:19Z
  note: `NetworkVersioner`, part of the formal research record.
- path: `src/melder/mutation_research/research_set/research_composition_view.py`
  start_line: 1
  end_line: 235
  loc: 235
  verified_at: 2026-11-17T12:30:19Z
  note: `ResearchCompositionView`, the research composition as references for the twin (#331).
- path: `src/melder/mutation_research/research_set/research_journal.py`
  start_line: 1
  end_line: 479
  loc: 479
  verified_at: 2026-11-17T12:30:19Z
  note: `ResearchJournal`, part of the formal research record.
- path: `src/melder/mutation_research/research_set/research_lane.py`
  start_line: 1
  end_line: 1103
  loc: 1103
  verified_at: 2026-11-17T12:30:19Z
  note: `ResearchLane` with `LaneState` and `LaneType`, part of the formal research record.
- path: `src/melder/mutation_research/research_set/research_node.py`
  start_line: 1
  end_line: 412
  loc: 412
  verified_at: 2026-10-24T22:31:53Z
  note: `ResearchNode`, part of the formal research record.
- path: `src/melder/mutation_research/research_set/research_set.py`
  start_line: 1
  end_line: 2846
  loc: 2846
  verified_at: 2026-12-29T19:41:11Z
  note: `ResearchSet`, the facade of the formal research record.
- path: `src/melder/mutation_research/research_set/residence_registry.py`
  start_line: 1
  end_line: 466
  loc: 466
  verified_at: 2026-11-17T12:30:19Z
  note: `ResidenceRegistry`, part of the formal research record.
- path: `src/melder/mutation_research/research_set/transition_entry.py`
  start_line: 1
  end_line: 564
  loc: 564
  verified_at: 2026-11-01T23:23:03Z
  note: `TransitionEntry` with `TransitionAct`, part of the formal research record.
- path: `src/melder/aether/aetheric_frame/aetheric_frame.py`
  start_line: 1
  end_line: 1322
  loc: 1322
  verified_at: 2026-12-29T14:13:50Z
  note: per-frame state and control plane.
- path: `src/melder/aether/aetheric_frame/spell_id_registry.py`
  start_line: 1
  end_line: 225
  loc: 225
  verified_at: 2026-12-09T22:33:48Z
  note: `SpellIdRegistry`: which Spellbook owns each spell_id in one uniqueness scope (0.2.8327).

Aetheric mediator plane (WIRED - FRAME_CREATE LIVE until 0.2.8340; since 0.2.8340 FRAME_CREATE, CHECKPOINT_LOAD and
FORMATION_LOAD LIVE; nesting since 0.2.8341; held by Aether):

- path: `src/melder/aether/aetheric_mediator/mediator.py`
  start_line: 1
  end_line: 1259
  loc: 1259
  verified_at: 2026-12-19T23:39:29Z
  note: plane root; constructed, owned, and cleaned by Aether and live for
    frame births and, since 0.2.8340, the crystallizer's two load verbs; since 0.2.8341 `begin(existing_request_id=)`
    nests a call under an open session and `get_active_session` replaces `has_any_active_session` (it read 1223).
- path: `src/melder/aether/aetheric_mediator/nested_transaction_joiner.py`
  start_line: 1
  end_line: 168
  loc: 168
  verified_at: 2026-12-20T08:32:58Z
  note: `NestedTransactionJoiner`, the plane's nesting rules: a joined call's plan claimed into its session, never
    waiting (new at 0.2.8341, GitHub #382; its typing-only imports under TYPE_CHECKING at 0.2.8342, it read 166).
- path: `src/melder/aether/aetheric_mediator/claim_table.py`
  start_line: 1
  end_line: 775
  loc: 775
  verified_at: 2026-12-19T23:39:29Z
  note: atomic mode-aware scope-claim table (leaf); `try_extend`, the never-waiting extension, since 0.2.8341 (it
    read 714).
- path: `src/melder/aether/aetheric_mediator/admission_orchestrator.py`
  start_line: 1
  end_line: 377
  loc: 377
  verified_at: 2026-12-19T23:39:29Z
  note: serialized admission decision point; `extend`, a joined call's extension under the same lock, since
    0.2.8341 (it read 329).
- path: `src/melder/aether/aetheric_mediator/transaction_session.py`
  start_line: 1
  end_line: 1099
  loc: 1099
  verified_at: 2026-11-01T23:23:03Z
  note: live transaction span, joins, inverses, outcome policy.
- path: `src/melder/aether/aetheric_mediator/information_registry.py`
  start_line: 1
  end_line: 1063
  loc: 1063
  verified_at: 2026-11-02T12:02:57Z
  note: fact baselines plus live activity indexes.
- path: `src/melder/aether/aetheric_mediator/strategy_builder.py`
  start_line: 1
  end_line: 310
  loc: 310
  verified_at: 2026-10-24T22:31:53Z
  note: transaction type to strategy class registry.
- path: `src/melder/aether/aetheric_mediator/transaction_strategy.py`
  start_line: 1
  end_line: 212
  loc: 212
  verified_at: 2026-10-24T22:31:53Z
  note: the per-family dispatch ABC; owns scope proportionality.
- path: `src/melder/aether/aetheric_mediator/identity.py`
  start_line: 1
  end_line: 347
  loc: 347
  verified_at: 2026-12-19T22:08:40Z
  note: claimant identity; caller-owned, borrowed by the plane; one actor on one thread (its contract since
    0.2.8340).
- path: `src/melder/aether/aetheric_mediator/claim_mode.py`
  start_line: 1
  end_line: 206
  loc: 206
  verified_at: 2026-11-02T12:02:57Z
  note: claim vocabulary and the static compatibility matrix.
- path: `src/melder/aether/aetheric_mediator/scope_keys.py`
  start_line: 1
  end_line: 199
  loc: 199
  verified_at: 2026-11-01T23:23:03Z
  note: canonical scope-key builders over the `ScopePrefix` vocabulary.
- path: `src/melder/aether/aetheric_mediator/transaction_type.py`
  start_line: 1
  end_line: 130
  loc: 130
  verified_at: 2026-12-19T22:08:40Z
  note: closed transaction vocabulary (PROVISIONAL membership); three members have live submitters since 0.2.8340.
- path: `src/melder/aether/aetheric_mediator/transaction_request.py`
  start_line: 1
  end_line: 576
  loc: 576
  verified_at: 2026-10-24T22:31:53Z
  note: frozen pre-admission record plus the value-only metadata guard.
- path: `src/melder/aether/aetheric_mediator/staged_transaction.py`
  start_line: 1
  end_line: 334
  loc: 334
  verified_at: 2026-10-24T22:31:53Z
  note: post-admission record consumed by commit hooks and reporting.
- path: `src/melder/aether/aetheric_mediator/admission_result.py`
  start_line: 1
  end_line: 340
  loc: 340
  verified_at: 2026-11-02T12:02:57Z
  note: admission verdict; evidence, never a bare bool.
- path: `src/melder/nexus/nexus.py`
  start_line: 1
  end_line: 4022
  loc: 4022
  verified_at: 2026-12-29T19:41:11Z
  note: public AR singleton root.
- path: `src/melder/nexus/frame_descriptor_manager.py`
  start_line: 1
  end_line: 871
  loc: 871
  verified_at: 2026-10-24T22:31:53Z
  note: frame-scoped descriptor and canonical-record owner.
- path: `src/melder/nexus/frame_acl_manager.py`
  start_line: 1
  end_line: 814
  loc: 814
  verified_at: 2026-10-24T22:31:53Z
  note: frame-local ACL container and profile manager.
- path: `src/melder/nexus/nexus_frame_manager.py`
  start_line: 1
  end_line: 1206
  loc: 1206
  verified_at: 2026-12-29T19:41:11Z
  note: Nexus-managed frame registry and topology owner.
- path: `src/melder/nexus/nexus_frame_builder.py`
  start_line: 1
  end_line: 268
  loc: 268
  verified_at: 2026-10-24T22:31:53Z
  note: fluent authored-frame builder for Nexus-managed frames.
- path: `src/melder/nexus/rift/rift.py`
  start_line: 1
  end_line: 1508
  loc: 1508
  verified_at: 2026-12-29T19:41:11Z
  note: live Rift runtime object.
- path: `src/melder/nexus/rift/frame_link/frame_link_contract.py`
  start_line: 1
  end_line: 301
  loc: 301
  verified_at: 2026-12-29T19:41:11Z
  note: per-frame ACL selection contract for one Rift/frame pair.
- path: `src/melder/nexus/rift/frame_link/frame_link.py`
  start_line: 1
  end_line: 256
  loc: 256
  verified_at: 2026-11-08T16:21:51Z
  note: view-safe frame target entry the viewers build on demand.
- path: `src/melder/nexus/rift/rift_gate/rift_gate.py`
  start_line: 1
  end_line: 659
  loc: 659
  verified_at: 2026-11-09T11:20:47Z
  note: per-Rift admission/drain gate, one ticket per thread inside.
- path: `src/melder/nexus/rift/rift_gate_controller/rift_gate_controller.py`
  start_line: 1
  end_line: 354
  loc: 354
  verified_at: 2026-11-09T11:20:47Z
  note: Nexus-owned coordinator for per-Rift gates.
- path: `src/melder/nexus/rift/frame_viewer/frame_viewer.py`
  start_line: 1
  end_line: 6717
  loc: 6717
  verified_at: 2026-11-09T11:20:47Z
  note: Rift-backed public viewer host.
- path: `src/melder/nexus/rift/frame_viewer/view_multiframe.py`
  start_line: 1
  end_line: 3134
  loc: 3134
  verified_at: 2026-10-24T22:31:53Z
  note: cross-frame descriptor viewer helper.
- path: `src/melder/nexus/rift/frame_viewer/view_frame.py`
  start_line: 1
  end_line: 2647
  loc: 2647
  verified_at: 2026-10-24T22:31:53Z
  note: frame-local viewer helper.
- path: `src/melder/nexus/rift/frame_viewer/view_conduit.py`
  start_line: 1
  end_line: 1929
  loc: 1929
  verified_at: 2026-10-24T22:31:53Z
  note: conduit-local viewer helper.
- path: `src/melder/nexus/rift/frame_viewer/view_spell.py`
  start_line: 1
  end_line: 3145
  loc: 3145
  verified_at: 2026-10-24T22:31:53Z
  note: spell-local viewer helper.
- path: `src/melder/nexus/rift/frame_viewer/static_frame_viewer.py`
  start_line: 1
  end_line: 355
  loc: 355
  verified_at: 2026-12-29T14:13:50Z
  note: static-room viewer overlay.
- path: `src/melder/nexus/rift/rift_space/rift_space.py`
  start_line: 1
  end_line: 1073
  loc: 1073
  verified_at: 2026-11-09T11:20:47Z
  note: base room/workspace object.
- path: `src/melder/nexus/rift/rift_space/event_system/rift_event_system.py`
  start_line: 1
  end_line: 290
  loc: 290
  verified_at: 2026-10-24T22:31:53Z
  note: room-local event publication system.
- path: `src/melder/nexus/rift/rift_space/event_system/rift_event.py`
  start_line: 1
  end_line: 166
  loc: 166
  verified_at: 2026-10-24T22:31:53Z
  note: immutable room-local event object.
- path: `src/melder/nexus/rift/rift_space/static_rift_space.py`
  start_line: 1
  end_line: 142
  loc: 142
  verified_at: 2026-10-24T22:31:53Z
  note: static room type.
- path: `src/melder/nexus/rift/rift_space/codegen_rift_space.py`
  start_line: 1
  end_line: 189
  loc: 189
  verified_at: 2026-12-17T13:28:08Z
  note: codegen room type; owns its CodegenSystem and, since 0.2.8338, its RiftDevOpsSystem.
- path: `src/melder/nexus/rift/rift_space/capability_rift_space.py`
  start_line: 1
  end_line: 182
  loc: 182
  verified_at: 2026-12-17T14:48:54Z
  note: broad manual non-codegen room type; owns its RiftDevOpsSystem since 0.2.8338.
- path: `src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py`
  start_line: 1
  end_line: 334
  loc: 334
  verified_at: 2026-12-17T14:48:54Z
  note: the room-owned DevOps system behind the DevOps commands (0.2.8338, GitHub #380).
- path: `src/melder/nexus/rift/rift_space/workstation.py`
  start_line: 1
  end_line: 1134
  loc: 1134
  verified_at: 2026-11-09T11:20:47Z
  note: room-local binding canvas.
- path: `src/melder/nexus/rift/rift_space/memory_system/rift_memory_system.py`
  start_line: 1
  end_line: 435
  loc: 435
  verified_at: 2026-10-24T22:31:53Z
  note: room-local memory sequencing and callback hub.
- path: `src/melder/nexus/rift/rift_space/memory_system/rift_memory.py`
  start_line: 1
  end_line: 135
  loc: 135
  verified_at: 2026-10-24T22:31:53Z
  note: immutable room-memory record object.
- path: `src/melder/nexus/rift/command_system/command_system.py`
  start_line: 1
  end_line: 2320
  loc: 2320
  verified_at: 2026-12-17T14:48:54Z
  note: shared room-local command surface; the two DevOps commands since 0.2.8338.
- path: `src/melder/nexus/rift/command_system/static_command_system.py`
  start_line: 1
  end_line: 810
  loc: 810
  verified_at: 2026-12-11T12:26:29Z
  note: static command posture.
- path: `src/melder/nexus/rift/command_system/capability_command_system.py`
  start_line: 1
  end_line: 1714
  loc: 1714
  verified_at: 2026-12-17T14:48:54Z
  note: capability command posture.
- path: `src/melder/nexus/rift/command_system/codegen_command_system.py`
  start_line: 1
  end_line: 2243
  loc: 2243
  verified_at: 2026-12-17T13:28:08Z
  note: codegen command posture.
- path: `src/melder/nexus/acl/builder/frame_acl_builder.py`
  start_line: 1
  end_line: 837
  loc: 837
  verified_at: 2026-12-29T19:41:11Z
  note: frame-local family draft/commit surface over view, command, and
    codegen ACL chains.
- path: `src/melder/nexus/rift/codegen_system/codegen_system.py`
  start_line: 1
  end_line: 615
  loc: 615
  verified_at: 2026-12-11T12:26:29Z
  note: internal codegen engine root owned by codegen rooms.
- path: `src/melder/nexus/rift/codegen_system/codegen_transaction_context.py`
  start_line: 1
  end_line: 293
  loc: 293
  verified_at: 2026-10-24T22:31:53Z
  note: per-call transaction context for validation/execution.
- path: `src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_builder.py`
  start_line: 1
  end_line: 282
  loc: 282
  verified_at: 2026-12-11T12:26:29Z
  note: live namespace builder for codegen transactions.
- path: `src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_configuration.py`
  start_line: 1
  end_line: 397
  loc: 397
  verified_at: 2026-10-25T10:22:33Z
  note: namespace policy/configuration payload.
- path: `src/melder/nexus/rift/codegen_system/validation/codegen_validator.py`
  start_line: 1
  end_line: 277
  loc: 277
  verified_at: 2026-10-24T22:31:53Z
  note: orchestrated codegen validation surface.
- path: `src/melder/nexus/rift/codegen_system/validation/codegen_validation_result.py`
  start_line: 1
  end_line: 310
  loc: 310
  verified_at: 2026-10-24T22:31:53Z
  note: validator-owned result object.
- path: `src/melder/nexus/rift/codegen_system/validation/codegen_validation_reporter.py`
  start_line: 1
  end_line: 103
  loc: 103
  verified_at: 2026-10-24T22:31:53Z
  note: public payload formatter for validation results.
- path: `src/melder/nexus/rift/codegen_system/execution/codegen_compiler.py`
  start_line: 1
  end_line: 170
  loc: 170
  verified_at: 2026-12-11T12:26:29Z
  note: compile step for accepted codegen requests.
- path: `src/melder/nexus/rift/codegen_system/execution/codegen_executor.py`
  start_line: 1
  end_line: 215
  loc: 215
  verified_at: 2026-12-11T12:26:29Z
  note: execution step for compiled codegen requests.
- path: `src/melder/nexus/rift/codegen_system/execution/codegen_execution_result.py`
  start_line: 1
  end_line: 437
  loc: 437
  verified_at: 2026-12-11T12:26:29Z
  note: executor-owned result object.
- path: `src/melder/nexus/rift/codegen_system/observability/codegen_monitor.py`
  start_line: 1
  end_line: 182
  loc: 182
  verified_at: 2026-10-24T22:31:53Z
  note: room-local codegen event publisher/monitor.
- path: `src/melder/nexus/rift/codegen_system/observability/codegen_event_publisher.py`
  start_line: 1
  end_line: 248
  loc: 248
  verified_at: 2026-10-24T22:31:53Z
  note: room-event publisher for codegen lifecycle signals.
- path: `src/melder/aether/aetheric_frame/conduit_cloud.py`
  start_line: 1
  end_line: 1244
  loc: 1244
  verified_at: 2026-12-30T19:15:29Z
  note: dynamic conduit registry.
- path: `src/melder/aether/conduit/conduit_cluster.py`
  start_line: 1
  end_line: 1971
  loc: 1971
  verified_at: 2026-12-30T19:15:29Z
  note: cluster auto-sharing.
- path: `src/melder/aether/conduit/creations/cluster_creations.py`
  start_line: 1
  end_line: 304
  loc: 304
  verified_at: 2026-10-25T12:41:30Z
  note: a member root's facade over the cluster's team store.

Introspection and tooling:

- path: `src/melder/aether/spellbook/spell_compiler/spell_examiner/spell_examiner.py`
  start_line: 1
  end_line: 242
  loc: 242
  verified_at: 2026-10-24T22:31:53Z
  note: registry-backed `general` / `detailed` profile facade.
- path: `src/melder/aether/spellbook/spell_compiler/spell_examiner/profiles/general_profile.py`
  start_line: 1
  end_line: 190
  loc: 190
  verified_at: 2026-10-24T22:31:53Z
  note: general spell profile.
- path: `src/melder/aether/spellbook/spell_compiler/spell_examiner/profiles/detailed_profile.py`
  start_line: 1
  end_line: 592
  loc: 592
  verified_at: 2026-10-24T22:31:53Z
  note: detailed spell profile.
- path: `src/melder/aether/spellbook/spell_compiler/profiles/resolution_profile.py`
  start_line: 1
  end_line: 515
  loc: 515
  verified_at: 2026-10-24T22:31:53Z
  note: resolution profile.

Conduit runtime:

- path: `src/melder/aether/conduit/conduit.py`
  start_line: 1
  end_line: 9849
  loc: 9849
  verified_at: 2026-12-30T16:02:13Z
  note: conduit lifecycle and meld facade; remeasured for 0.2.8344 (it read 8968).
- path: `src/melder/aether/conduit/conduit_pool.py`
  start_line: 1
  end_line: 165
  loc: 165
  verified_at: 2026-10-24T22:31:53Z
  note: root-owned lesser pool.
- path: `src/melder/aether/conduit/conduit_state/conduit_state.py`
  start_line: 1
  end_line: 119
  loc: 119
  verified_at: 2026-11-02T12:02:57Z
  note: conduit state enum.
- path: `src/melder/aether/conduit/conduit_ward/conduit_ward.py`
  start_line: 1
  end_line: 5579
  loc: 5579
  verified_at: 2026-12-30T19:15:29Z
  note: contracts and lineage.
- path: `src/melder/aether/conduit/conduit_ward/policies/policies.py`
  start_line: 1
  end_line: 107
  loc: 107
  verified_at: 2026-12-30T16:02:13Z
  note: policy enum.
- path: `src/melder/aether/conduit/conduit_ward/permissions/permissions.py`
  start_line: 1
  end_line: 109
  loc: 109
  verified_at: 2026-12-30T16:02:13Z
  note: permission enum.
- path: `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py`
  start_line: 1
  end_line: 3880
  loc: 3880
  verified_at: 2026-12-30T16:02:13Z
  note: ownership transfer.

Resolution and creations:

- path: `src/melder/aether/conduit/creations/managed_spell_quantity.py`
  start_line: 1
  end_line: 1123
  loc: 1123
  verified_at: 2026-12-29T15:02:36Z
  note: the managed pool: an `AbstractElasticPool` of one managed version's idle objects, its count, reserve,
    put_back, abandon, adopt, destroy and cleanup (0.2.8243); an elastic pool sized by its binding's retention
    settings (0.2.8322).
- path: `src/melder/aether/conduit/creations/release_managed_spell.py`
  start_line: 1
  end_line: 686
  loc: 686
  verified_at: 2026-10-24T22:31:53Z
  note: the Aether-owned release registry: class-keyed copy-on-write maps, release, managed, release_all,
    describe and the cold resolver (0.2.8244).
- path: `src/melder/aether/conduit/creations/managed_spell_lease.py`
  start_line: 1
  end_line: 161
  loc: 161
  verified_at: 2026-10-24T22:31:53Z
  note: one leased managed object and its pool.
- path: `src/melder/aether/conduit/meld/meld.py`
  start_line: 1
  end_line: 3388
  loc: 3388
  verified_at: 2026-12-30T19:15:29Z
  note: meld orchestration.
- path: `src/melder/aether/conduit/meld/creation_context/creation_context.py`
  start_line: 1
  end_line: 314
  loc: 314
  verified_at: 2026-12-29T14:13:50Z
  note: compiled execution lanes and runtime dispatch.
- path: `src/melder/aether/conduit/meld/contracts/spell_map.py`
  start_line: 1
  end_line: 388
  loc: 388
  verified_at: 2026-12-11T12:26:29Z
  note: SpellMap descriptor.
- path: `src/melder/aether/conduit/meld/contracts/spell_contract.py`
  start_line: 1
  end_line: 355
  loc: 355
  verified_at: 2026-12-29T19:41:11Z
  note: SpellContract descriptor.
- path: `src/melder/aether/conduit/creations/creations.py`
  start_line: 1
  end_line: 2083
  loc: 2083
  verified_at: 2026-12-29T14:13:50Z
  note: instance registry.
- path: `src/melder/aether/conduit/creations/conduit_creations.py`
  start_line: 1
  end_line: 134
  loc: 134
  verified_at: 2026-10-24T22:31:53Z
  note: conduit/root specialization seam over the generic creations store.
- path: `src/melder/aether/conduit/spell_space/spell_space.py`
  start_line: 1
  end_line: 996
  loc: 996
  verified_at: 2026-12-29T14:13:50Z
  note: spellspace scoping; lease flag and finished exits.
- path: `src/melder/aether/conduit/spell_space/spell_space_pool.py`
  start_line: 1
  end_line: 363
  loc: 363
  verified_at: 2026-12-29T14:13:50Z
  note: spellspace pool.
- path: `src/melder/aether/conduit/spell_space/spell_space_thread_state.py`
  start_line: 1
  end_line: 328
  loc: 328
  verified_at: 2026-10-24T22:31:53Z
  note: per-thread managed spellspace stack.

Control plane:

- path: `src/melder/aether/aetheric_frame/dev_ops/dev_ops_manager.py`
  start_line: 1
  end_line: 591
  loc: 591
  verified_at: 2026-12-15T22:47:30Z
  note: dev-ops hub.
- path: `src/melder/aether/aetheric_frame/dev_ops/devops_information_registry.py`
  start_line: 1
  end_line: 1775
  loc: 1775
  verified_at: 2026-10-24T22:31:53Z
  note: frame-local topology and transaction mirror.
- path: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py`
  start_line: 1
  end_line: 2653
  loc: 2653
  verified_at: 2026-12-30T19:15:29Z
  note: lineage registry; swallows no child's error since 0.2.8343, tests no field for None since 0.2.8344, and
  gives public reads of its lineages and topologies since 0.2.8345 (it read 2398).
- path: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py`
  start_line: 1
  end_line: 814
  loc: 814
  verified_at: 2026-12-15T22:47:30Z
  note: lineage state.
- path: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_state.py`
  start_line: 1
  end_line: 138
  loc: 138
  verified_at: 2026-12-10T01:39:36Z
  note: lineage flags.
- path: `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_state_change_reason.py`
  start_line: 1
  end_line: 146
  loc: 146
  verified_at: 2026-11-02T12:02:57Z
  note: change reasons.
- path: `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py`
  start_line: 1
  end_line: 1836
  loc: 1836
  verified_at: 2026-12-15T22:47:30Z
  note: change control.
- path: `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py`
  start_line: 1
  end_line: 1462
  loc: 1462
  verified_at: 2026-12-15T22:47:30Z
  note: risk gating - open reasons per conduit, the Book flag written under its lock, the lineage-settled announcement.
- path: `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py`
  start_line: 1
  end_line: 1186
  loc: 1186
  verified_at: 2026-12-29T14:13:50Z
  note: the frame's incidents - keyed open, refresh and conversion, resolution on the RiskManager's announcement.
- path: `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident.py`
  start_line: 1
  end_line: 874
  loc: 874
  verified_at: 2026-12-29T14:13:50Z
  note: one live incident; labels refuse a resolved one.
- path: `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_record.py`
  start_line: 1
  end_line: 198
  loc: 198
  verified_at: 2026-12-17T13:28:08Z
  note: the detached, value-only incident record agents receive (0.2.8335).
- path: `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_record/change_record.py`
  start_line: 1
  end_line: 121
  loc: 121
  verified_at: 2026-12-17T13:28:08Z
  note: the frozen record of one change that ended (0.2.8335).
- path: `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py`
  start_line: 1
  end_line: 1640
  loc: 1640
  verified_at: 2026-12-29T14:13:50Z
  note: live transaction sessions; one change record at every root end.

Utilities:

- path: `src/melder/utilities/caching_system/caching_system.py`
  start_line: 1
  end_line: 1298
  loc: 1298
  verified_at: 2026-12-30T14:18:53Z
  note: release-bound creation-cache admission, the envelope's world stamp and atomic persistence.

- path: `src/melder/utilities/general_base/abstract_elastic_pool.py`
  start_line: 1
  end_line: 599
  loc: 599
  verified_at: 2026-10-24T22:31:53Z
  note: elastic pool base of both kernel pools: stretch under pressure, timed decay with catch-up, bounded trims
    outside the lock, the fixed-capacity eviction (0.2.8234).
- path: `src/melder/utilities/general_base/cleanable.py`
  start_line: 1
  end_line: 440
  loc: 440
  verified_at: 2026-11-08T16:21:51Z
  note: cleanup contract.
- path: `src/melder/utilities/synchronization/phase_scheduler.py`
  start_line: 1
  end_line: 988
  loc: 988
  verified_at: 2026-10-24T22:31:53Z
  note: phase orchestration.
- path: `src/melder/utilities/logger/safe_logger.py`
  start_line: 1
  end_line: 699
  loc: 699
  verified_at: 2026-10-24T22:31:53Z
  note: logger adapter.
- path: `src/melder/utilities/ai_native_support_tools/protocol_crafter.py`
  start_line: 1
  end_line: 2734
  loc: 2734
  verified_at: 2026-12-06T12:28:20Z
  note: protocol generation and bounded interface-file maintenance utility.
- path: `src/melder/utilities/helpers/id_builder.py`
  start_line: 1
  end_line: 173
  loc: 173
  verified_at: 2026-12-06T12:28:20Z
  note: id generation.
- path: `src/melder/utilities/helpers/ulid_factory.py`
  start_line: 1
  end_line: 503
  loc: 503
  verified_at: 2026-12-11T12:26:29Z
  note: `new_ulid` and `ULID_Factory`: 26-character Crockford ULIDs, encoded by character pairs (0.2.8320).
- path: `src/melder/utilities/helpers/init_helpers.py`
  start_line: 1
  end_line: 145
  loc: 145
  verified_at: 2026-10-24T22:31:53Z
  note: logger resolution.
- path: `src/melder/utilities/custom_exceptions/managed_spell_exhausted_error.py`
  start_line: 1
  end_line: 174
  loc: 174
  verified_at: 2026-10-24T22:31:53Z
  note: `ManagedSpellExhaustedError`, a MeldExecutionError raised before a refused managed meld builds
    anything (0.2.8243).
- path: `src/melder/utilities/custom_exceptions/spell_id_collision_error.py`
  start_line: 1
  end_line: 106
  loc: 106
  verified_at: 2026-12-06T12:58:10Z
  note: `SpellIdCollisionError`, the RuntimeError the duplicate spell-ID guard raises, carrying `spell_id`
    (0.2.8324).
- path: `src/melder/utilities/custom_exceptions/spellbook_validation_error.py`
  start_line: 1
  end_line: 516
  loc: 516
  verified_at: 2026-12-29T19:41:11Z
  note: `SpellbookValidationError`.

## Diagrams
### Creation Cache Compatibility
```text
bundle -> checksum (0.2.8363) -> format/release/interpreter admission -> compatible payloads -> existing context loading
                                           -> cold store -> normal planning -> fresh stamped bundle
```

```mermaid
flowchart LR
  B[Persisted creation bundle] --> G[Checksum, then format, Melder release and Python tag checks]
  G -->|Compatible| H[Existing context loading]
  G -->|Incompatible| C[Empty cache]
  C --> P[Normal creation planning]
  P --> W[Fresh release-stamped bundle]
```

### Named Scope Discovery and Replay
```text
create(name) -> attach -> Cloud + dynamic record + Nexus -> active named lesser
cleanup -> dispose descendants -> retire name/record -> clear/detach -> ready pool
checkpoint -> fold surviving carriers -> validate ancestry -> new root and lesser IDs
```

```mermaid
flowchart LR
  A[Acquire named lesser] --> C[Cloud named directory]
  A --> R[Dynamic structural twin with ancestry]
  A --> N[Nexus published scope]
  A --> D[Cleanup and named retirement]
  D --> P[Unnamed ready pool]
  R --> F[Fold and validate hierarchy]
  F --> B[Replay root then lesser parents with fresh IDs]
  B --> A
```

### Pooled Hook Lifecycle
```text
root-owned baseline -> scope lease -> dispose creations -> restore temporary hooks -> idle pool
                                                                  next acquisition -> owner selection
```

```mermaid
flowchart LR
  R[Root-owned shared baseline] --> L[Active scope with optional local hooks]
  L --> D[Dispose current creations]
  D --> H[Restore hooks only when modified]
  H --> P[Publish ready scope to pool]
  P --> A[Acquire next lease]
  A --> O[Space adopts owner-local hooks when present]
  O --> L
```

### Bind Lifecycle
```text
Book admission -> capture stages -> pre(reference) -> native Spell construction
 -> activation(Spell) -> profile/publication -> post(Spell) -> transaction completion
```

```mermaid
flowchart LR
  B[Book: admit and capture] --> P[Bind: pre reference checks]
  P --> C[Bind: construct Spell]
  C --> A[Bind: activation receives Spell]
  A --> R[Book: profile, register, publish]
  R --> H[Bind: captured post callbacks]
  H --> T[Existing transaction completion]
```

### Incident Lifecycle Diagram
The 0.2.8335 incident path (Sequence: Incident Lifecycle). Producers open; only the RiskManager's announcement
resolves; agents read records through a Nexus room's `devops_list_incidents` and run owed checks through a capability
or codegen room's `devops_validate_pending` (0.2.8338; a codegen room's alone until 0.2.8339). Dashed: the post-open
check, which hands the IncidentManager an announcement the producer's open may have missed.
```text
producer (late bind | notch | meld gate | validate_resolution | transfer)
   | 1. Book pin, dependents (dependents_of, kept with an open reason), root cause
   v
IncidentManager.open_broken_spell_incident / open_validation_required_incident / create_incident
   |                                   (leaf lock; one keyed incident per (Book, lineage))
   +.. 3. lineage_has_open_reason(Book, lineage)? no -> on_lineage_settled(Book, lineage, "validated")
   v
open / acknowledged / suppressed  --- agents: a room's devops_list_incidents -> Conduit._list_incidents
   |                                          -> IncidentRecord (detached)
   | check passes (a meld, or a room's devops_validate_pending -> Conduit._validate_pending)
   |   -> verdict published -> RiskManager reason closes -> flag written under its lock
   v
RiskManager._announce (lock released) -> IncidentManager.on_lineage_settled
   | "validated": the Book's incidents of the lineage, dependents excepted
   | "removed":   the Book's (or every Book's) incidents of every kind
   v
resolved (resolved_by validated | removed | root_resolved for the root's dependents); 256 kept per frame
```

```mermaid
flowchart TD
  P[Producer: late bind, notch, meld gate, validate_resolution, transfer]
  O[IncidentManager: open or refresh or convert]
  P -->|pin, dependents, root cause| O
  O -.->|post-open check: no open reason| S[IncidentManager.on_lineage_settled]
  O --> U[Unresolved incident]
  U -->|room command devops_list_incidents| R[IncidentRecord, detached]
  C[Check passes - a meld or devops_validate_pending: verdict published]
  C --> K[RiskManager: reason closes, flag written under its lock]
  K -->|announce with lock released| S
  S --> D[Resolved: validated, removed or root_resolved]
```

### Scoped Purge
```text
Conduit / SpellSpace -> shared discovery -> concrete Meld: authorize -> Creations: lock + retire -> dispose
                        (a spell_id: that version, active or parked, owned or borrowed)
Creations: the spell_id's shelf -> every binding's slot, newest filed first -> each slot's own disposal record
```

```mermaid
flowchart LR
  C[Conduit or SpellSpace] --> L[Meld: inspect class or use explicit selectors; a spell_id reaches a parked version]
  L --> M[ConduitMeld or SpellSpaceMeld: scope authority]
  M --> S[Creations: retire every slot on the spell_id's shelf, or one object, under writer locks]
  S --> D[Each slot's own disposal record, after lock release]
```

### Registration Capability Foundation
```text
bind / bind_inactive -> Bind bool admission -> Spell.resolvable (a binding-manifest field, 0.2.8258)
                                                     |
                                          spellbook descriptions
(the spell_id is the target's code and does not depend on resolvable since 0.2.8257)
```

```mermaid
flowchart LR
  B[Active or inactive bind] --> V[Bind: validate the bool]
  V --> S[Spell: immutable per-version capability]
  S --> D[Spellbook descriptions]
```

This diagram describes the registration boundary. Compiler selection preserves reference-only
required inputs through both plan variants. Direct runtime admission refuses False; ordinary supplied
inputs use existing execution, Nexus exposes references, and durable replay preserves the capability.

### Unresolved Input Resolution
```text
conjure: typed parameter, no provider -> UNRESOLVED_INPUT socket -> Phase-4 warning (conjure succeeds;
         listed only by conjure(validation_warnings=True))
         class lookup whose class is bound only under a spellframe or a binding name (0.2.8281)
             -> UNRESOLVED_INPUT socket + hidden candidates -> Phase-4 error HIDDEN_PROVIDER
                (conjure, a late bind and every meld refused, override or not)
         SpellContract with no provider -> SPELL_CONTRACT socket without a dependency; the same error, naming the contract
meld:    value supplied -> constructor receives it
         value missing  -> UnresolvedInputError (a MeldExecutionError) before construction
                           (naming where the class is bound, when it is)
bind:    matching provider added later -> consumer re-resolves -> normal dependency edge
         framed or named provider of the class added later -> type key announced -> refused at the next meld
```

```mermaid
flowchart LR
  C[Conjure: no registered provider] --> U[UNRESOLVED_INPUT socket]
  U --> I[Phase-4 warning; reported only with validation_warnings=True; conjure continues]
  U --> M{Meld supplies the value?}
  M -->|Yes| K[Constructor receives it]
  M -->|No| E[UnresolvedInputError before construction]
  B[Later matching bind] --> R[Re-resolve to a normal edge]
  U --> R
  H[Class bound only under a spellframe or a binding name] --> HU[UNRESOLVED_INPUT socket with hidden candidates]
  HU --> HP[Phase-4 error HIDDEN_PROVIDER: conjure, late bind and every meld refused]
  F[Later framed bind, notch or grant of the class] --> T[Type key announced]
  T --> HP
```

### Override Key-Set Plans
```text
meld(override) -> key tuple -> stored plan? -> plan(meld, ov)
                               no -> resolver -> demand (skip supplied subtrees) -> emit, compile, store
normal meld   -> normal plan (empty key set) of the same runtime
```

```mermaid
flowchart LR
  O[Override meld] --> K[Key tuple]
  K --> C{Plan stored?}
  C -->|No| R[Resolve keys, demand, emit, compile]
  R --> P[Plan]
  C -->|Yes| P
  P --> B[Build only unsupplied sites]
  N[Normal meld] --> Q[Normal plan of the same runtime]
```

### Conduit Lookup Coverage
```text
Aether lookup(frame: str = "default") -> _resolve_lookup_frame -> frame
  *_root_*            -> frame root maps              -> roots
  get_conduit_by_name -> frame ConduitCloud directory -> named roots + active named lessers
  get_conduit_by_id   -> root map snapshot, then each root ward's lineage snapshot -> any live conduit
```

```mermaid
flowchart LR
  L[Aether lookup with frame name] --> R[Frame resolver: str required]
  R --> F[Existing frame]
  F -->|root lookups| M[Root maps: roots]
  F -->|get_conduit_by_name| C[ConduitCloud: named roots and named lessers]
  F -->|get_conduit_by_id| W[Root map, then ward lineages: any live conduit]
```

### Frame Lookups
```text
find_frame(name) | get_frame(name) -> _find_registered_frame -> registry dict.get
    live frame -> borrowed frame | absent or cleaned -> None (get_frame: ValueError)
list_frame_names() -> registry dict.copy() -> live names, creation order
(no lock, no plane claim, no frame created, no regime sealed)
Spellbook(aetheric_frame=F) -> _ensure_frame(F) -> creates F when absent
conduit lookups, get_conduit_cloud -> _get_existing_frame -> creates "default" when absent; others must exist
_ensure_frame(F), F live -> F under the Aether lock (no plane claim, never waits on the plane; 0.2.8340)
_ensure_frame(F), F absent | _create_frame(F) (Nexus; a live F -> ValueError at once)
    -> no claim when the load admits the thread and it holds no plane session (an enrolled worker)
    -> thread inside a plane session (the load's own): FRAME_CREATE nested under it (0.2.8341), never waits:
       frame:F claimed into that session, or refused at once if another identity holds it
    -> otherwise FRAME_CREATE as a root: waits while a crystallizer load holds its claim, up to 30 s
    -> re-checks F under the Aether lock -> creates F (_create_frame: ValueError if F now exists)
(until 0.2.8341 a thread inside a plane session took no claim, as an enrolled worker does)
```

```mermaid
flowchart LR
  H[Host] -->|find_frame / get_frame| G[Registry: one dict.get]
  H -->|list_frame_names| L[Registry copy: live names in creation order]
  G --> Q{Live frame?}
  Q -->|yes| B[Borrowed frame, no lease]
  Q -->|no| N[None, or ValueError from get_frame]
  P[Conduit lookups, get_conduit_cloud] --> D[_get_existing_frame: default is created when absent]
  O[Spellbook construction] --> E[_ensure_frame: creates its frame when absent]
  D --> E
  E -.->|first frame only| S[Seals the regime, freezes the Aether configuration]
  E -->|frame is live| R[Returned with no plane claim, never waits on the plane]
  E -->|birth| C[FRAME_CREATE root claim: waits while a crystallizer load holds its claim]
  E -->|birth inside a plane session, 0.2.8341| K[FRAME_CREATE nested under that session: claimed or refused at once]
  E -->|birth on an enrolled worker| W[No claim: the load's claim covers it]
  X[Nexus: _create_frame] -->|birth| C
  X -->|birth inside a plane session| K
```

### Scope Exit and Pool Return
```text
with lesser: / lesser.cleanup():
  descendants -> SpellSpaces -> own store -> retire name | detach -> hooks -> pool -> raise failures
with conduit.enter_spellspace() as space:
  pop (LIFO) -> dispose space store -> reset hooks -> release (released=True) -> raise failures
  released space: meld / purge -> SpellSpaceScopeError; the next acquisition clears the flag
with root: / root.cleanup():
  ward (lesser lineage) -> SpellSpaces -> stores -> hooks -> logger -> raise failures
```

```mermaid
flowchart LR
  X[with block exit or cleanup] --> K{Scope}
  K -->|lesser| D[Descendants return first]
  D --> S[SpellSpaces, then own store]
  S --> P[Retire or detach, reset hooks, back to pool]
  K -->|root| T[Permanent teardown, logger last]
  K -->|SpellSpace| R[Dispose store, reset hooks, release sets the flag]
  P --> E[Raise the collected disposal failures]
  T --> E
  R --> E
  R -.->|kept handle| F[meld or purge refused]
```

### Managed Lease and Release
```text
meld or injection -> plan: pop the pool's idle deque -> hit: the object (no lock)
                                                     -> empty: miss: reserve -> children -> object -> adopt children
                                                        (refused: ManagedSpellExhaustedError; raised: abandon)
holder -> ReleaseManagedSpell().release(obj) -> type(obj) -> pool.put_back: resets -> append (-> trim, notify)
root teardown -> ward, SpellSpaces -> Creations.cleanup: unregister the pools -> clean them (idle objects, every
                 recorded child, out objects' included) -> the store's registry
ownership transfer -> rows carry the pool; the owner stamp follows; a failed one stamps back, discards composed pools
rebind under the same spell_id (cleanup_spell, bind) -> ensure_managed_quantity -> the same pool, new settings
```

```mermaid
flowchart LR
  M[Meld or injection] --> P{Idle object in the pool?}
  P -->|yes| O[Leased object]
  P -->|no| R[Miss: reserve a place]
  R -->|refused| X[ManagedSpellExhaustedError]
  R --> B[Build children, then the object]
  B -->|raises| A[Abandon: place back, children disposed]
  B --> O
  O --> H[Holder uses it]
  H --> L[ReleaseManagedSpell.release]
  L --> S[Resets, then back to the idle deque]
  S --> P
  T[Root teardown] --> C[Pools unregistered, then cleaned before the store's registry]
  N[Rebind under the same spell_id] -->|the pool takes the new settings| P
```

### ASCII Context Diagram (C4)
```
[User Code]
    |
    v
[Spellbook] -> [Aether (global)] -> [AethericFrame] -> [SpellExaminer Profiles]
    |               |
    |               +--> [AetherUtilitySystem]
    |               +--> [Nexus] -> [Rift] -> [RiftSpace]
    |
    v
[Conduit] -> [Meld] -> [Creations]
    |
    v
[Resolved Instances]
```

### Mermaid Context Diagram (C4)
```mermaid
graph TD
  U[User Code] --> SB[Spellbook]
  SB --> AE[Aether Singleton]
  AE --> AUS[AetherUtilitySystem]
  AE --> AF[AethericFrame]
  AE --> NX[Nexus]
  NX --> RF[Rift]
  RF --> RS[RiftSpace]
  SB --> C[Conduit]
  C --> M[Meld]
  M --> CR[Creations]
  AF --> SP[SpellExaminer Profiles]
  CR --> I[Resolved Instances]
```

### ASCII Conjure Pipeline Diagram
```
[Spellbook.conjure]
  -> validate/freeze config
  -> bind config to Aether
  -> structural tier: full hit -> replay phase 3-4 rows | else phases 1-4 (structural)
  -> phases 5-7 (foundational resolution)
  -> phases 8-11 (plan resolution, if no errors)
  -> Conduit() + hooks
  -> wire ownership into spells (active versions; parked versions get the stamp alone)
```

### Mermaid Meld Flow
```mermaid
sequenceDiagram
  participant C as Conduit
  participant M as Meld
  participant CC as CreationContext
  participant P11 as Phase-11 executor doors
  participant CR as Creations
  C->>M: meld(spell_id/input)
  M->>CC: get/build creation context
  M->>CC: execute / execute_no_hooks(meld, overrides)
  CC->>P11: no-overrides or overrides door
  P11->>CR: reuse/construct/register
  P11-->>CC: instance
  CC-->>M: instance
  M-->>C: instance
```

### Mermaid Conduit Upgrade
```mermaid
sequenceDiagram
  participant LC as Lesser Conduit
  participant G as CreationGate
  participant W as ConduitWard
  participant SB as New empty Spellbook
  participant F as AethericFrame
  LC->>G: close_and_drain()
  LC->>SB: construct with optional configuration
  LC->>W: detach former parent and prepare normal root
  LC->>SB: _conjure_existing_conduit(LC)
  SB->>SB: normal phases using existing conduit ID
  SB->>LC: attach Book, hooks and Meld/Space lookup owners
  SB->>F: register same root and publish records
  SB->>G: restore original admission
  SB->>SB: normal activation/publication tail
  SB-->>LC: same conduit, retained creation stores
```

### Ordered Disposal Data Flow
```text
Book + per-bind candidates -> Bind -> Spell list -> compiler -> Creations -> ordered calls
                                       |
                                       +-> crystal ordered values -> replay -> new Bind
```

```mermaid
flowchart LR
  B[Book candidates and priority] --> M[Bind: match and compose once]
  E[Per-bind candidates] --> M
  M --> S[Spell-owned ordered list, a binding-manifest field]
  S --> P[Compiler references]
  P --> C[Creations: ordered method calls]
  S --> V[Crystal: ordered values]
  V --> R[Replay through receiving book]
  R --> M
```

Recorded values cross a persistence boundary; runtime references do not create a second
policy source. Receiving-book order wins on replay. The order is a binding-manifest field, so a
receiving book's order keeps the spell_id, moves the binding hash and is reported in the restore's
`binding_changes` (0.2.8258).

## Information Sources
- `src/melder/aether/conduit/meld/creation_context/creation_context_factory.py`
- `src/melder/utilities/synchronization/creation_gate_controller.py`
- `src/melder/utilities/synchronization/creation_gate.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/hidden_provider_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/validation/hidden_provider_report.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/required_holes_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/topology/spell_local_topology.py`
- `src/melder/aether/spellbook/spell_compiler/system/validation/empty_collection_strategy.py`
- `src/melder/utilities/custom_exceptions/phase_execution_error.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_session.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_request/transaction_request.py`
- `src/melder/nexus/configuration/rift_access_mode.py`
- `src/melder/nexus/configuration/rift_creation_mode.py`
- `src/melder/nexus/configuration/nexus_frame_mode.py`
- `src/melder/nexus/configuration/rift_space_type.py`
- `src/melder/nexus/configuration/rift_validation_mode.py`
- `src/melder/nexus/configuration/rift_configuration.py`
- `src/melder/mutation_research/research_set/research_composition_view.py`
- `src/melder/mutation_research/research_set/research_lane.py`
- `src/melder/mutation_research/research_set/transition_entry.py`
- `src/melder/aether/aetheric_mediator/participation.py`
- `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_validity.py`
- `src/melder/aether/conduit/conduit_state/conduit_state.py`
- `src/melder/crystallizer/crystals/recorded_unit_state.py`
- `src/melder/mutation_research/mutation_research.py`
- `src/melder/aether/spellbook/spell_compiler/structural_snapshot/structural_snapshot.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/spellmap_shape_validation_strategy.py`
- `src/melder/utilities/caching_system/caching_system.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/ambiguous_provider_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/dag/socket_kind.py`
- `src/melder/aether/spellbook/spellframe_kind/spellframe_kind.py`
- `src/melder/crystallizer/crystal_loader_system/graft_runner.py`
- `src/melder/utilities/helpers/general_helpers.py`
- `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py`
- `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_override_runtime.py`
- `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/override_key_resolver.py`
- `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/strategies/generalized/hydration/generalized_hydrator.py`
- `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/strategies/generalized/compilers/generalized_manifest_no_overrides_compiler.py`
- `src/melder/utilities/helpers/signature_reflection.py`
- `src/melder/utilities/custom_exceptions/unresolved_input_error.py`
- `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_3.py`
- `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_4.py`
- `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_5.py` (0.2.8346)
- `src/melder/aether/spellbook/spell_compiler/system/resolution_run_artifacts.py` (0.2.8346)
- `src/melder/crystallizer/crystal_analysis/conduit_hierarchy.py`
- `src/melder/crystallizer/crystal_analysis/preflight/conduit_hierarchy_strategy.py`
- `README.md`
- `src/melder/__init__.py`
- `src/melder/_build_assets/_bind_guard/manifest/bind_guard_manifest.py`
- `src/melder/system_document.py`
- `src/melder/__architecture__.py`
- `src/melder/__components__.py`
- `src/melder/__graph_network__.py`
- `src/melder/__graph_details__.py`
- `src/melder/aether/aether_configuration.py`
- `src/melder/nexus/configuration/nexus_configuration.py`
- `src/melder/crystallizer/crystal_loader_system/restore_engine.py`
- `src/melder/crystallizer/crystallizer.py`
- `src/melder/crystallizer/crystals/spell_crystal.py`
- `src/melder/crystallizer/persistence/persistence_profile.py`
- `src/melder/crystallizer/persistence/record_version.py`
- `src/melder/utilities/helpers/ulid_factory.py`
- `src/melder/crystallizer/crystal_loader_system/load_admission.py`
- `src/melder/crystallizer/crystal_loader_system/load_collisions.py` (0.2.8359)
- `src/melder/crystallizer/crystal_loader_system/crystal_loader_system.py` (0.2.8340)
- `src/melder/utilities/synchronization/load_gate.py` (0.2.8340)
- `src/melder/aether/aether_utility_system.py`
- `src/melder/aether/aether_configuration_builder.py`
- `src/melder/aether/spellbook/spellbook.py`
- `src/melder/aether/spellbook/spellbinder.py`
- `src/melder/aether/spellbook/bind/bind.py`
- `src/melder/aether/spellbook/bind/spell_code_digest.py`
- `src/melder/aether/spellbook/bind/installed_packages.py` (0.2.8363)
- `src/melder/aether/spellbook/bind/binding_manifest.py`
- `src/melder/aether/spellbook/bind/scan.py`
- `src/melder/aether/spellbook/bind/spell_index.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/add_to_index_transaction_strategy.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/remove_from_index_transaction_strategy.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py`
- `src/melder/aether/spellbook/spell.py`
- `src/melder/aether/spellbook/configuration/spellbook_configuration.py`
- `src/melder/aether/spellbook/existence/existence.py`
- `src/melder/aether/spellbook/existence/managed_spell_mode.py`
- `src/melder/aether/spellbook/spell_types/spell_types.py`
- `src/melder/aether/spellbook/resolution_style_matrix.py`
- `src/melder/aether/spellbook/spell_compiler/spell_requirements_finder/parameter_di_shape.py`
- `src/melder/aether/spellbook/spell_compiler/spell_compiler.py`
- `src/melder/aether/spellbook/spell_compiler/spell_compiler_system.py`
- `src/melder/aether/spellbook/spell_compiler/validation/validation_system.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/circular_dependency_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/duplicate_spell_name_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/binding_resolution_cycle_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/validation/strategies/contract_provider_presence_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/system/spell_system_validation_system.py`
- `src/melder/aether/spellbook/spell_compiler/system/validation/cycle_detection_strategy.py`
- `src/melder/aether/spellbook/spell_compiler/system/validation/contract_graph_cycle_strategy.py`
- `src/melder/aether/aether.py`
- `src/melder/aether/aetheric_frame/aetheric_frame.py`
- `src/melder/aether/aetheric_frame/spell_id_registry.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/embargo_manager/embargo_manager.py`
- `src/melder/aether/aetheric_frame/lookup_container.py`
- `src/melder/aether/aetheric_frame/aetheric_frame_configuration.py`
- `src/melder/aether/aetheric_mediator/mediator.py`
- `src/melder/aether/aetheric_mediator/nested_transaction_joiner.py` (0.2.8341)
- `src/melder/aether/aetheric_mediator/claim_table.py`
- `src/melder/aether/aetheric_mediator/claim_mode.py`
- `src/melder/aether/aetheric_mediator/admission_orchestrator.py`
- `src/melder/aether/aetheric_mediator/admission_result.py`
- `src/melder/aether/aetheric_mediator/identity.py`
- `src/melder/aether/aetheric_mediator/information_registry.py`
- `src/melder/aether/aetheric_mediator/scope_keys.py`
- `src/melder/aether/aetheric_mediator/staged_transaction.py`
- `src/melder/aether/aetheric_mediator/strategy_builder.py`
- `src/melder/aether/aetheric_mediator/transaction_request.py`
- `src/melder/aether/aetheric_mediator/transaction_session.py`
- `src/melder/aether/aetheric_mediator/transaction_strategy.py`
- `src/melder/aether/aetheric_mediator/transaction_type.py`
- `src/melder/aether/aetheric_mediator/strategies/frame_create_transaction_strategy.py` (0.2.8340)
- `src/melder/aether/aetheric_mediator/strategies/checkpoint_load_transaction_strategy.py` (0.2.8340)
- `src/melder/aether/aetheric_mediator/strategies/formation_load_transaction_strategy.py` (0.2.8340)
- `src/melder/nexus/nexus.py`
- `src/melder/nexus/frame_descriptor_manager.py`
- `src/melder/nexus/frame_acl_manager.py`
- `src/melder/nexus/nexus_frame_manager.py`
- `src/melder/nexus/nexus_frame_builder.py`
- `src/melder/nexus/acl/builder/frame_acl_builder.py`
- `src/melder/nexus/rift/rift.py`
- `src/melder/nexus/rift/frame_link/frame_link_contract.py`
- `src/melder/nexus/rift/frame_link/frame_link.py`
- `src/melder/nexus/rift/rift_gate/rift_gate.py` (its one-ticket-per-thread model and drains, 0.2.8301)
- `src/melder/nexus/rift/rift_gate_controller/rift_gate_controller.py`
- `src/melder/nexus/rift/rift_space/codegen_rift_space.py`
- `src/melder/nexus/rift/rift_space/memory_system/rift_memory_system.py`
- `src/melder/nexus/rift/rift_space/memory_system/rift_memory.py`
- `src/melder/nexus/rift/codegen_system/codegen_system.py`
- `src/melder/nexus/rift/codegen_system/codegen_transaction_context.py`
- `src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_builder.py`
- `src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_configuration.py`
- `src/melder/nexus/rift/codegen_system/validation/codegen_validator.py`
- `src/melder/nexus/rift/codegen_system/validation/codegen_validation_result.py`
- `src/melder/nexus/rift/codegen_system/validation/codegen_validation_reporter.py`
- `src/melder/nexus/rift/codegen_system/execution/codegen_compiler.py`
- `src/melder/nexus/rift/codegen_system/execution/codegen_executor.py`
- `src/melder/nexus/rift/codegen_system/execution/codegen_execution_result.py`
- `src/melder/nexus/rift/codegen_system/observability/codegen_monitor.py`
- `src/melder/nexus/rift/codegen_system/observability/codegen_event_publisher.py`
- `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_builtin_policy_strategy.py`
- `src/melder/nexus/rift/codegen_system/validation/strategies/codegen_name_resolution_strategy.py`
- `src/melder/nexus/rift/codegen_system/namespace/strategies/codegen_builtins_strategy.py`
- `src/melder/nexus/acl/frame_acl_compiler.py`
- `src/melder/nexus/acl/configurations/profiles/codegen/stdlib_import_sets.py`
- `src/melder/nexus/rift/frame_viewer/static_frame_viewer.py`
- `src/melder/nexus/rift/frame_viewer/frame_viewer.py` (its class Threading, 0.2.8292; its gated reads, 0.2.8301)
- `src/melder/nexus/rift/rift_space/rift_space.py`
- `src/melder/nexus/rift/rift_space/event_system/rift_event_system.py`
- `src/melder/nexus/rift/rift_space/event_system/rift_event.py`
- `src/melder/nexus/rift/rift_space/static_rift_space.py`
- `src/melder/nexus/rift/rift_space/codegen_rift_space.py`
- `src/melder/nexus/rift/rift_space/capability_rift_space.py`
- `src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py` (0.2.8338)
- `src/melder/nexus/rift/rift_space/workstation.py`
- `src/melder/nexus/rift/command_system/command_system.py`
- `src/melder/nexus/rift/command_system/static_command_system.py`
- `src/melder/nexus/rift/command_system/capability_command_system.py`
- `src/melder/nexus/rift/command_system/codegen_command_system.py`
- `src/melder/aether/conduit/conduit.py`
- `src/melder/aether/conduit/conduit_cluster.py`
- `src/melder/aether/conduit/creations/cluster_creations.py`
- `src/melder/aether/aetheric_frame/conduit_cloud.py`
- `src/melder/aether/conduit/creations/creations.py`
- `src/melder/aether/conduit/creations/managed_spell_quantity.py`
- `src/melder/aether/conduit/creations/release_managed_spell.py`
- `src/melder/aether/conduit/creations/managed_spell_lease.py`
- `src/melder/aether/conduit/conduit_ward/conduit_ward.py`
- `src/melder/aether/conduit/spell_space/spell_space.py`
- `src/melder/aether/conduit/spell_space/spell_space_pool.py`
- `src/melder/aether/conduit/conduit_pool.py`
- `src/melder/utilities/general_base/abstract_elastic_pool.py`
- `src/melder/aether/conduit/spell_space/spell_space_thread_state.py`
- `src/melder/aether/conduit/meld/spellspace_meld.py`
- `src/melder/utilities/general_base/cleanable.py`
- `src/melder/utilities/custom_exceptions/spell_space_scope_error.py`
- `src/melder/utilities/custom_exceptions/managed_spell_exhausted_error.py`
- `src/melder/utilities/custom_exceptions/spell_id_collision_error.py`
- `src/melder/utilities/custom_exceptions/spellbook_validation_error.py`
- `src/melder/aether/conduit/meld/meld.py`
- `src/melder/aether/conduit/meld/conduit_meld.py`
- `src/melder/aether/spellbook/spellbook_creation_system.py`
- `src/melder/aether/conduit/meld/creation_context/creation_context_rebuild.py`
- `src/melder/aether/conduit/meld/creation_context/creation_context.py`
- `src/melder/aether/spellbook/spell_compiler/spell_compiler_artifact.py`
- `src/melder/aether/spellbook/spell_compiler/codegen_creation_system/codegen_creation_system.py`
- `src/melder/aether/conduit/meld/contracts/spell_map.py`
- `src/melder/aether/conduit/meld/contracts/spell_contract.py`
- `src/melder/aether/spellbook/spell_compiler/dag/resolution_frame/resolution_frame.py`
- `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py`
- `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py`
- `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py`
- `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_state.py`
- `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_state_change_reason.py`
- `src/melder/aether/aetheric_frame/dev_ops/dev_ops_manager.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py`
- `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py`
- `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/conduit_resolution_state.py` (0.2.8335)
- `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py` (0.2.8335)
- `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident.py` (0.2.8335)
- `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_record.py` (0.2.8335)
- `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_status.py` (0.2.8335)
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_record/change_record.py` (0.2.8335)
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py`
- `src/melder/aether/spellbook/bind_window.py` (0.2.8335)
- `src/melder/aether/spellbook/spell_compiler/spell_examiner/spell_examiner.py`
- `src/melder/aether/spellbook/spell_compiler/spell_examiner/profiles/general_profile.py`
- `src/melder/aether/spellbook/spell_compiler/spell_examiner/profiles/detailed_profile.py`
- `src/melder/aether/spellbook/spell_compiler/profiles/resolution_profile.py`
- `src/melder/utilities/ai_native_support_tools/protocol_crafter.py`
"""
