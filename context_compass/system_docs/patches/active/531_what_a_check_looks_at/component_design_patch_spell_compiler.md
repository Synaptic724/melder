# Design patch: SpellCompiler

- **Signed off:** not yet, this is a draft.
- **Worked in:** 2026-12-31, at 0.2.8407 (f79e2b4cb): the rows for #529 and #387, into the SpellCompiler entry.
  The rows for A and B wait. Two landings are proposed: A (the check holds one class at a time, and judges
  only that one), then B (the check looks only at what changes touched).
- **Comes from:** #531 in the epic #533, with the owner's answers of 2026-12-22, 2026-12-23 and 2026-12-29 on
  #392 and #531.
- **Builds on:** `466_sort_the_design_docs`, the same part. Nothing there is changed.

## What changes, for a part that has an entry

It covers the check of a whole Book, which `validate_resolution()` runs.

| Line | It says today | It will say |
| --- | --- | --- |
| Promises (A) | nothing | The check never holds more than one class at a time. It checks each class as a meld checks it, what a class is built on first, and lets it go before the next one. |
| Promises (A) | nothing | Melds, binds and other checks go on beside it. None of them fails because of it, and none waits without end. |
| Promises (A) | nothing | When a meld stays inside a class for more than one second, the check raises and names the class. |
| Promises (A) | nothing | In an automatic world the check returns what conjure recorded, and rebuilds nothing. |
| What people see (A) | nothing | The check goes through every class before it raises. One error names every class that failed, and why. |
| Promises (A) | nothing | A class is refused only for a fault of its own or of what it's built on; a class that is fine isn't refused because another one failed (#522). A check of one class judges that class, and the one that holds a fault it finds (#529). |
| Promises (#529) | nothing | A class refused because of a fault in a class it's built on has an incident that points to that one's (D25), also a class built on a broken one. A part that a borrower doesn't hold is the borrower's own fault and opens nothing for the part's owner (D99). Approved by the owner, 2026-12-31. |
| Promises (#387) | nothing | In a dynamic world, a cleanup leaves each class that took what was removed with a `validation_required` incident that names it. Its next meld or check closes it. Approved by the owner, 2026-12-31. |
| What people see (A) | nothing | A refused class raises its reasons at every meld, until it's checked again (#522). |
| Promises (A) | nothing | A class that a cleanup takes away while the check runs is passed over. |
| What people see (A) | nothing | A class that is refused for what it's built on gets a reason of its own, which names the cause. |
| What people see (A) | nothing | The check raises for everything it finds, a missing or contract dependency too, and an internal error reaches the caller. Its warnings say what they say today. |
| Promises (A) | nothing | A cleanup beside the check waits for the class that's being checked and for what's built on it, so no healthy class is left refused. |
| Always holds (A) | nothing | Only a class that nothing is built on gets a verdict as a root. An incident keeps one cause, with the classes that fail because of it. |
| Always holds (A) | nothing | Every class that the check refuses has its broken-spell incident (#528). A class that passes a check isn't refused any more, and its incident is resolved (#544). |
| Promises (B) | nothing | A change marks every class that it can break or free: those that use what arrived or left, those that wait for or collect its address, and everything built on them, in every Book that sees it. One place works this out from what arrived and what left. A call that changes something doesn't pick its own marks. |
| Promises (B) | nothing | The check looks at the marked classes and the broken ones, and at no others. A healthy class keeps its ready plan. Its answer is the same as that of a world built fresh. |

**Stays:** conjure checks everything and refuses a broken world (D5). A change stands and is checked after it
(D13, D14). The meld path doesn't change (D18). A broken class shows when it's used or asked about, as today.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| Beside melds and checks | Checks and first melds of one Book on several threads, over and over: no call fails, none is left waiting (#392, #502). | New |
| Beside binds | Binds and checks on several threads: each succeeds, or fails for its own reason (#503). | New |
| Judges one class | A broken class beside healthy ones: after the check, and after a meld of what needs it, only the classes with a fault are refused (#522). | New |
| Says why | Three melds of a refused class, another class checked in between: each names the reason. | New |
| Incident and recovery | A class that the check refused has its incident. After the repair and another check it melds, and the incident is resolved (#528, #544). | New |
| Warm melds | Timed before and after on a warm Book: no slower. | New |
| A meld that stays inside | A constructor that waits: the check raises after one second and names the class. | New |
| Old behaviour that goes (A) | A meld beside a check isn't refused any more, and in an automatic world a second check returns what conjure recorded. | Changed |
| Marks are complete (B) | For each kind of change, the check of the marked classes gives the same verdicts as a world built fresh in the same end state (#385, #386, #387, #210, #541). | New |

## From which day it counts

Between A and B the check is much slower, because it still looks at every class, one at a time, and each look goes
over the whole Book. Tried by melder_0 on 0.2.8393, on a throwaway copy (#531): at 100 classes 306 ms against
26 ms today; at 1,000 classes 12.9 s against 0.3 s, and 6.6 s with the pictures of the Book shared within a run;
at 2,000 classes 50 s against 0.8 s. About 3 ms a class stays whatever is shared, so only B makes it small. Warm
melds don't change. Only the call to the check is affected, in dynamic worlds.

## Open, the owner's

After B, the check no longer covers a mark that was missed. A full check could stay as an option, which is A's way of
checking over every class: slow, and safe. Without it, B's comparison with a fresh world has to cover every kind of
change. Proposed: keep the option.

## Why

- Today the check throws away every class's plan and builds it again over the whole Book, holding none of them.
  A meld that is preparing one of those classes at that moment can be left waiting for good (#392, run by
  melder_0; the mechanism is read).
- Also today, run on 0.2.8392: the check returns without raising when it finds a fault together with what a class
  is built on, and the next meld of that class gives no reason.
- One hold over the whole Book was built at 0.2.8347 and taken back: fixing one spell never holds up the others
  (D17).
- The owner, 2026-12-29: a check looks at the classes a change impacts, and not at every class unless it has to.
- Considered: a whole check that only judges and keeps healthy plans. It changes what every phase of the compiler
  does, so it's the bigger way.
- Whether A lands on its own is open again: it ends the hang, at the cost above until B. Together with B there's
  no slow stretch, and the hang stays until both are built. B needs every mark to be right before the check may
  skip a class.
- #522 goes with A: checked one by one, a failing class would otherwise refuse the healthy ones that were
  checked before it, and replace their reasons.
- #529 (an incident points to its cause's, D25) and #387 (a cleanup opens incidents) need neither A nor B. Their
  lines are in the table since the owner approved their plans.
