# Structural operations and admission

Prerequisites: [dynamic composition](../intermediate/dynamic-linking.md) and
[room boundaries](agent-rooms.md). Continue using public structural verbs such as
bind, link, sever, transfer, and staged binding. Each owns its admission and
bookkeeping; normal application code does not open an extra transaction around it.

## Read and write paths have different jobs

The internal DevOps plane coordinates structural changes through scopes and claim
modes. Resolution uses its own validity and creation gates. A failure at an
admission or posture gate should be diagnosed at the boundary named by the error.
The rewiring lesson demonstrates both a static world and a dynamic world whose
posture explicitly disables linking.

## A late bind that fails its check stays bound and broken

A bind after `conjure` registers its spell and commits its bind window; the
structural check runs right after, in the same call: at the end of the `bind`
call, or at the exit of an explicit `with book.transaction("bind"):`. When that
check fails a spell, nothing is undone. The spell stays bound and broken, and the
call raises `SpellbookValidationError` whose first line says so - "'Name' (spell_id
...) is bound but broken" - before the report of what is wrong. Every other spell
of the window stays bound. The broken spell's melds raise that report, and binding
the same object again is refused as a duplicate (`ensure_bound` answers it found).
Fix the cause the report names - its next meld checks it again - or dispose it
with `cleanup_spell` and bind the corrected class. A window whose own body raises
compiles nothing: what it bound before the error stays bound.

Until the check has run, a meld on another thread that would build one of the
window's spells, or a consumer that resolves one, raises `MeldExecutionError`
saying the spell "is being late-bound by another thread". Nothing waits: meld
again once the bind finishes. The thread that holds the window melds what it binds
as usual. One exception: a consumer that thread has already melded inside its
window is compiled, so another thread's meld of it in the window builds it - the
window's spells included - without the refusal. Nothing undoes a late bind, so the
spells it was built from stay registered.

## Cleaning up a spell while other threads work

`cleanup_spell` takes its spell off every list first, and takes it apart afterward. In between it waits for the checks
that were already running in the frame, on any thread: those of a bind after `conjure`, of a first meld and of a notch.
A `validate_resolution()` that is running ends before the spell leaves the lists. So no check meets a spell that is half
gone.

Only the thread that cleans up waits. Binds, melds and checks on the others go on, and a check that begins later is none
to wait for. The wait is usually a fraction of a millisecond, and as long as the check beside a `validate_resolution()`.
After ten seconds the cleanup goes on anyway, with a warning in the log.

This orders the checks, and nothing else. It is still up to you that no other thread melds or notches the very spell
that you clean up.

## A gate is more than a mutex

Stopping new entrants does not prove existing readers have left. The gate lesson
distinguishes reversible disable/enable from terminal shutdown. It selects the
`raise` entry policy for a single-threaded demonstration, disables admission,
checks refusal, reopens the gate, and checks that the same validation call works.

For shutdown, it performs a bounded `close_and_wait_rift(...)` and checks the
remaining active-thread count afterward. That count is a diagnostic, not a polling
loop to use as a substitute for synchronization.

The [concurrency guide](concurrency.md) demonstrates several rooms executing actual
jobs against a shared target. Use the architecture reference for the internal
coordination design behind these public operations.
