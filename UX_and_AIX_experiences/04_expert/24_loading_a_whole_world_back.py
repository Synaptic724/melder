"""
TIER: expert (24)
GOAL: SEAL A WORLD, THEN UNFOLD IT AGAIN. Expert 01 taught the pod-boot
      ORDER; expert 09 taught what crosses the wire. This is the round
      trip itself - checkpoint a live world, put it in the cache, and
      unfold it back into the runtime.

      THE FIVE VERBS, IN ORDER
        create_checkpoint(profile, description) -> a ULID id
        describe_checkpoint(id)                 -> what got captured
        flush_checkpoint(id)                    -> seal it into the cache
        reload_cached_checkpoint(id)            -> cache back into ledger
        load_checkpoint(id)                     -> UNFOLD into the runtime
      Only the last one touches the live world. The first four move a
      record around; `load_checkpoint` is the boot verb.

      A LOAD NEVER BUILDS OVER SOMETHING THAT IS THERE
      Before it builds anything, it looks for everything that it would
      bring: frames, conduit and cluster names, bound classes, an active
      Nexus or MutationResearch. When one is taken, it refuses, and the
      error names EACH of them and how to clear it. A new process has
      nothing in the way. This lesson loads in the same process, so it
      ends its root, meets the refusal, and clears what that names. The
      recorder itself stays alive.

      A RESTORE IS NOT A RESURRECTION, AND THE REPORT SAYS SO
      `load_checkpoint` hands back a RestoreReport carrying:
        status                      did it complete
        built counts                how many of each kind came back
        shortfall entries           what could NOT be rebuilt
        identity translation map    OLD id -> NEW id
      That last field is the one to understand. Rebuilt objects get NEW
      identities - the world that comes back is equivalent, not
      identical - and the map is how you follow one thing across a boot.
      Anything holding a raw pre-restore id and expecting it to still
      resolve is holding a stale address, and the map is the only honest
      way to translate it.

      SHORTFALLS ARE REPORTED, NOT HIDDEN
      A spell whose class can no longer be imported, a module that
      moved, a binding whose target is gone - each becomes a shortfall
      ENTRY rather than a silent omission. Expert 18's law at the boot
      grain: a restore that quietly dropped what it could not rebuild
      would look identical to a world that never had those things, and
      the second invites everyone downstream to invent.

      CHECKPOINTS ACCUMULATE; THEY NEVER OVERWRITE
      Every `create_checkpoint` mints a new ULID and
      `list_checkpoint_ids()` returns them in exact ledger creation
      order. There is no "the checkpoint" - there is a history of them,
      and an id is the whole handle. Each one holds the WHOLE recorded
      world, so any of them loads without the others.

      AND THE OPERATOR'S ONE-CALL VERSION
        md.CrystallizerBootstrap()
            .with_crystallizer_configuration(...)
            .with_profile(...)
            .with_pull_remote(False)
            .bootstrap()
      That is expert 01's flow: the same steps in a fixed sequence, for
      the case where you are starting a process rather than inspecting a
      round trip. Note `with_preflight_gate` is an ACCEPTED NO-OP - the
      knob still exists and does nothing, and its own docstring says so
      rather than pretending.
SURFACE EXERCISED: md.Crystallizer create_checkpoint /
                   describe_checkpoint / flush_checkpoint /
                   list_cached_checkpoint_ids / list_checkpoint_ids /
                   reload_cached_checkpoint / load_checkpoint, and
                   md.CrystallizerBootstrap
VERIFY: rides the owner's 3.14t harness; asserts are the contract.
"""
import melder as md

FRAME = "restore-world"


class Ledger:
    def __init__(self) -> None:
        self.entries = []


class Auditor:
    def __init__(self) -> None:
        self.checked = 0


