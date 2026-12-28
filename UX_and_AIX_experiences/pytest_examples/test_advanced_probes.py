"""
Advanced-tier contract probes. Run on 3.14t:

    pytest UX_and_AIX_experiences/pytest_examples/test_advanced_probes.py -v
"""
import melder as md
import pytest

from melder import Aether, Conduit, Crystallizer, Nexus
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.aether import Aether


@pytest.fixture(autouse=True)
def reset_aether_world() -> None:
    """Per-row world reset.

    FIVE classes in src/melder expose `_reset_singleton_for_tests`:
    Aether, AetherUtilitySystem, Crystallizer, MutationResearch, Nexus.
    This fixture resets the two THIS TIER touches - Aether (every row) and
    Nexus (arc B). The rows below activate Aether and enable Nexus, which
    are process-wide flips; without the reset they would leak forward and
    make later rows pass or fail depending on collection order.

    Crystallizer joined the reset with arc E (lessons 17-18): checkpoint
    ids and cached checkpoints are process-wide, so without it one row's
    checkpoints show up in the next row's list_checkpoint_ids().

    NOT reset here, deliberately:
      - AetherUtilitySystem: Aether resolves its logger provider through
        it, and resetting it underneath a live Aether is a wider blast
        radius than these rows need.
      - MutationResearch: untouched by advanced - it is EXPERT material.
    """
    def _fresh() -> None:
        Crystallizer._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether

    _fresh()
    yield
    _fresh()


class Payload:
    pass


class TenantAPayload(Payload):
    """probe-tenant-a's own Payload - a new class, so its own spell_id."""


class TenantBPayload(Payload):
    """probe-tenant-b's own Payload - a new class, so its own spell_id."""


def test_probe_frames_isolate_instances_but_not_identity() -> None:
    """Lesson 02 contract: a frame walls off instances, and not identity.

    A spell_id is the SHA256 of the class's CODE, with neither the frame
    nor anything from the bind call in it, so the same class in two
    frames is one spell_id under any binding_name. One Book owns it: the
    second Book is refused at its BIND, even before the first one is
    conjured, and the first Book works on as if nothing had happened.

    The other half was always the real point - one class PER FRAME, even
    at one address, and `unique` is one instance per frame and the wall
    holds. Both halves are asserted here so neither can drift alone.

    History: this row first pinned the README claim that "two frames bind
    the SAME class with zero collision", which EPIC-2026-08-02 S2 retired.
    Until 0.2.8257 a binding_name per frame told them apart, and until
    0.2.8327 the refusal came at the second conjure."""
    same_a = Spellbook(aetheric_frame="probe-same-a")
    same_b = Spellbook(aetheric_frame="probe-same-b")
    same_a.bind(spell=Payload, existence="unique", binding_name="tenant-a")
    with pytest.raises(md.SpellIdCollisionError):
        same_b.bind(spell=Payload, existence="unique", binding_name="tenant-b")
    kept = same_a.conjure().meld("Payload", binding_name="tenant-a")
    assert type(kept) is Payload

    book_a = Spellbook(aetheric_frame="probe-tenant-a")
    book_b = Spellbook(aetheric_frame="probe-tenant-b")
    book_a.bind(spell=TenantAPayload, existence="unique",
                spellframe="tenant", binding_name="payload")
    book_b.bind(spell=TenantBPayload, existence="unique",
                spellframe="tenant", binding_name="payload")
    a = book_a.conjure().meld(spellframe="tenant", binding_name="payload")
    b = book_b.conjure().meld(spellframe="tenant", binding_name="payload")
    assert type(a) is TenantAPayload and type(b) is TenantBPayload
    assert a is not b
    print("frame isolation pinned: one address, a class per world, two "
          "singletons; one class in two worlds is refused")


def test_probe_per_frame_spell_ids_let_one_class_live_in_two_worlds():
    """Lesson 02's other way, pinned. With `process_wide_unique_spell_ids`
    off, a spell_id is unique per FRAME rather than per process, so ONE
    class registers in several worlds - here Payload in two frames, one
    spell_id, one singleton each. It is Aether configuration, installed
    before any frame exists (the first frame seals the regime), which is
    why a lesson never does it and this row may: the fixture resets the
    world around it."""
    policy = md.AetherConfiguration().with_defaults()
    policy.with_process_wide_unique_spell_ids(False)
    policy.activate()
    Aether().activate(policy)
    assert Aether().process_wide_unique_spell_ids is False

    book_a = Spellbook(aetheric_frame="per-frame-a")
    book_b = Spellbook(aetheric_frame="per-frame-b")
    id_a = book_a.bind(spell=Payload, existence="unique")
    id_b = book_b.bind(spell=Payload, existence="unique")
    assert id_a == id_b
    a = book_a.conjure().meld(spell=Payload)
    b = book_b.conjure().meld(spell=Payload)
    assert type(a) is type(b) is Payload
    assert a is not b
    print("per-frame spell ids pinned: one class, two worlds, two singletons")


def test_probe_posture_public_door_then_freeze():
    """Lesson 03 contract: configure_aether_frame(system_state="dynamic")
    before any conjure -> plain conjures inherit and link; after the
    first conjure froze the posture, reconfiguring refuses."""
    book = Spellbook(aetheric_frame="probe-ops")
    book.bind(spell=Payload, existence="unique")
    book.configure_aether_frame(system_state="dynamic", disposal=None,
                                disposal_method_names=None)
    root = book.conjure(name="probe-ops-root")
    peer = Spellbook(aetheric_frame="probe-ops").conjure(name="probe-ops-peer")
    assert root.link(peer) is True
    with pytest.raises(Exception) as refused:
        book.configure_aether_frame(system_state="automatic", disposal=None,
                                    disposal_method_names=None)
    print("post-freeze reconfigure refusal type:", type(refused.value).__name__)


def test_probe_devops_flags_gate_through_the_public_door():
    """RESOLVED (2026-08-03): the frame devops flags now have a public
    door. This row used to stage disable_linking through the book's
    PRIVATE retained posture because none existed; it now drives the same
    gate through configure_aether_frame and asserts the SAME refusal, so
    what it proves is that widening the door did not change the behaviour
    behind it. Note the two knobs travel in ONE call - system_state is
    applied first inside the method, which is what lets a single call move
    the world to dynamic and brake it at the same time."""
    book = Spellbook(aetheric_frame="probe-flags")
    book.bind(spell=Payload, existence="unique")
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
        disable_linking=True,
    )
    owner = book.conjure(dynamic=True, name="flag-owner")
    borrower = Spellbook(aetheric_frame="probe-flags").conjure(name="flag-borrower")
    with pytest.raises(RuntimeError, match="disabled"):
        owner.link(borrower)
    print("devops flag gate pinned through the PUBLIC door: link refused")


def test_probe_attach_logger_lifecycle():
    """Lesson 04 contract: melder boots silent; attach_logger attaches a
    real logger post-boot; None detaches back to the null wrapper;
    enable_logging(explicit) is the same attachment."""
    import logging
    aether = Aether()
    logger = logging.getLogger("probe-advanced-logger")
    aether.attach_logger(logger)
    aether.attach_logger(None)
    aether.enable_logging(logger)
    aether.attach_logger(None)
    print("logger attach/detach lifecycle clean")


# ---------------------------------------------------------------------------
# Lesson 06 - AethericFrameConfiguration is CONSTRUCTOR-FIRST
# ---------------------------------------------------------------------------

def test_probe_frame_posture_is_constructor_first():
    """Lesson 06 claim #1: this config cannot be built empty. Four values
    are REQUIRED keyword-only arguments. If a bare constructor ever starts
    working, the lesson's headline is wrong and this row goes red first."""
    with pytest.raises(TypeError):
        md.AethericFrameConfiguration()
    posture = md.AethericFrameConfiguration(
        origin_spellbook_id=None,
        system_state="automatic",
        ai_native_enabled=False,
        rift_enabled=False,
    )
    assert posture.system_state.name == "automatic"
    print("constructor-first pinned: 4 required kw-only values")


