# Melder 0.2.8329

**Unreleased**

## Codegen validation accepts every way Python binds a name

Room code that binds a name through an exception handler, a match pattern or a type parameter was refused by codegen
validation, although it is valid Python: `except ValueError as e:` followed by `str(e)` was refused with "Name 'e' is
not available in the codegen namespace.", and so were `case n:`, `case [first, *rest]:`, `case {'a': v, **rest}:`,
`case int() as n:` and `def first[T](items: list[T]) -> T:` (GitHub issue #337). Name resolution counted only
assignment-style bindings, definitions, parameters and imports. It now counts every binding form - `except ... as` and
`except* ... as`, the match captures and PEP 695 type parameters included - so such code validates and runs. A name
that nothing in the code binds is still refused with the same message.

## `execute_codegen` returns what room code printed

What room code printed went to the stdout of the process running Melder, where the agent that sent the code never saw
it. A codegen room now captures it: `execute_codegen`'s payload carries it under a new `output` key, also when the code
raised (beside `runtime_error`), and nothing reaches the host's stdout.

```python
payload = command.execute_codegen("print('rows:', 3)\nresult = {'answer': 42}\n", frame_name="ops")
# {'accepted': True, 'frame_name': 'ops', 'result': {'answer': 42}, 'output': 'rows: 3\n'}
```

Two new room settings control it, fixed when the room is created:
`RiftConfiguration.with_codegen_output_capture(enabled)` (on by default) and `with_codegen_output_limit(characters)`
(65,536 by default). Text past the limit is dropped and `output` ends with one line, "[output truncated: N more
characters not kept]". A limit below 1 is refused with ValueError, a bool or a non-int with TypeError.
`print(..., file=x)` still writes to `x`, and a materialized module's `print` is unchanged. `execute_codegen`'s
docstring - the room's own help - now says that assigning `result` returns a value and names every payload key (GitHub
issue #337).

**Breaking change:** in a codegen room, room code's `print` no longer reaches the host process's stdout by default.
To keep the old behaviour, create the room from a configuration with `.with_codegen_output_capture(False)`.

## A room's commands can be listed, explained and run by name

