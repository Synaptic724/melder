<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Binding Pipeline: parent Protocols, and which package a module comes from

- **From:** commit 9369399a4 (Melder 0.2.8362). Not built.
- **Built from:** the plan of wave 4 on #497, approved by the owner on 2026-12-29, without a look at each give-back.

Allowed by the signed design of Binding Pipeline (cases 8 and 11); #486 needs no sentence (melder_architect).

## Purpose and boundary
A new internal class, `InstalledPackages`, in `aether/spellbook/bind/`: it answers for each module which installed
package's files hold it. The Aether makes and ends it; each Book's `SpellCodeDigest` borrows it.

## Behavior (`src_components.md`)
- `Bind._structurally_implements_protocol`: also goes through the parent Protocols, by the rule Bind has for what a
  Protocol is (#461). A class, an object or a staged version without a parent's member is refused, naming it. Names
  with an underscore, data without a value and parameters aren't checked, as for a Protocol's own members.
- "`importlib.metadata.version` of the top-level name, else the first distribution in sorted order that
  `packages_distributions()` maps it to, else `?==?`" and "a namespace package that several distributions install is
  named by the first in sorted order"
  after: the package whose files hold the module counts (#463). The package with the import's own name is asked first,
  all of them only when it doesn't hold the file; when none lists it, the answer of today stays.
- "The third-party verdict is memoized per module name and the version per top-level name, in the digest instance"
  after: the version and distribution memos of the digest go away; `InstalledPackages` answers, once for the whole
  program, so a Book no longer searches every package again (#486).

## Interface and failure modes
New refusal at a bind (#461). No new public name.

## State, lifecycle, ordering
One owner, the Aether (D64); two threads may ask at once. A package installed later is found, because an unknown module
is looked up anew. A package upgraded while the program runs keeps the answer, as the loaded code stays.

## Validation
The plan's rows; two threads at once; the end with the Aether.

## Unknowns
1. Whether `load_collisions.py` needs the new class (one line), which melder_1 settles with melder_0.