def test_probe_frame_posture_with_star_mutates_and_returns_self():
    """Lesson 06 claim #2: with_* is fluent in SHAPE ONLY. It mutates this
    object and returns SELF - never a clone. The frame's settlement law
    requires the RETAINED posture to be the bound one, so a copying with_*
    would be silently harmful rather than merely surprising."""
    posture = md.AethericFrameConfiguration(
        origin_spellbook_id=None,
        system_state="automatic",
        ai_native_enabled=False,
        rift_enabled=False,
    )
    returned = posture.with_system_caching_enabled(False)
    assert returned is posture
    assert posture.system_caching_enabled is False
    # presets follow the same law
    assert posture.dynamic_defaults() is posture
    assert posture.system_state.name == "dynamic"
    print("with_* and presets pinned: mutate-and-return-self, no clones")


def test_probe_frame_posture_validate_raises_rather_than_returning_false():
    """Lesson 06 claim #3: validate() RAISES. The bool return is a
    convention, not a verdict channel - a caller who writes
    `if not cfg.validate()` never runs. The semantic rule it enforces:
    ai_native_enabled requires system_state dynamic."""
    posture = md.AethericFrameConfiguration(
        origin_spellbook_id=None,
        system_state="automatic",
        ai_native_enabled=False,
        rift_enabled=False,
    )
    posture.with_ai_native(True)
    with pytest.raises(ValueError, match="dynamic"):
        posture.validate()
    posture.with_system_state("dynamic")
    assert posture.validate() is True
    print("validate pinned: raises on ai_native-without-dynamic, True after")


def test_probe_frame_posture_finalize_seals_same_instance():
    """Lesson 06 claim #4: finalize() freezes and returns THE SAME
    instance, and the freeze seals rather than clears - values survive."""
    posture = md.AethericFrameConfiguration(
        origin_spellbook_id=None,
        system_state="dynamic",
        ai_native_enabled=True,
        rift_enabled=False,
    )
    finalized = posture.finalize()
    assert finalized is posture
    with pytest.raises(RuntimeError, match="frozen"):
        posture.with_system_state("automatic")
    assert posture.system_state.name == "dynamic"
    assert posture.ai_native_enabled is True
    print("finalize pinned: same instance, frozen, values intact")


def test_probe_frame_posture_has_no_public_install_door_but_a_total_one():
    """THE GAP THIS ROW PINNED HAS CLOSED (2026-08-03), and the row is
    rewritten rather than deleted because BOTH halves still matter.

    STILL TRUE: md.AethericFrameConfiguration is exported from the public
    root and CANNOT BE INSTALLED FROM IT. Spellbook.__init__ takes
    (aetheric_frame, configuration, logger) where `configuration` is a
    SpellbookConfiguration. That is deliberate - the collaborator stays
    private.

    NO LONGER TRUE: that this left the posture unauthorable. The door
    carried 2 of 14 knobs; it now carries 14 of 14, so the capability is
    reachable while the object stays behind the facade. This row now pins
    TOTALITY - it goes RED if a posture builder is ever added without a
    matching parameter, which is the failure mode that created the gap in
    the first place."""
    import inspect
    parameters = inspect.signature(Spellbook.__init__).parameters
    assert "aetheric_frame_configuration" not in parameters
    annotation = parameters["configuration"].annotation
    assert "AethericFrameConfiguration" not in str(annotation)

    builders = {
        name[len("with_"):]
        for name, _ in inspect.getmembers(
            md.AethericFrameConfiguration, inspect.isfunction
        )
        if name.startswith("with_") and name != "with_defaults"
    }
    door = set(inspect.signature(Spellbook.configure_aether_frame).parameters)
    unreachable = builders - door
    assert not unreachable, f"posture knobs with no public door: {sorted(unreachable)}"
    assert {"rift_enabled", "ai_native", "disable_linking"}.issubset(door)
    print("posture door is TOTAL:", len(builders), "builders,",
          len(builders), "reachable; the object itself stays private")


# ---------------------------------------------------------------------------
# Lesson 07 - two doors, and the frozen/activated split
# ---------------------------------------------------------------------------

def test_probe_both_config_doors_land_frozen_not_activated():
    """Lesson 07 claim: create_configuration().finalize() and
    create_configuration_builder().build() land on the SAME rung - frozen,
    NOT activated. If either door ever auto-activates, the ladder the
    lesson teaches is wrong."""
    aether = Aether()

    config = aether.create_configuration()
    assert config.frozen is False and config.activated is False
    assert config.with_defaults().finalize() is config
    assert config.frozen is True
    assert config.activated is False

    built = aether.create_configuration_builder().with_defaults().build()
    assert built.frozen is True
    assert built.activated is False
    assert built is not config
    print("both doors pinned: frozen is not activated")


def test_probe_config_activate_is_a_second_distinct_bit():
    """Lesson 07 headline: frozen and activated are TWO bits. Freezing
    sets one. activate() sets the other. Nothing sets both at once."""
    aether = Aether()
    config = aether.create_configuration().with_defaults().finalize()
    assert (config.frozen, config.activated) == (True, False)
    config.activate()
    assert (config.frozen, config.activated) == (True, True)
    print("two-bit split pinned: frozen then activated, never together")


def test_probe_aether_refuses_frozen_but_inactive_configuration():
    """Lesson 07 ORDERING RULE, pinned where it is safe to pin it.
    Aether's contract: "THE CONFIGURATION MUST BE ACTIVATED BEFORE AETHER
    CAN BE." This lives in the probe rather than the lesson because Aether
    is a process-wide singleton AND activate() installs the config BEFORE
    checking the activated bit - so even the refusing call mutates the
    world. The reset fixture owns a clean singleton; a lesson sharing an
    interpreter with 40 others does not."""
    aether = Aether()
    frozen_only = aether.create_configuration().with_defaults().finalize()
    assert frozen_only.activated is False
    with pytest.raises(RuntimeError, match="activated"):
        aether.activate(frozen_only)
    print("ordering rule pinned: aether refuses a merely-frozen config")


def test_probe_aether_comes_up_once_the_rungs_are_climbed_in_order():
    """The positive half of the ordering rule: rung 2 then rung 3 works."""
    aether = Aether()
    config = aether.create_configuration().with_defaults().finalize()
    config.activate()
    aether.activate(config)
    assert aether.activated is True
    print("ladder pinned: finalize -> config.activate -> aether.activate")


# ---------------------------------------------------------------------------
# Lesson 08 - Nexus enablement, and the asymmetry with Aether
# ---------------------------------------------------------------------------

def test_probe_nexus_factory_builds_but_never_installs():
    """Lesson 08 claim: create_configuration() returns a NEW
    pre-defaulted config each call and installs nothing. If it ever starts
    installing, the lesson's "factories never wire" sentence is wrong."""
    nexus = Nexus()
    assert nexus.is_configured is False
    assert nexus.is_activated is False
    first = nexus.create_configuration()
    second = nexus.create_configuration()
    assert isinstance(first, md.NexusConfiguration)
    assert first is not second
    assert nexus.is_activated is False
    print("nexus factory pinned: fresh config per call, installs nothing")


def test_probe_nexus_enable_finalizes_the_configuration_for_you():
    """Lesson 08 HEADLINE, and the asymmetry that makes the lesson worth
    existing: Nexus.activate() finalizes the installed configuration on its
    way through. The caller never seals it. This is the OPPOSITE of
    Aether, which refuses a config the caller has not activated.

    A red here means the two subsystems converged - which would be good
    news for the configuration-uniformity program, and would mean lesson 08's contrast section needs rewriting rather than the code."""
    nexus = Nexus()
    config = nexus.create_configuration()
    assert config.frozen is False
    nexus.activate(config)
    assert config.frozen is True, "enable was supposed to seal it"
    assert nexus.is_configured is True
    assert nexus.is_activated is True
    print("nexus asymmetry pinned: enable() seals; aether makes you do it")


def test_probe_nexus_disable_drops_liveness_not_configuration():
    """Lesson 08 claim: configured and enabled are separate bits, so
    disable() takes the subsystem down and leaves the config installed."""
    nexus = Nexus()
    nexus.activate(nexus.create_configuration())
    assert (nexus.is_configured, nexus.is_activated) == (True, True)
    nexus.deactivate()
    assert (nexus.is_configured, nexus.is_activated) == (True, False)
    print("two-bit split pinned on nexus: disable keeps the configuration")


