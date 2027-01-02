<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Melder: the owner's decisions

These are the decisions that several parts build on. Each one was made by the owner, on the day and in the record
that stand with it, and all of them hold today.

- **A number never changes.** A new decision gets the next number, whatever its subject is.
- **When a decision is replaced,** it stays here, and says which one took its place.
- **What was turned down** stands with the decision, so that nobody builds it again by accident.
- ***Not built yet*** means that the code doesn't do it, or not in full.
- **What only one part has to know** isn't here. It goes into the design entry of that part.
- A number with # is a ticket in this repository. An epic or a story is a file in `context_compass/tickets/`.

## What Melder is

### D1. The structure is the contract

2026-10-14, epic `slotted_lifetime_ownership_fixes`, and 2026-10-17, #209. For all parts.

Melder is a graph that runs, and wiring objects together is only one thing that it does. What has to be right is the
structure, and not the objects that come out of it. A defect is structure that Melder records wrong or leaves stuck.
The user's own objects aren't policed. So an old version that is still alive, or an object that keeps what it was
built with, is no defect.

### D2. Melder doesn't manage agents

2026-12-12 and 2026-12-15, #371. For all parts.

It gives them an interface to understand the system. When the changes of two agents collide, that is theirs to
settle, and Melder describes what was left broken. Turned down: sending `cleanup_spell` through admission to keep
two agents apart (#273).

### D32. Melder is built for agents, and a person's program lives by the same rules

2026-10-14, epic `slotted_lifetime_ownership_fixes`, and 2026-12-20, #209 (note 7893136054). For all parts.

When a bind fails in a running world, a person's program stops at the error, and the person corrects the wiring. An
agent repairs the objects, binds them again, and has the graph checked. There is no second set of rules.

### D49. Melder requires no other package

2026-12-24, #398. For the package as a whole.

It needs Python, and nothing else. It replaces the choice of 2026-11-09 to require pip 26.3 or later (#286): Melder
never uses pip, and on Windows that requirement stops the README's own install command when the pip there is older.
The price: installing Melder no longer brings anybody's pip up to date. *Not built yet:* the requirement is still
there. Taking it out needs the owner's approval of that change.

### D58. Melder is one package with one release

2026-12-26, #398. For the package as a whole.

The core and the three services, Crystallizer, MutationResearch and Nexus, are installed together and released
together. Turned down: a service that is installed or released on its own. That would need a contract between the
service and the core that holds across versions, and a test of every pair of versions.

### D59. A package for others, with parts that hide their inside, in one release

2026-12-26, #398. For all parts.

These three hold for the whole system. Melder is designed as a package that others install, call and extend
(`contracts/a_package_for_others`). Each part hides how it works, and promises what the others may use
(`principles/information_hiding`). And all parts ship together, while each fact belongs to one part, which alone
changes it (`deployment/modular_monolith`). The reasons, and what would change each, stand in `hld.md`, section 4.
Turned down: a core with plug-ins, because no service ships on its own (D58). And staying plain, because then
nobody notices a new write into another part's data. *Not kept today:* ten places write another part's data, and
nothing in the build checks it (`hld.md`, "Where the borders leak").

### D60. The promise about public names comes once the interface is stable, after 0.4

2026-12-26, #398. For the package as a whole.

Until then, nothing public is promised to stay, and a break is announced in the release note. What the promise
will say, such as how long an old form stays, is settled then. The roadmap proposes one minor series of notice.

### D61. Responsibility-driven design and structured concurrency, for the whole system

2026-12-27, #398. For all parts.

They are added to the three of D59. Each decision has one owner that has the facts (`domain/responsibility_driven`).
And work that runs side by side has a parent that waits for it (`concurrency/structured_concurrency`). The reasons,
what would change each, and the two places that don't wait to the end stand in `hld.md`, section 4.

### D62. The whole runtime is safe to use from many threads

2026-12-27, #398. For all parts.

Melder is built for free threading. It is a runtime that many threads call, and that changes while they do, so this
holds for every part, and not only for the threads that Melder starts itself. *Not kept today* in full: #391, #392,
#410 and #415.

### D63. The free-threading page counts for the whole system

2026-12-27, #398. For all parts.

It is added to the five of D59 and D61, because of D62: the page for free-threaded Python among the `concurrency`
methods. Each value that changes has one part that owns it. And each part's design says whether it is for one thread
only, one object on each thread, or one object for all of them. *Not written yet:* the part drafts don't say it.

### D66. Melder's cache is kept outside its package, by version

2026-12-28, #488. For Spellbook, Crystallizer and the loader that runs at import.

The cache moves out of the installed package into the user's cache folder, which Melder works out itself, with
no other package (D49). It's kept by version: a new version makes its own folder, and deletes the caches of
older versions. What happens to checkpoints and formations is D69. Built in Melder 0.2.8354. Turned down:
staying inside the package, and another package that knows the folders.

### D67. No program claims an ID, and a load follows one line of saves

2026-12-28, #488, #510. For Crystallizer, Aether.

No program has to say who it is, and none is refused because another one runs. A load builds from the checkpoint
that's asked for and those that it continues, never from what another run saved beside them. Programs that share
a profile share its folder and its checkpoint limit, and laying them out is the user's job. Built in Melder 0.2.8354.
Turned down: an ID for each program, claimed while it runs, with an error for one in use. Its rule about what a load builds from is replaced by D70.

### D68. Saves are kept by version, and a new version moves them forward

2026-12-28, #488. For Crystallizer. **Replaced by D69**, the same day.

Checkpoints and formations lie in a folder

Checkpoints and formations lie in a folder for each version of Melder. A new version looks into the previous
version's folder, only that one, and moves what's there into its own. A save with another format version isn't
converted, and the user loses it; whether its file is deleted is still open. *Not built
yet.* Turned down: one place for all versions, and code that converts old saves.

### D69. Melder migrates nothing that was saved

2026-12-28, #488. For Crystallizer.

A new version of Melder moves and converts no checkpoint and no formation. A save with a format version that it
can't read is lost to it. A migrator is built if people ask for one. Saves lie in one place for all versions, so
one in the same format still loads after an upgrade. Built in Melder 0.2.8354.

### D70. Each checkpoint holds the whole world

2026-12-29, #512. For Crystallizer.

A load needs no other file. Checkpoints of older versions hold only what changed, and load as before, with those
before them in their line. Built in Melder 0.2.8356. Turned down: parts with a whole checkpoint now and then,
merging the oldest file into the next one, and writing the missing ones along with the last.

## Worlds

### D3. The first conjure settles the mode of a world

2026-07-20, named in #381. For AethericFrame, Spellbook, Conduit.

Every later conjure inherits it, and a wish for the other mode isn't treated as a mistake.

### D4. Nothing changes in an automatic world after conjure

2026-12-22, #392. For AethericFrame, Spellbook, Conduit.

So it never needs a later check, and it has no gates. The code keeps this for each Spellbook: what it has bound,
which version is active, what it shares and what it owns. The world itself can still gain a root from another
Spellbook, and lose one. *Open:* whether the decision means the Book or the whole world.

### D5. Conjure refuses a broken graph, in both kinds of world

2026-12-15, #372. For Spellbook, SpellCompiler.

It raises its report, and makes no conduit. Turned down on the same day: a dynamic conjure that hands out a broken
conduit.

## Registering

### D6. A spell's id is the code of the registered object

2026-10-18, epic `spell_identity_is_the_code`. For Binding Pipeline.

An object that exists already is identified by the code of its class and by its data. Values in the body of a class
count, and so does the name of a local variable. A package that is installed counts with its version. How something
is bound isn't part of the id, and has a hash of its own. The same object registers once, and a second bind is
refused.

### D7. One registry owns the ids

2026-12-09, #361, and 2026-12-16, #209. For Aether, AethericFrame, Spellbook.

There is one for the whole process, or one for each world, as configured. The first world that is born settles which
of the two it is, whoever creates it. A spell gets in at its bind. Turned down: claims in the admission plane, which
would be slower.

### D8. A spellframe is an interface

2026-10-03, story `annotation_type_vs_category_matching`, and 2026-11-07, #212. For Binding Pipeline, SpellCompiler.

A string only groups. A Protocol groups, and is a contract as well. A class isn't allowed as a frame. What is bound
under a spellframe or a binding name is reached that way, and never by its class. Conjure refuses a consumer that
asks for the class, and names the place where it is bound. Turned down: a second address by class.

### D9. What is unclear is refused, and what is missing waits

2026-11-16, #328. For SpellCompiler, Meld.

Several candidates for one place are an error. A dependency without a provider waits as an input, at conjure and at
a late bind.

### D53. A class annotation gets that class, or a version of it

2026-12-24, #408. For SpellCompiler, Meld.

When only a different class of the same name is bound, Melder raises an error, as it does for a class that isn't
bound. Another version from the same index still counts, so a notch goes on working. Turned down: the name alone.
Built in Melder 0.2.8384.

A note of 2026-12-30 (#408): a version is known by its module and qualified name, and a class made inside a
function by the class itself. So a class that is unbound, edited and bound again still counts.

### D10. Every version of an index is bound the way its first one was

2026-10-25, story `notch_moves_signature_by_incoming_key_only`, and 2026-12-25, #441. For Binding Pipeline.

That means the same spellframe and the same binding name. So a notch never moves the address. The class can be a
completely different one, and then everybody who depends on the spell gets that one. The lifetime and the settings
don't have to be the same.

### D55. Only Melder changes a SpellIndex

2026-12-25, #465. For Binding Pipeline, Spellbook, Conduit.

People change which versions there are, and which one is active, through a conduit: `bind_inactive`, `notch_spell`,
`add_to_spell_index`, `remove_from_spell_index` and `cleanup_spell`. A notch does all the work that belongs to it,
in the index, in the Book, in the addresses of the world and at the borrowers. What the index itself has for
changing it isn't public. *Not built yet:* today, anybody can call it.

### D56. An index always has an active version

2026-12-25, #441. For Binding Pipeline, Spellbook, Conduit.

There is no empty index, and none that only has parked versions. So the active version of several can only be
cleaned up after a notch to another one, as decided on 2026-10-18 (story
`direct_cleanup_of_active_member_orphans_parked_versions`). A version that is alone goes together with its index,
and a parked one can always go. It replaces the ruling of 2026-10-17, by which a version that is moved out with
`remove_from_spell_index` stays parked in an index of its own. *Not kept today* by that call. What it does instead
is still open.

### D42. Melder leaves the user's own modules alone

2026-08-02, epic `agent_authored_synthetic_modules`. For Crystallizer, Nexus.

It takes none into its care, and replaces none. Agents add code as modules that Melder builds, through a codegen
room. Turned down: taking over the import of ordinary modules.

### D84. Two classes of one name are told apart by their binding signature

2026-12-29, #550. For Binding Pipeline, Spellbook.

A spell's address stays the spellframe, or the class name when there is none, plus the binding name. The module
isn't part of it, and one address has one active spell in a world. Turned down: changing that for classes that
share a name. The price: whoever binds a second class of a name gives it a binding name or a spellframe. And until
#408 is built, a lookup by the class alone goes by the name, so it can reach another class of that name without an
error. Revisit if a program can't choose a binding signature for what it binds.

## Who owns what

### D11. An object belongs to the scope that built it

2026-10-19, #209, and 2026-10-24, epic `reassess_many_child_disposal_ownership`. For Creations, Meld.

Cleaning up a spell never disposes what it built. An object doesn't own the `many` objects that it was given.

### D57. Cleanup is a feature, and every part has it

2026-12-25, #467. For all parts.

Whatever a part holds ends when its scope ends: once, in a fixed order, children before their parent, and nothing is
left to the garbage collector. What a part only borrows, it lets go of, and doesn't end. Every design shows it as
required: each part's design says what the part holds, who ends it, and in which order, and so does each canvas. A
class that holds something gets its cleanup in the design when a change adds or alters it. The code follows the
project's Python rules for it. Turned down: going through every class of today's code first. Which parts keep it
today isn't checked yet.

### D64. Cleanup is required in everything, to release references

2026-12-27, #467. For all parts.

It's a design philosophy of the project, and it goes with D57. Whatever holds a reference releases it when its scope
ends, also when it only borrows the thing, which it then doesn't end. Cleaning up is a responsibility, with one
owner for each thing that has to be ended. Every design writes it clearly: that cleanup is required, who owns what,
and when it is released. And it says how cleanup is used: who calls it, when, in which order, and what a call
afterward does.

A note of 2026-12-29 (#492): the two caches of compiled plans are released at the end of the Aether. Keeping
them for the process was turned down, although a restart in one process takes longer: 3.0 seconds instead of 1.8
for 120 classes. Built in Melder 0.2.8367.

### D54. Disposal methods that a bind names are called, whatever was bound

2026-12-25, #460. For Binding Pipeline, Creations.

It makes no difference whether that is a class, an object that exists already, or what a function returns. For an
object that exists already, it takes up what was accepted in September 2026 and parked on 2026-09-19 (#214). The
names in a Book's configuration aren't part of it. Turned down: taking the names, and never using them. The price: a
program that names them today, and also ends the object itself, ends it twice. *Not built yet:* today, only a class
gets it.

### D12. A spell owns its own parts, and a Spellbook owns its spells

2026-12-22, #384. For Spellbook, Binding Pipeline, SpellCompiler.

What a run builds for the whole Book belongs to that run, and ends with it.

### D48. What a contract change drops isn't disposed

2026-10-14, epic `slotted_lifetime_ownership_fixes`. For ConduitWard, Creations.

When a pull, a removal or the end of a link makes a stored object useless, Melder lets go of it and leaves it as it
is. Whoever works in the world cleans it up. The record names three cases, and each of them is meant. The lender
ends while the borrower goes on: the borrower's object that was built on it leaves the store undisposed. A link
ends: what a child conduit has stored stays there, and is handed out again after a new link. That holds even when
the first lender has ended, and what the object was built on is closed. The decision says nothing about the
borrower's own end: there, D11 counts. It says nothing either about objects that the change doesn't concern.

D98 (2026-12-31) takes the place of letting go: what a conduit has in its own creations stays usable.

### D43. Whoever gets a managed object gives it back

2026-10-13, epic `managed_spell_quantity`. For Creations.

Melder trusts that. It doesn't track who holds one, and never takes one back by itself. An object that nobody gives
back keeps its place until the root ends.

### D85. What a cluster has lent goes back, and a leave ends the links that it empties

2026-12-30, #527. For ConduitCluster Auto-Sharing, ConduitWard.

Whoever leaves a cluster gives back everything that the cluster has lent it, and everybody does when it's
deleted. What two conduits have shared by themselves stays. A leave ends every link to another member that it
has emptied, also one made by hand. A link that the cluster made itself ends once it's empty, by either. A
deletion ends no other link. Turned down: a leave that keeps the links, so that a conduit can come back without
linking again, which 0.2.8370 did. The price: whoever comes back links the two again first. Built in Melder
0.2.8372.

D97 (2026-12-31) takes the place of what this says about links, and D98 of letting go of what was built.

## Changing a running world

A note of 2026-12-29 (#476): giving one object back twice is the caller's mistake. Melder doesn't look for it,
and the guide says to give each object back once.

### D13. A late bind that fails its check stays bound and broken

2026-12-09, #362. For Spellbook, SpellCompiler, Meld.

It registers and commits, and the check follows in the same call. Turned down: undoing the bind, which was built for
#330 and taken back before a release had it.

The same goes for several binds together, in a window or in a scan (2026-12-20 and 2026-12-25, #441). When one of
them fails, it raises, and what was bound before it stays. The program stops there, and whoever wrote it corrects
the wiring (D32).

### D14. A notch to a version that fails its check stands

2026-12-13 and 2026-12-14, #209. For Conduit, Spellbook, Meld.

The call raises, and names the version to go back to. Every notch checks its version anew. `validate=False` leaves
the check to the first meld. Looking ahead, and going back, are the caller's. It replaces the refusal of 2026-10-17.

### D15. A spell is retired by one route

2026-10-19 (#209) and 2026-11-30 (#343). For Spellbook, Conduit, ConduitWard.

One at a time, and only in a dynamic world that allows binding. Every contract that holds the version lets go of it
first, and then it is disposed.

### D16. A transfer hands over stewardship, and not a working setup

2026-10-14, epic `slotted_lifetime_ownership_fixes`, and 2026-12-13, #209. For ConduitWard, Creations.

By default the objects move along, and nothing is disposed. When the new owner's store holds an object of the
spell already, the one that arrives takes its place (for a taken place, replaced by D71). When the caller leaves
the objects behind, Melder doesn't know them any more. In both cases, they aren't disposed either (2026-10-14).
When a transfer fails halfway, it takes back what it can, and the error and an incident say what it couldn't.

### D17. Fixing one spell never stops the others

2026-12-23, #392. For SpellCompiler, Meld, Conduit.

Turned down: holding a whole Book while it is checked. That had landed as 0.2.8347, and was taken back.

### D18. The meld path and its lock stay as they are

2026-12-22, #392. For Meld.

Whoever replaces a spell's plan goes through that spell's creation gate: close, drain, replace, open. A check of the
whole Book waits there for one second at most, and then raises. A meld's own rebuild and a notch keep their 30
seconds. *Not built yet* for the check: #392 is parked, so it waits 30 seconds today, too. Turned down: a flag
beside the lock.

### D19. A meld that meets a spell in the middle of another thread's bind is refused at once

2026-11-22, #330. For Meld, Spellbook.

The caller tries again. Turned down: waiting for the bind.

### D20. A cleanup tells the system what it affects

2026-12-21, #209. For Spellbook, DevOps Control Plane.

On 2026-11-07 (#221), the owner had said that what a consumer meets after a cleanup is no defect, and the agent's
matter. This goes further: Melder has to say what is affected. *Not built yet* in full: #386 and #387.

### D21. The end of a root waits for one second at most

2026-12-12, #209. For Conduit.

It closes its gates for good, gives the melds inside that second, and goes on with a warning.

### D33. A borrower follows the lender's index

2026-10-17 (#209), 2026-10-25 (epic `notch_fanout_inflight_melds`) and 2026-12-13 (#209). For ConduitWard, Meld.

Who shares an index shares its active version. Who shares a spell by its id shares exactly that one. At a notch, the
borrowers come along in the same step, and each checks the new version itself, at its own meld.

### D71. A transfer refuses when an arriving object's place is taken

2026-12-29, #458. For ConduitWard, Creations. It replaces a sentence of D16.

When an arriving object needs a place that is already taken, the transfer raises before anything changes. A
`many` needs no place, so the new owner's own ones stay, and end with its conduit (D11). Built in Melder 0.2.8358.
Turned down: the arriving object takes the place, and the other one is never closed.

### D72. A managed pool that was left behind is ended when its spell comes back

2026-12-29, #458 and #497. For ConduitWard, Creations. An exception to D16 and D71.

A managed pool that was left behind at a transfer, and that nobody can lease from any more, is ended when the
spell comes back: its idle objects are closed, and the arriving pool takes its place. An object that is still
lent out then belongs to whoever has it, and giving it back at the end of its `with` block raises an error that
says so. The reason: a transfer moves the pool, which builds the objects, and an object that somebody has out is
a thing of its own. Built in Melder 0.2.8358.

### D86. A transfer that keeps the shares moves them to the new owner, or is refused

2026-12-30, #552. For ConduitWard, ConduitCluster Auto-Sharing.

With `force_unshare=False`, whoever borrowed the spell, or its index, holds it from the new owner afterward,
with the same permission. When the new owner can't lend to one of them, the transfer is refused before anything
changes. A cluster lends it from the new owner when the new owner is a member, and otherwise its members no
longer have it. Turned down: ending one borrower's loan and going on. The price: a transfer that went through
before can be refused now. Built in Melder 0.2.8373.

A note of 2026-12-30 (#559): what it says of a cluster holds in both modes, by D87.

### D87. A cluster follows a spell to its new owner, whatever `force_unshare` says

2026-12-30, #559. For ConduitWard, ConduitCluster Auto-Sharing.

After a transfer, with or without `force_unshare`, a cluster lends the spell from the new owner when the new
owner is a member, and otherwise its members no longer have it. It widens D86 to the default. Turned down:
correcting only the cluster's list, which would name a sharer while no member has the spell. The price: the
default no longer ends every loan. Built in Melder 0.2.8375.

### D88. A lookup by id answers with that version, and never with another one

2026-12-30, #558. For ConduitWard.

A lookup by `spell_id`, and the lists of what a conduit has on loan, answer with exactly that version, active or
inactive, from the borrower's Spellbook, and never with another one. A meld still refuses an inactive one.
Turned down: answering with the version that the borrower holds now. The price: whoever asked by an old id and
got the current one gets the old one, or nothing. Built in Melder 0.2.8380.

### D89. A change of a cluster that meets its deletion is refused

2026-12-30, #549. For ConduitCluster Auto-Sharing.

A leave, join, election or unelection that meets the deletion of its cluster is refused with a clear error and
changes nothing. One that started first finishes first. Turned down: a leave that waits and returns quietly.
The price: whoever leaves at that moment has to handle an error. Built in Melder 0.2.8380.

### D90. A borrowed index hands over no version that the lender blocks

2026-12-30, #565. For ConduitWard.

An index link lends no version whose own permission is too small, also when the version comes later. While such
a version is active, the borrower has nothing in its place, and the error says why. A lender that is
`whitelist_all` still lends everything (changed by D94). Turned down: leaving it, by which a blocked version
reaches the borrower. The price: a notch to a blocked version takes the spell away from the borrowers of the index until it's
taken back. *Not built yet.*

### D91. A lender can block one version, or a whole index

2026-12-30, #565. For ConduitWard.

A lender chooses what it blocks: one version, by its spell id, or a whole index, with every version of it. The
policy `block_all` stays for a whole conduit. More ways may follow. An index can be blocked wherever a version
can, and by a call on the conduit with the id of any of its versions. *Not built yet* for an index.

### D92. A conduit can borrow all from another, and only the borrower asks

2026-12-30, #565. For ConduitWard.

A borrower can borrow all from a conduit that it's linked to, by index, which the guides recommend, or by
spell id: what is there, and what the lender binds after conjure. A blocked spell stays out, unless the lender
is `whitelist_all`. Only late binds of a lender that somebody borrows all from do extra work. Turned down: the
lender switching it on. With spell ids, every version is lent, active or not, also one added later, and one is
melded only while it's the active one. The rest stands in the design patch of #565. *Not built yet.*

A note of 2026-12-30 (#565): borrow all is saved with the world, and a load switches it on again. Removing one
spell by hand while it's on is refused, with an error that says to stop borrowing all first.

### D93. A definition-only class that isn't supplied is a missing input like any other

2026-12-30, #551. For SpellCompiler, Meld.

A constructor that needs a definition-only class, and isn't given it, gets Melder's error that names the
class, also when it asks with a `SpellMap`. It replaces the decision of 2026-09-19, by which Python's own
`TypeError` came. The price: code that catches `TypeError` there misses it. *Not built yet.*

### D94. The narrower setting wins: a spell over its index, an index over the conduit

2026-12-30, #569. For ConduitWard.

`block_all` lends nothing but what is whitelisted, and `whitelist_all` lends everything but what is blocked. A
spell or an index is blocked, whitelisted or neither, and never both. A whitelisted spell of a blocked index
is lent. It takes over from D90, D92 and the
published text where they let `whitelist_all` lend a blocked spell. The price: a program that relied on that
loses it. *Not built yet.*

### D95. A cluster can share everything its members register

2026-12-30, #518. For ConduitCluster Auto-Sharing, ConduitWard.

Sharing everything is an option of a cluster, and not the default. Each member gets what the others own, except what
is blocked (D94), and loses it on leaving. A `block_all` member may join, and gives only what it whitelisted. The
link policies are honoured as they are. A conduit is in one cluster at most for now; more than one is designed
later (#583). Turned down: lending spell by spell, as today's cluster does. The price: links grow with the square
of the members, and two members that may not start a link get nothing from each other. *Not built yet.*

D100 (2026-12-31) changes it: sharing everything goes by the cluster's setting, by index unless set.

### D96. Meld catches a clash that sharing brought

2026-12-30, #518. For Meld, ConduitWard.

Two providers for a request that names no binding stay a validation error (D9), and the caller names the one it
wants. When a share leaves a class with two, its next meld raises; conjure needn't catch it. Turned down: the
member's own winning over a shared one, and refusing the join. The price: a class that worked stops working until
it names one. *Not built yet*, and borrow all has the same gap today.

A note of 2026-12-30 (#584): it holds for every borrowed copy, also one from borrow all or a loan by hand.

### D97. A link knows who holds it

2026-12-31, #598 (story #583). For ConduitWard, ConduitCluster Auto-Sharing.

A `link()` holds its link until `sever_link()`. Each cluster that has both its ends holds it, also before it has lent
anything over it, and a borrow that had to make it holds it while something of it is on it. It's severed when the last
holder lets go and nothing is on it, index links included; `sever_link()` and the end of a root sever it whoever holds
it. Turned down: a link that ends with its last share. The price: `block_all` needs `sever_link()` first. It takes the
place of what D85 says about links.

### D98. What a conduit has in its own creations stays usable after a loan ends

2026-12-31, #588, #603 and #604. For ConduitWard, Creations.

A loan that ends takes the lent spell away, also as a part of something new. What the borrower built and keeps stays
usable, in every kind of cluster and however its class took the spell. An error comes only when something new would
have to be made from what was lent. Passing an object that is still held as an `override` is fine. Turned down: letting
go of what was built. The price: a kept object can hold one that has been closed since. *Not built yet* in two places:
a share-everything cluster's leave and a `SpellContract` parameter (#604).

### D99. A borrower holds every part that it builds with

2026-12-31, #602. For ConduitWard, Meld.

A borrow brings the parts, and a `SpellContract` provider counts as one. A part that is blocked or can't be lent refuses
the borrow, and a meld refuses a part that the borrower doesn't hold, unless the object is there already or the
parameter is passed. Sharing stays explicit: a part held by its id stops counting when the lender notches it, and a
shared index follows the notch. Turned down: enforcing only the block. The price: borrows and melds that went through
before are refused now.

### D100. A cluster chooses how it shares: by index or by spell id

2026-12-31, #599. For ConduitCluster Auto-Sharing.

By SpellIndex is the default: members follow the owner's versions, for a spell shared by hand and for sharing
everything. A cluster made to share by spell id keeps the version shared, as borrowing by id does. It holds for the
cluster's life and is saved. What a cluster shares by itself carries every change in either setting; only a spell
shared by hand by its id stays on its version. A plain borrow, handed the spell or its id, keeps that version: without
sharing the index there are no updates. Turned down: one way for every cluster. The price: a second way to share, that behaves
nearly the same for sharing everything. It changes D95. Built in 0.2.8409 (#599).

### D102. The two big design documents hold drafts, marked

2027-01-02, #663. For `src_architecture_design.md` and `src_components_design.md`.

Material that isn't signed off yet goes into both documents, marked as a draft, so that they cover the whole system.
The owner signs it off afterwards, part by part, and the mark goes. Turned down: keeping drafts only in the design
patches until they're signed. The price: a reader has to look at the mark to know what counts.

### D103. Room code keeps its room's limits after a load

2027-01-02, #663. For Crystallizer, Nexus.

Code that a room made keeps that room's limits when a saved world is loaded: what the room took away is taken away
again. Turned down: ending the limits at the save and writing that down. *Not built yet.*

## Marks and checks

### D34. A Book has one flag for "a check is owed"

2026-12-15, #372. For DevOps Control Plane, Spellbook, Meld.

It is off only when the Book has no open incident and nothing that waits for a check. Turned down: a quick way
around it for a single spell while it is up. A better signal is a talk of its own (#342).

### D35. A recheck is lazy

2026-12-16, #209 (note 7779866738). For DevOps Control Plane, Meld.

A change marks the spell, and the next meld reads the mark. There is no list of work to do. Turned down: a set of
changed indexes, which every mark filled and nothing read.

### D36. The check of the whole system and the check of one spell stay apart

2026-09-26, epic `comptime_ir_phase_pipeline`. For SpellCompiler.

Each can be run without the other. Turned down: fusing the phases 5 to 7 into one.

## Order, and who acts

### D22. Melder is identity-first

2026-12-19, #209 and #382. For Aetheric Mediator, Aether.

An identity is one actor on one thread. Above the worlds, a claim belongs to an identity, and a call inside its own
open session joins that session. A call of another identity gets in only when it names the session. Turned down:
claims that belong to a transaction.

### D23. The admission plane keeps changes apart, and no new lock does

2026-08-03 (epic `conflict_manager_zombie`) and 2026-12-06 (#359). For Transaction Admission Plane.

Every request ends in one of three ways. It gets in, it waits, or it's refused with the name of who holds the place.
Slower binds are fine for it. `cleanup_spell` doesn't go through it (D2).

### D24. The Aetheric Mediator doesn't depend on the Aether

2026-07-31, epic `aetheric_mediator_subsystem`. For Aetheric Mediator, Aether.

It stands above the planes of the worlds, and doesn't replace them.

### D37. A load keeps its claim as long as it runs

2026-12-19, #209. For Crystallizer, Aetheric Mediator, Aether.

Finding a world that exists never waits for it. Creating one on another thread does, for 30 seconds at most, and is
then refused. A recorded mode that doesn't fit the live world is reported, and the live one stays. Since D65, a whole
saved world isn't loaded into one that exists, so the last sentence holds for a saved conduit and for a checkpoint.

## What Melder tells

*Its last sentence is replaced by D73.*

### D25. Every broken spell has an incident, and the root cause has one that they point to

2026-12-15, #372. For DevOps Control Plane.

Melder opens and closes them itself. An automatic world has none.

Since 2026-12-31 (#529) a class built on a broken one has the pointing incident too.

### D26. Melder remembers who changed what, and why

2026-12-15, #372. For DevOps Control Plane.

The last 256 changes of each world, and its latest 256 closed incidents, in memory. *Not built yet* in full: only a
notch records why, a bind doesn't name its spell, and no public call reads the records. Creating or deleting a
cluster, a new link policy and the end of a root leave none.

### D27. Agents reach DevOps through their room

2026-12-16 and 2026-12-17, #379 and #380. For Nexus, DevOps Control Plane.

The `devops_` commands serve only the conduits that the agent's Rift gives it. The codegen and the capability room
have them, and the static room doesn't. Turned down: an accessor on the Conduit.

## Recording and building again

### D28. The Crystallizer is for dynamic worlds

2026-07-05, epic `agent_object_persistence_loop`. For Crystallizer.

An automatic world records nothing.

### D29. A world is built again through the normal public calls

2026-07-05, epic `agent_object_persistence_loop`, and 2026-07-11, epic `crystallizer_v3_horizon_iteration`. For
Crystallizer.

There are no special loaders. Only configurations are loaded directly, because they have to come back as recorded.
Ids that belong to one run are recorded, and never brought back.

### D30. What was recorded comes back as it was

2026-10-17, #219. For Crystallizer.

That includes a version that is parked alone in its index. *Not built yet.*

### D38. A world that isn't recorded isn't touched by the Crystallizer

2026-07-05, epic `agent_object_persistence_loop`. For Crystallizer, and for every part that reports to it.

It only listens. While it's off, nothing is different. While it's on, a dynamic conjure is refused when something
was bound before the configuration was final, because a recorded world must not start out wrong. A later text says
that recording never changes how Melder runs. That goes further than the decision did (#300).

### D39. The services are set up in one order

2026-07-05, epic `agent_object_persistence_loop`. For Aether, Crystallizer, MutationResearch, Nexus.

Aether, Crystallizer, MutationResearch, Nexus, and then the worlds. In what order they restore and end is still open
(#321).

### D40. One profile is active, and everything that is recorded goes there

2026-07-05, epic `agent_object_persistence_loop`. For Crystallizer.

There is always one called "default". A new profile becomes the active one, unless the caller says otherwise. It's
one for the whole process. *Open:* whether that still fits D22 when several agents record.

### D41. MutationResearch derives, and doesn't act

2026-07-02, epic `agent_object_persistence_loop`. For MutationResearch.

It answers from what the Crystallizer holds: which version is active, how two of them differ, and how far a change
reaches. It works in dynamic worlds only.

### D47. A plan that an older Melder cached is never used

2026-09-23, epic `invalidate_creation_cache_on_melder_version_change`. For SpellCompiler.

A new release makes its plans anew.

### D65. A whole saved world is only loaded where no world of its name exists

2026-12-28, #416. For Crystallizer, AethericFrame.

When a world of that name exists already, the load says so and does nothing. That holds for every mode, and also
before the world's first conjure. A single saved conduit is left alone: it loads into a world that exists. The error
doesn't send anybody to another world, because links, borrowing, lookups by id and the rooms' access rules go by the
world's name. Turned down: a warning only, and a refusal for automatic worlds only.

*Replaced by D73.*

### D73. A load never builds over something that is there

2026-12-29, #499 and #517. For Crystallizer, AethericFrame, Aether. It takes the place of D65 and of the last
sentence of D37.

A load never builds over something that is there. When anything that it brings is taken (a frame, conduit or
cluster of that name, a bound class or address, a module with other code), or it brings a Nexus or a
MutationResearch and one is active, it refuses, names each of them, and builds nothing. What is free loads, also
a saved conduit into a live frame. A load that fails takes back all that it has built, and ends nothing else.
Built in Melder 0.2.8359. Turned down: using an empty frame that has the saved settings, and keeping a live
Nexus or MutationResearch with a note in the report.

### D74. A managed spell isn't transferred without its objects while one is out

2026-12-29, #519. For ConduitWard, Creations.

A managed spell can't be transferred without its objects while one of them is out. The transfer raises before
anything changes, and says how many are out. It adds to D16 and D72. Not covered, and known to the owner: an
object given back by its class after its root ended, or after its spell was cleaned up and bound elsewhere, can
still go into another pool, and so can one that the caller built. Built in Melder 0.2.8360. Turned down: a pool that
records what it built, for its cost on each give-back, and refusing every transfer while an object is out.

### D75. A managed object built with an override counts once it's back

2026-12-29, #459 and #497. For Creations.

An object that was built with an `override` doesn't count while it's out. Once it's back, the pool can lend out
more than its limit one time. When those come back, the surplus is closed, and the limit holds again. *Not built
yet.* Turned down: a comparison on each give-back, for its cost; it would also have refused some second
give-backs.

### D76. A program of one file starts again from what it saved

2026-12-29, #515. For Crystallizer.

A program of one file is known by the name of its file. A class from that file is built again when a program of
the name runs and the class is there; where there is no file, the class name alone counts. Otherwise the load
names both programs and builds nothing. When the file is also at the path that it was saved from, a class that
is gone is left out and named, and the rest loads; when none of the classes is there, nothing loads. A worker
process counts as the program that started it. Built in Melder 0.2.8362, but for the rule for a class that is gone, which D77 replaces. Turned down: the class name alone, the whole path as what names a program, and
leaving the rest out wherever the file lies.

### D77. A class that is gone refuses the load of a program of one file

2026-12-29, #515 and #524. For Crystallizer. It takes the place of D76's rule for a class that is gone.

When a class of the started file was deleted or renamed, the load is refused and builds nothing, also while the
file lies where it was saved from. The owner had chosen the other way the same day, and took it back to keep it
simple. Built in Melder 0.2.8362. Revisit with #524.

### D78. A change that research can't record is finished, and then raises

2026-12-29, #402 and #497. For MutationResearch, Spellbook, Conduit.

When MutationResearch can't record a bind, a parked bind or a notch, the change is finished, and then the call
raises, saying what is bound, that research has no record of it, why, and the way out. The calls that make the
mistake in the first place are refused. It holds for research alone: what the Crystallizer and Nexus do when
they can't hear of a change is still open. Turned down: returning as usual with a line in the log. Built in
Melder 0.2.8367.

### D79. A direct cleanup of a room or a cluster does the whole job

2026-12-29, #494, #495 and #497. For Nexus, ConduitCluster Auto-Sharing.

`rift.cleanup()` does all that `remove_rift` does: it waits for the threads that are inside, up to the
configured time, and raises when they stay, and a world that Nexus made for its rooms ends with its last room.
`cluster.cleanup()` does all that `delete_cluster` does. Neither is refused. Built in Melder 0.2.8367.

### D80. Recording loads no module

2026-12-29, #537. For Crystallizer.

Neither a bind nor the check before a load loads a module that the program hasn't loaded. Melder searches for a
module itself, and runs nothing. A module that does something when it's loaded, such as signing itself in as a
plugin, isn't loaded by a bind any more; the program imports it. *Not built yet.* Turned down: recording only
what is loaded, and loading a module and taking it out again.

### D81. A saved class names the installed packages that its modules import

2026-12-29, #530. For Crystallizer.

A saved class names each installed package that its modules import, with its version. It restores what was ruled
on 2026-07-19. *Not built yet.*

### D82. An installed package that can't be read stops no bind

2026-12-29, #538. For Binding Pipeline, Crystallizer. An exception to D6.

An installed package that can't be read stops no bind. A warning names it, and a class from it counts with an
unknown version, so its id changes once the package is installed again. *Not built yet.* Turned down: an error
that names the broken package.

### D83. A SpellContract without a provider is a missing input like any other

2026-12-29, #532. For SpellCompiler, Meld, Spellbook.

A `SpellContract` without a provider is a missing input like any other: the `override` of a meld can hand its
value over, also on the class itself. The contract is answered by the Spellbook of the class that is melded.
While nothing fills it, a meld that needs it raises before anything is built, and names the class, the parameter
and the contract. It takes the place of the gate of 2026-10-16, which refused the class itself. Built in Melder
0.2.8367.

## Rooms

### D51. A room is a container of policies and features, and the user decides

2026-12-24, #428. For Nexus.

Through the policies of a room, the user defines how tools work with it. That is what a room is for. Melder's job is
to make that convenient and easy.

### D52. The kind of room says how much an agent may change

2026-12-24, #428. For Nexus.

- **A static room** is for agents that should change less. It uses the objects that exist already, and creates none.
  It can still change what is inside them.
- **A capability room** has what a static one has, and more. It runs no code.
- **A codegen room** is the most open one, and runs code.

Turned down: a static room that only looks.

### D31. The docs say what a codegen profile really limits

2026-11-21, #337. For Nexus.

That is the Python that a room may run. What a profile says about conduits and spells doesn't hold for room code
yet. The owner designs that with the architect (#338).

### D44. Nexus creates a world through a Spellbook, and hands out a conduit

2026-04-21, epic `refactor_nexus_frame_realization_into_spellbook_mediated_rooted_creation`. For Nexus.

It never hands out the frame. The caller can choose the name.

### D45. A world can have several sets of access rules

2026-04-11, epic `frame_scoped_contract_registries_and_rift_binding`. For Nexus.

A Rift chooses one of them. When it names none, it gets the one called "default". Turned down: one set of rules for
everybody in a world. *Not kept today:* on 2026-04-21, a task took the choice out, and no word of the owner about
that is on record. Since then, every Rift reads a set that has the name of its world (#423).

A note of 2026-12-29 (#423): a room reads "default" again. A set of rules that somebody has registered under the
name of the world is refused until a Rift can choose its set (#427). Built in Melder 0.2.8367.

### D50. A rule above closes everything below it

2026-04-04, task `design_profile_contracts_and_access_boundaries`. For Nexus.

Access rules stand on several levels: the world, a conduit, a Spellbook, a spell and its members. A room gets
something only when every level above it allows it. A lower rule can take away more. When it opens what a higher one
has closed, it's refused, and the error names the contradiction. Turned down: the lower rule wins.

## What comes later

### D46. Async comes later, as a kind of conduit that belongs to a thread

2026-10-05, epic `melder_services_and_pools`. For Conduit, Creations.

*Not built yet.* Until then, nothing in the design may stand in its way. Turned down: following the running task
from the inside, and cleanup by `yield`.
