# Read ward policy before changing it

Prerequisite: [linking and permissions](../intermediate/permissions.md).
`Conduit.policy` reports the current ward policy. A policy says who may start a
link, and what the conduit lends.

| Policy | Starts a link | Is linked to | Borrows | Lends |
| --- | --- | --- | --- | --- |
| `default` | yes | yes | yes | by the spell's own permission |
| `whitelist_all` | yes | yes | yes | every spell that isn't blocked, for `create` or `read` |
| `block_all` | no | only for what it whitelists | no | only what it whitelists |
| `inbound_only` | no | yes | yes | by the spell's own permission |
| `outbound_only` | yes | no | yes | by the spell's own permission |

Use the names or the enum members. `Policies` is a string enum, so `.value` is
the name.

`block` is a permission of a spell, not something that a borrower can ask for.
Bind a spell with `block` to keep it in: no policy lends it. Give a conduit
`block_all` to keep it out of every contract: it then has no link and joins no
cluster, unless it [whitelists](../intermediate/permissions.md) spells, which it
can then be linked for. A [cluster that shares everything](clusters.md) takes it,
and it gets what the others give.

## Diagnose the refusal boundary

The saved policy lesson checks three conditions: the frame must be dynamic, the
conduit must be normal, and `block_all` is refused while the conduit has a link
or is in a cluster. A policy change does not silently tear down existing
relationships. `whitelist_all` only opens more, so it can be set at any time.

Read the current relationships, end the contracts deliberately if that is the intended
application operation, leave its clusters, sever the links with `sever_link()` (a link
that you made stays also after you have given everything back), then apply the policy. Use
the existing [severing guide](../intermediate/ownership.md) for the relationship's
lifecycle.

## Frames that refuse contract changes

`configure_aether_frame(disable_contract_mutation=True)` makes a frame refuse
your own calls that add or remove a contract. Links are still made and cut,
clusters still lend and take back, and a conduit that ends still takes its
contracts with it.