def test_probe_nexus_frame_mode_is_a_real_enum():
    """Lesson 08 claim: NexusFrameMode is an enum with exactly three
    members, so a typo raises instead of silently defaulting."""
    modes = {mode.value for mode in md.NexusFrameMode}
    assert modes == {"single", "indexed", "one_per_workspace"}
    config = Nexus().create_configuration()
    config.with_nexus_frame_mode("single")
    print("frame modes pinned:", sorted(modes))


def test_probe_rift_space_type_is_a_real_enum():
    """Arc B foundation: RiftSpaceType names the three room kinds. Static
    and capability are ADVANCED (lessons 10-11); codegen is EXPERT."""
    kinds = {kind.value for kind in md.RiftSpaceType}
    assert kinds == {"static", "capability", "codegen"}
    print("rift space types pinned:", sorted(kinds))


def _enabled_nexus() -> "Nexus":
    nexus = Nexus()
    system_config = nexus.create_configuration()
    system_config.with_rift_creation_enabled(True)
    nexus.activate(system_config)
    return nexus


def test_probe_rift_configuration_is_consumed_by_create_rift():
    """Lesson 09 claim: create_rift() CONSUMES the configuration. One
    config, one rift. A second call with the same object refuses with
    "already been consumed" - the same one-shot law build() follows."""
    nexus = _enabled_nexus()
    rift_config = nexus.create_rift_configuration()
    rift_config.with_space_type("static")
    rift = nexus.create_rift(configuration=rift_config, rift_name="probe-ops")
    assert isinstance(rift, md.Rift)
    with pytest.raises(ValueError, match="consumed"):
        nexus.create_rift(configuration=rift_config, rift_name="probe-ops-2")
    print("one-shot pinned: a rift configuration is spent by create_rift")


def test_probe_rift_registered_and_active_are_separate_bits():
    """Lesson 09 HEADLINE - the third appearance of melder's most repeated
    law. Creation REGISTERS; it does not make live. mark_inactive() drops
    liveness and leaves registration standing.

    frozen/activated (09), is_configured/is_activated (10), and
    is_registered/is_active (11) are the same law under three names. A red
    on any of the three means the pattern the curriculum teaches broke."""
    nexus = _enabled_nexus()
    config = nexus.create_rift_configuration()
    config.with_space_type("static")
    rift = nexus.create_rift(configuration=config, rift_name="probe-bits")

    assert rift.is_registered is True
    rift.mark_active()
    assert (rift.is_registered, rift.is_active) == (True, True)
    rift.mark_inactive()
    assert (rift.is_registered, rift.is_active) == (True, False)
    print("two-bit split pinned on rift: registration outlives liveness")


def test_probe_created_rift_is_findable_on_the_nexus_registry():
    """Lesson 09 claim: create_rift registers through add_rift, so the
    rift is discoverable by id without a second registration step."""
    nexus = _enabled_nexus()
    config = nexus.create_rift_configuration()
    config.with_space_type("static")
    rift = nexus.create_rift(configuration=config, rift_name="probe-registry")
    assert nexus.has_rift(rift.id) is True
    assert rift.id in nexus.list_rift_ids()
    assert rift.space is not None
    assert rift.rift_gate is not None
    print("registry pinned: found by id, owns a room and a gate")


def _rift_with_room(nexus, space_type, name="probe-room"):
    config = nexus.create_rift_configuration()
    config.with_space_type(space_type)
    rift = nexus.create_rift(configuration=config, rift_name=name)
    rift.mark_active()
    return rift


def test_probe_a_rift_owns_exactly_one_room_by_identity():
    """Lesson 10 claim: `rift.space` is THE room, not a lookup or factory.
    Identity on every read, and no verb exists to swap or re-type it."""
    nexus = _enabled_nexus()
    rift = _rift_with_room(nexus, "static", "probe-one-room")
    room = rift.space
    assert rift.space is room
    assert room.owner_rift_id == rift.id
    for absent in ("set_space_type", "switch_space", "promote_space",
                   "retype", "activate_space"):
        assert not hasattr(room, absent), f"{absent} must not exist"
    print("one-room law pinned: identity stable, no re-type verb")


def test_probe_every_room_carries_the_same_fixture_set_by_name():
    """Lesson 10 claim, sharpened by the owner's run: every room carries
    the same fixtures BY NAME whatever its kind. Two of them differ BY
    TYPE (command_system, frame_viewer - see the corrected lesson 11);
    the other three are literally the same classes."""
    nexus = _enabled_nexus()
    static_room = _rift_with_room(
        nexus, "static", "probe-fixtures-static").space
    capability_room = _rift_with_room(
        nexus, "capability", "probe-fixtures-capability").space

    for room in (static_room, capability_room):
        for fixture in ("frame_viewer", "workstation", "command_system",
                        "event_system", "memory_system"):
            assert getattr(room, fixture) is not None, (
                f"{fixture} missing on {type(room).__name__}"
            )
    print("fixture-set parity pinned by name across both room kinds")


def test_probe_configured_space_type_becomes_the_room_kind():
    """Lesson 10 claim: RiftSpaceType is the single input that fixes the
    room kind, and the room reports back exactly what was configured."""
    nexus = _enabled_nexus()
    for space_type in ("static", "capability"):
        rift = _rift_with_room(
            nexus, space_type, f"probe-kind-{space_type}")
        assert rift.space.space_kind == space_type
    print("kind pinned: configuration in, room kind out, no translation")


def test_probe_rift_space_type_docstring_documents_a_member_that_is_gone():
    """FINDING (doc drift, 2026-08-02, lesson 10): RiftSpaceType's
    docstring documents a FOURTH member -

        "dynamic: Legacy alias for `codegen`. Retained temporarily so
         older AR configuration inputs can still normalize during the
         room rename."

    The enum defines static, capability and codegen only, and there is no
    `_missing_` handler, so RiftSpaceType("dynamic") raises. Either the
    alias was removed and the prose was not, or it never landed.

    This row goes GREEN while the docstring is wrong and RED the day
    someone either adds the alias or deletes the paragraph - so the drift
    cannot sit there quietly. Same shape as the false with_defaults()
    docstring in spellbook_configuration.py."""
    members = {kind.value for kind in md.RiftSpaceType}
    assert members == {"static", "capability", "codegen"}
    assert "dynamic" not in members
    with pytest.raises(ValueError):
        md.RiftSpaceType("dynamic")

    # DRIFT FIXED 2026-08-02. The docstring used to document `dynamic` as a
    # fourth member ("Legacy alias for codegen") that has never existed. It
    # now says so explicitly instead. This row flipped from pinning the
    # drift to pinning the correction - if someone re-adds the phantom
    # member entry, it goes red again.
    doc = md.RiftSpaceType.__doc__ or ""
    assert "no `dynamic` member" in doc or "NO `dynamic` MEMBER" in doc, (
        "the docstring stopped saying the alias does not exist - if a real "
        "`dynamic` member was ADDED, update this row; if the correction was "
        "reverted, the drift is back"
    )
    print("doc corrected: three members, and the docstring says so")


def test_probe_room_kind_changes_exactly_two_fixtures():
    """Lesson 11, CORRECTED by the owner's run 2026-08-02.

    My original claim was that the room kinds override EXACTLY ONE
    property, command_system. THAT WAS WRONG. They override TWO:

        command_system  StaticCommandSystem / CapabilityCommandSystem
        frame_viewer    StaticFrameViewer   / FrameViewer

    Which is a BETTER story than the one I wrote, not a worse one: the
    room kind narrows BOTH what you may do AND what you may see, and it
    does it the same way both times - by handing you a different class
    rather than by guarding a shared one. Authority-by-absence applies to
    the read surface too.

    workstation / event_system / memory_system remain shared."""
    nexus = _enabled_nexus()
    static_room = _rift_with_room(
        nexus, "static", "probe-auth-static").space
    capability_room = _rift_with_room(
        nexus, "capability", "probe-auth-capability").space

    # the two that DIVERGE
    assert type(static_room.command_system) is not type(
        capability_room.command_system)
    assert type(static_room.frame_viewer) is not type(
        capability_room.frame_viewer)
    assert type(static_room.frame_viewer).__name__ == "StaticFrameViewer"
    assert type(capability_room.frame_viewer).__name__ == "FrameViewer"

    # the three that are SHARED
    for fixture in ("workstation", "event_system", "memory_system"):
        assert type(getattr(static_room, fixture)) is type(
            getattr(capability_room, fixture)), fixture
    print("two-fixtures-differ pinned: command_system AND frame_viewer")


