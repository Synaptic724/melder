<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Binding Pipeline, a package that is upgraded and loaded again

- **From:** commit 1db054c33 (Melder 0.2.8363). Not built.
- **Built from:** the plan of question 8 on #525, approved by the owner on 2026-12-29.

## Purpose and boundary
Unchanged. Only `InstalledPackages` changes; its owner, its lock and the order of its end stay.

## Behavior (`src_components.md`, "Installed third-party code")
- "The answer is kept for each module for the whole program, so a package is searched once and not once for each Book"
  after: the answer is kept for each load of a module. It is kept with the `__spec__` that the module had; after
  `importlib.reload` or a new import that is another object, so the module is looked up again, and what was read about
  packages is read again. One search still serves every Book.
- The known limit about a package installed while the program runs, under a first name that was there before, stays.

## Interface and failure modes
No new call or error. A class that is loaded again after an upgrade gets an id of its own, and binds beside the old one.

## State, lifecycle, ordering
The old `__spec__` is dropped when it is replaced, and with everything else when the Aether ends. No module is held. An
upgrade without a reload changes nothing. A bind of an installed class reads one attribute more; a meld reads nothing
new.

## Same line elsewhere
`InstalledPackages`' node in the source graph ("kept for each module").

## Validation
Two tests that fail first: the answer names the new version after a reload, and the new class binds in another
Spellbook.

## Unknowns
1. The old class, asked for again after the reload, gets the new version, as on 0.2.8362. Which load a class came from
   stays open (question 4 on #525).
