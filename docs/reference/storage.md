# Where Melder stores things

Melder writes nothing inside its installed package, so a read-only `site-packages`
is enough. Everything lies in two folders of the user:

| System | What Melder can make again | What you save |
| --- | --- | --- |
| Linux | `$XDG_CACHE_HOME/melder`, or `~/.cache/melder` | `$XDG_DATA_HOME/melder`, or `~/.local/share/melder` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

The first folder holds the saved build plans, which let a program start faster. The
second one holds your checkpoints and formations, with a folder for each profile.
Your program can ask for both:

```python
import melder as md

folders = md.Aether().storage_folders
print(folders.cache_folder)  # you may delete it at any time
print(folders.data_folder)   # your checkpoints and formations
```

## Move both folders

Set the variable `MELDER_HOME` to an absolute path before the program starts. The
caches then lie in `cache` under that path, and what you save lies in `data`. A
container needs this when only a mounted folder can be written.

A program can also name the path itself, before its first world:

```python
configuration = md.Aether().create_configuration().with_defaults()
configuration.with_melder_home("/srv/shop/melder")
md.Aether().activate(configuration.activate())
```

- The path in the program comes before the variable.
- While a world exists, another path is refused, because its files would lie in two places.
- What Melder writes while `melder` is imported follows `MELDER_HOME` only.
- Moving the path moves no files.

## Give each program a profile of its own

All programs of a user share the data folder. What a program saves lies under its
profile, and that is `default` when it names none. Two programs in one profile share
its limit on checkpoints. And a start with `CrystallizerBootstrap` takes the newest
checkpoint, whichever program saved it. When that is a world of another program,
whose classes aren't there, the start is refused.

So name a profile when your program isn't alone:

```python
report = md.CrystallizerBootstrap().with_profile("shop").bootstrap()
```

The start makes `shop` the active profile, so what the program saves later goes
there, too. Each checkpoint holds one whole world, and a load needs no other file. So a
load never mixes two worlds, also when programs share a profile.

## What a checkpoint takes

Each checkpoint is one file, `<id>.json.gz`: the whole recorded world as JSON, packed
with gzip. It takes roughly half a kilobyte for each spell. So 100 checkpoints of a
world with 1,000 spells take about 50 MB. When it also keeps the text of your modules
(`with_retain_user_sources(True)`), a file is several times as big. Where that's too
much, keep fewer checkpoints:

```python
configuration = md.CrystallizerConfiguration().with_defaults()
configuration.with_max_persistence_crystals(20)
```

Formations are plain JSON files, in the folder `__formations__` of the profile.

## What gets deleted, and when

| What | When |
| --- | --- |
| Saved build plans | A folder keeps the newest 100. The one that was saved longest ago goes first |
| The caches of an older Melder | When a newer version runs for the first time on this computer |
| Checkpoints | Above `max_persistence_crystals` for each profile (100 by default), the oldest goes, and the others still load. Or with `delete_cached_checkpoint(...)` |
| Formations | Only with `delete_formation(...)` |

A new version of Melder never deletes or moves what you saved. Uninstalling Melder
leaves both folders where they are.

## When a folder can't be written

Melder goes on without its caches. `flush_checkpoint` and `save_formation` raise an
`OSError` that names the folder. On Windows, they first wait up to 3 seconds when
another program has the file open. An automatic checkpoint that can't be written fails
nothing. It writes a warning to Melder's log, which you only see when
[logging](../advanced/logging.md) is switched on.

## Coming from Melder 0.2.8353 or older

Older versions saved inside the installed package. Your checkpoints and formations
are still there, in
`<site-packages>/melder/__melder_cache__/__crystallizer_cache__/<profile>/`. Melder
doesn't look there any more, and deletes nothing there. To go on using them, copy the
folder of the profile into `data_folder`, before you delete that environment.

If you had mounted a writable folder at `melder/__melder_cache__`, set `MELDER_HOME`
to that folder instead. In it, move `__crystallizer_cache__/<profile>` to
`data/<profile>`.

The checkpoints of an older version hold only what had changed since the one before,
so a start needs all of them, and reads them all. What the program saves after that
holds the whole world. An older Melder can't load it.