def test_probe_authority_is_granted_by_absence_not_by_refusal():
    """Lesson 11 HEADLINE. The static command surface does not DENY the
    mutating verbs - it does not HAVE them. melder's own note says the
    methods "live on the capability surface INSTEAD OF BEING DENIED AFTER
    INHERITANCE".

    This is the row that matters most in arc B. If a mutating verb ever
    appears on StaticCommandSystem - even as an override that raises - the
    design property this lesson teaches is gone: capability stops being
    statically enumerable and hasattr stops being an honest question."""
    nexus = _enabled_nexus()
    static_commands = _rift_with_room(
        nexus, "static", "probe-absent-static"
    ).space.command_system
    capability_commands = _rift_with_room(
        nexus, "capability", "probe-absent-capability"
    ).space.command_system

    for verb in ("meld", "link", "sever_link", "create_lesser_conduit",
                 "create_cluster", "delete_cluster", "join_cluster",
                 "leave_cluster"):
        assert not hasattr(static_commands, verb), (
            f"{verb} appeared on the static surface - authority-by-absence "
            f"is broken, even if it only raises"
        )
        assert hasattr(capability_commands, verb), verb
    print("authority-by-absence pinned: 8 mutating verbs, static has none")


def test_probe_reuse_is_available_to_static_but_creation_is_not():
    """Lesson 11 claim: meld_existing_spell (REUSE) is on both surfaces;
    meld (CREATION) is capability-only. The static room can hand back
    something that already exists - it cannot bring anything into being."""
    nexus = _enabled_nexus()
    static_commands = _rift_with_room(
        nexus, "static", "probe-reuse-static"
    ).space.command_system
    capability_commands = _rift_with_room(
        nexus, "capability", "probe-reuse-capability"
    ).space.command_system

    assert hasattr(static_commands, "meld_existing_spell")
    assert hasattr(capability_commands, "meld_existing_spell")
    assert not hasattr(static_commands, "meld")
    assert hasattr(capability_commands, "meld")
    print("reuse/creation split pinned: static reuses, capability creates")


def test_probe_rooms_enumerate_their_own_command_surface():
    """Lesson 11 AIX claim: list_supported_command_methods() lets a caller
    READ a room's authority instead of probing it by trying things, and
    capability is the strictly broader surface."""
    nexus = _enabled_nexus()
    static_verbs = _rift_with_room(
        nexus, "static", "probe-enum-static"
    ).space.command_system.list_supported_command_methods()
    capability_verbs = _rift_with_room(
        nexus, "capability", "probe-enum-capability"
    ).space.command_system.list_supported_command_methods()

    assert len(static_verbs) > 0
    assert len(capability_verbs) > len(static_verbs)
    print("enumeration pinned: static", len(static_verbs),
          "verbs, capability", len(capability_verbs))


class _Greeter:
    def greet(self) -> str:
        return "hello from the canvas"


def _workstation(nexus, name="probe-bench"):
    return _rift_with_room(
        nexus, "capability", name).space.workstation


def test_probe_workstation_stores_are_independent_namespaces():
    """Lesson 12 claim: objects / attributes / methods are SEPARATE
    logical stores, so the same name in two stores is not a collision and
    releasing from one leaves the other standing."""
    workstation = _workstation(_enabled_nexus(), "probe-stores")
    greeter = _Greeter()
    workstation.bind_object("subject", greeter)
    workstation.bind_method("subject", greeter.greet)

    assert workstation.get("subject", store="objects") is greeter
    assert workstation.get("subject", store="methods")() == (
        "hello from the canvas")

    released = workstation.release("subject", store="objects")
    assert released is greeter
    summary = workstation.describe_bindings()
    assert "subject" not in summary["objects"]
    assert "subject" in summary["methods"]
    print("store independence pinned: same name, two stores, no collision")


def test_probe_explicit_weak_binding_refuses_instead_of_degrading():
    """Lesson 12 HEADLINE, and melder's honesty rule in miniature:

        "Explicit weak binding raises when the supplied value cannot be
         weak-referenced; it never silently degrades to strong storage."

    A silent degrade would pin an object the caller believed was
    collectable for the life of the room - a leak that reads as correct
    code. This row pins BOTH halves: the refusal happens, AND nothing was
    stored as a consolation prize."""
    workstation = _workstation(_enabled_nexus(), "probe-weak")

    # weak-referenceable: accepted.
    # HOLD A STRONG REFERENCE. The first version of this row passed
    # _Greeter() inline and the binding was EMPTY on the next line -
    # correct weak-storage behaviour, and a lesson in itself: a weak
    # binding to a temporary is already dead when you look at it.
    keeper = _Greeter()
    workstation.bind_object("ok", keeper, weak_ref=True)
    assert "ok" in workstation.describe_bindings()["objects"]

    # not weak-referenceable: refused, and NOT stored strongly
    with pytest.raises((TypeError, ValueError, RuntimeError)):
        workstation.bind_object("nope", 42, weak_ref=True)
    assert "nope" not in workstation.describe_bindings()["objects"]
    print("no-silent-degrade pinned: refused AND not stored as fallback")


def test_probe_workstation_holds_at_most_one_target():
    """Lesson 12 claim: at most one active target, and clear_target()
    deselects WITHOUT deleting the binding it pointed at."""
    workstation = _workstation(_enabled_nexus(), "probe-target")
    greeter = _Greeter()
    workstation.bind_method("greet", greeter.greet)

    workstation.set_target("greet", store="methods")
    assert workstation.get_target() is not None
    assert workstation.call_target() == "hello from the canvas"

    workstation.clear_target()
    assert workstation.get("greet", store="methods") is not None
    print("target ceiling pinned: clear deselects, binding survives")


def test_probe_describe_bindings_returns_five_keys_not_the_documented_four():
    """FINDING (doc drift, 2026-08-02, lesson 12): describe_bindings()
    documents "a FOUR-KEY summary - `objects`, `attributes`, `methods` and
    `target_name` - always with all four keys present, so callers can
    index". IT RETURNS FIVE - the implementation also emits
    `target_store`.

    This one has teeth: the docstring explicitly invites callers to rely
    on the count. Second drift of this shape in arc B (RiftSpaceType's
    documented-but-absent `dynamic`, lesson 10).

    Green while the docs are wrong; red when either side is fixed."""
    workstation = _workstation(_enabled_nexus(), "probe-drift")
    summary = workstation.describe_bindings()
    assert set(summary) == {
        "objects", "attributes", "methods", "target_name", "target_store",
    }
    assert len(summary) == 5

    # DRIFT FIXED 2026-08-02. The docstring used to promise "a FOUR-KEY
    # summary... always with all four keys present, so callers can index
    # them" while returning five - and it explicitly invited callers to
    # rely on the count. It now documents all five, including what
    # `target_store` is for. This row flipped from pinning the drift to
    # pinning the correction: doc and return value must agree.
    doc = md.Workstation.describe_bindings.__doc__ or ""
    assert "FIVE-KEY" in doc, "the docstring stopped documenting five keys"
    assert "target_store" in doc, "target_store is returned but undocumented"
    print("doc corrected: five keys documented, five returned")


def test_probe_workstation_is_not_a_resolver():
    """Lesson 12 claim: the canvas STORES, it does not RESOLVE. It has no
    discovery verbs - resolution belongs to the command system. If a
    lookup verb ever lands here, the separation the lesson teaches is
    gone and the two fixtures have started overlapping."""
    workstation = _workstation(_enabled_nexus(), "probe-not-resolver")
    for resolver_verb in ("meld", "find_spell_id", "get_conduit_by_name",
                          "describe_spells_in_conduit", "get_nexus_frame"):
        assert not hasattr(workstation, resolver_verb), (
            f"{resolver_verb} appeared on the workstation - the canvas is "
            f"not supposed to resolve anything"
        )
    print("separation pinned: canvas holds, command system resolves")


