"""
TIER: expert (01)
GOAL: BOOTING A POD. Advanced 17-18 taught checkpoint and load as two
      verbs you call yourself. This is the operator's version: one entry
      point that runs the whole restart flow in a fixed sequence.

      melder's own contract line is the lesson title:

          "Contract (the ORDER is the product)"

      Read that as a claim, because it is one. Every step below is
      something you could call by hand. The value CrystallizerBootstrap
      adds is not the calls - it is that they happen in THIS order, and
      the order encodes reasoning you would otherwise have to rediscover
      after a bad restart.

      THE SIX STEPS
        1. Activate the crystallizer (the persistence system comes up
           with it).
        2. Attach the external manager, when one is configured.
        3. Read the profile's NEWEST CHECKPOINT, from the LOCAL folder,
           or from the REMOTE when that is enabled AND a manager is
           attached. ONE IS ENOUGH: each holds the whole recorded world.
           What came from the remote is written into the folder, too.
           Finding none is tolerated.
        4. Pull REMOTE FORMATIONS (mesh-aware boot). Default-on when the
           attached manager carries the generic fetch+list lanes;
           legacy-only managers skip SILENTLY.
        5. Verify it. "broken" REFUSES loudly; anything else rides the
           report.
        6. Load it.

      WHY THE ORDER IS LOAD-BEARING
      Step 3 asks both places BEFORE it reads anything, so a pod whose
      folder is older than its remote does not boot an old world. Writing
      it into the folder is the part people miss: a pod that pulled and
      then lost the network would otherwise come back empty the next
      time. And with_pull_remote(False) boots it from the folder alone.
      Verify (5) sits BEFORE load (6) so damaged history refuses instead
      of half-restoring a world.

      WHAT CAN STILL BE "BROKEN". A checkpoint of today stands alone and
      is always intact. An older melder saved only the changes, so for
      such files a start reads ALL of the profile, and a gap between
      them is what "broken" means.

      THE TWO REFUSAL SHAPES, BOTH DELIBERATE
        DAMAGED HISTORY  -> an error that names it. Loud. There is no
                            correct partial restore of it.
        NO HISTORY AT ALL-> boots an EMPTY WORLD, `restored_checkpoint_id`
                            is None. A first boot is not an error.
      That distinction is the whole difference between "nothing to
      restore" and "the thing I was going to restore is damaged", and
      melder refuses to collapse them into one outcome.

      IT IS ONE-SHOT. bootstrap() consumes the object; calling it twice
      raises. Same law as AetherConfigurationBuilder.build() (advanced 07)
      and create_rift() consuming its configuration (advanced 09).
SURFACE EXERCISED: md.CrystallizerBootstrap - with_profile,
                   with_pull_remote, with_formation_reload,
                   with_preflight_gate, bootstrap
VERIFY: RUN GREEN 2026-08-03 on the owner's 3.14t harness.
"""
import melder as md


REPORT_KEYS = (
    "activated",
    "profile_name",
    "cache_reload",
    "remote_reload",
    "formation_reload",
    "chain_report",
    "restored_checkpoint_id",
    "restore_report",
)


def main() -> None:
    # THE FLUENT SETUP. Every with_* returns self, like every other
    # configuration surface in melder.
    boot = md.CrystallizerBootstrap()
    assert boot.with_profile("expert-pod") is boot
    assert boot.with_pull_remote(False) is boot
    assert boot.with_formation_reload(False) is boot
    assert boot.with_preflight_gate(True) is boot
    print("boot staged for profile 'expert-pod'")

    # No external manager attached, no remote pull requested - so steps 2
    # and 4 have nothing to do, and step 3 looks into the folder alone.
    # This is the offline restart case, and it is the one that must work
    # when everything else is on fire.
    report = boot.bootstrap()
    assert isinstance(report, dict)
    print("bootstrap ran; report keys:", len(report))

    # THE REPORT IS THE RECORD. Every step reports, including the ones
    # that did nothing - a None is "this step was not applicable", which
    # is different from the key being absent.
    for key in REPORT_KEYS:
        assert key in report, f"{key} missing from the bootstrap report"
        print(f"  {key:24s} {report[key]!r}"[:88])

    assert report["activated"] is True
    assert report["profile_name"] == "expert-pod"

    # A HISTORY-LESS PROCESS BOOTS AN EMPTY WORLD. Not an error - there
    # was simply nothing to restore. This is the FIRST BOOT case.
    print()
    print("restored checkpoint:", report["restored_checkpoint_id"])
    print("first boot restores nothing, and that is not a failure")

    # Steps that had no work report None rather than a fake summary.
    assert report["remote_reload"] is None, "no manager attached"
    assert report["formation_reload"] is None, "formation reload disabled"
    print("skipped steps reported None, not an invented summary")

    # ONE-SHOT. The object is consumed by the run.
    try:
        boot.bootstrap()
        raise AssertionError("expected a refusal - bootstrap is one-shot")
    except RuntimeError as error:
        print()
        print("second bootstrap refused:", type(error).__name__)

    print()
    print("the ORDER is the product - find the newest, verify, then load")
    print("damaged history REFUSES; no history boots empty. not the same.")


if __name__ == "__main__":
    main()
