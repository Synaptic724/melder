<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, where Melder stores things

- **Signed off:** By the owner on 2026-12-28, the whole page, as at commit fe4da5e2b (#488). Two lines added later were signed with the plan the same day (#488, part 2).
- **Worked in:** 2026-12-28, the whole page, into `src_architecture_design.md` and
  `tests_architecture_design.md`, going by commit 4b228448c (0.2.8354). The folder waits while the owner reads the
  code.
- **Comes from:** #488, with what the owner said on 2026-12-28, #509, #506, #510, D66, D67 and D69.
- **Builds on:** Nothing.

## Main parts

| What is stored | The part that saves and loads it | Its kind |
| --- | --- | --- |
| Saved build plans | Spellbook | Melder can make it again |
| Caches of Melder's own built files, such as the bind guard | The loader that runs at import | Melder can make it again |
| Checkpoints | Crystallizer | People save it on purpose |
| Formations | Crystallizer | People save it on purpose |

- **One small new thing says where all of this lies.** It sits at the bottom, and uses nothing else of Melder, so
  code that runs at import can use it.

## Who may use what

Every part that saves or loads asks that one place for its folder, for both. No part works out a folder itself.

## What holds everywhere

**No program has an ID** (D67)
- No program claims anything, and none is refused because another one runs.
- What a program saves lies under its profile, which it can name today. Unnamed, it's `default`.
- Programs that share a profile share its folder and its checkpoint limit, and a formation saved under a name
  replaces one of that name. Laying programs out over profiles is the user's job.
- A start that loads the newest checkpoint of a shared profile gets the newest save of any
  program in it. When it can't build that, it stops with an error that says to name a profile or to set
  `MELDER_HOME`.

**The folders**
- Melder writes nothing inside its installed package (D66).

| System | Can be made again | Saved by people |
| --- | --- | --- |
| Linux | `melder` under `$XDG_CACHE_HOME`, or `~/.cache` | `melder` under `$XDG_DATA_HOME`, or `~/.local/share` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- One environment variable, `MELDER_HOME`, holds one absolute path and moves both.
- **The cache** (D66): a folder for each version of Melder, and in it one for each installed copy, named by a short
  hash of the folder that the package is installed in.
- **What people saved:** in the data folder, one folder for all versions of Melder, with a folder for each profile.
  So an upgrade, a new environment or a moved project still finds it.
- A program can also set the folder on the Aether's configuration, before its first world. What's written while
  `melder` is imported follows `MELDER_HOME` only.
- `Aether().storage_folders` shows both folders, and `AetherConfiguration.with_melder_home(path)` is the
  configuration's setting for them.

**What can be made again**
- A version that finds no folder of its own makes it, and deletes the folders of older versions (D66). It never
  deletes a newer one. Two processes may do this at once, and neither fails. What can't be deleted is left for
  the next time.
- Several processes may write the same build plan file. Each writes it whole, at the end of a conjure or a meld, so
  the last one wins. What the file loses is built again (*recovered*; read, not run).
- Anything there may be deleted at any time, also while a program runs. Melder makes it again.
- There are at most 100 saved build plans in a folder. The one saved longest ago goes first (#509).

**What people saved**
- Melder moves and converts nothing that was saved (D69). A load refuses a format version that it can't read, as
  it does today.
- A new version of Melder deletes nothing that was saved.
- Only a call made for it deletes a checkpoint or a formation, and the limit that checkpoints have already.
- **A load follows one line of saves** (D67): the checkpoint that's asked for and those that it continues, and
  nothing that another run saved beside them (#510).

**When a folder can't be written**
- The caches are skipped, and Melder runs on (*recovered*).
- Saving a checkpoint or a formation raises, and names the folder and `MELDER_HOME`.
- An automatic checkpoint that can't be written doesn't fail the change that set it off. The failure is logged.

**Also**
- Melder needs no other package, so it works these folders out itself (D49, D66).
- The loader at import closes every file that it opens (D64). Today it leaves each bundle that it reads to Python
  (#506, part of this refactor by the owner, 2026-12-28).
- **Cleanup** (D57, D64): on disk, the version folders are removed by the new place, the build plans above the limit
  by Spellbook's cache, and checkpoints and formations by the Crystallizer.

## What changes for people

- What Melder saves is no longer found inside `site-packages`.
- Checkpoints and formations that were saved under the package stay there, and aren't found any more. The release
  note says where they are.
- All projects of a user share the profiles, `default` among them. Today, each environment has its own.
- A program that still runs an older version loses its caches when a newer version first runs on the machine, and
  makes them again.
- A world's own setting for a cache folder names a folder inside Melder's cache folder, no longer inside the
  package.

## Methods and structure

As the whole system (D59, D61, D63). No exceptions.

## Kinds of checks

None has been run.

1. With the package installed read-only: bind, conjure, save a checkpoint, start again, and load it.
2. With `MELDER_HOME` set: nothing is written outside it.
3. Save, run a newer version with the same record format, and load. The older caches are gone, and the save is
   there.
4. Two programs save into one profile at once. Each load builds its own program's world, and neither fails.
5. Save, move the project to another environment, and load.
6. Delete the cache folder while a program runs. It goes on.
7. Save build plans for 101 pairs of world and root conduit. There are 100 files.
8. Turn automatic flushing on, make the data folder read-only, and remove a spell. It goes through, and the
   failure is logged.

## Why

- The owner wants this reorganized: it lies inside `site-packages` with a normal install, and people have to be able
  to delete what's in it (#488).
- The owner decided that the cache moves out of the package, that Melder works the folder out itself, and that a new
  version deletes the caches of older ones (D66, 2026-12-28).
- The owner decided that there's no ID that a program claims, and that programs which share a profile sort that out
  themselves (D67, 2026-12-28).
- The owner decided that nothing saved is migrated, and that a migrator is built if people ask for one (D69,
  2026-12-28).
- Turned down: an ID for each program with an error for one in use, because a second process of any program would
  fail, and every test would need an ID of its own.
- Turned down: telling programs apart by where the package is installed, for what people saved, because a new
  environment wouldn't find it.

## How it is today

Read at Melder 0.2.8350, and not run. All four lie inside the package folder. The build plans can be moved inside the
package only, for each world. A read-only install skips the caches, and saving a checkpoint or a formation raises.
Checkpoints have a limit, and build plans have none.
