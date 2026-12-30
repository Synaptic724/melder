from enum import StrEnum
from typing import Optional

class Policies(StrEnum):
    """
    Runtime policy mode for conduit-to-conduit contracting.

    Values match the member names exactly. Historical numeric values 1-5
    remain accepted by value, including in older enum pickle payloads.

    These policies primarily matter in dynamic mode, where wards are allowed to
    form and sever contracts at runtime. They govern two things: who may start a
    link, and what the ward lends.

    | Policy | Starts a link | Is linked to | Borrows | Lends |
    | --- | --- | --- | --- | --- |
    | `default` | yes | yes | yes | by the spell's own permission |
    | `whitelist_all` | yes | yes | yes | every spell that isn't blocked, for create or read |
    | `block_all` | no | no | no | nothing |
    | `inbound_only` | no | yes | yes | by the spell's own permission |
    | `outbound_only` | yes | no | yes | by the spell's own permission |

    Modes:
        - `default`:
          links both ways. Each spell is lent by its own permission, and a spell
          bound with `block` is not lent at all.
        - `whitelist_all`:
          links both ways, and every spell that isn't blocked is lent for what the
          borrower asks, `create` or `read`. It only opens more, so it can be set
          while links exist.
        - `block_all`:
          unless it whitelists spells, which it can then be linked for and lends
          alone (GitHub #569), the conduit takes part in no contract: no link from
          either side and no
          cluster. It can be set only on a conduit with no link and in no cluster.
        - `inbound_only`:
          the conduit can't start a link; it can be linked to, and then lends and
          borrows as under `default`.
        - `outbound_only`:
          the conduit can't be linked to; it can start a link, and then lends and
          borrows as under `default`.

    `block` is a permission of a spell, never something a borrow can ask for.
    To keep one spell in, bind it with `block`; to keep a conduit out of every
    contract, give it `block_all`.

    Registration:
        MELDER KERNEL, USER-FACING as a value. Guarding and using are orthogonal here:
        a user passes `Policies.default` into `Spellbook.conjure(...)` by value all
        the time; only binding the enum CLASS itself is refused, which is never a
        meaningful thing to do.

    Subsystem Context:
        One of the four ward vocabularies. This one is the WARD-LEVEL gate
        (may a contract form at all, and in which direction), while
        `Permissions` is the PER-SPELL ceiling (what a peer may do with a
        spell once a contract exists). `ContractTypes` then labels each stored
        `Detail` by perspective and `DetailReason` records why it exists. A
        contract only grants when the ward policy admits the direction AND the
        spell's own permission allows the capability (under `whitelist_all`,
        any permission but `block`). A blocked spell is never granted (#569).

    System Context:
        Policy is only half-live: these modes "primarily matter in dynamic
        mode" because contracting itself is gated on it. A `dynamic=False`
        conjure admits ONLY `Policies.default`, and `Conduit.link(...)` /
        `sever_link(...)` raise outside dynamic mode - so in an automatic-mode
        world the other four values are unreachable rather than merely unused.
        `whitelist_all` is the one mode that can OVERRIDE a spell's permission:
        it lends every spell that isn't blocked for `create` or `read`. That
        makes it the widest authority in the conduit layer and the value to
        reach for last, not first.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Ward contracting mode: default, whitelist_all, block_all, inbound_only,
        outbound_only. Pass to conjure(...). Only default is legal when dynamic=False.
        whitelist_all overrides a spell's permission, never a block; block_all takes part in no contract but
        for what it whitelists; inbound_only and outbound_only only say who may start a link.
    """
    default = "default"
    whitelist_all = "whitelist_all"
    block_all = "block_all"
    inbound_only = "inbound_only"
    outbound_only = "outbound_only"

    @classmethod
    def _missing_(cls, value: object) -> Optional[Policies]:
        """
        Resolve a historical numeric policy to its original member.

        Current names use ordinary enum lookup. Values equal to the old
        integer values remain readable; unknown or unhashable inputs return
        None so enum construction raises its normal ValueError.
        """
        legacy_values: dict[object, Policies] = {
            1: cls.default,
            2: cls.whitelist_all,
            3: cls.block_all,
            4: cls.inbound_only,
            5: cls.outbound_only,
        }
        try:
            return legacy_values.get(value)
        except TypeError:
            return None
