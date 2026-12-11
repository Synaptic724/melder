# architecture_patch

## Metadata
- Patch ID: new_ulid_thread_minting_2026_12_09
- Status: implemented at 0.2.8326; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T13:03:23Z
- Updated: 2026-12-09T13:16:51Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8326), GitHub #360, written by the MelderOps lead on the owner's request; the owner's
  decisions of 2026-12-09:
  - take #360 before the design calls of #359;
  - keep `new_ulid`'s ordering contract: ids from different milliseconds sort by mint time, ids from one millisecond
    are not ordered;
  - mint from per-thread state in `ulid_factory`, refilled from `os.urandom` in bulk, with a fork guard. The measured
    design keeps, per thread, a batch of random suffixes, the current millisecond's timestamp characters and the
    thread's own copy of the pair table. Its four deviations from the synaptic_python_developer rules were raised and
    accepted: a module-level `threading.local()`, a fork hook registered at import, no `cleanup()` on the per-thread
    object, and a caught `AttributeError` on a thread's first mint.
- Non-goals: ordering within a millisecond; any change to the id format, to `ULID_Factory`'s decoders and validator,
  or to `new_ulid`'s signature; a C extension; changes to callers.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Logging and Initialization Helpers | modify | `new_ulid` mints from per-thread state | none |

## Interface and Boundary Deltas
- None to the API: `new_ulid() -> str`, and `ULID_Factory.new_ulid` (the same function), keep their signature and
  format.
- Behaviour: an id's 80 random bits come from 16 `os.urandom` bytes, one per character (the byte's low 5 bits), drawn
  256 ids at a time per thread. Through 0.2.8325 they were the big-endian value of a fresh `os.urandom(10)` call.
- Process level: importing the module registers `os.register_at_fork(after_in_child=...)` where the platform has it.

## Cross-Component Invariants
- Every id is 26 Crockford characters, the first 0-7: the first 10 encode the low 48 bits of the clock in
  milliseconds at the call, the last 16 are uniformly random and drawn from `os.urandom`.
- No two calls hand out the same random suffix: a thread's suffixes come from its own draws and each is taken once,
  by one iterator step; threads never share a batch; a process created by `fork` drops the batch its forking thread
  inherited before it mints.
- Ids from different milliseconds sort by mint time; ids from one millisecond are not ordered (unchanged).

## Migration and Rollout Order
1. Ticket #360's decisions and this patch, with the consumption mapping in its Notes.
2. Failing-first tests with the GIL off: the byte-for-byte encoding from fixed inputs, the evenness of the random
   characters, one `os.urandom` draw per 256 ids, the reset seam, the fork guard (POSIX), the clock across
   milliseconds, uniqueness on 16 threads.
3. `ulid_factory.py`: the per-thread `_ThreadMint`, the module's `threading.local()`, `_forget_thread_mint` and its
   fork registration, and `new_ulid` over them.
4. One full run with the GIL off; the system documents, the release note, the notch (0.2.8326), the asset and bundle
   rebuild; the after-numbers on #360.

## Rollback Strategy
- Rollback trigger: a regression the change reaches (an invalid or repeated id, a duplicate across a fork).
- Rollback steps: revert the change's commits; no id format, record or cache depends on how the random bits were
  drawn.
- Post-rollback verification: `test_ulid_factory.py` and the suites that mint ids pass.

## Validation Expectations and Evidence Plan
- Byte for byte: with the clock and `os.urandom` fixed, an id equals the per-character reference encoding of the field
  built from the clock's low 48 bits and the low 5 bits of the 16 bytes.
- Evenness: a batch drawn from the 256 byte values, 16 times each, gives each of the 32 characters exactly 128 times.
- One `os.urandom(4096)` call per 256 ids on a thread; each thread draws its own batch; forgetting a thread's mint
  draws a fresh batch; a forked child mints a suffix its parent does not (POSIX only; skipped on Windows).
- Sixteen threads minting 4,000 ids each: all valid and distinct. Ids follow the clock into a new millisecond and
  back.
- Performance: the #360 probe, before and after, at 1 and 16 threads with the GIL off.
- Evidence source: the Notes of #360.

## Ticket Coverage Map
- Epic: none
- Story: none
- Tasks: #360 (a faster new_ulid, keeping the ULID's format and guarantees)

## Unknowns and Decision Requests
- Decided 2026-12-09 (the owner): see Patch Scope and Non-Goals.
- UNKNOWN: whether CPython on Linux and macOS shows the same contention (measured on Windows, 32 CPUs); the fork test
  runs only on platforms with `os.fork` (CI), not on the Windows machine this change is built on.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off; measured
  against 0.2.8325 in one process: 1,038 -> 316 ns a call on one thread and 3,430 -> 509 ns on each of 16
  (the Notes of #360).
- What remains: nothing in this patch; the fork test runs only where `os.fork` exists (see Unknowns).
- Next entrypoint: none (completed).