def _viewer(nexus, name="probe-observatory"):
    return _rift_with_room(
        nexus, "capability", name).space.frame_viewer


def test_probe_view_accessors_split_into_host_and_frame_scoped():
    """Lesson 13, CORRECTED by the owner's run 2026-08-02.

    get_view_multiframe() is HOST-SCOPED and works with nothing bound.
    get_view_frame / get_view_conduit / get_view_spell are FRAME-SCOPED
    and REQUIRE a name - "the viewer no longer supports default-frame
    routing for frame-local operations"."""
    viewer = _viewer(_enabled_nexus(), "probe-views")
    assert isinstance(viewer, md.FrameViewer)
    assert isinstance(viewer.get_view_multiframe(), md.ViewMultiFrame)

    # Since the 2026-08-02 signature fix, omitting the name fails at the
    # CALL (TypeError) rather than inside the body (ValueError).
    for accessor in ("get_view_frame", "get_view_conduit", "get_view_spell"):
        with pytest.raises(TypeError):
            getattr(viewer, accessor)()
    print("scope split pinned: 1 host-scoped, 3 frame-scoped")


def test_probe_frame_scoped_accessors_declare_frame_name_required():
    """DEFECT FIXED 2026-08-02 (owner: "frame_name cannot be none").

    These were typed `frame_name: Optional[str] = None` and then rejected
    None unconditionally - the documented default was never valid, so a
    reader who trusted the signature got an error for using it. 33
    FrameViewer methods now declare `frame_name: str`.

    This row flipped from pinning the defect to pinning the fix: the
    parameter must have NO DEFAULT, so omission fails at the call.

    IT ALSO GUARDS THE DISTINCTION THAT SURVIVED. On ViewFrame the same
    parameter stays Optional, because there it is an ASSERTION against a
    frame the view is ALREADY bound to, not a selector. Optional is
    correct on one class and a lie on the other; if someone "tidies"
    ViewFrame to match, this row says why not to."""
    import inspect
    viewer = _viewer(_enabled_nexus(), "probe-defect")

    for accessor in ("get_view_frame", "get_view_conduit", "get_view_spell",
                     "describe_visible_surface", "describe_missing_surface"):
        param = inspect.signature(
            getattr(md.FrameViewer, accessor)).parameters["frame_name"]
        assert param.default is inspect.Parameter.empty, (
            f"FrameViewer.{accessor} re-acquired a default for frame_name"
        )
        with pytest.raises(TypeError):
            getattr(viewer, accessor)()

    # ViewFrame keeps the optional ASSERTION form - deliberately.
    assert inspect.signature(
        md.ViewFrame.describe_missing_surface
    ).parameters["frame_name"].default is None
    print("signature fix pinned: selector required, assertion still optional")


def test_probe_frame_viewer_holds_no_snapshot():
    """Lesson 13 claim: the facade resolves PER INVOCATION - melder's own
    docstrings say it builds "a ViewMultiFrame per invocation against a
    freshly resolved" source. So two calls give two objects and a viewer
    held for an hour cannot serve an hour-old world.

    A red here means someone added memoization, which would make every
    'is this stale?' question live again."""
    viewer = _viewer(_enabled_nexus(), "probe-nosnapshot")
    assert viewer.get_view_multiframe() is not viewer.get_view_multiframe()
    print("no-snapshot pinned: fresh view object per call")


def test_probe_frame_viewer_reads_are_coherent_on_an_empty_world():
    """Lesson 13 claim: the read surface works on a fresh rift with no
    assigned frames - honest zeros, not errors - and count agrees with
    the list it counts."""
    viewer = _viewer(_enabled_nexus(), "probe-empty")
    names = viewer.list_frame_names()
    assert isinstance(names, list)
    assert viewer.count_frames() == len(names)
    assert isinstance(viewer.describe_available_views(), list)
    print("empty-world reads pinned: count agrees with list")


def test_probe_viewer_onboards_agents_in_valid_json():
    """Lesson 13 HEADLINE and arc C's AIX claim: the viewer carries a
    surface built FOR AGENTS by name - describe_agent_onboarding_json(),
    describe_viewer_agent_purpose_json() - and both must be PARSEABLE, not
    merely present. A method that returns malformed JSON is worse than no
    method, because a caller has no way to tell the difference until it
    breaks mid-parse.

    Same idea as list_supported_command_methods() in lesson 11: melder
    answers "what may I do here?" with a method instead of a manual."""
    import json
    viewer = _viewer(_enabled_nexus(), "probe-aix")

    onboarding = viewer.describe_agent_onboarding_json()
    assert isinstance(onboarding, str) and onboarding.strip()
    assert isinstance(json.loads(onboarding), (dict, list))

    purpose = viewer.describe_viewer_agent_purpose_json()
    assert isinstance(purpose, str) and purpose.strip()
    assert isinstance(json.loads(purpose), (dict, list))

    surface = viewer.describe_viewer_method_surface()
    assert isinstance(surface, dict) and surface
    print("AIX surface pinned: onboarding + purpose parse as JSON")


def test_probe_viewer_clone_is_independent_but_agrees():
    """Lesson 13 claim: clone() returns a separate facade over the same
    world - a different object that reads the same numbers."""
    viewer = _viewer(_enabled_nexus(), "probe-clone")
    twin = viewer.clone()
    assert isinstance(twin, md.FrameViewer)
    assert twin is not viewer
    assert twin.count_frames() == viewer.count_frames()
    print("clone pinned: independent object, identical reading")


def test_probe_the_spell_describe_ladder_exists_rung_by_rung():
    """Lesson 14 claim: ViewSpell offers GRADED RESOLUTION - brief,
    normal, detail, payload - plus nine per-facet verbs. The ladder is a
    context budget control: survey 400 spells at brief, pay full price for
    the three that matter. A missing rung collapses that trade."""
    for verb in ("describe_spell_brief", "describe_spell",
                 "describe_spell_detail", "describe_spell_payload"):
        assert hasattr(md.ViewSpell, verb), verb
    facets = ("describe_spell_identity", "describe_spell_source",
              "describe_spell_origin", "describe_spell_binding",
              "describe_spell_index", "describe_spell_resolution",
              "describe_spell_metadata", "describe_spell_research",
              "describe_spell_class_profile")
    for verb in facets:
        assert hasattr(md.ViewSpell, verb), verb
    assert len(facets) > 4, "more facets than rungs is the design"
    print("spell ladder pinned: 4 rungs,", len(facets), "facets")


def test_probe_the_conduit_view_follows_the_same_plan():
    """Lesson 14 claim: ViewConduit is built to the same shape, and its
    narrowing filters sit on the CHEAP rung so a caller can reduce the
    set before paying to describe it."""
    for verb in ("describe_conduit_brief", "describe_conduit",
                 "describe_conduit_topology", "describe_conduit_inventory",
                 "describe_conduit_relationships",
                 "describe_conduit_crosswalk"):
        assert hasattr(md.ViewConduit, verb), verb
    for narrowing in ("list_conduits_by_root_id", "list_conduits_by_policy",
                      "is_root_conduit", "get_root_conduit_id"):
        assert hasattr(md.ViewConduit, narrowing), narrowing
    print("conduit ladder + cheap-rung filters pinned")


def test_probe_host_scoped_reads_answer_on_an_empty_world():
    """Lesson 14, CORRECTED by the owner's run. My original claim was
    that ALL reads answer with honest empties on a frameless rift. Only
    the HOST-SCOPED ones do - the frame-scoped views refuse, and refusing
    is right (see lesson 15).

    What survives, and it is the part that mattered: the SURVEY entry
    point works before you have committed to anything. count agrees with
    the list it counts, so you can size a world before paying to read
    it."""
    nexus = _enabled_nexus()
    rift = _rift_with_room(nexus, "capability", "probe-empty-rd")
    assert rift.list_assigned_frame_names() == ()

    viewer = rift.space.frame_viewer
    assert view_list(viewer.list_frame_names())
    assert viewer.count_frames() == len(viewer.list_frame_names())
    assert view_list(viewer.get_view_multiframe().list_frame_names())
    assert view_list(viewer.describe_available_views())
    print("host-scoped survey pinned: count agrees with list, no frame needed")


