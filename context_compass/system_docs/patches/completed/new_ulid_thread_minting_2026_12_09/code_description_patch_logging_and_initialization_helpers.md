# code_description_patch_logging_and_initialization_helpers

## Metadata
- Patch ID: new_ulid_thread_minting_2026_12_09
- Component: Logging and Initialization Helpers
- Status: implemented at 0.2.8326; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T13:03:23Z
- Updated: 2026-12-09T13:16:51Z

## Trigger Justification
- Concurrency-sensitive: uniqueness rests on per-thread state that no other thread reads, on each suffix being taken
  by one iterator step, and on a fork hook; there is no lock.

## Control-Flow Description (Pseudocode Level)
1. `mint = _THREAD_MINTS.mint`. On a thread's first call the plain `threading.local()` has no attribute yet:
   `AttributeError` is caught and the thread's `_ThreadMint()` is created and stored. (A `threading.local` subclass
   building it in `__init__` contends across threads: 90 -> 2,965 ns a read at 16 threads, #360.)
2. `suffix = next(mint.suffixes)`. When the batch is spent, `StopIteration` is caught and `mint.draw()` refills it:
   `os.urandom(4096)` translated through a 256-entry table (each byte's low 5 bits pick one of the 32 Crockford
   characters, so each character has exactly 8 of the 256 byte values), decoded as ASCII and cut into 256 suffixes
   of 16 characters; it stores their iterator and returns the first.
3. `milliseconds = time.time_ns() // 125 // 125 // 64`: small-int floor divisions only, as before.
4. `stamp = mint.stamp`, a `(milliseconds, 10 characters)` tuple. When `milliseconds == stamp[0]` the id is
   `f"{stamp[1]}{suffix}"`.
5. Otherwise `mint.encode_stamp(milliseconds)` encodes the 10 characters from the low 48 bits (the last six of eight
   signed big-endian bytes, a negative clock included) with five lookups in the thread's own pair-table copy, stores
   the new tuple and returns the characters; the id is them joined to the suffix.

## Edge/Error and Rollback Semantics
- A clock before 1970 or past 48 bits of milliseconds wraps to its low 48 bits, as before; the first stamp holds
  `None`, which no clock reading equals.
- A signal handler that mints on the same thread mid-call takes the next suffix of the same iterator, or draws a
  batch of its own; a batch it replaces is dropped, never reused.
- `os.urandom` raising propagates from `new_ulid` and leaves the spent batch in place, so the next call draws again.
- Rollback: revert the change; nothing persisted depends on how the random bits were drawn.

## Invariants and Idempotency Expectations
- A suffix is handed out once: only its own thread steps its iterator, and a step is one C-level `next`.
- The 10 timestamp characters always encode the millisecond that produced them: the stamp tuple is replaced whole.
- `_forget_thread_mint()` is idempotent: it clears the calling thread's slot of the thread-local, minted or not.

## Explicit Non-Goals
- Ordering within a millisecond; a lock; sharing batches between threads; changing the format or the decoders.

## Validation Focus Points
- Fixed clock and fixed bytes reproduce the per-character reference encoding byte for byte.
- One `os.urandom(4096)` per 256 ids; the reset seam draws a fresh batch; a forked child never reuses its parent's
  next suffix.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #360).
- Remaining unknowns: Linux and macOS contention.
- Next entrypoint: none (completed).
