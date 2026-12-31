<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus, room code

**Signed off:** By the owner, 2026-12-31, by voice (#452): the sheet as it stood at commit 52f60a7fc.

The 28 modules and 28 classes of story #452, as they are today, at source 0.2.8393: everything under
`nexus/rift/codegen_system/`. This is how a codegen room runs code that an agent wrote. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing.

- **Read by** melder_design_eng (with a subagent) on 2026-12-30, at commit 9260413f2.
  - *Read to the end:* all 28 modules.
  - *Read in part:* the callers (the three codegen commands, their memory record and `materialize_codegen`'s name
    check in `CodegenCommandSystem`; `CodegenRiftSpace`; the projection lookup in `Rift`; the sending of events and
    memory records), the codegen parts of `src_components.md`, single entries of the decisions index, the tickets
    #338 and #428, parts of #274, #311, #323, #337, #339, #344 and #345, and parts of the older epics and tasks
    about the engine.
  - *Not read:* the ACL compiler and the profiles beyond single functions, `Workstation` beyond `get_target`, the
    frame viewer, `SyntheticModule`, and the bodies of the tests (only their names, and the test doubles).
  - Where a line says "Run", it was run on a copy of that commit, in one process for each script, with a safe-profile
    room unless it says otherwise. melder_design_eng then held points
    3 and 15 against the code by reading.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it any
  more, the sheet says so. A D-number stands in `../design/decisions/INDEX.md`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a *run* is one `execute_codegen` call. *Room code* is the Python it runs. A *profile* is the frame's
  codegen rule set (`safe`, `hybrid`, `precision`, `permissive`, `full_access`). The *command lock* is the lock of the
  room's command system. The *engine lock* is the lock of `CodegenSystem`.
- **What the rules are:** they are checks in the application's own process. Melder says that a room is no protection
  against code that means harm. D31: what a profile limits is the Python that room code may run. What it says about
  conduits and spells doesn't hold for room code yet (#338).
- **Against the overview** (`nexus.md`): nothing here disagrees with it. It adds that a room's engine ends only its
  monitor (1), and that the ban on nested runs covers one name only (15).

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `CodegenSystem` | The engine of one codegen room | 1 to 5 |
| `CodegenTransactionContext` | What one request carries from stage to stage | 6 |
| `CodegenValidator` | Runs the checks on the source, in a fixed order | 7, 8 |
| `CodegenValidationResult` | The answer of the checks | 9 |
| `CodegenValidationReporter` | Turns that answer into a dictionary | nothing |
| `CodegenAstStructureStrategy` | Refuses some kinds of statement | 10 |
| `CodegenImportPolicyStrategy` | Checks import statements | nothing |
| `CodegenBuiltinPolicyStrategy` | Refuses calls of denied builtins | 11 |
| `CodegenNameResolutionStrategy` | Refuses names that nothing provides | 12 |
| `CodegenAttributeAccessStrategy` | Refuses dunder attributes | 13 |
| `CodegenReflectionPolicyStrategy` | Refuses reflection helpers | 14 |
| `CodegenRecursiveControlStrategy` | Refuses nested runs | 15 |
| `CodegenNamespaceConfiguration` | Says what a request's namespace holds | 16 |
| `CodegenNamespaceBuilder` | Builds that namespace | nothing |
| `CodegenBuiltinsStrategy` | Builds the builtins of a request | 17, 18 |
| `CodegenRoomObjectsStrategy` | Adds `viewer` | nothing |
| `CodegenWorkstationStrategy` | Adds `workstation` | nothing |
| `CodegenTargetStrategy` | Adds `target` | 19 |
| `CodegenCommandStrategy` | Adds `command` | nothing of its own, see 15 |
| `CodegenControlStrategy` | Adds `codegen` | nothing |
| `CodegenNamespace` | The live namespace of one run | 20 |
| `CodegenOutputCapture` | The room's `print` | see 6 and 20 |
| `CodegenControlSurface` | What room code sees as `codegen` | 21 |
| `CodegenCompiler` | Makes a code object, named after its run | 22 |
| `CodegenExecutor` | Runs it, and finds the failing line | 23, 24 |
| `CodegenExecutionResult` | The answer of a run | nothing |
| `CodegenMonitor` | Passes each step on to the publisher | nothing |
| `CodegenEventPublisher` | Sends the room events | 25 |

**New finds:** 1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 19, 20, 21, 22, 23, 24, 25. No ticket was found for
them in #274, #311, #323, #337, #338, #339, #344, #345 and #428; other tickets weren't searched for each point.
**With a ticket:** 2 (#323), 5 (#311), 16 (#338, #344), 18 (#345, in part). **Close to a ticket:** 3 (#344, #345).
**Decided:** none. **Stays like that:** none. **Known before, without a ticket:** none found.

## The objects

### `CodegenSystem`

- **What it does:** The engine of one codegen room. For each request it makes the context, runs the checks and, for
  a run, keeps the source, builds the namespace, compiles and runs. `validate_codegen_request` and
  `execute_codegen_request` return the context and the result; `validate_codegen` and `execute_codegen` return the
  result only; `build_materialize_builtins` gives `materialize_codegen` the builtins of a room.
- **Why it's like that:**
  - *An engine of its own, under a thin command system* (the owner's direction, 2026-04-23 and 2026-04-24, epic
    `investigate_codegen_foundation_acl_and_validation_strategy`).
  - *Check first, build the namespace afterwards.* So nothing is built for code that gets refused. The class's own
    text gives this reason.
  - *The source of every accepted run is kept,* so that a later run that fails inside an older function can quote
    the line (#339, 2026-11-22). That memory grows until the room is removed, which the owner accepted on that day.
  - *A frame without a projection runs under the safe posture* (0.2.8270, epic `codegen_room_policy_defects`,
    2026-10-25): before, such a request could open files.
  - *A codegen room is the most open kind of room* (D52).
- **Who relies on it:** `CodegenRiftSpace` makes and ends it. `CodegenCommandSystem` calls it for the three codegen
  commands. `CodegenControlSurface` calls it for nested runs.
- **How it ends:** The room's `cleanup` calls it, before the rest of the room. It takes the engine lock, so another
  thread's run finishes first. It cleans the monitor, empties the kept sources, and lets all its fields go. It
  borrows the Rift and the room. A later call raises, through `check_cleaned`.
- **What looks odd:**
  1. **Its cleanup ends only the monitor.** The validator, the reporter, the namespace builder, the compiler and the
     executor are its own, and it only lets them go (`codegen_system.py:180-193`). So their `cleanup()`, and those of
     the 13 strategies under them, don't run when a room is removed. Run: after `cleanup()`, all five said
     `cleaned == False`. D57 and D64 ask for the children to be ended. What speaks for leaving it: they hold only
     locks and each other.
  2. **One room runs one script at a time.** The engine lock is held from the context to the last event, the script
     included. The other requests of the room wait, `validate_codegen` too. Whether that should be so is question 13
     of #323. A script that never ends is task 2 of #345. *From reading.*
  3. **A script and a waiting check can stop each other for good.** `execute_codegen` runs the script without the
     command lock, so that other commands don't wait (#274, W5). `validate_codegen` and `materialize_codegen` still
     take the command lock and then wait for the engine lock. When that happens while a script runs, and the script
     then calls a command that takes the command lock (such as `command.list_conduit_ids()`), neither goes on. The
     script holds the engine lock and waits for the command lock; the other thread holds the command lock and waits
     for the engine lock. Run: both threads were still waiting after ten seconds, at those two places. #344 (item 8)
     measured a wait behind a script that calls nothing, and #345 (task 2) describes a script that never ends. This
     one needs only a normal script and one `validate_codegen` from a second agent.
  4. **Room code that removes its own room gets an `AttributeError`.** The same thread may re-take the engine lock, so
     `cleanup` runs under its own run and deletes the fields that the run still needs. After the script returns, the
     engine reads `_monitor`, which is gone. The command system expects this case and skips its memory record
     (`codegen_command_system.py`, the comment in the `finally`), but the caller still gets the error. Run on the test
     doubles, with a command that cleans the engine; not run with a real Rift.
  5. **A frame name that the room doesn't know runs, too.** `execute_codegen(code, frame_name="no_such_frame")` is
     accepted, under the safe posture, with all five room objects. Also, the lookup turns an `AttributeError`,
     `KeyError` or `ValueError` from anywhere inside it into "no projection" (`codegen_system.py:608-615`), so a
     fault there wouldn't show. Whether such a request should run is #311. Run.

### `CodegenTransactionContext`

- **What it does:** Holds one request: a new id (the `run_id` of the payload), the frame name, the source and its
  SHA-256, the projection, the namespace configuration and, for a run, the namespace.
- **Why it's like that:** Every stage reads the same object, so the events, the memory record and the result speak
  about the same request. Each request has its own, so two requests share no state.
- **Who relies on it:** Every stage of the engine; `CodegenCommandSystem`, for the memory record and the name check
  of `materialize_codegen`.
- **How it ends:** It has a `cleanup()` that lets everything go and doesn't end the projection, which it borrows.
  Nothing in `src` calls it. Its `_namespace` and `_namespace_configuration` are let go, not ended.
- **What looks odd:**
  6. **Nothing ends the objects of a request.** The context, the namespace, its configuration, the output capture,
     both result objects and the control surface are never cleaned by the engine or the command system. They go when
     the last reference goes. D57 and D64 ask for an owner that ends them. It also means that a promise of the output
     capture isn't kept: its text says that a thread which still prints after its request ended gets an error, and
     without a cleanup it gets none. Run: a run made no call of `CodegenNamespace.cleanup` or of the context's.

### `CodegenValidator`

- **What it does:** Parses the source. A syntax error ends it. Then it runs seven strategies in this order: structure,
  imports, builtins, names, attributes, reflection, nested runs. The first refusal is the answer.
- **Why it's like that:** Parsing first means that every strategy gets a tree. The strategies have taken their
  settings from the frame's profile since 2026-04-25 (epic
  `projection_driven_codegen_acl_validation_profiles`): keep ordinary Python usable, and check what can be checked in
  the source.
- **Who relies on it:** `CodegenSystem`, for all three commands.
- **How it ends:** Its `cleanup()` ends the seven strategies. Nothing in `src` calls it (1).
- **What looks odd:**
  7. **One refusal for each try.** `validation_issues` is a tuple, but it always holds one message. Code with an
     import, a denied call and an unknown name is told about the import only, so an agent needs one run for each
     fault. What speaks for leaving it: later checks may rest on earlier ones. Run.
  8. **Old leftovers.** The class's text still says that a valid script gets a "not implemented" answer. The methods
     that build such an answer (`not_implemented` on both result classes) have no caller in `src`, and neither have
     `CodegenNamespace.create_placeholder`, `CodegenTransactionContext.set_projection` and `codegen_system_id`.
     *From reading.*

### `CodegenValidationResult`

- **What it does:** Says whether the source was accepted, for which frame, why, and with which issue.
- **Why it's like that:** It's apart from the run's result, so a check without a run has no run fields.
- **Who relies on it:** The command system, the control surface, the publisher.
- **How it ends:** A `cleanup()` of plain values. Nothing calls it (6). It holds no object.
- **What looks odd:**
  9. **The answer of `validate_codegen` has no `run_id`.** The object holds the transaction id, and the events and the
     memory record carry it, but `to_payload` leaves it out (`codegen_validation_result.py:301-310`). A caller can't
     tie its answer to the record. Every answer of `execute_codegen` has one. *From reading.*

### `CodegenValidationReporter`

- **What it does:** Calls the result's `to_payload`.
- **Why it's like that:** So the formatting is apart from the decision. The class's text gives this reason.
- **Who relies on it:** `CodegenSystem.report_validation_result`.
- **How it ends:** It holds only its lock. Its `cleanup()` isn't called (1).
- **What looks odd:** Nothing.

### `CodegenAstStructureStrategy`

- **What it does:** Refuses `async def`, `await`, `async for`, `async with`, `global` and `nonlocal`.
- **Why it's like that:** The class's text says that shapes nobody planned for are refused first. Nothing was found on
  why these six.
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:**
  10. **`global` and `nonlocal` are refused under every profile,** `full_access` included, because the strategy reads
      no setting. A counter in a closure with `nonlocal n` is refused. No reason was found. Run under `full_access`.

### `CodegenImportPolicyStrategy`

- **What it does:** Refuses import statements when the profile has imports off. Otherwise it refuses relative imports,
  `*`, and roots that are denied or not on the allow list. It checks the first part of the name only.
- **Why it's like that:** An import brings in what no other check sees. The posture comes from the profile (epic of
  2026-04-25). The builtins strategy checks the same rule again when the code runs, for calls that
  the source check can't see (0.2.8271, the owner's choice on 2026-10-25).
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:** Nothing. The check covers the room code's own imports, not what an allowed module imports.