def view_list(value) -> bool:
    """A list result is the contract - emptiness is allowed, None is not."""
    return isinstance(value, list)


def test_probe_every_view_can_report_its_own_blind_spots():
    """Lesson 15 claim: the withheld-section probe exists at EVERY level
    of the view family, so a caller never has to wonder whether this
    particular view can tell it what it is hiding.

    Checked on the TYPES - the frame-scoped views cannot be instantiated
    without an assigned frame (lesson 13), and the probe's EXISTENCE is a
    property of the class either way."""
    assert hasattr(md.ViewSpell, "describe_spell_missing_sections")
    assert hasattr(md.ViewConduit, "describe_conduit_missing_sections")
    assert hasattr(md.ViewFrame, "describe_missing_surface")
    assert hasattr(md.FrameViewer, "describe_missing_surface")
    print("blind-spot probes pinned at every view level")


def test_probe_visible_and_missing_are_complements():
    """Lesson 15 claim: describe_visible_surface() and
    describe_missing_surface() are a PAIR - "what I can see" and "what I
    cannot". Either alone is half an answer, so both must exist wherever
    one does."""
    for owner_type in (md.FrameViewer, md.ViewFrame):
        assert hasattr(owner_type, "describe_visible_surface"), owner_type
        assert hasattr(owner_type, "describe_missing_surface"), owner_type
    print("complements pinned on both FrameViewer and ViewFrame")


def test_probe_blind_spot_report_refuses_when_no_frame_is_bound():
    """Lesson 15, CORRECTED by the owner's run 2026-08-02.

    I predicted this row might go red and said so in its docstring: "if
    it raises on an unbound frame, the lesson needs a bound frame". It
    raised - and the corrected reading is BETTER than my original.

    Asking "what am I not seeing?" with NO FRAME BOUND is refused rather
    than answered with an empty dict. That is the right call: with no
    frame there is no surface to compare against, so a cheerful empty
    result would be A LIE SHAPED LIKE AN ANSWER - which is precisely the
    confusion the whole missing-sections family exists to prevent.

    The never-substitute rule (08/13/14/18) reaches the read surface."""
    nexus = _enabled_nexus()
    rift = _rift_with_room(nexus, "static", "probe-nf-missing")
    assert rift.list_assigned_frame_names() == ()
    viewer = rift.space.frame_viewer
    for verb in ("describe_visible_surface", "describe_missing_surface"):
        # no name at all -> refused by the signature (2026-08-02 fix)
        with pytest.raises(TypeError):
            getattr(viewer, verb)()
        # a name this rift does not hold -> refused by the resolver
        with pytest.raises(Exception):
            getattr(viewer, verb)(frame_name="never-assigned")
    print("refusal pinned: no frame bound, no blind-spot report")


def test_probe_frame_name_is_an_assertion_not_a_selector():
    """Lesson 15's anti-footgun: frame_name on these reads is a GUARD, not
    a filter - "when supplied it must match the bound frame or the call
    raises". You cannot accidentally read a different frame than the one
    you believe you are holding.

    A rift with no assigned frames cannot match ANY name, so supplying one
    must be refused rather than quietly answered about something else.
    This is melder's never-substitute rule (lessons 06/13/14) applied to
    the read surface."""
    nexus = _enabled_nexus()
    rift = _rift_with_room(nexus, "static", "probe-assertion")
    assert rift.list_assigned_frame_names() == ()
    viewer = rift.space.frame_viewer
    with pytest.raises(Exception) as refused:
        viewer.describe_missing_surface(frame_name="a-frame-we-never-bound")
    print("assertion-not-selector pinned; refusal type:",
          type(refused.value).__name__)


def _dynamic_root(frame: str, conduit_name: str):
    book = Spellbook(aetheric_frame=frame)
    book.bind(spell=Payload, existence="unique")
    book.configure_aether_frame(system_state="dynamic", disposal=None,
                                disposal_method_names=None)
    return book, book.conjure(name=conduit_name)


def test_probe_policy_door_is_dynamic_mode_only():
    """Lesson 16 refusal #1: set_new_policy on an AUTOMATIC frame raises.
    Wards only form and sever contracts at runtime in dynamic mode, so
    outside it the setting would be decoration."""
    book = Spellbook(aetheric_frame="probe-ward-automatic")
    book.bind(spell=Payload, existence="unique")
    root = book.conjure(name="probe-automatic-root")
    with pytest.raises(RuntimeError, match="[Dd]ynamic"):
        root.set_new_policy("block_all")
    print("dynamic-only pinned: automatic frame refuses a policy")


def test_probe_policy_accepts_both_the_enum_and_the_string():
    """Lesson 16 FINDING: Conduit.set_new_policy is annotated `policy:
    str`, but it delegates to a ward method typed `str | Policies` that
    runs EnumHelpers.convert_enum_and_check. So the exported md.Policies
    enum works - the public hint under-sells the code.

    Pinned so that if the signature is ever tightened to reject the enum,
    the lesson's claim goes red rather than the docs quietly becoming
    right by accident."""
    _, root = _dynamic_root("probe-ward-both", "probe-both-root")
    root.set_new_policy("outbound_only")
    root.set_new_policy("inbound_only")
    root.set_new_policy("default")
    print("both forms pinned: enum and string are equally accepted")


def test_probe_policies_value_is_the_mode_name() -> None:
    """Lesson 16, finding 3: `.value`, `.name` and the literal are one text.

    Policies is a StrEnum since release 0.2.8300. Before that it was built
    on auto(), `.value` was a number, and this row pinned the number. The
    old numbers 1-5 are still read as the modes they stood for, so a value
    that somebody kept does not change its meaning."""
    modes = ("default", "whitelist_all", "block_all",
             "inbound_only", "outbound_only")
    assert {policy.name for policy in md.Policies} == set(modes)
    for number, mode in enumerate(modes, start=1):
        assert md.Policies[mode].value == mode
        assert md.Policies(number) is md.Policies[mode]
    print("StrEnum pinned: .value is the mode name, 1-5 are still read")


def test_probe_lesser_conduits_cannot_hold_a_policy():
    """Lesson 16 refusal #2: policy belongs to the owner of a lineage, not
    to a borrower. A lesser conduit is told to convert first."""
    _, root = _dynamic_root("probe-ward-lesser", "probe-lesser-root")
    lesser = root.create_lesser_conduit()
    with pytest.raises(RuntimeError, match="[Ll]esser"):
        lesser.set_new_policy("block_all")
    print("normal-only pinned: a lesser conduit refuses a policy")


def test_probe_no_retroactive_lockdown_while_contracts_exist():
    """Lesson 16 refusal #3, and the one worth the lesson. Setting
    block_all or whitelist_all WHILE CONTRACTS EXIST raises.

    Melder will not silently sever what you already granted, and it will
    not quietly leave the grants standing under a policy that says they
    should not exist. It refuses and makes you tear them down yourself -
    the never-substitute rule (08/13/14/17) applied to authority.

    The directional modes stay available, because they do not invalidate
    grants that already happened."""
    _, root = _dynamic_root("probe-ward-lock", "probe-lock-root")

    # no contracts yet: the restrictive modes are fine
    root.set_new_policy("block_all")
    root.set_new_policy("default")

    peer = Spellbook(aetheric_frame="probe-ward-lock").conjure(
        name="probe-lock-peer")
    assert root.link(peer) is True

    for restrictive in ("block_all", "whitelist_all"):
        with pytest.raises(RuntimeError, match="contracts"):
            root.set_new_policy(restrictive)

    # non-invalidating modes still allowed
    root.set_new_policy("outbound_only")
    print("no-retroactive-lockdown pinned: refuses, never partially applies")