A room offered its commands as methods and their names through `list_supported_command_methods()`, and nothing more.
A caller that ran them by name - as an agent's tool layer does - used `getattr(room, name)(**arguments)`: a missing
argument raised Python's `TypeError` in the caller, and any attribute of the room, `cleanup` included, was reachable
(GitHub issue #339). Every room - static, capability and codegen - now answers four more calls, all read from its
commands' own signatures and docstrings, so they cannot drift from the code:

- `describe_commands()`: each command with its signature and the first line of its docstring.
- `describe_command(name)`: one command's arguments (name, type, required, default) and its whole docstring.
- `run_command(name, arguments)`: runs a command of the room's list with keyword arguments and returns exactly what
  the command returns. A name outside the list, or arguments that do not fit the command's signature, are answered
  instead of raised; what the command itself raises still propagates.
- `tool_definitions()`: one `{name, description, input_schema}` per command, ready to offer each command as its own
  tool. The description is the docstring's text before `Args:`, each argument is described by its `Args:` entry,
  and the JSON Schema comes from the signature.

```python
command.run_command("validate_codegen", {})
# {'accepted': False, 'command': 'validate_codegen', 'reason': 'command_arguments_invalid',
#  'message': "Command 'validate_codegen' cannot run with these arguments: missing required argument 'code'.
#              Call it as validate_codegen(code: str, *, frame_name: Optional[str] = None) -> Dict[str, object].",
#  'missing_arguments': ('code',), 'unknown_arguments': ()}
```

`describe_commands` and `describe_command` are appended to every room's `list_supported_command_methods()`;
`run_command` and `tool_definitions` serve the caller and are not in it. A command run by name passes the same checks,
locks and hooks as a direct call. `validate_codegen`, `execute_codegen` and `materialize_codegen` no longer require
`frame_name`: when it is omitted they use the room's only assigned frame, as the room's other commands already did,
and a room assigned no frame or several raises the existing "Rift has no default runtime frame." `ValueError`.

## `execute_codegen` says where room code failed

A runtime failure reported only its type and message, so a failing bare `assert` came back as `"AssertionError: "`
with no line (GitHub issue #339). Every execute payload now carries `run_id`, the id of that run. A run that raised
also carries `runtime_error_line`, `runtime_error_run_id` and `runtime_error_line_text`: the innermost line of room
code on the failing path, the run whose code it is, and that line's text.

```python
command.execute_codegen("x = 1\nassert x == 2\n")
# {'accepted': False, 'frame_name': 'ops', 'run_id': '...', 'reason': 'codegen_execution_runtime_failed',
#  'runtime_error': 'AssertionError: ', 'runtime_error_line': 2, 'runtime_error_run_id': '...',
#  'runtime_error_line_text': 'assert x == 2'}
```

A failure inside a function an earlier run left on the room's workstation names that earlier run and the line of its
code; a failure inside melder or library code names the room line that called it. To quote such lines, a codegen room
keeps the source of every run that passed validation until the room is removed. `runtime_error` itself is unchanged.
`execute_codegen`'s docstring now says that each run starts from a fresh namespace and that state kept between runs
goes on the workstation (`workstation.bind_object(name, obj)`, then `workstation.get(name)`), and `research_heads`
says that each lane's tip is the newest version recorded there, not the active one: after a notch back,
`research_residency(spell_id)` names the active version.

## A late bind that fails its check says it is bound and broken

A bind after `conjure` - a late bind - registers its spell, and its structural check runs right after its bind window
commits, in the same call (GitHub issues #330 and #362). When the check fails, for example with HIDDEN_PROVIDER, the
spell stays bound and broken, as before, and the error now says so: its first line names the spell as bound but broken
and says nothing was undone, before the report of what is wrong. Fix the cause the report names - the spell's next meld
checks it again - or dispose it with `cleanup_spell` and bind the corrected class; binding the same object again is
refused as a duplicate, and `ensure_bound` answers it found.

```python
world = book.conjure(dynamic=True, name="world")
try:
    book.bind(spell=Host, existence="many")   # Host asks for a class bound only under a spellframe
except SpellbookValidationError as error:
    print(str(error).splitlines()[0])
# 'Host' (spell_id ...) is bound but broken: its structural check failed after its bind committed and nothing was
# undone, so its melds raise this error. Fix the cause the report below names, or dispose it with cleanup_spell and
# bind it again.
world.meld(Host)                              # SpellbookValidationError: the same report
```

In `with book.transaction("bind"):` every spell the window bound stays bound, and the error at the block's exit names
the broken ones. A spell the binding thread already compiled broken inside its window - by melding it there - is
reported the same way; it used to pass silently. A broken spell keeps its Book's meld validation on, so every meld of
that Book takes the validation path until the spell is fixed or disposed.

**Breaking change:** a late bind's `SpellbookValidationError` message now starts with the line above; the report
follows unchanged on the next lines. Code that compares the whole message should compare from the second line.

**Breaking change:** until a late bind's check has run, a meld on another thread that reaches one of its spells -
melding it, or melding a consumer whose plan would resolve it - raises `MeldExecutionError` "'<Name>' (spell_id <id>)
is being late-bound by another thread: its bind has not finished its structural check yet, so nothing is built from
it until the bind resolves. Meld again once that bind finishes; ...". Retry the meld once the bind finishes; there is
no wait. The thread that holds the window melds what it binds as before. One exception: a consumer that thread has
already melded inside its window is compiled, so another thread's meld of it in the window builds it - the window's
spells included - without the refusal; nothing undoes a late bind, so the spells it was built from stay registered.

Unchanged: binds before `conjure`, which compile at `conjure`; a late bind whose check passes; a window whose body
raises, which keeps what it bound; and every meld while no late bind is open in the frame, which pays one map read.

## A meld can name a spell index by its id

`Conduit.meld`, `SpellSpace.meld` and `Conduit.managed_spell_meld` take `spell_index_id=` beside `spell_id=` (GitHub
issue #346). A spell_id names one version; a spell index id names the index and melds whichever version it has active,
so one call follows every notch. The index is one the conduit's Spellbook owns, or borrows through an index link
(`add_index_to_contract`).

```python
spell_id = book.bind(spell=ReportService, existence="unique")
conduit = book.conjure(dynamic=True)
index = conduit.get_spell_by_spell_id(spell_id).spell_index

report = conduit.meld(spell_index_id=index.id)    # the version the index has active
id_v2 = conduit.bind_inactive(spell=EditedReportService, spell_index=index, existence="unique")
conduit.notch_spell(spell_index=index, spell_id=id_v2)
edited = conduit.meld(spell_index_id=index.id)    # the edited version: the index id follows the notch
```

`spell_index_id` takes no other selector: given with `spell`, `spell_id`, `spellframe` or `binding_name` it raises
`ValueError`, and a non-string raises `TypeError`. An id the Spellbook cannot answer raises `KeyError` "[MELD] No
SpellIndex found with spell_index_id: <id>. ..."; an index that holds only parked versions - one
`remove_from_spell_index` created - raises `KeyError` "[MELD] SpellIndex <id> has no active version to meld: ...",
naming them. A version granted on its own (`add_spell_to_contract`) shares that version, not its index: meld it by its
spell_id.

A meld of a parked version's spell_id still raises `KeyError` "[MELD] No spell found with spell_id: <id>", and the text
now says where the version is parked and how to reach the index's active version: "'<Name>' (spell_id <id>) is a
parked version of SpellIndex <index id>, and a meld builds only an active version. Meld spell_index_id='<index id>'
for the version that index has active, or notch this one active first." Code that matches the first words is
unaffected.

Performance: every warm meld that does not pass `spell_index_id` - by spell_id, by name or by class - is 6 to 11 ns
slower on an automatic conduit (measured on 3.14t with the GIL off: `meld(spell_id=...)` 253 -> 263 ns), because
Python fills one more keyword-only default on each call; dynamic melds stayed within run-to-run noise. A warm meld by
index id costs about one id meld more (468 ns automatic).

Known, and not changed here: a borrower's meld of a version its lender staged after `conjure` and has not melded yet
raises "Cannot build CreationContext before spell_codegen_creation exists" in every form, by index id included; meld
the version once through the lender first.

Unchanged: `spell_id=` and every other form; purge, the live-creation probes and the version verbs, which take
spell_ids.

## One route retires a spell

A spell - a version of a spell index - is retired through one route, with two ways in: `Conduit.cleanup_spell`, the
agents' way, and `Spellbook.cleanup_spell`, the Book's, which goes through the root conduit once the Book is conjured.
A direct `Spell.cleanup()` of a live spell enters the same route (GitHub issue #343). Every retirement takes the
version out of every contract first (an index link or a version grant), then disposes it - an active version with its
index when it was the index's only one, a parked version alone - and ends the lineage cleanly when it was the last
version.

```python
spell_id = book.bind(spell=ReportService, existence="unique")
root = book.conjure(dynamic=True)
report = root.get_spell_by_spell_id(spell_id)
root.cleanup_spell(spell=report)                   # or book.cleanup_spell(spell=report), or report.cleanup()
book.bind(spell=ReportService, existence="many")   # bound again, another way
```

Fixed: once a Book's last spell was removed, its frame no longer saw the spell ids the Book bound afterwards, so the
same object could be bound again in another Book of the frame - or of another frame, while spell ids are unique per
process - and a second Book holding it could conjure: one object, two spells. Both are refused again ("Spell ID
collision detected", "Conjure refused"). A torn-down root also left an empty entry in its frame's spell registry
when its Book held no index; the root's teardown now takes the whole entry.

Fixed: an index that ended left its creation gate registered with the frame until the frame was torn down - one gate
per `bind_inactive` after `conjure`, per `cleanup_spell` of an index's last version and per index move that emptied
its source. An index now takes its gate with it.

Fixed: a version staged after `conjure`, or moved with `add_to_spell_index` or `remove_from_spell_index`, kept the
creation gate of the index it was first stamped on, so once notched active its melds passed a gate the rest of its
index did not use, and a rebuild of that index did not wait for them. A moved version now follows its index's gate.

**Breaking change:** `Spellbook.cleanup_and_remove_spell` is private (`_cleanup_and_remove_spell`); call
`cleanup_spell`.

**Breaking change:** a direct `Spell.cleanup()` of a live spell does what `cleanup_spell` does. It takes the version
out of every contract and tells index-link borrowers when its index goes; it disposes a parked version, which it
refused with "Spellbook could not resolve the requested local spell."; and it refuses the active version of an index
that still holds parked versions with `cleanup_spell`'s text, "cleanup_spell: spell <id> is the active member of a
multi-member index, ..." (it raised "Spellbook cannot remove spell <id>: ..."), naming the same remedies.

**Breaking change:** a spell is retired one at a time only in a dynamic frame, and only where a spell can be bound.
In an automatic frame `Conduit.cleanup_spell`, `Spellbook.cleanup_spell` and a direct `Spell.cleanup()` raise
`RuntimeError` "Dynamic environment is not enabled. cleanup_spell requires dynamic mode: ..." before and after
`conjure`; in a dynamic frame that refuses binding - `disable_bind`, or `disable_all_transactions_after_conjure` once
conjured - they raise `RuntimeError` "cleanup_spell is disabled for the current frame posture: ...". Either way nothing
changes, and the frame's spells go with their Spellbook - `book.cleanup()`, or the root conduit's teardown - as a bind
is refused there too. Until now a direct cleanup removed the spell, `cleanup_spell` of an active version in an
automatic frame failed at its invalidation, and the bind flags did not apply. A dynamic frame that binds retires spells
before and after `conjure`; before it, `cleanup_spell` of an active version now succeeds where it failed at the
invalidation.

Unchanged: a Book's and a root's teardown; `purge`; the objects already built from a retired version, which stay with
their holders until they are purged or their scope ends; the index moves and the notch; a late bind that its commit
refuses, which is still undone by its own steps.

## A lesser conduit torn down for good is no longer found by id

`Aether().get_conduit_by_id(lesser_id)` kept answering a lesser conduit torn down with `permanent_cleanup()` while its
parent lived, handing back the cleaned conduit, and a parent that retired many lessers this way kept every cleaned one
until the parent itself ended (GitHub issue #354). A lesser torn down for good now leaves its parent's registry, as a
lesser returned to its pool already did, so the lookup raises its `ValueError` "Conduit with id '<id>' not found in
frame '<frame>'. ..." and the parent keeps nothing of it.

```python
lesser = root.create_lesser_conduit()
lesser_id = lesser.id
lesser.permanent_cleanup()
md.Aether().get_conduit_by_id(lesser_id)   # ValueError: Conduit with id '...' not found in frame 'default'. ...
```

Unchanged: a lesser returned to its pool, its siblings and its parent, and `Conduit.cleanup_lesser_conduits()`, which
still tears down every child.

## `new_ulid()` costs much less, most of all on many threads

`md.new_ulid()` and `ULID_Factory.new_ulid()` mint the same 26-character ids as before: the first ten characters are
the millisecond, so ids sort by time across milliseconds and are not ordered within one, and the last sixteen are 80
random bits from `os.urandom`. Two changes make a call cheaper.

- It looks up two characters at a time from a table built at import, instead of one character at a time (GitHub
  issue #355). Measured per call on free-threaded CPython 3.14 with the GIL off, against 0.2.8318: 3,179 -> 1,162 ns
  on one thread, 2,609 -> 1,126 ns on two, 1,292 -> 600 ns on four and 658 -> 332 ns on eight. The table costs about
  0.2 ms at import.
- Each thread mints from state of its own (GitHub issue #360): a batch of 256 random suffixes drawn with one
  `os.urandom(4096)` call, the ten characters of its current millisecond, and its own copy of the table. Threads
  minting at once no longer slow each other down through the shared table and `os.urandom`. Each thread's cost per
  call, measured with the GIL off against 0.2.8325 in the same process: 1,038 -> 316 ns on one thread and 3,430 ->
  509 ns on each of sixteen, for a call in the same millisecond as the thread's previous one; a call in a new
  millisecond costs about 760 ns on one thread and 1,630 ns on each of sixteen.

What else changes with #360: a thread's first call costs 26-41 microseconds once, while it draws its batch and copies
the table, and each minting thread keeps about 30 KB until it ends. A process created with `os.fork()` drops the batch
it inherited, so it never hands out its parent's random characters. Each random character now comes from one random
byte (its low five bits) instead of all sixteen coming from ten bytes read as one number; they are still 80 uniformly
random bits, so nothing that reads an id changes.

## `Pack` and `Package` leave Melder

**Breaking change:** `Pack`, `Package` and the module `melder.utilities.helpers.package` are removed (GitHub issue
#353). `from melder import Pack, Package` raises `ImportError`, and importing the module raises `ModuleNotFoundError`.
Nothing in Melder used them. To bind arguments to a callable, use `functools.partial` or a plain function or lambda:

```python
import functools

send = functools.partial(notifier.send, channel="ops")   # was Package(notifier.send, channel="ops")
send("deploy finished")
```

A chain composed with `|` becomes a small function that calls each step in turn.

## An elastic managed pool can be tuned per binding

An `elastic` managed spell's pool kept a fixed retention: a floor of the smaller of 20 and the limit, no headroom, a
30-minute pressure window and a 10% decay every 10 minutes. Five keyword-only bind options now set them per binding
(GitHub issue #351), on `Spellbook.bind` and `bind_inactive`, the conduit facades, `scan_bind` and
`SpellBinder.as_managed_spell_quantity` (as `baseline_idle`, `stretch_percent`, `settle_time_seconds`,
`decay_percent_per_interval` and `decay_interval_seconds`):

- `managed_spell_baseline_idle` - idle objects the pool always keeps, from 0 to the limit;
- `managed_spell_stretch_percent` - headroom, in percent of the idle count, added when the pool's target rises;
- `managed_spell_settle_time_seconds` - how long after the last build the pool counts as under pressure;
- `managed_spell_decay_percent_per_interval` - the percent of the raised target removed per decay step, 0 to 100;
- `managed_spell_decay_interval_seconds` - the seconds between decay steps once the pool has settled.

```python
book.bind(
    spell=RenderBuffer,
    existence=md.Existence.managed_spell_quantity,
    managed_spell_limit=64,
    managed_spell_baseline_idle=4,
    managed_spell_settle_time_seconds=30,
    managed_spell_decay_percent_per_interval=50,
    managed_spell_decay_interval_seconds=5,
)
```

Each option left out keeps its default, so a binding that sets none behaves as before and keeps its binding hash: no
creation cache goes cold and no record changes. The options are settings of the binding, never part of the spell_id:
change them as other managed settings change, with `cleanup_spell` and a new `bind`, which keeps the spell's pool and
every object in it. Bind refuses them before anything is registered on `limited_quantity` and `queue` (which keep
every idle object up to their limit) and on any other existence, with `ValueError`, and refuses a bool or a value of
another type with `TypeError` and a value out of range with `ValueError`, each message naming the option and its
range. A pool's `describe()` shows the values it runs with. Crystallizer records carry the options and restore and
graft bind with them; records are stamped 5.1.0, and a record written before replays with every option unset.

## Melder's own annotations spell unions with `Optional` and `Union`

Melder's type annotations now spell a union as `Optional[X]` or `Union[A, B]`, never with PEP 604's `|`: a codemod
rewrote 452 annotations in 40 modules and proved every module's code otherwise unchanged, and the package's one
`type: ignore` and four `from __future__ import annotations` are gone (GitHub issue #357). A test now fails the suite
when any of the three comes back. On Python 3.14 both spellings evaluate to the same `typing.Union`, so
`typing.get_type_hints`, `inspect.signature` and every runtime check see what they saw before.

Two readers see the spelling itself:

- A room's command catalog shows signatures as the source spells them. In a capability room, `meld`'s `override` reads
  `Optional[Union[dict, list, tuple]]` in `describe_command("meld")` and `describe_commands()` where it read
  `Optional[dict | list | tuple]`; `tool_definitions()` is unchanged.
- A spell_id covers the code of every class outside the standard library that a class inherits from, annotations
  included. A class of yours that subclasses one of these Melder classes gets a new spell_id, as it does whenever a
  Melder base class's code changes: `Aether`, `AetherConfiguration`, `AetherConfigurationBuilder`,
  `AethericFrameConfiguration`, `Conduit`, `Crystallizer`, `CrystallizerConfigurationBuilder`, `MutationResearch`,
  `ProtocolCrafter`, `Spell`, `SpellBinder`, `SpellContract`, `SpellIndex`, `SpellMap`, `Spellbook` and
  `ULID_Factory`. A class that only holds Melder objects or classes, or subclasses a Melder class this release left
  alone such as `Cleanable`, keeps its spell_id.

`ULID_Factory.is_ulid` answers False for a value that is not a string before it decodes anything; it answered False
before too, by catching the decoder's `TypeError`.

## A spell-ID collision has its own error type, one Book owns each spell ID, and you can ask first or bind in one step

**Breaking change:** a spell ID now belongs to one Spellbook from the moment it is bound (GitHub issue #361). A Book
that binds an object another Book already holds - in the same frame, or in any frame while spell IDs are process-wide,
the default - is refused at that bind with `SpellIdCollisionError`, before either Book conjures. Until now that second
bind went through and the second Book's conjure was refused instead ("Conjure refused: ..."), and two Books binding or
conjuring at the same moment could both end up owning the object. A Book holds what it binds until `cleanup_spell` or
the Book's own `cleanup()` gives it up. To use one object in several Books, bind it in one and share it with the others
through a link or a contract, or bind a distinct class in each. Under per-frame spell IDs each frame still keeps its
own: Books of different frames may each bind the object, and within a frame it belongs to one Book.

`Spellbook.bind` and `Spellbook.bind_inactive` now refuse an object that is already registered with
`SpellIdCollisionError` (`from melder import SpellIdCollisionError`). It is a `RuntimeError` subclass, so every
existing `except RuntimeError` keeps catching it; its message is the same text as before; and its `spell_id` attribute
names the spell the object is already registered as (GitHub issue #356).

```python
import melder as md

try:
    book.bind(spell=Cache, existence="unique", binding_name="second")
except md.SpellIdCollisionError as error:
    registered_as = error.spell_id
```

`Spellbook.registered_spell_id(obj)` asks the same question without binding: it returns the spell_id `obj` is
registered under wherever a bind would be refused - a version of this Book, active or parked, or another Book's from
the moment that Book binds it (every frame by default, the Book's frame under per-frame spell ids) - and None
otherwise. It registers nothing. The answer costs one lookup however many Books and frames exist (about 0.2
microseconds, measured with the GIL off, where a hit used to cost up to half a millisecond with 300 Books). A bind on
another thread can still land between the question and your own bind; `ensure_bound` closes that gap.

`Spellbook.ensure_bound(...)` and `Conduit.ensure_bound(...)` bind an object unless it is already registered, and
say which happened (GitHub issue #358). They take `bind`'s arguments and return `(spell_id, bound)`: `bound` is True
when the call registered the object, False when it was already registered wherever `bind` would have refused it -
then nothing is built and no registration callback runs. The check and the bind are one step against every bind of
every Book: threads racing to ensure one object, through one Book or several, bind it once, and every other call gets
its spell_id with False. A hit in another Book returns that spell's id too; `book.find_spell_by_spell_id(spell_id)`
is None when it is not this Book's. `bind` itself still raises on a collision.

```python
spell_id, bound = book.ensure_bound(spell=Cache, existence="unique")
```

`check_if_bound(obj)`, on the Spellbook and the Conduit, asks the same question as a bool. The new read-only
`Spellbook.process_wide_unique_spell_ids` says which spell-id regime the Book lives under, read from the Aether: True
when a spell_id may be registered only once in the whole process (the default), False when only once per frame - so
whether an object registered in another frame counts.

A transaction window that widens its scope after admission into a key another window holds now fails, with nothing
claimed, instead of holding that key alongside it (GitHub issue #361). A bind meets this only when a `cleanup_spell`
frees an address while another bind window holds it.

## Packaging and documentation

The codegen profile docstrings and `docs/expert/codegen.md` now state what a profile enforces on room code: its
capability rules - imports, the denied builtins, reflection, dunder access and nested codegen. Its frame, conduit and
spell rules, among them `safe`'s denial of linking, lesser conduits, transfers, spell creation, method calls and
attribute writes, are published to agents as the frame's `allowed_commands` but are not yet enforced on room code,
which can call any method of a live object it holds, such as the conduit `command.get_conduit_by_name` returns (GitHub
issue #338). The same page now lists what `execute_codegen` returns and the room settings above, including `run_id`,
the failure location and keeping state between runs on the workstation, and `docs/expert/agent-rooms.md` gains a
section on learning and running a room's commands by name (GitHub issue #339).

Two new kernel classes: `CodegenOutputCapture` (`melder.nexus.rift.codegen_system.namespace.codegen_output_capture`)
is room code's `print` in a capturing room, and `CommandCatalog` (`melder.nexus.rift.command_system.command_catalog`)
reads a room command's signature and docstring for the command line. The internal-bind guard manifest holds 637
entries (635 at 0.2.8310): neither class can be bound. The docstrings of `RiftConfiguration`,
`CodegenNameResolutionStrategy`, `CodegenNamespaceBuilder`, `CodegenBuiltinsStrategy`, `CodegenNamespace`,
`CodegenSystem`, `CodegenCompiler`, `CodegenExecutor`, `CodegenExecutionResult`, `CommandSystem` and its static,
capability and codegen rooms describe the changes; the source and test maps, their indexes and the source graph
describe them.

The docstrings of `Spellbook.bind`, `Spellbook.transaction`, `Spellbook.ensure_bound` and `Spellbook.scan` describe
the late bind's check after its commit, and `SpellState` gains the member `late_bind_in_progress`, declared after the
existing members (their legacy numbers are unchanged). `docs/expert/transactions.md` gains a section on a late bind
that fails its check and on retrying a meld that lands inside another thread's late bind. The source and test maps,
their indexes and the source graph describe the change (GitHub issues #330 and #362).

The docstrings of `Conduit.meld`, `Conduit.managed_spell_meld` and `SpellSpace.meld` describe `spell_index_id=` and its
measured cost, with a note that moving `spell_id` and `spell_index_id` into a door of their own would win the cost
back. The README, `docs/expert/governed-change.md`, `docs/intermediate/managed-spells.md` and beginner example 26 show
the index form. The source and test maps, their indexes and the source graph describe the change (GitHub issue #346).

The docstrings of `Conduit.cleanup_spell`, `Spellbook.cleanup_spell`, `Spell.cleanup`, the frame's spell-registry verbs
and the Spellbook steps that retire a version describe the one cleanup route, the dynamic-only posture and the gates
that follow their index. The agent guide (`agents/MELDER_AGENT_OPERATIONS.md`) says how to retire a spell. The source
and test maps, their indexes and the source graph describe the change (GitHub issue #343).

`ConduitWard.cleanup`, `cleanup_all_lesser_conduits` and `Aether.get_conduit_by_id` describe the lesser that leaves
its parent's registry (GitHub issue #354), and `new_ulid` describes its pair encoding (GitHub issue #355).
`docs/api.toml` no longer lists `Pack` and `Package`, and the internal-bind guard manifest holds 636 entries (637 at
0.2.8318): `Package` left with its module (GitHub issue #353). The docstrings of `Spellbook.bind` and
`bind_inactive`, the conduit facades, `SpellBinder.as_managed_spell_quantity`, `scan_bind`, `Spell`,
`BindingManifest`, `ManagedSpellMode`, `ManagedSpellQuantity`, `SpellCrystal` and `RecordVersion` describe the
elastic options; `docs/intermediate/managed-spells.md` gains a section on tuning an elastic pool, and the README and
the agent guide (`agents/MELDER_AGENT_OPERATIONS.md`) list the options (GitHub issue #351). The source and test maps,
their indexes and the source graph describe all four changes.

The API reference lists the managed bind options of `Spellbook.bind`, `bind_inactive` and `ensure_bound`, of their
conduit facades and of `scan_bind` one parameter at a time: each docstring entry now names its settings on one line,
which the documentation site's build requires (0.2.8329).

The docstring of `ULID_Factory.is_ulid` describes its string check. The source and test maps, their indexes and the
source graph describe the sweep, and the test map lists the new rule test (GitHub issue #357).

`docs/api.toml` lists `SpellIdCollisionError` with the errors, and the internal-bind guard manifest holds 637 entries
(636 at 0.2.8323): the new type cannot be bound. The docstrings of `Spellbook.bind`, `bind_inactive` and
`registered_spell_id` and the agent guide (`agents/MELDER_AGENT_OPERATIONS.md`) describe the typed refusal and the
question; the source and test maps, their indexes and the source graph describe the change (GitHub issue #356).

The docstrings of `Spellbook.ensure_bound`, `check_if_bound` and `process_wide_unique_spell_ids` and of the Conduit's
two doors describe the new calls, and the agent guide lists them with the collision rules. `Spellbook.bind`'s
docstring no longer says the resolved disposal order is part of the spell_id: it is part of the binding (its
binding hash) since 0.2.8258. The source and test maps, their indexes and the source graph describe the change
(GitHub issue #358).

The module docstring of `melder.utilities.helpers.ulid_factory` and the docstrings of `new_ulid` and `ULID_Factory`
describe the per-thread minting, what a thread keeps and the fork hook. The internal-bind guard manifest holds 638
entries (637 at 0.2.8325): the new internal class `_ThreadMint` cannot be bound. The source and test maps, their
indexes and the source graph describe the change (GitHub issue #360).

The docstrings of `Spellbook.bind`, `bind_inactive`, `registered_spell_id`, `check_if_bound` and `ensure_bound`
describe the claim at bind and its release, `AetherConfiguration.process_wide_unique_spell_ids` names the registry the
regime selects, and the agent guide's collision rules say a Book holds what it binds until it gives it up. The
internal-bind guard manifest holds 639 entries (638 at 0.2.8326): the new internal class `SpellIdRegistry` cannot be
bound. The source and test maps, their indexes and the source graph describe the change (GitHub issue #361).

Agent documentation metadata and the whole-repository LLM bundles are rebuilt for 0.2.8329.
