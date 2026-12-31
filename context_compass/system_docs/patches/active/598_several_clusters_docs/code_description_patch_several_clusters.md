<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Code description patch: the one-lock check (#598)

- **From:** commit 1a20b3b33. Not built.
- **Built from:** section 2 of #598, approved by the owner on 2026-12-30 with the lent spell lent as today, and the
  design patch of `583_several_clusters` (a draft).

## The rule to hold
No conduit is in two clusters that have, or are electing, a leader.

## How
One lock in the cloud holds each check together with its mark, at both doors (a join and an election). Separate checks
let two joins at once through in 192 of 200 rounds (melder_1, #583).

## Checks
Joins and elections from several threads with a held step; leave, delete, teardown and step-down for a cluster with a
leader and for an overlay; each way something comes off a link, then the links read and a later share arriving; save and
load; a warm meld timed.
leader and for an overlay; a link that two clusters hold; save and load; a warm meld timed.
