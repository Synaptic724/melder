# Melder 0.2.8439

**Unreleased**

## Cleaning up a spell beside a borrow breaks neither

A `cleanup_spell` that ran while another conduit was borrowing the version (`add_spell_to_contract`,
`add_index_to_contract`, borrowing all, a cluster's share) could fail with an internal error on either side. In the
worst case the cleanup raised, and a second one left the borrower holding the disposed version, whose meld then raised
`AttributeError`. A cleanup now waits for a borrow that is under way and takes back its loan too, and a borrow that
starts meanwhile treats the version as gone: a borrow by id raises, and a borrow of its index leaves it out (GitHub
issue #627).

## A skill for agents ships with the package

The installed package now carries a skill, in the open Agent Skills format, that teaches an agent to use Melder.
`print(melder.__skills__)` shows the package's `AGENTS.md` and where the skills folder is; `melder.__skills__.path` is
that folder, `melder/.agents/skills`, and the skill's first page is `melder/SKILL.md` in it.

Its pages under `references/` are grouped by subsystem. Each one goes from a first step to the hard cases, and every
code block in it is a whole program that runs. Beside binding and scopes they cover frames, rooms and codegen,
saving and restoring, the research record, changing a running program, and looking inside one.

## Packaging and documentation

Agent documentation metadata and the whole-repository LLM bundles are rebuilt for 0.2.8439.
