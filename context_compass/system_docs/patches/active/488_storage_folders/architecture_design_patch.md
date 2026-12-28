<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, where Melder stores things and whose they are

- **Signed off:** Not yet. This is a draft. The owner wants #488 built (2026-12-28), and it's built after the sign-off.
- **Worked in:** Nothing yet.
- **Comes from:** #488, with what the owner said on 2026-12-28, #509, #506 and D66.
- **Builds on:** Nothing.

Everything below is *proposed*, unless it says otherwise.

## Main parts

| What is stored | The part that saves and loads it | Its kind |
| --- | --- | --- |
| Saved build plans | Spellbook | Melder can make it again |
| Caches of Melder's own built files, such as the bind guard | The loader that runs at import | Melder can make it again |
| Checkpoints | Crystallizer | People save it on purpose |
| Formations | Crystallizer | People save it on purpose |

- **One small new thing says where all of this lies.** It sits at the bottom, and uses nothing else of Melder, so
  code that runs at import can use it.
- **The Aether hands out the Melder ID,** which says whose things these are. It comes from the Aether's
  configuration.

## Who may use what

Every part that saves or loads asks the one place for its folder, for both, and asks the Aether for the Melder ID.
No part works out a folder or an ID itself.

## What holds everywhere

**The Melder ID**
- A program sets it on the Aether's configuration, before its first world. It's any name that the program chooses,
  and it uses the same one each time it runs.
- Unset, it's `default`.
- Spellbooks and the Crystallizer file what they save under it.
- **A program that claims an ID which another running program holds, stops with an error.** The error says that the
  ID is in use, how to set another one on the Aether's configuration, and where the docs say it.
- A program claims its ID when it activates the Crystallizer. A program that saves no checkpoints claims none, so
  several processes of it run side by side as they do today.
- The claim ends with the Aether, and also when the process dies.
- Choosing IDs, and how programs are laid out over them, is the user's job.

**The folders**
- Melder writes nothing inside its installed package (D66).

| System | Can be made again | Saved by people |
| --- | --- | --- |
| Linux | `melder` under `$XDG_CACHE_HOME`, or `~/.cache` | `melder` under `$XDG_DATA_HOME`, or `~/.local/share` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- One environment variable, `MELDER_HOME`, holds one absolute path and moves both.
- **The cache** (D66): a folder for each version of Melder. In it, one for each installed copy, and in that one the
  build plans under each Melder ID. Melder's own built files don't depend on an ID.
- **What people saved:** a folder for each Melder ID, with no versions and no installed copy in between. So a new
  environment or a moved project still finds it.

**What can be made again**
- A version that finds no folder of its own makes it, and deletes the folders of older versions (D66). It never
  deletes a newer one. Two processes may do this at once, and neither fails. What can't be deleted is left for
  the next time.
- Several processes may write the same build plan file. Each writes it whole, at the end of a conjure or a meld, so
  the last one wins. What the file loses is built again (*recovered*; read, not run).
- Anything there may be deleted at any time, also while a program runs. Melder makes it again.
- There are at most 100 saved build plans in a folder. The one saved longest ago goes first (#509).

**What people saved**
- A new version of Melder never deletes or moves it.
- Only a call made for it deletes a checkpoint or a formation, and the limit that checkpoints have already.
- A load can still mix what two runs saved under one ID, one after the other (#510). The repair is its own.

**When a folder can't be written**
- The caches are skipped, and Melder runs on (*recovered*).
- Saving a checkpoint or a formation raises, and names the folder and `MELDER_HOME`.

**Also**
- Melder needs no other package, so it works these folders out itself (D49, D66).
- The loader at import closes every file that it opens (D64). Today it leaves each bundle that it reads to Python
  (#506, part of this refactor by the owner, 2026-12-28).
- **Cleanup** (D57, D64): the claim on an ID is released by the Aether, which owns it. On disk, the version folders
  are removed by the new place, the build plans above the limit by Spellbook's cache, and checkpoints and
  formations by the Crystallizer.

## What changes for people

- What Melder saves is no longer found inside `site-packages`.
- Checkpoints and formations that were saved under the package stay where they are, and aren't found any more. The
  release note says where they are.
- Programs that set no ID share one folder of checkpoints for the whole machine, with one limit. Two of them can't
  have the Crystallizer on at the same time. Today, each environment has its own folder.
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
3. Run a newer version. The folders of older versions are gone, those of newer ones stay, and the checkpoints
   still load.
4. Start a second program with an ID in use, and the Crystallizer on. It stops with the error, and the first goes
   on. End the first, and the second starts.
5. Start two processes of one program without the Crystallizer. Both run.
6. Set an ID, save, move the project to another environment, and load.
7. Delete the cache folder while a program runs. It goes on.
8. Save build plans for 101 pairs of world and root conduit. There are 100 files.

## Why

- The owner wants this reorganized: it lies inside `site-packages` with a normal install, and people have to be able
  to delete what's in it (#488).
- The owner decided that the cache moves out of the package, that Melder works the folder out itself, and that a new
  version deletes the caches of older ones (D66, 2026-12-28).
- The owner's idea of an ID on the Aether's configuration, with `default`, an error for one that's in use, and the
  rest left to the user (2026-12-28).
- Turned down: telling programs apart by where the package is installed, for what people saved, because a new
  environment wouldn't find it.

## How it is today

Read at Melder 0.2.8350, and not run. All four lie inside the package folder. The build plans can be moved inside the
package only, for each world. A read-only install skips the caches, and saving a checkpoint or a formation raises.
Checkpoints have a limit, and build plans have none.