def main() -> None:
    """Seal and replay a complete world while keeping its in-memory recorder alive.

    Contract:
        Establish recording posture before binds, retire original runtime claims
        before replay and assert that rebuilt application state starts fresh.
        A retained ordinary Ledger reference has no disposer in this example.
    Returns:
        None.
    """
    # Custody first - nothing is recorded into a crystallizer that is not
    # yet recording (expert 22's ordering law).
    crystallizer = md.Crystallizer()
    crystallizer.activate(
        md.CrystallizerConfigurationBuilder().with_defaults().activate(),
    )
    research = md.MutationResearch()
    configuration = research.create_configuration()
    configuration.with_defaults().activate()
    research.activate(configuration)
    print("custody recording:", crystallizer.activated)

    # A REAL WORLD with two spells and a live object.
    # A RECORDED WORLD MUST BE BORN CONFIGURED. With custody active, a
    # dynamic conjure REFUSES if any bind ran before the configuration
    # was finalized - the profile record and default bootstrap would
    # otherwise durably persist binds made against unsettled config.
    spellbook_configuration = (
        md.SpellbookConfiguration(FRAME).with_defaults().finalize()
    )
    book = md.Spellbook(aetheric_frame=FRAME,
                        configuration=spellbook_configuration)
    # Establish dynamic recording posture before binding custody. Configuring
    # the frame afterward cannot retroactively record earlier automatic binds.
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
    )
    book.bind(spell=Ledger, existence="unique",
              permissions="create", binding_name="restore-ledger")
    book.bind(spell=Auditor, existence="many",
              permissions="create", binding_name="restore-auditor")
    conduit = book.conjure(name="restore-root")
    ledger = conduit.meld("Ledger", binding_name="restore-ledger")
    ledger.entries.append("before the checkpoint")
    print("world up; ledger holds", len(ledger.entries), "entry")

    # 1. SEAL IT. A checkpoint is minted, not overwritten.
    first_id = crystallizer.create_checkpoint()
    second_id = crystallizer.create_checkpoint()
    assert first_id != second_id
    ledger_of_ids = crystallizer.list_checkpoint_ids()
    print()
    print("two checkpoints minted:", first_id[:10], "...,", second_id[:10])
    print("list_checkpoint_ids() ->", len(ledger_of_ids),
          "in ledger creation order")
    print("  checkpoints ACCUMULATE - there is no 'the' checkpoint, and")
    print("  the id is the whole handle")

    # 2. WHAT IS ACTUALLY IN ONE?
    described = crystallizer.describe_checkpoint(second_id)
    print()
    print("describe_checkpoint keys:", sorted(described)[:8])
    counts = described.get("captured_counts")
    if isinstance(counts, dict):
        live = {k: v for k, v in counts.items() if v}
        print("captured:", live)

    # 3. SEAL IT INTO THE CACHE. Advanced 18's warning still applies -
    #    the cache is FIFO bounded, so a flush can evict an older entry.
    flushed = crystallizer.flush_checkpoint(second_id)
    assert second_id in flushed
    cached = crystallizer.list_cached_checkpoint_ids()
    assert second_id in cached
    print()
    print("flushed ->", len(flushed), " cached now:", len(cached))

    # 4. CACHE BACK INTO THE LEDGER. This is history bookkeeping, not a
    #    world change - nothing has been unfolded yet.
    summary = crystallizer.reload_cached_checkpoint(second_id)
    assert isinstance(summary, dict)
    print("reload_cached_checkpoint -> the checkpoint's own summary")
    print("  still no live object touched; that is the NEXT verb")

    # 5. THE BOOT VERB, and its first answer is no. The root has ended, but
    # its frame outlives it, and the research that was saved with this world
    # is still on.
    conduit.permanent_cleanup()
    try:
        crystallizer.load_checkpoint(second_id)
    except RuntimeError as refusal:
        reason = str(refusal)
    else:
        raise AssertionError("a load may never build over what is there")
    assert "The frame 'restore-world' already exists" in reason, reason
    assert "MutationResearch is active" in reason, reason
    print()
    print("load_checkpoint REFUSED, and built nothing. In the way:")
    for line in reason.splitlines()[1:-1]:
        print("  ", line[:88])

    # Clear what it names, and load again. The sealed checkpoint remains in
    # the living recorder, and needs no other.
    md.Aether().find_frame(FRAME).cleanup()
    research.deactivate()
    report = crystallizer.load_checkpoint(second_id)
    assert report["status"] == "complete"
    restored_conduit = md.Aether().get_conduit_by_name("restore-root", FRAME)
    restored_ledger = restored_conduit.meld("Ledger", binding_name="restore-ledger")
    assert restored_ledger is not ledger
    assert restored_ledger.entries == []
    print()
    print("load_checkpoint -> RestoreReport keys:", sorted(report))
    print("   status:", report.get("status"))

    # THE IDENTITY TRANSLATION MAP is the field that changes how you
    # think about a restore.
    translation = None
    for key in ("identity_translation", "identity_translation_map",
                "translation_map", "identity_map"):
        if key in report:
            translation = report[key]
            print(f"   {key}: {len(translation)} remapped identities")
            break
    if translation is None:
        print("   (identity map under another key - see the keys above)")
    print("  rebuilt objects get NEW ids: the world that comes back is")
    print("  EQUIVALENT, not identical. A raw pre-restore id is a stale")
    print("  address, and this map is the only honest way to translate")

    # SHORTFALLS: what could not be rebuilt, named rather than dropped.
    for key in ("shortfall", "shortfalls", "shortfall_entries"):
        if key in report:
            entries = report[key]
            print()
            print(f"   {key}: {len(entries)} entr(y/ies)")
            for entry in list(entries)[:3]:
                print("      ", str(entry)[:88])
            print("  a restore that silently dropped what it could not")
            print("  rebuild would look exactly like a world that never")
            print("  had those things - so it names them instead")
            break

    # This Ledger has no disposer. Our ordinary Python reference therefore
    # still holds its earlier data; it is not the object in the rebuilt runtime.
    # Objects with disposal contracts may be unusable after their scope ends.
    assert ledger.entries == ["before the checkpoint"]
    print()
    print("the object we held across all of this is untouched:",
          ledger.entries)
    print("  the rebuilt ledger is a different object with fresh empty state")

    # 6. THE OPERATOR'S ONE-CALL VERSION exists and is exported.
    assert hasattr(md, "CrystallizerBootstrap")
    print()
    print("md.CrystallizerBootstrap() is the pod-boot form of all of the")
    print("above - same steps, fixed order (expert 01). Note one of its")
    print("knobs, with_preflight_gate, is an ACCEPTED NO-OP that says so")
    print("in its own docstring rather than quietly doing nothing")

    print()
    print("seal, cache, reload, unfold - and only the last one is a boot")
    print("a restore rebuilds an EQUIVALENT world and hands you the map")
    restored_conduit.permanent_cleanup()


if __name__ == "__main__":
    main()
