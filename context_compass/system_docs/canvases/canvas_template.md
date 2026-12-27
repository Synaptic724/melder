<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. Delete what doesn't apply. -->

# Canvas: <the name of the part>

**Signed off:** Not yet. This is a draft.
<!-- After the owner's yes: "By the owner on <day>, at commit <commit> (#<the story>)."
     After a correction that changes what was agreed to: "By the owner on <day>, at commit <commit> (#<the story>).
     Changed since then, and waiting for a new yes: <the sections or numbers>." -->

The <number> modules and <number> classes of story #<number>, as they are today, at source <version>. A canvas says
what an object does, why it was built like that, who relies on it, and what looks odd. It changes nothing. What the
part has to do stands in its design patch until it's signed off and built: `component_design_patch_<part>.md`, in
`<folder>`.

- **Read by** <agent> on <day>, at commit <commit>: <what was read to its end, and what wasn't>. Where a line comes
  from a run, it says so. <Who held it against the code, and when.>
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it
  any more, the sheet says so. A D-number stands in `../design/decisions/INDEX.md`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** <words that somebody could take for something else>

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `<class>` | <what it's for> | <numbers, or nothing> |

**New finds:** <numbers>. **With a ticket:** <numbers>. **Decided:** <numbers>. **Stays like that:** <numbers>.
**Known before, without a ticket:** <numbers>.

## The objects

### `<class>`

- **What it does:** <in plain words, with an example when it isn't clear at once>
- **Why it's like that:**
  - *<the point>* (<who decided it, and the day>). <The fault that it prevents.>
- **Who relies on it:** <parts and people>
- **How it ends:** <cleanup is required in everything, to release references. What it holds, what it owns and what
  it only borrows, who is responsible for ending it, when and in which order, and what a call afterward does. Every
  canvas shows it (D57, D64). When it holds nothing, say so>
- **What looks odd:**
  1. **<The point in one sentence.>** <A small example. What follows from it. What speaks for leaving it.> *<From
     reading, or who ran it on which day.>*

## The life of <the thing>

<Only when several calls change its state: a table with each call, and what happens then.>

## What the owner added

<What the owner says while reading, in plain words and without quotes, each with its number, its D-number and its
ticket. Whether it works like that today, or isn't built yet.>

**Still to work out,** by the team:

- <Each question that the owner has left open, with its ticket. The sign-off doesn't cover these. None of them goes
  into the design patch before it's settled. Until then, it stands at the end of `src_architecture_design.md`, under
  "Open questions".>
