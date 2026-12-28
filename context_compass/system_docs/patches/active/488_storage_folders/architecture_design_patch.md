<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, where Melder stores things

- **Signed off:** Not yet. This is a draft. The owner wants #488 built (2026-12-28), and it's built after the
  sign-off.
- **Worked in:** Nothing yet.
- **Comes from:** #488, with the owner's ideas of 2026-12-28, and #509.
- **Builds on:** Nothing.

Everything below is *proposed*, unless it says otherwise.

## Main parts

| What is stored | The part that saves and loads it | Its kind |
| --- | --- | --- |
| Saved build plans | Spellbook | Melder can make it again |
| Caches of Melder's own built files, such as the bind guard | The loader that runs at import | Melder can make it again |
| Checkpoints | Crystallizer | People save it on purpose |
| Formations | Crystallizer | People save it on purpose |

**One small new thing says where all of this lies.** It sits at the bottom, and uses nothing else of Melder, so
code that runs at import can use it. Each part keeps its own saving, loading and cleanup.

## Who may use what

Every part that saves or loads asks that one place for its folder, for both. No part works out a folder itself.

## What holds everywhere

**The folders**
- Melder writes nothing inside its installed package.
- What it can make again lies in the user's cache folder, and what people saved lies in the user's data folder.

| System | Can be made again | Saved by people |
| --- | --- | --- |
| Linux | `melder` under `$XDG_CACHE_HOME`, or `~/.cache` | `melder` under `$XDG_DATA_HOME`, or `~/.local/share` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- One environment variable, `MELDER_HOME`, holds one absolute path. Set, it moves both, to `cache` and `data` under
  that path. It's read when `melder` is imported.
- **The cache** (D66): under the cache folder lies one folder for each version of Melder, and in it one for each
  installed copy, named by a short hash of the folder that the package is installed in. So two programs never
  write into each other's files.
- In the data folder, each installed copy has a folder of its own, and there are no versions.

**What can be made again**
- A version that finds no folder of its own makes it, and deletes the folders of older versions (D66). It never
  deletes a newer one. Two processes may do this at once, and neither fails. What can't be deleted is left for
  the next time.
- Several processes may write the same build plan file. Each writes it whole, from what it holds in memory, at the
  end of a conjure or a meld, so the last one wins. What the file loses is built again (*recovered*; read, not
  run). No lock is needed.
- Anything there may be deleted at any time, also while a program runs. Melder makes it again.
- There are at most 100 saved build plans in a copy's folder. The one saved longest ago goes first (#509).

**What people saved**
- A new version of Melder never deletes or moves it.
- Only a call made for it deletes a checkpoint or a formation, and the limit that checkpoints have already.
- Programs that use one installed copy share this folder, as they do today.
- A program can name the folder for its checkpoints and formations in the Crystallizer's configuration. Then a
  new environment or a moved project still finds them, and programs with different folders don't share.
- **Not solved here:** a load can mix what two programs, or two runs of one, saved into the same folder (#510).
  No layout of folders repairs that, because two runs of one program share the folder on purpose. The repair is
  in how a load picks its checkpoints.

**When a folder can't be written**
- The caches are skipped, and Melder runs on (*recovered*).
- Saving a checkpoint or a formation raises, and names the folder and `MELDER_HOME`.

**Also**
- Melder needs no other package, so it works these folders out itself (D49, D66).
- **Cleanup** (D57, D64): the new place holds only paths, and has nothing to end. On disk, each set of files has one
  part that's responsible for removing them: the version folders, the new place; the build plans above the limit,
  Spellbook's cache; checkpoints and formations, the Crystallizer.

## What changes for people

- What Melder saves is no longer found inside `site-packages`.
- Checkpoints and formations that were saved under the package stay where they are, and aren't found any more. The
  release note says where they are.
- A world's own setting for a cache folder names a folder inside Melder's cache folder, no longer inside the
  package.
- A program that still runs an older version loses its caches when a newer version first runs on the machine,
  and makes them again.
- A new environment at another path, or a moved project, doesn't find what was saved, unless the program named
  its folder. The files stay where they are.

## Methods and structure

As the whole system (D59, D61, D63). No exceptions.

## Kinds of checks

None has been run.

1. With the package installed read-only: bind, conjure, save a checkpoint, start again, and load it.
2. With `MELDER_HOME` set: nothing is written outside it.
3. Run a newer version. The folders of older versions are gone, those of newer ones stay, and the checkpoints
   still load.
4. Start two processes of a new version at once. Neither fails.
5. Delete the cache folder while a program runs. It goes on.
6. Save build plans for 101 pairs of world and root conduit. There are 100 files.

## Why

- The owner wants this reorganized: it lies inside `site-packages` with a normal install, and people have to be able
  to delete what's in it (#488).
- The owner decided that the cache moves out of the package, that Melder works the folder out itself, and that
  a new version deletes the caches of older ones (D66, 2026-12-28).
- Turned down: files that all programs share inside a version's folder, because two programs with the same names
  for their worlds would write over each other's build plans.

## How it is today

Read at Melder 0.2.8350, and not run. All four lie inside the package folder. The build plans can be moved inside the
package only, for each world. A read-only install skips the caches, and saving a checkpoint or a formation raises.
Checkpoints have a limit, and build plans have none.
