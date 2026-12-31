"""
TIER: advanced (16)
GOAL: WARD POLICIES - how permissive a conduit is about contracting with
      other conduits, and the three refusals that come with the door.

      A policy is broader than a visibility flag. It governs THREE
      control surfaces at once:
        - may this conduit initiate OUTBOUND grants?
        - may it accept INBOUND borrowed lineages?
        - is each spell lent by its own permission, or every spell?

      FIVE MODES
        default        both directions allowed, but every spell still has
                       to satisfy its own permission and whitelist rules
        whitelist_all  lend every spell, for create or read, also one bound
                       with `block`
        block_all      take part in no contract: no link from either side,
                       and no cluster
        inbound_only   don't start links; being linked to works, and lending
                       and borrowing are as under default
        outbound_only  don't be linked to; starting links works, and lending
                       and borrowing are as under default

      `block` is never something a borrow can ask for.

      THREE REFUSALS, AND THE THIRD IS THE INTERESTING ONE

      1. DYNAMIC MODE ONLY. On an automatic frame the door raises. This
         is not a policy engine that sits idle in automatic mode - wards
         only form and sever contracts at runtime in dynamic mode, so
         outside it the setting would be decoration.

      2. NORMAL CONDUITS ONLY. A lesser conduit cannot hold a policy -
         "Convert to a normal Conduit first". Policy belongs to the thing
         that owns a lineage, not to a borrower of one.

      3. NO RETROACTIVE LOCKDOWN.
         Setting block_all WHILE CONTRACTS EXIST raises.
         Melder will not silently sever what you already granted, and it
         will not quietly leave the grants standing under a policy that
         says they should not exist. It refuses and makes you tear the
         contracts down yourself. whitelist_all only opens more, so it
         can be set at any time.

         That is the never-substitute rule (lessons 06/13/14/17) applied
         to authority: a policy change that cannot be honestly applied is
         an error, never a partial application.
SURFACE EXERCISED: md.Policies, Conduit.set_new_policy, the dynamic-only
                   / normal-only / no-existing-contracts refusals
VERIFY: rides the owner's 3.14t run; asserts are the contract.

FINDINGS (init surface, 2026-08-02):
 1. RESOLVED 2026-08-03 - NO PUBLIC READER. `set_new_policy` was public
    with no public way to ask a conduit what its policy currently IS:
    write-only authority. `Conduit.policy` now answers that. Note the
    deliberate asymmetry - the WRITE is gated on a dynamic frame and a
    normal (non-lesser) conduit, the READ on neither, because an
    automatic conduit still enforces a policy and hiding live behaviour
    behind a mode gate would be worse than the gap was.
 2. RESOLVED 2026-08-03 - THE SIGNATURE UNDER-SOLD THE CODE.
    Conduit.set_new_policy was annotated `policy: str`, but it delegates
    to a ward method that runs EnumHelpers.convert_enum_and_check and has
    always accepted a member OR its string name. A reader trusting the
    public hint would think the exported md.Policies enum was unusable
    here. It is now annotated Union[str, Policies], which also makes
    read-then-write a legal round-trip instead of a type error.
 3. RESOLVED in release 0.2.8300 - `.value` WAS A NUMBER. Policies was
    built on auto(), so anyone reaching for `.value` to build the string
    argument got 3 instead of "block_all". It is a StrEnum now: `.value`,
    `.name` and the literal are the same text. The old numbers are still
    read, so `md.Policies(3)` is `block_all`.
"""
import melder as md


class Payload:
    """A spell to give the ward something to be a policy about."""


class DynamicPayload(Payload):
    """The dynamic world's own Payload - a new class, so its own spell_id."""


MODES = ("default", "whitelist_all", "block_all",
         "inbound_only", "outbound_only")


