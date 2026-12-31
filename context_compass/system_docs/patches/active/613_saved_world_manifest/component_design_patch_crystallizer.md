<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Crystallizer

- **Signed off:** not yet, this is a draft. The owner asked for a version check and a manifest on 2026-12-31, and
  the same day said that any 3.14 release is fine for a save from 3.14 (#625). The other sentences wait for a yes.
- **Worked in:** nothing yet.
- **Comes from:** the owner, 2026-12-31: a saved world isn't moved to another Python version for now, and users are
  told (#556); then, the same day, a version check and a manifest on what is saved. D69: Melder migrates nothing.
- **Builds on:** nothing. The entry has its two promises on record paths already (#616), and they stay.

## What changes, for a part that has an entry

| Line | It says today | It will say |
| --- | --- | --- |
| Promises | nothing | Everything that Melder saves for a later load, a checkpoint, a formation, a graft and any kind added later, carries a manifest: the full Python version, the Melder version, the record's format and the day it was made. |
| Promises | nothing | A load under another Python feature version than the one that saved, such as 3.15 for a save from 3.14, is refused before anything is built. The error says what made the save, what runs now, and that a saved world can't be moved to another Python version. |
| Promises | nothing | Any release of the same Python series loads, such as a save from 3.14.7 under 3.14.11, and nothing is said about the last number. A different Melder version doesn't refuse a load either. |
| Promises | nothing | A save without a manifest, made before this, loads as it does today, and the report says that it doesn't name its Python. |

**Stays:** the record's format still decides what can be read at all, and nothing is converted (D69). The cache of
saved plans isn't loaded by a user and keeps its own rule (D47, D66): what doesn't fit is built again, silently.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| Every save has a manifest | Make each kind of save and read its manifest: the four values are those of the running program | New |
| Another feature version is refused | Load a save whose manifest names another feature version: it's refused, the error names both versions, and nothing was built or changed | New |
| Any release of the series loads | Load a save whose manifest names another 3.14 release: it loads as one from the same release does | New |
| A save without a manifest | Load one: it loads as before, and the report says that no Python version is named | New |

With the real thing: save under 3.14 and load under 3.15, refused. A save made under one machine's store and
loaded through an external store keeps its manifest.

## From which day it counts

Saves made from that build on carry a manifest. Older saves load as before.

## Why

- Today such a load reports success and leaves saved research naming spell ids that no spell has (run by melder_0,
  2026-12-31, on #556). The owner wants a clear error that says what made the save.
- The series and not the patch release: a spell ID includes the interpreter's series only, so every release of it
  keeps every ID (run: the same IDs under 3.14.7 and 3.14.11, others under 3.15). The owner: checking closer than
  the series is too strict.
- The manifest is also what a later upgrader reads to know what it converts from.
- Not chosen: the guides' warning alone, which a load doesn't enforce.
