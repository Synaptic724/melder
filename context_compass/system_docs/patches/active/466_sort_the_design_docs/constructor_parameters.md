<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# What a constructor's parameter becomes

**Signed off:** the section "What counts as that class", with its ten cases, 2026-12-30, on #408 (built in
0.2.8384, and worked into the design docs that day). The rest is a
draft. It goes with the entry "SpellCompiler".

This is the detail behind the entry "SpellCompiler", which is a draft in `component_design_patch_spell_compiler.md`,
in the same folder. It says what Melder does today, at source 0.2.8346. melder_0 ran every line of it (#398, answer
A), unless it says otherwise. What is *published* stands in the README or the docs. For the rest, the owner hasn't
said yet that it was meant.

**When it's read:** once, at the bind.

**Whoever melds can always give a parameter** with `override`. That doesn't help against what conjure has refused
already.

## What Melder fills in

- **A class:** the spell of that class, or of another version of it, that was bound without a spellframe and without
  a name (*published*, D8, D53). Kept since 0.2.8384 (#408); before, the name of
  the class decided alone.
  - Nothing is bound: conjure goes through, and the meld raises UnresolvedInputError. It names the parameter and the
    ways out (*published*).
  - It's bound only under a frame or a name: conjure refuses, and says where (D8).
- **A Protocol:** the one spell that is bound under it (*published*).
  - Nothing is bound: as for a class.
  - Two or more: conjure refuses, and names them (*published*, D9).
- **Text, or a name that is only imported for the type checker:** the name is looked up. When it isn't found, the
  text itself is the name of what is asked for.
- **`list[...]`** of a class, a Protocol or a text: all that fit (*published*).
  - Nothing fits: an automatic world refuses at conjure, and a dynamic one gives an empty list.
- **An optional one without a default:** as without "optional". When nothing is bound, the meld raises, and it isn't
  `None`.
- **`SpellMap` as the default:** exactly that address (*published*). When nothing is bound there, it waits as an
  input (D9).
- **`SpellContract` as the default:** what the contract lends (*published*). An automatic world always refuses it at
  conjure.

A class from Python's own library counts as a class. So `where: Path` is something that Melder looks for.

## What Melder leaves to the caller

- **One with any other default,** also `None`: the default stays, also when a provider is bound (*published*).
- **`int`, `str`, `Any`, `object`, or no annotation:** nothing. When nobody gives it, the meld fails with Python's
  own TypeError.
- **Any other shape,** such as two types in a union, `dict[...]`, `tuple[...]`, `Sequence[...]`, `Callable[...]`,
  `Annotated[...]` or `list[str]`: nothing, also when there is a provider for a class inside. The same TypeError.
- **`*args` and `**kwargs`:** nothing, and they're empty. With a class as their annotation, conjure refuses.

A parameter that can only be given by its position is filled in like any other. When the caller has to give it, the
override is a tuple or a list, because a name isn't accepted.

## Which constructor counts

- **An inherited one:** as if it were the class's own. *Not kept today* when its annotations are text, or are only
  imported for the type checker (#390).
- **`__new__` and `__init__` in one class:** only `__new__`. *Open:* whether that was meant.
- **`__new__` with text annotations:** the names aren't looked up at all today. *Proposed:* as for `__init__`
  (#390).
- **An inherited `__new__`, and an `__init__` of its own:** the `__init__`.
- **`(*args, **kwargs)` that passes everything on:** Melder sees nothing to fill in, and doesn't look behind it.
- **A dataclass, a named tuple, a generic or an abstract base:** as any constructor.
- **A function, a method or a lambda:** its parameters are read like a constructor's. Only `unique` is allowed
  (*published*), and a lambda needs a binding name.
- **An object that exists already,** or a class whose signature Python can't read: it asks for nothing.

## Cases for the check of #390

The base constructor stands in a module of its own, with its annotations as text. The subclass has no constructor,
and stands in another module.

1. The base asks for `**kwargs: Any`, and the subclass's module doesn't know `Any`. The class can be bound, and
   conjure goes through. *Today* conjure refuses.
2. The base asks for `value: Any`. That is left to the caller. *Today* Melder looks for something that is called
   "Any".
3. The base asks for `engine: Engine`, and the subclass's module says `from engines import Motor as Engine`. The
   Engine arrives. *Today* it's the Motor.
4. The base asks for `engine: Engine`, and the subclass has `Engine = int` in its body. The Engine arrives. *Today*
   it's taken for a plain type, and the meld fails.
5. The base asks for `part: Part`, and `Part` is written in the body of the base class. The Part arrives. *Today*
   the meld raises.
6. `__new__(cls, size: int)`, with the annotations as text. The size is left to the caller. *Today* Melder looks for
   something that is called "int".
7. The same base without text annotations. Everything is as it is today.

## What counts as "that class" (#408)

The owner decided it on 2026-12-24 (D53): a class annotation takes the class that it names, or another version of
the same index. When only a different class of that name is bound, an error says so. *Built in 0.2.8384.*

How that is kept: the address finds the index, and the index answers only for its own. A Protocol goes the same way.

- **Why not the name alone:** two classes called `Pool` have nothing to do with each other. Today, one arrives in
  place of the other, and nothing raises. Capital letters don't count either.
- **Why not the class alone:** a new version is another class object, and often from another module. After a notch,
  everybody who asks for the old class has to get the new version (D10, D14).
- **An index remembers what it has served,** also after a version was cleaned up (D15). Otherwise its consumers
  would lose their provider at that moment. It remembers each class by its module and qualified name, and a class
  made inside a function (`<locals>` in its qualified name) by the class itself, held weakly: two of those can share
  both. So a class that is unbound, edited and bound again is met by the edited one.
- **When only a name is known,** because a type is imported only for the type checker, the name decides, as today.
  The docs say so.
- **What has no provider waits as an input** (D9). The error names the class that was asked for, with its module,
  and says that another one of that name is bound.
- **`meld(TheClass)`, `purge` and `has_live_creation` follow the same rule,** because the README says that an
  annotation gives exactly what `meld(TheClass)` returns. A warm meld may not get slower for it (D18).

**#390 comes first, or together with this one.** Today, an inherited constructor can name another class of the same
name from the subclass's module, and the right object arrives all the same, because only the name counts.

Cases, with what has to come out. `Work.Pool` and `Garden.Pool` are two classes, and `Store` asks for `pool:
Work.Pool`:

1. Only `Garden.Pool` is bound. The meld of `Store` raises UnresolvedInputError. *Today* it gets a `Garden.Pool`.
2. `Garden.Pool` is bound plainly, and `Work.Pool` under a binding name. Conjure refuses `Store`, and names the
   place (D8). *Today* it gets a `Garden.Pool`.
3. `Work.Pool` is bound. A new version of it from another module is staged and notched. `Store` gets the new
   version. As today.
4. As in 3, and then the old version is cleaned up. `Store` still gets the new one. As today.
5. `Store` asks for `list[Work.Pool]`. A `Garden.Pool` isn't in the list, and neither is a function called `Pool`.
   *Today* both are.
6. Two Protocols of one name. A consumer of one doesn't get what is bound under the other. *Today* it does, and
   fails at the first call.
7. `Work.Pool` is imported only for the type checker. The name decides. As today.
8. A borrower has pulled the lender's `Garden.Pool`. Its `Store` doesn't get it. *Today* it does.
9. Only `Garden.Pool` is bound. `meld(Work.Pool)` and `purge(Work.Pool)` find nothing. *Today* the first returns a
   `Garden.Pool`, and the second closes it.
10. A warm meld takes as long as in the version before.