def main() -> None:
    # Pass the mode NAME. That is the whole API - every setter in melder
    # that takes an enum is typed Union[Enum, str] and normalizes for you.
    print("the five modes:", list(MODES))
    assert {policy.name for policy in md.Policies} == set(MODES)

    # AND THERE IS NO WRONG SPELLING TO PICK. Policies is a StrEnum, so
    # `.value`, `.name` and the literal are the same text. Until release
    # 0.2.8300 `.value` was a number, and passing it on was a trap; those
    # numbers are still read as the modes they stood for.
    assert md.Policies.block_all.value == "block_all"
    assert md.Policies.block_all.name == "block_all"
    assert md.Policies(3) is md.Policies.block_all
    print("Policies.block_all.value is", md.Policies.block_all.value,
          "- the mode name, the same text you pass in.")

    # ------------------------------------------------------------------
    # REFUSAL 1 - DYNAMIC MODE ONLY
    # ------------------------------------------------------------------
    # Each world binds its OWN class. A spell_id is the SHA256 of the
    # class's code and neither the frame nor the binding_name is in it,
    # so the same class bound in two frames is one spell_id and the
    # second registration is refused process-wide. Frames isolate
    # instances, not identity - see advanced 02.
    automatic_book = md.Spellbook(aetheric_frame="ward-automatic")
    automatic_book.bind(spell=Payload, existence="unique",
                        binding_name="automatic")
    automatic_root = automatic_book.conjure(name="automatic-root")
    try:
        automatic_root.set_new_policy("block_all")
        raise AssertionError("expected RuntimeError on an automatic frame")
    except RuntimeError as error:
        print()
        print("automatic frame refused set_new_policy:", error)

    # ------------------------------------------------------------------
    # A DYNAMIC WORLD - now the door opens
    # ------------------------------------------------------------------
    book = md.Spellbook(aetheric_frame="ward-dynamic")
    book.bind(spell=DynamicPayload, existence="unique", binding_name="dynamic")
    book.configure_aether_frame(system_state="dynamic", disposal=None,
                                disposal_method_names=None)
    root = book.conjure(name="ward-root")
    print()
    print("dynamic frame conjured")

    # Plain strings, like every other enum-shaped argument in melder. The
    # ward normalizes through EnumHelpers.convert_enum_and_check, so the
    # mode NAME is all you ever need to pass.
    root.set_new_policy("outbound_only")
    print("policy -> outbound_only")

    root.set_new_policy("inbound_only")
    print("policy -> inbound_only")

    root.set_new_policy("default")
    print("policy -> default")

    # ------------------------------------------------------------------
    # REFUSAL 2 - NORMAL CONDUITS ONLY
    # ------------------------------------------------------------------
    lesser = root.create_lesser_conduit()
    try:
        lesser.set_new_policy("block_all")
        raise AssertionError("expected RuntimeError on a lesser conduit")
    except RuntimeError as error:
        print()
        print("lesser conduit refused a policy:", error)

    # ------------------------------------------------------------------
    # REFUSAL 3 - NO RETROACTIVE LOCKDOWN
    # ------------------------------------------------------------------
    # With no contracts yet, the restrictive mode is allowed.
    root.set_new_policy("block_all")
    print()
    print("block_all accepted while the ward has no contracts")
    root.set_new_policy("default")

    # Form a contract, and block_all stops being available - melder
    # refuses rather than severing behind your back.
    peer_book = md.Spellbook(aetheric_frame="ward-dynamic")
    peer = peer_book.conjure(name="ward-peer")
    linked = root.link(peer)
    print("linked to a peer:", linked)

    try:
        root.set_new_policy("block_all")
        raise AssertionError("expected RuntimeError setting block_all with contracts")
    except RuntimeError as error:
        print("block_all      refused while contracts exist")

    # whitelist_all only opens more, and the directional modes only say who
    # may start a link, so neither would invalidate what was granted.
    root.set_new_policy("whitelist_all")
    print("whitelist_all  accepted - it only opens more")
    root.set_new_policy("outbound_only")
    print("outbound_only  accepted - it does not invalidate grants")

    # A block_all conduit takes part in no contract: a link to it is refused.
    root.sever_link(peer)
    peer.set_new_policy("block_all")
    try:
        root.link(peer)
        raise AssertionError("expected RuntimeError linking to a block_all conduit")
    except RuntimeError as error:
        print("a link to a block_all conduit is refused:", error)

    print()
    print("policy governs who may start a link and what is lent")
    print("a change that cannot be honestly applied is refused, not partial")


if __name__ == "__main__":
    main()
