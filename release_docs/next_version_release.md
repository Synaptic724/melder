# Melder 0.2.8433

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
`print(melder.__skills__)` lists its pages and `melder.__skills__["melder"]` is the first one; `melder.__skills__.path`
is the folder, `melder/.agents/skills`.

## Packaging and documentation

Agent documentation metadata and the whole-repository LLM bundles are rebuilt for 0.2.8433.