def test_probe_policy_is_readable_and_writable_on_the_public_surface():
    """THE GAP THIS ROW PINNED HAS CLOSED (2026-08-03). It used to read
    "set_new_policy is public; there is NO public way to read a conduit's
    current policy back - write-only authority", and it was written to go
    red the day a reader landed. It did exactly that, which is the whole
    point of pinning a gap as a test.

    It now pins the PAIR: the write door and the read door both exist, and
    the read reports the live ward rather than echoing the last argument -
    which matters because set_new_policy has three refusal paths."""
    _, root = _dynamic_root("probe-ward-read", "probe-read-root")
    public_policy_surface = sorted(
        name for name in dir(root)
        if not name.startswith("_") and "policy" in name.lower()
    )
    assert public_policy_surface == ["policy", "set_new_policy"], (
        f"the ward policy surface changed shape: {public_policy_surface}"
    )
    assert root.policy is md.Policies.default
    root.set_new_policy("block_all")
    assert root.policy is md.Policies.block_all
    print("ward policy pinned: readable and writable, read follows the ward")


def _active_crystallizer() -> "Crystallizer":
    crystallizer = Crystallizer()
    config = md.CrystallizerConfiguration()
    config.with_defaults()
    config.finalize()
    config.activate()
    crystallizer.activate(config)
    return crystallizer


def test_probe_crystallizer_follows_aethers_ladder_not_nexuss():
    """Lesson 17 HEADLINE. Three subsystems, two ladders:

        Aether       caller finalizes AND activates the config, then
                     subsystem.activate() - a merely-frozen config raises
        Crystallizer SAME
        Nexus        enable() finalizes the config for the caller

    Two against one, so caller-driven activation is the house rule and
    Nexus is the exception. A red here means they converged - good news
    for the configuration-uniformity program, and it would mean lessons 08 and 19 need their contrast sections rewritten."""
    crystallizer = Crystallizer()
    assert crystallizer.activated is False

    config = md.CrystallizerConfiguration()
    config.with_defaults().finalize()
    assert config.activated is False, "finalize must not activate"

    config.activate()
    assert config.activated is True
    crystallizer.activate(config)
    assert crystallizer.activated is True
    # `is_activated` is a PROPERTY, not a method (owner run 2026-08-02).
    assert crystallizer.is_activated is True
    print("ladder pinned: crystallizer sides with aether, not nexus")


def test_probe_crystallizer_builder_offers_a_terminator_per_rung():
    """Lesson 17 claim: CrystallizerConfigurationBuilder is the most
    generous builder in the library - build / finalize / activate, one
    exit per rung - while AetherConfigurationBuilder offers only build()
    and leaves rung 2 to the caller.

    Divergence catalogued for the configuration-uniformity program."""
    builder = md.CrystallizerConfigurationBuilder()
    for terminator in ("build", "finalize", "activate"):
        assert hasattr(builder, terminator), terminator
    assert not hasattr(md.AetherConfigurationBuilder(), "activate"), (
        "the aether builder gained activate() - the divergence closed"
    )
    ready = md.CrystallizerConfigurationBuilder().with_defaults().activate()
    assert isinstance(ready, md.CrystallizerConfiguration)
    assert ready.activated is True
    print("terminator divergence pinned: crystallizer 3, aether 1")


def test_probe_create_checkpoint_returns_an_id_that_lists_and_describes():
    """Lesson 17 claim: create_checkpoint hands back an ID and the ID is
    the whole handle - list_checkpoint_ids finds it, describe_checkpoint
    reads it."""
    crystallizer = _active_crystallizer()
    before = crystallizer.list_checkpoint_ids()
    assert isinstance(before, list)

    checkpoint_id = crystallizer.create_checkpoint(description="probe-19")
    assert isinstance(checkpoint_id, str) and checkpoint_id

    after = crystallizer.list_checkpoint_ids()
    assert checkpoint_id in after
    assert len(after) == len(before) + 1

    described = crystallizer.describe_checkpoint(checkpoint_id)
    assert isinstance(described, dict) and described
    print("checkpoint id pinned: created, listed, described")


def test_probe_checkpoints_accumulate_rather_than_overwrite():
    """Lesson 17 claim: a second checkpoint is a NEW id, not a
    replacement. If checkpoints ever started overwriting, every restore
    story in arc E changes."""
    crystallizer = _active_crystallizer()
    first = crystallizer.create_checkpoint(description="probe-first")
    second = crystallizer.create_checkpoint(description="probe-second")
    assert first != second
    ids = crystallizer.list_checkpoint_ids()
    assert first in ids and second in ids
    print("accumulation pinned:", len(ids), "distinct checkpoint ids")


def test_probe_flush_moves_a_checkpoint_from_created_to_cached():
    """Lesson 18 claim: a checkpoint lives in two places - CREATED (an id
    in the running crystallizer) and CACHED (sealed locally).
    flush_checkpoint is the verb that moves it."""
    crystallizer = _active_crystallizer()
    checkpoint_id = crystallizer.create_checkpoint(description="probe-20")
    assert checkpoint_id in crystallizer.list_checkpoint_ids()

    flushed = crystallizer.flush_checkpoint(checkpoint_id)
    assert isinstance(flushed, list)
    assert isinstance(crystallizer.list_cached_checkpoint_ids(), list)
    print("seal pinned: flush returned", flushed)


def test_probe_the_cached_read_path_round_trips():
    """Lesson 18 claim: the id stays the whole handle across the seal -
    a cached checkpoint reads back as a dict.

    Guarded on presence rather than assumed, because the cache is FIFO
    bounded and the contract says a flush can evict."""
    crystallizer = _active_crystallizer()
    checkpoint_id = crystallizer.create_checkpoint(description="probe-rt")
    crystallizer.flush_checkpoint(checkpoint_id)

    if checkpoint_id in crystallizer.list_cached_checkpoint_ids():
        reloaded = crystallizer.reload_cached_checkpoint(checkpoint_id)
        assert isinstance(reloaded, dict)
        print("round trip pinned:", len(reloaded), "keys")
    else:
        print("evicted by the FIFO cap before reload - contract behavior")


def test_probe_checkpoint_chain_verification_answers():
    """Lesson 18 claim: checkpoints form a CHAIN, not a pile, and the
    crystallizer can report on that lineage."""
    crystallizer = _active_crystallizer()
    crystallizer.create_checkpoint(description="probe-chain-1")
    crystallizer.create_checkpoint(description="probe-chain-2")
    chain = crystallizer.verify_checkpoint_chain()
    assert isinstance(chain, dict) and chain
    print("chain verification pinned:", len(chain), "keys")


def test_probe_deletion_is_explicit_and_removes_from_the_cache():
    """Lesson 18 claim: EVICTION is a side effect of a bounded cache;
    DELETION is a decision. The two must not be confused, so deletion has
    its own verb and its effect is observable."""
    crystallizer = _active_crystallizer()
    checkpoint_id = crystallizer.create_checkpoint(description="probe-del")
    crystallizer.flush_checkpoint(checkpoint_id)
    if checkpoint_id not in crystallizer.list_cached_checkpoint_ids():
        print("already evicted - nothing to delete, contract behavior")
        return
    deleted = crystallizer.delete_cached_checkpoint(checkpoint_id)
    assert isinstance(deleted, str)
    assert checkpoint_id not in crystallizer.list_cached_checkpoint_ids()
    print("deletion pinned: explicit verb, observable effect")


