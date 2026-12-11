# component_patch_logging_and_initialization_helpers

## Metadata
- Patch ID: new_ulid_thread_minting_2026_12_09
- Component: Logging and Initialization Helpers
- Status: implemented at 0.2.8326; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T13:03:23Z
- Updated: 2026-12-09T13:16:51Z

## Component Purpose and Boundary
- Current boundary: `new_ulid()` reads the clock and `os.urandom(10)` on every call and encodes all 13 character pairs
  from the module's interned pair table. It keeps no state. On free-threaded CPython 3.14 every call loads that shared
  table, a mortal tuple whose reference count all minting threads touch, and calls `os.urandom`, which slows down
  when many threads call it: 1,130 ns a call on one thread, 3,667 ns on each of 16 (#360).
- Target boundary: `new_ulid()` mints from per-thread state reached through one plain `threading.local()` read. A call
  in the same millisecond as its thread's previous call touches no shared mutable object.

## Before/After Behavior Summary
- Before: each call draws 10 fresh random bytes and encodes the clock and those bytes as 13 pairs.
- After: each thread keeps a `_ThreadMint` - a batch of 256 random 16-character suffixes cut from one
  `os.urandom(4096)` draw translated to Crockford characters, the last millisecond it encoded with its 10 characters,
  and its own copy of the pair table. A call takes the next suffix, reads the clock, reuses the 10 characters when
  the millisecond is the same and encodes them from the copy when it is not, and joins the two parts with one
  f-string.

## Interface Deltas
- Inputs: none (`new_ulid()` takes no arguments).
- Outputs: a 26-character ULID, as before; the random part is drawn differently (architecture patch).
- Error semantics: unchanged; `os.urandom` failures propagate, as before.

## State and Lifecycle Deltas
- New: a module-level `threading.local()` holding each minting thread's `_ThreadMint`. A thread's first mint creates
  it; it holds only strings, an int, a tuple and an iterator, and is released when its thread ends. About 30 KB a
  thread: 256 suffixes, the batch's list and a pair-table copy.
- New: `_forget_thread_mint()` drops the calling thread's `_ThreadMint`; registered as the `after_in_child` fork hook
  where `os.register_at_fork` exists, and the seam tests use.

## Failure Mode Deltas
- None new. A thread's first mint costs 26-41 us once (the batch and the table copy; 4.4 us through 0.2.8325).

## Dependency and Ordering Constraints
1. `_ThreadMint` and `_forget_thread_mint` before `new_ulid` uses them; the fork registration after
   `_forget_thread_mint` is defined.

## Validation Expectations
- Unit tests, the GIL off: see the architecture patch's validation section.
- Evidence target: the Notes of #360.

## Unknowns and Open Decisions
- UNKNOWN: Linux and macOS contention (architecture patch).
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #360).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
