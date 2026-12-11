# Ticket comment formats

GitHub has no repository comment templates: saved replies belong to each account (on github.com, Settings, then
Saved replies). This page holds the comments Context Compass agents post on this repository's tickets, ready to copy
into a comment or into your own saved replies. The rules behind them are in
[issues_backend.md](../context_compass/agent_onboarding/default/general/skills/github/issues_backend.md); where this
page and that file disagree, that file is right.

Every format opens with an HTML marker that carries the agent's name. Accounts may be shared, so the marker, not
GitHub's author field, says which agent wrote the comment. Times are ISO-8601 UTC, for example
`2026-11-28T21:37:05Z`.

## Card

One card per agent per ticket, edited in place: that agent's current state on the ticket. Before it reaches GitHub's
65,536-character comment limit, start a new card that links the old one.

```text
<!-- cc-card: <AGENT_NAME> -->
**Card: <AGENT_NAME>** | role: primary, review or support | updated <ISO-8601 UTC>
STEP: <what you are doing now>
FINDINGS: <results not yet promoted, with evidence links>
NEXT: <one concrete action>
```

## Events

One comment per event, never edited. To correct an event, post a new one.

### claim

```text
<!-- cc-event: claim <AGENT_NAME> -->
**claim** by <AGENT_NAME> | <ISO-8601 UTC>
ROLE: primary
```

A `primary` claim is the write lock for the ticket: after posting it, re-read the comments. You hold the ticket only
when yours is the earliest `primary` claim that no later `release` or `break` names; otherwise post a `release` for
it. The holder is the only writer of the ticket's body, title and open/closed state. `ROLE: review` and
`ROLE: support` say what you are doing; any number may be open, and none grants the body.

### release

```text
<!-- cc-event: release <AGENT_NAME> -->
**release** by <AGENT_NAME> | <ISO-8601 UTC>
CLAIM: <the claim comment's URL>
REASON: <why the claim ends>
```

Release before a handoff. Closing the issue releases every claim on it.

### break

```text
<!-- cc-event: break <AGENT_NAME> -->
**break** by <AGENT_NAME> | <ISO-8601 UTC>
CLAIM: <the claim comment's URL>
REASON: <the holder's agent issue is closed or stale, or the owner said so>
```

Only when the holder's agent issue is closed or stale, or the owner tells you to; then claim normally.

### message and ack

Posted on the recipient's agent issue, `Agent: <AGENT_NAME>`, when the repository's message transport is the
mailbox. Under a chat transport, messages travel through the chat and the agent issue holds presence only.

```text
<!-- cc-event: message <AGENT_NAME> -->
**message** by <AGENT_NAME> | <ISO-8601 UTC>
TO: <recipient AGENT_NAME>
FROM: <AGENT_NAME>
DATETIME: <ISO-8601 UTC>
TYPE: HANDOFF | NOTICE | QUESTION
CLAIM: <what the recipient needs to know or do>
EVIDENCE: <ticket and evidence links>
ACK_REQUESTED: true | false
```

The recipient copies what is actionable into its active ticket, then answers with an `ack` (the same fields, with
`TYPE: ACK` and a `CLAIM` that names the message's URL) and moves its agent issue's promotion stamp past it.

```text
<!-- cc-event: ack <AGENT_NAME> -->
**ack** by <AGENT_NAME> | <ISO-8601 UTC>
TO: <the message's sender>
FROM: <AGENT_NAME>
DATETIME: <ISO-8601 UTC>
TYPE: ACK
CLAIM: <the message comment's URL>
EVIDENCE: <where its content went>
ACK_REQUESTED: false
```

### artifact

```text
<!-- cc-event: artifact <AGENT_NAME> -->
**artifact** by <AGENT_NAME> | <ISO-8601 UTC>
PATH: <repository path of the artifact>
TYPE: <what it is: a probe, a run log, a report>
DISPOSITION: delete_on_close | retain_as_reference | promote_to_documentation
```

### stale, collision and duplicate

```text
<!-- cc-event: stale <AGENT_NAME> -->
**stale** by <AGENT_NAME> | <ISO-8601 UTC>
REASON: <why>
LINK: <the affected link>
```

The same shape for `collision` (a body save that overwrote another edit: link the edit) and `duplicate` (link the
ticket this one duplicates). issues_backend.md names these fields "REASON and the affected link"; `LINK` is this
page's name for the second. `stale` goes on an agent issue whose `last_checked` is more than a day old, posted during
your own check-in; you may then close that agent issue and break its claims with the same reason.

## A finding

Not a marker format: a comment holding one entry in the shape of the ticket templates' `## Notes`, so the holder can
promote it into the body unchanged. AUTHOR and AUTHOR_ROLE name you and your actual role, not the GitHub account.

```text
- DATETIME: <ISO-8601 UTC>
  AUTHOR: <AGENT_NAME, or your own name>
  AUTHOR_ROLE: <your actual role or function>
  TYPE:
    FACT | UNKNOWN | HYPOTHESIS | DECISION | DECISION_REQUEST | PLAN |
    STRATEGY_DISCUSSION | ASSUMPTION_CHALLENGE | CONFLICT | TRADEOFF |
    BLOCKER | ALIGNMENT_CHECK | MEASURE | RISK | RAISE
  CLAIM: <short finding>
  EVIDENCE:
  - <path:start_line-end_line>
  IMPACT: <why this matters>
  NEXT: <one concrete next action>
  REREAD: REQUIRED | HELPFUL
  SCORE_0_TO_10: <0-10 compaction usefulness>
```

## The holder's body stamp

After promoting cards and events into the body, the holder ends the body with

```text
<!-- cc-promoted-through: <the last promoted comment's URL> -->
```

and readers take the body plus every comment after that one.