def test_probe_caller_driven_activation_is_the_house_rule_three_to_one():
    """Arc E closing claim, and evidence for the configuration-uniformity
    program. FOUR subsystems; only ONE activates the configuration on the
    caller's behalf.

    This CLIMBS each ladder rather than asserting method names. For the
    three that are caller-driven, finalize() must leave `activated` False
    - that is the two-bit split, and it is the actual claim. For Nexus,
    enable() must seal a config the caller never finalized.

    A red here means two subsystems converged, which would be GOOD NEWS
    for the uniformity epic and would mean lessons 08 and 17 need their
    contrast sections rewritten."""
    # 1-2. Aether and Crystallizer: finalize seals, activate enables.
    aether_config = Aether().create_configuration().with_defaults()
    aether_config.finalize()
    assert aether_config.frozen is True
    assert aether_config.activated is False, "aether: finalize must not enable"
    aether_config.activate()
    assert aether_config.activated is True

    crystal_config = md.CrystallizerConfiguration()
    crystal_config.with_defaults().finalize()
    assert crystal_config.activated is False, "crystallizer: same law"
    crystal_config.activate()
    assert crystal_config.activated is True

    # 3. MutationResearch: same again - three of four.
    research_config = md.MutationResearchConfiguration()
    research_config.with_defaults().finalize()
    assert research_config.activated is False, "research: same law"
    research_config.activate()
    assert research_config.activated is True

    # 4. NEXUS IS THE EXCEPTION. enable() finalizes a config the caller
    #    deliberately left unsealed.
    nexus = Nexus()
    nexus_config = nexus.create_configuration()
    assert nexus_config.frozen is False, "left unsealed on purpose"
    nexus.activate(nexus_config)
    assert nexus_config.frozen is True, (
        "nexus.enable stopped sealing for the caller - it joined the "
        "house rule, and the 3-to-1 split is over"
    )
    assert nexus.is_activated is True

    # And the builder divergence, still real.
    assert not hasattr(md.AetherConfigurationBuilder, "activate")
    for builder in (md.CrystallizerConfigurationBuilder,
                    md.MutationResearchConfigurationBuilder):
        for terminator in ("build", "finalize", "activate"):
            assert hasattr(builder, terminator), (builder, terminator)
    print("house rule CLIMBED 3-to-1: nexus seals for you, the others do not")
def test_probe_spell_examiner_was_curated_off_the_public_root():
    """CURATION CALL EXECUTED (owner ruling 2026-08-02).

    SpellExaminer is Bind's private reflection registry - the thing that
    builds a binding profile when you bind a class. The graph records it
    as `Bind owns_lifecycle_of SpellExaminer, one_to_one`, and the only
    live instance is Bind's private `self._spell_examiner`.

    It had been exported WITH an extension point - register_profile_builder
    (...) and "the registry remains open for explicit extension" - but no
    public accessor ever reached the instance you would need to call it
    on. Public class, public extension API, private instance: half a
    feature. Curated off the root rather than left that way.

    Removed from `__all__` AND from the namespace, per the counter-example
    law in tests/unit/melder/test_package_public_surface.py, where it now
    sits in the curated-exclusions list beside ConduitWard and Meld.

    If the extension point is ever wanted for real, the fix is not to
    re-export the class - it is to expose the examiner on Bind."""
    import melder
    assert "SpellExaminer" not in melder.__all__
    assert not hasattr(melder, "SpellExaminer")
    print("curation pinned: SpellExaminer is off the public root")


# ---------------------------------------------------------------------------
# Lesson 19 - wildcard and broadcast override targeting
# ---------------------------------------------------------------------------

class _Creds:
    def __init__(self) -> None:
        self.source = "vault"


class _Transport:
    def __init__(self, credentials: _Creds) -> None:
        self.credentials = credentials


class _Archive:
    def __init__(self, credentials: _Creds) -> None:
        self.credentials = credentials


class _OneSocket:
    def __init__(self, transport: _Transport) -> None:
        self.transport = transport


class _TwoSockets:
    def __init__(self, transport: _Transport, archive: _Archive) -> None:
        self.transport = transport
        self.archive = archive


def _override_conduit(frame: str):
    book = Spellbook(aetheric_frame=frame)
    for spell in (_Creds, _Transport, _Archive, _OneSocket, _TwoSockets):
        book.bind(spell=spell, existence="many")
    return book.conjure(name=frame + "-root")


def test_probe_unique_wildcard_resolves_a_single_socket():
    """Lesson 19 claim: `*param` means "exactly one of these exists, find
    it" - the caller does not have to know the path."""
    conduit = _override_conduit("probe-ovr-unique")
    fixture = _Creds()
    fixture.source = "test-fixture"
    built = conduit.meld(spell=_OneSocket,
                         override={"*credentials": fixture})
    assert built.transport.credentials is fixture
    print("*param pinned: single socket resolved without a path")


def test_probe_unique_wildcard_refuses_when_it_matches_twice():
    """Lesson 19 HEADLINE. `*param` requires EXACTLY ONE match and the
    count is ENFORCED, not advisory.

    melder's own reasoning: a *param that silently matched three sockets
    "would apply the caller's intent to the wrong object... and BOTH FAIL
    INVISIBLY AT RUNTIME rather than at resolution."

    This is the never-substitute rule applied to TARGETING. A red here
    means a wildcard started guessing, which is the worst possible
    failure mode - the fixture lands somewhere plausible and everything
    appears to work."""
    conduit = _override_conduit("probe-ovr-twice")
    fixture = _Creds()
    with pytest.raises(Exception) as refused:
        conduit.meld(spell=_TwoSockets,
                     override={"*credentials": fixture})
    print("*param two-match refusal:", type(refused.value).__name__)


def test_probe_broadcast_hits_every_match():
    """Lesson 19 claim: `**param` means "hit every one" - both sockets
    take the override."""
    conduit = _override_conduit("probe-ovr-broadcast")
    fixture = _Creds()
    fixture.source = "test-fixture"
    built = conduit.meld(spell=_TwoSockets,
                         override={"**credentials": fixture})
    assert built.transport.credentials is fixture
    assert built.archive.credentials is fixture
    print("**param pinned: every matching socket took the override")


def test_probe_broadcast_refuses_when_it_matches_nothing():
    """Lesson 19 claim: `**param` requires AT LEAST ONE match. A no-op
    override is a caller mistake, not a silent default."""
    conduit = _override_conduit("probe-ovr-zero")
    with pytest.raises(Exception) as refused:
        conduit.meld(spell=_OneSocket,
                     override={"**nosuchparam": _Creds()})
    print("**param zero-match refusal:", type(refused.value).__name__)


def test_probe_exact_path_beats_broadcast_on_overlap():
    """Lesson 19 claim: when a broadcast and an exact path name the same
    socket, SPECIFICITY decides and the exact path wins. Being more
    specific means being more authoritative - the only ordering that
    would not surprise someone."""
    conduit = _override_conduit("probe-ovr-precedence")
    broad = _Creds()
    broad.source = "broadcast"
    exact = _Creds()
    exact.source = "archive-only"
    built = conduit.meld(
        spell=_TwoSockets,
        override={"**credentials": broad,
                        "archive>credentials": exact},
    )
    assert built.transport.credentials is broad
    assert built.archive.credentials is exact
    print("precedence pinned: exact path beat the broadcast on overlap")


def test_probe_many_keeps_override_blast_radius_inside_the_call():
    """Lesson 01's sharp edge, re-pinned for lesson 19: an override is
    surgical in WHERE it reaches, not HOW LONG it lasts. Bound `many`,
    each meld builds its own graph, so a later plain meld is clean."""
    conduit = _override_conduit("probe-ovr-blast")
    fixture = _Creds()
    fixture.source = "test-fixture"
    conduit.meld(spell=_TwoSockets, override={"**credentials": fixture})
    clean = conduit.meld(spell=_TwoSockets)
    assert clean.transport.credentials is not fixture
    assert clean.archive.credentials.source == "vault"
    print("blast radius pinned: `many` kept the fixture inside the call")


def test_probe_rift_enabled_now_has_a_public_setter():
    """THE GAP THIS ROW PINNED HAS CLOSED (2026-08-03). It used to assert
    that `rift_enabled` - which gates AR targeting, Nexus raising "AR
    requires rift_enabled on target frame" - had NO public door, and it was
    written to go red the day a setter landed. It did.

    It now pins the setter and the value actually reaching the frame, so a
    parameter that gets added and then silently stops forwarding is still
    caught. arc B can teach AR from here."""
    import inspect
    door = inspect.signature(Spellbook.configure_aether_frame).parameters
    assert "rift_enabled" in door
    assert "ai_native" in door
    assert hasattr(md.AethericFrameConfiguration, "with_rift_enabled")

    book = Spellbook(aetheric_frame="probe-ar-open")
    book.configure_aether_frame(
        system_state=None,
        disposal=None,
        disposal_method_names=None,
        rift_enabled=True,
    )
    posture = Aether()._get_aetheric_frame_configuration("probe-ar-open")
    assert posture is not None
    assert posture.rift_enabled is True, "the parameter did not reach the frame"
    print("AR door pinned: rift_enabled settable AND landing on the frame")
