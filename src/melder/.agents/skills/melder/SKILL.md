---
name: melder
description: Use the Melder Python package (import melder as md) - bind classes and functions into a Spellbook, conjure conduits, meld objects with their dependencies filled in, choose how objects are shared, and clean them up. Read it before you write or change code that imports melder.
---

# Melder

Melder builds your program's objects for you. You bind classes and functions into a Spellbook, conjure a conduit from it,
and meld what you need: Melder fills in each object's dependencies and keeps track of what it built. It needs Python 3.14
or newer, built for the free-threaded 3.14t.

```text
Spellbook            what can be built: classes, functions and ready objects, each bound with how it is shared
  Conduit            conjured from a Spellbook; you meld objects out of it
    lesser conduit   a child scope with its own per-conduit objects
```

## The smallest program

```python
import melder as md


class Database:
    """The store."""

    def __init__(self) -> None:
        """Start with no rows."""
        self.rows: list = []


class Orders:
    """Reads and writes orders."""

    def __init__(self, database: Database) -> None:
        """Keep the Database that Melder passes in."""
        self.database = database


def main() -> None:
    """Bind, conjure, meld, clean up."""
    book = md.Spellbook()
    book.bind(spell=Database, existence="unique")
    book.bind(spell=Orders, existence="many")
    conduit = book.conjure()

    orders = conduit.meld(Orders)
    assert orders.database is conduit.meld(Database)  # unique: one shared object
    assert conduit.meld(Orders) is not orders  # many: a new one at every meld
    print("orders share one database:", conduit.meld(Orders).database is orders.database)  # True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Read these two now

Before you write code that imports `melder`, read [how it fits together](references/start/how-it-fits.md) and
[rules and errors](references/start/rules.md). Read every other page when your task needs it.

## Find what you need

| You want to | Read | Level |
| --- | --- | --- |
| **Start here** | | |
| Understand the parts and their life | [How it fits together](references/start/how-it-fits.md) | beginner |
| Know the rules and read the first errors | [Rules and errors](references/start/rules.md) | beginner |
| Learn Melder in order | [The learning path](references/start/learning-path.md) | beginner to expert |
| **Binding** | | |
| Register a class, a function or an object you built | [Binding](references/binding/bind.md) | beginner to intermediate |
| Have two implementations of one thing, or group spells | [Names, frames and addresses](references/binding/names-and-frames.md) | beginner to intermediate |
| Chain the options of a registration | [SpellBinder](references/binding/spellbinder.md) | intermediate |
| Have classes declare their own registration | [Scanning](references/binding/scanning.md) | intermediate |
| Run code when objects are built or registered | [Hooks](references/binding/hooks.md) | intermediate to advanced |
| Check and refuse what an agent binds | [Review what agents bind](references/binding/agent-binding-review.md) | intermediate |
| **How objects are shared** | | |
| Decide what is shared and what is new | [Existence](references/lifetimes/existence.md) | beginner to advanced |
| Pool objects that are leased and given back | [Managed pools](references/lifetimes/managed-pools.md) | beginner to expert |
| **Getting objects** | | |
| Get objects out of a conduit | [Melding](references/resolving/meld.md) | beginner to intermediate |
| Have a class receive its dependencies | [Constructor injection](references/resolving/injection.md) | beginner to advanced |
| Pass values in at meld time, or swap one object deep in a graph | [Overrides](references/resolving/overrides.md) | intermediate to expert |
| Change a value several constructors down, and read why a key is refused | [Deep graph overrides](references/resolving/deep-graph-overrides.md) | advanced to expert |
| **Scopes and cleanup** | | |
| Give each request, job or thread its own objects | [Lesser conduits](references/scopes/lesser-conduits.md) | beginner to advanced |
| Close resources when a scope or the program ends | [Cleanup and disposal](references/scopes/cleanup-and-disposal.md) | beginner to advanced |
| Have objects per unit of work, or one per conduit family | [Spell spaces](references/scopes/spellspace.md) | beginner to expert |
| **Sharing between conduits** | | |
| Add, replace or remove spells after conjure | [Dynamic mode](references/sharing/dynamic-mode.md) | beginner to expert |
| Use another conduit's spells | [Linking](references/sharing/linking.md) | beginner to expert |
| Follow new versions, borrow everything or give loans back | [Borrowing by index](references/sharing/borrowing-by-index.md) | intermediate to advanced |
| Depend on what another conduit provides later | [Late binding](references/sharing/late-binding.md) | beginner to advanced |
| Decide who may borrow a spell, or which conduits may link | [Permissions](references/sharing/permissions.md) | beginner to expert |
| See what each ward policy does to links and loans | [Ward policies](references/sharing/ward-policies.md) | intermediate to advanced |
| Stop lending a spell on loan, or lend one from a closed conduit | [Lending control](references/sharing/lending-control.md) | intermediate to expert |
| Share one object, or everything, among several conduits | [Clusters](references/sharing/clusters.md) | beginner to expert |
| Move a spell and its objects to another conduit | [Transfer](references/sharing/transfer.md) | beginner to advanced |
| Find a conduit by name, or the owner of a spell | [The conduit cloud](references/sharing/conduit-cloud.md) | beginner to advanced |
| **Configuration** | | |
| Set teardown names, compile workers or timeouts | [Spellbook configuration](references/configuration/spellbook-configuration.md) | beginner to expert |
| Set process-wide rules: spell-id scope, storage home, logging switches | [Aether configuration](references/configuration/aether-configuration.md) | beginner to intermediate |
| Trace melds and conduits from a configuration | [Hooks from a configuration](references/configuration/hooks.md) | intermediate to advanced |
| Hook a running conduit, or watch links and loans | [Hooks on conduits, melds and links](references/configuration/conduit-hooks.md) | advanced to expert |
| Get Melder's own log messages | [Logging](references/configuration/logging.md) | beginner to intermediate |
| **Frames** | | |
| Keep parts of a program in separate worlds, and find them again | [Frames](references/frames/frames.md) | beginner to expert |
| Choose a world's mode and brakes before they freeze | [Frame posture](references/frames/posture.md) | beginner to expert |
| **Rooms** | | |
| Give an agent or a tool its own door into a running program | [Nexus and rifts](references/rooms/nexus-and-rifts.md) | beginner to advanced |
| Let a room look into, or act on, a frame you built | [Attach your frame](references/rooms/attach-your-frame.md) | beginner to advanced |
| Choose what an agent may do in its room | [Rift rooms](references/rooms/rift-rooms.md) | beginner to expert |
| Keep objects and results between an agent's steps | [The workstation](references/rooms/workstation.md) | beginner to advanced |
| Limit what a room may see and do, pause it or give it a frame | [Room access control](references/rooms/access-control.md) | beginner to expert |
| Give each job a child scope that others find by name | [Named scopes](references/rooms/named-scopes.md) | beginner to expert |
| **Codegen** | | |
| Let an agent run Python it wrote against your live objects | [Codegen room](references/codegen/codegen-room.md) | beginner to advanced |
| Run several agents' code at the same time | [Many agents](references/codegen/many-agents.md) | beginner to advanced |
| Know what a change would do before you run it, or compose two versions | [Foresight and composing](references/codegen/foresight-and-composing.md) | beginner to advanced |
| Write `typing.Protocol` classes from your classes | [Protocol crafter](references/codegen/protocol-crafter.md) | beginner to advanced |
| **Saving and restoring** | | |
| Save a program's structure and build it again | [Checkpoints](references/persistence/checkpoints.md) | beginner to expert |
| Get your world back after a restart | [Boot and restore](references/persistence/boot-and-restore.md) | beginner to advanced |
| Keep checkpoints in your own database or object store | [External persistence](references/persistence/external-persistence.md) | beginner to advanced |
| Save, copy or move one conduit, frame or spell | [Formations and grafts](references/persistence/formations-and-grafts.md) | beginner to advanced |
| Turn source text into a module, or read recorded source | [Synthetic modules](references/persistence/synthetic-modules.md) | beginner to expert |
| Choose where Melder keeps its files | [Storage folders](references/persistence/storage-folders.md) | beginner to advanced |
| **The research record** | | |
| Record which versions exist and where each belongs | [Research sets and lanes](references/research/sets-and-lanes.md) | beginner to expert |
| Read a recorded version's code, or what changed between two | [Diffs and recorded code](references/research/diffs-and-recorded-code.md) | beginner to expert |
| Try changes on a side lane and join them back | [Branch, join and organise](references/research/branch-join-organise.md) | beginner to expert |
| Treat versions as one subsystem, and see what a change reaches | [Compositions and impact](references/research/compositions-and-impact.md) | beginner to expert |
| See recorded code, reach, drift and history | [Research views](references/research/views.md) | beginner to advanced |
| **Changing a running program** | | |
| Swap a class for a new version, and back | [Versions and notch](references/runtime-change/versions-and-notch.md) | beginner to advanced |
| Make several changes act as one step | [Transactions](references/runtime-change/transactions.md) | beginner to expert |
| Lend, take back, swap and hold agents out while it runs | [Live rewiring](references/runtime-change/live-rewiring.md) | beginner to expert |
| **Looking inside** | | |
| See what a frame holds without touching its objects | [The frame viewer](references/introspection/frame-viewer.md) | beginner to expert |
| Find what a change broke, and validate | [Incidents and validation](references/introspection/incidents-and-validation.md) | beginner to advanced |
| Learn how Melder itself works, from the package | [System documents](references/introspection/system-documents.md) | beginner to expert |
| Make sortable ids, or write a class that owns resources | [Ids and helpers](references/introspection/ids-and-helpers.md) | beginner to advanced |
| **Errors** | | |
| Know why bind or conjure raised | [Errors from bind and conjure](references/errors/bind-and-conjure.md) | beginner to intermediate |
| Know what meld and cleanup raise, and what to catch | [Errors from meld and cleanup](references/errors/meld-and-cleanup.md) | beginner to advanced |

## Rules that hold everywhere

- `import melder as md`, and use only `md.` names.
- Bind, then `conjure()`. Binding after it raises `RuntimeError`, unless the world is dynamic: its first conjure passed
  `dynamic=True`.
- A Spellbook conjures one conduit, and conduit names are unique per world (`"default"` unless you give one).
- Melding what isn't bound raises `KeyError`.
- A constructor parameter receives the spell its annotation names when that class is bound bare and the parameter has
  no default.

Each page holds whole programs that run as they stand and print what their comments say. `md.__skills__.path` is the
skills folder, so a page reads as
`(md.__skills__.path / "melder/references/<folder>/<page>.md").read_text(encoding="utf-8")`.