### `CodegenBuiltinPolicyStrategy`

- **What it does:** Refuses a call of a plain name that the profile denies, such as `open(...)` under `safe`.
- **Why it's like that:** It gives a clear message before the run. The name is also left out of the run's builtins,
  which is what holds when the call is written another way.
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:**
  11. **It goes by the written name.** Room code that defines its own function `dir` and calls it is refused with
      "Builtin 'dir' is not allowed". The reflection check does the same with its names. What speaks for leaving it:
      following which `dir` is meant needs scope rules that no check here has. Run.

### `CodegenNameResolutionStrategy`

- **What it does:** Refuses a name that is read and that nothing provides: not a room object, not a builtin that the
  profile leaves, and not bound anywhere in the code. It doesn't look at scopes.
- **Why it's like that:** It checks against the configuration, so no namespace has to exist yet. Every way in which
  Python binds a name counts since 0.2.8311 (#337, 2026-11-21): before, `except ... as error` was refused.
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:**
  12. **A module to publish is checked as if it ran in the room.** `materialize_codegen` uses the same checks, so
      `x = workstation` passes. The module runs with the room's builtins only, and fails with `NameError: name
      'workstation' is not defined`. Run.

### `CodegenAttributeAccessStrategy`

- **What it does:** When the profile denies dunder access, it refuses any written attribute that starts with `__`.
- **Why it's like that:** Such attributes lead from a room object to types and globals.
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:**
  13. **It also refuses ordinary class code.** `super().__init__('x')`, `self.__count` and `type(e).__name__` are
      refused under `safe`. The rule reads dotted attribute syntax only; it doesn't look at other ways in which Python
      reads an attribute. Run for `super().__init__()` and for `A.__module__`.

### `CodegenReflectionPolicyStrategy`

- **What it does:** When the profile denies unsafe reflection, it refuses calls of nine builtin names (`dir`,
  `getattr`, `hasattr`, `setattr`, `delattr`, `globals`, `locals`, `vars`, `type`), of calls on names that stand for
  `inspect`, `importlib` or `builtins`, and of some helpers imported from them.
- **Why it's like that:** Reflection turns text into an object, which the checks by name can't see.
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:**
  14. **It refuses `type(x)`, and it holds for the listed spellings only.** `result = type(1)` is refused under
      `safe`. The lists of helpers and of followed aliases are short, so the check is a help against plain use, as the
      class's text says ("obvious" use). Run for `type(1)`.

### `CodegenRecursiveControlStrategy`

- **What it does:** When the profile denies nested runs, it refuses `codegen.execute_codegen(...)` and
  `codegen.validate_codegen(...)`.
- **Why it's like that:** It was added on 2026-04-25 with the control surface, which checks the same at run time.
- **Who relies on it:** The validator.
- **How it ends:** It holds only a lock. The validator's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `validate` raises `RuntimeError` through `check_cleaned`.
- **What looks odd:**
  15. **The denial holds for the name `codegen` only.** `command` is in the same namespace and has the same two
      methods, and neither this check nor the command system asks whether nested runs are allowed. Under `safe`, the
      first line below is refused and the second runs: `codegen.execute_codegen('result = 1')` and
      `command.execute_codegen('result = 1')`. A nested run uses the profile of the frame it names, or of the room's
      default frame. Run.

### `CodegenNamespaceConfiguration`

- **What it does:** The settings of one request: which room objects, which imports, which builtins are denied, and
  whether reflection, dunder access and nested runs are allowed.
- **Why it's like that:** The checks and the builder read the same settings, so a check needs no namespace. With no
  projection, the denied builtins are read from the safe profile's list and not copied (0.2.8270).
- **Who relies on it:** All strategies, the builder, the engine.
- **How it ends:** A `cleanup()` of plain values. Nothing calls it (6).
- **What looks odd:**
  16. **The five switches for room objects are never turned off.** `include_viewer` to `include_codegen` are on by
      default, no profile and no caller sets them, so every profile gives `viewer`, `workstation`, `target`, `command`
      and `codegen`. What that means for a profile's rules is #338; whether a host should be able to choose is item 13
      of #344. *From reading.*

### `CodegenNamespaceBuilder`

- **What it does:** Asks six strategies for their names, builds the capture when the room captures output, and returns
  a `CodegenNamespace`. `build_builtins` gives only the builtins, for a published module.
- **Why it's like that:** One owner for each name in the namespace. A published module gets the room's builtins so
  that it can't do what room code can't (0.2.8272, 2026-10-25). It gets no capture, because it runs after the request
  has returned (#337).
- **Who relies on it:** `CodegenSystem`.
- **How it ends:** Its `cleanup()` ends the six strategies. Nothing in `src` calls it (1). A capture that no namespace
  took is cleaned at once.
- **What looks odd:** Nothing.

### `CodegenBuiltinsStrategy`

- **What it does:** Copies the interpreter's builtins, takes out the denied names, puts a checking `__import__` in
  when an import list applies, and puts the capture's `print` in.
- **Why it's like that:** A name that isn't there can't be called. The import wrapper is what holds at run time
  (0.2.8271). `print` is replaced, and the process's stdout isn't redirected (the owner, 2026-11-21, #337).
- **Who relies on it:** The builder; the import statements and calls of room code.
- **How it ends:** It holds only a lock. The builder's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `build_namespace_entries` raises `RuntimeError` through
  `check_cleaned`. The dictionary it returns belongs to the namespace.
- **What looks odd:**
  17. **`exit` and `quit` stay in every profile's builtins.** `exit()` under `safe` raises `SystemExit` to the caller
      of `execute_codegen` (23), and Python's `exit` closes the process's standard input first. Run: the caller got
      `SystemExit`, and a stand-in stream put in as standard input
      was closed.
  18. **Room code's `__name__` is `builtins`.** The namespace sets no `__name__`, so Python finds the one of the
      builtins. A class defined in a run says that it comes from `builtins`. #345 (task 1) records this for
      `__module__`, and that research then has no source for such a class. Run: `result = __name__` gives
      `'builtins'`.

### `CodegenRoomObjectsStrategy`

- **What it does:** Adds `viewer`, the room's frame viewer.
- **Why it's like that:** One strategy for each name. Nothing more is on record.
- **Who relies on it:** The builder; room code.
- **How it ends:** It holds only a lock. The builder's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `build_namespace_entries` raises `RuntimeError` through
  `check_cleaned`. The viewer is the room's.
- **What looks odd:** Nothing.

### `CodegenWorkstationStrategy`

- **What it does:** Adds `workstation`, the room's store of bound objects.
- **Why it's like that:** It's how a run keeps something for a later one, since each run starts with a new namespace.
  Agents share one workstation and settle its names themselves (the owner, 2026-11-08).
- **Who relies on it:** The builder; room code.
- **How it ends:** It holds only a lock. The builder's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `build_namespace_entries` raises `RuntimeError` through
  `check_cleaned`. The workstation is the room's.
- **What looks odd:** Nothing.

### `CodegenTargetStrategy`

- **What it does:** Adds `target`, the workstation's current target, or `None` when there is none.
- **Why it's like that:** Wired in on 2026-04-26 on the owner's approval (task `wire_codegen_target_into_namespace`).
  A room often has no target, and that mustn't stop a run.
- **Who relies on it:** The builder; room code.
- **How it ends:** It holds only a lock. The builder's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `build_namespace_entries` raises `RuntimeError` through
  `check_cleaned`. It borrows the target.
- **What looks odd:**
  19. **`target` is taken once, before the script starts.** After `workstation.set_target('b')` in a run, `target`
      still names the old object until the next run. And `None` means both "no target" and a target that is `None`.
      What speaks for leaving it: a run sees one fixed set of names. *From reading.*

### `CodegenCommandStrategy`

- **What it does:** Adds `command`, the room's own command system.
- **Why it's like that:** Room code goes through the same commands, rules and memory records as any caller of the
  room. The DevOps commands reach agents this way (D27).
- **Who relies on it:** The builder; room code.
- **How it ends:** It holds only a lock. The builder's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `build_namespace_entries` raises `RuntimeError` through
  `check_cleaned`. The command system is the room's.
- **What looks odd:** Nothing of its own. See 15. What `command` returns is a live object, see #338.

### `CodegenControlStrategy`

- **What it does:** Adds `codegen`: a new `CodegenControlSurface` with this request's frame and permission.
- **Why it's like that:** So room code never holds the engine itself (2026-04-25).
- **Who relies on it:** The builder; room code.
- **How it ends:** It holds only a lock. The builder's `cleanup()` ends it; nothing calls that today (1), so it goes
  with the last reference. After its own cleanup, `build_namespace_entries` raises `RuntimeError` through
  `check_cleaned`.
- **What looks odd:** Nothing.

### `CodegenNamespace`

- **What it does:** The globals of one run, a second dictionary for the locals, the configuration and the capture.
  `get_result` reads `result`; `get_output` reads the capture.
- **Why it's like that:** Each run starts fresh, so nothing leaks from one run into the next by name. The room's docs
  say so.
- **Who relies on it:** The executor. Every function that a run defines holds on to the globals.
- **How it ends:** Its `cleanup()` ends the capture and empties its dictionaries. Nothing calls it (6). A function
  kept on the workstation keeps the globals alive until the workstation lets it go or the room ends.
- **What looks odd:**
  20. **A function from an earlier run still lives in that run's world.** Its `print`, `command`, `target`, `codegen`
      and builtins are those of the run that defined it. So what it prints goes into the finished run's capture and
      shows in no answer, and the denied names are those of the defining run, not of the calling one. Run 1:
      `def say(): print('x')` and bind `say` on the workstation. Run 2: `workstation.get('say')()` answers
      `accepted: True` with no `output`. The room's docs offer keeping functions this way. Run for the print; the rest
      *from reading*. Note that emptying the namespace after a run (20 against 6) would break such functions.

### `CodegenOutputCapture`

- **What it does:** Stands in for `print`. It keeps the first 65,536 characters (the Rift's setting), counts the rest,
  and adds one line that says so. `print(..., file=x)` goes to `x`.
- **Why it's like that:** The payload is all that an agent sees of its run, and a loop mustn't fill the memory (#337,
  2026-11-21).
- **Who relies on it:** The builtins strategy, the namespace, the executor.
- **How it ends:** `cleanup()` drops the text; later calls raise. It's owned by the namespace, which nobody ends (6).
- **What looks odd:** Nothing of its own. See 6 and 20.

### `CodegenControlSurface`

- **What it does:** Gives room code `codegen.validate_codegen` and `codegen.execute_codegen`. It checks the permission,
  defaults the frame to the run's frame, and calls the engine.
- **Why it's like that:** Added on 2026-04-25, so the engine itself never enters a namespace. It checks the
  permission at run time, when the source check didn't see the call.
- **Who relies on it:** Room code.
- **How it ends:** It has no `cleanup()`. It holds the engine, which it borrows. One kept on the workstation keeps its
  run's frame and permission, and raises once the room is gone.
- **What looks odd:**
  21. **A nested run through `codegen` leaves no memory record.** It goes to the engine and not through the command
      system, so there is no record of its source, and no action hook runs for it. The same code through `command`
      leaves a record. Room events are still sent. Run under `full_access`: one record for two runs.

### `CodegenCompiler`

- **What it does:** Compiles the source under the file name `<melder-codegen:RUN_ID>`, and reads the id back from
  such a name.
- **Why it's like that:** So every function carries the run that defined it, and a failure can name it (#339,
  2026-11-22).
- **Who relies on it:** The engine and the executor.
- **How it ends:** It holds a lock. Its `cleanup()` isn't called (1).
- **What looks odd:**
  22. **Code can pass the check and then fail to compile.** Parsing accepts `return 1`, `break` or `yield 1` outside a
      function or loop; compiling doesn't. `validate_codegen` answers `accepted: True`. `execute_codegen` then raises
      `SyntaxError` to the caller instead of answering: no payload, no `run_id`, no "execution finished" event and no
      memory record, while the source stays kept. Run.

### `CodegenExecutor`

- **What it does:** Runs the code object with the namespace as globals and locals. It answers with `result` and the
  printed text, or with the error and the innermost room-code line.
- **Why it's like that:** A failed run has to say what failed and where, so an agent can repair it (#337 and #339).
- **Who relies on it:** `CodegenSystem`.
- **How it ends:** It holds a lock. Its `cleanup()` isn't called (1).
- **What looks odd:**
  23. **`SystemExit`, `KeyboardInterrupt` and `GeneratorExit` aren't caught.** `raise SystemExit(3)` under `safe` goes
      straight to the caller of `execute_codegen`: no payload, no printed text, no "finished" event, no memory record.
      What speaks for leaving it: an interrupt has to stop the program. Run for `SystemExit`.
  24. **After each good run, the whole namespace is copied into a second dictionary** (`codegen_executor.py:131-132`),
      only so that `get_result` can read `result` there. The code never runs with that dictionary. *From reading.*

### `CodegenExecutionResult`

- **What it does:** Says whether the run was accepted and why not, with the issue or the error, the line, `result`
  and the printed text. `result` is the live object, not a copy; a `result` of `None` is left out.
- **Why it's like that:** A caller has to tell a refusal from a failure. The keys for the place came with #339.
- **Who relies on it:** The command system, the control surface, the publisher.
- **How it ends:** A `cleanup()` that lets `result` go. Nothing calls it (6).
- **What looks odd:** Nothing of its own. See 6 and 8.

### `CodegenMonitor`

- **What it does:** Has one method for each step, and passes it to the publisher.
- **Why it's like that:** It keeps no history, so the room's memory system stays the only record. The class's text
  gives this reason.
- **Who relies on it:** `CodegenSystem`.
- **How it ends:** The engine's cleanup ends it, and it ends its publisher.
- **What looks odd:** Nothing.

### `CodegenEventPublisher`

- **What it does:** Sends a room event at the start and end of a check and of a run, with the transaction id, the
  hash and the length of the source, never the source itself.
- **Why it's like that:** One order of events for each room, and no queue of its own.
- **Who relies on it:** Whoever registers an event callback on the room.
- **How it ends:** The monitor ends it. It borrows the room and lets it go.
- **What looks odd:**
  25. **A callback that raises replaces the answer.** Callbacks run on the caller's thread, inside the request. When
      one raises at "execution finished", the script has run and its changes stay, but the caller gets the callback's
      error, no payload, and there is no memory record. At a "started" event it stops the request. Run for the
      finished event: the object was bound, the caller got the error.

## The life of one request

| Call | Locks | What it leaves behind |
| --- | --- | --- |
| `command.validate_codegen` | command, then engine | two events, one memory record |
| `command.execute_codegen`, accepted | engine only, while it runs | four events, a record, the kept source |
| the same, refused by a check | engine | four events, a record, nothing kept |
| the same, ending in 22, 23 or a raising last callback | engine | no answer, no record, the kept source |
| `codegen.execute_codegen` in room code | the engine lock again | events and the kept source, no record (21) |
| `command.materialize_codegen` | command, then engine | a record; a module, when it's accepted |
| removal of the room | engine | the kept sources are dropped |

Memory records exist only while the room's memory is enabled.

## What the owner added

Nothing yet.

**Still to work out,** by the team:

- What a profile's conduit and spell rules mean for room code (#338).
- Whether a room's scripts run one at a time, and whether engine locks may be held across agent code (#323).
- Whether a run can be bounded or stopped (#345, task 2).
- Whether a request for a frame without a projection should run (#311).
