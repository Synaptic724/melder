from enum import StrEnum


class LendingRule(StrEnum):
    """
    What a lender says about one spell or one SpellIndex: that it is never lent, or lent even under `block_all`.

    Purpose:
        The per-spell and per-index half of what decides a loan (#569, D94), beside the conduit's `Policies`. The
        narrower setting wins: a spell's own rule, then its index's, then the conduit's policy. One spell or one
        index is never both.

    Contract:
        - `blocked`: no link gets it, not even from a `whitelist_all` conduit, and a borrower that holds it keeps the
          loan but not the spell until the block is taken off. A spell bound with `permissions="block"` is blocked
          for as long as it lives.
        - `whitelisted`: a `block_all` conduit lends it, and can be linked for it. Under another policy it changes
          nothing.
        - No rule is `None`; the policy decides then.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Set through `Conduit.block_spells`, `block_spell_index`, `whitelist_spells` and their
        counterparts, or `block_index=True` when binding; read by the lending gate.
    """

    blocked = "blocked"
    whitelisted = "whitelisted"
