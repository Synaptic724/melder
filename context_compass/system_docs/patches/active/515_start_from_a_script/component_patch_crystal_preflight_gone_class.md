<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the preflight row, when a class of the started file is gone

- **From:** commit 84579bf09 (Melder 0.2.8363). Not built.
- **Built from:** the rule the owner signed off on 2026-12-29, in part 2 of #515. It adds to the merged patch beside it.

## Purpose and boundary
Unchanged. One place in the code, `HydrationStrategy._started_file_findings`.

## Behavior (`src_components.md`, Three-Lane Tail, "The hydration row and a class saved from the started file")
- "Each failure is a blocker that names the programs, or says to load after the classes are defined or under a new
  profile." and "One deleted or renamed class refuses the whole load."
  after: a class that is gone is a warning while the running file is still at the path that it was saved from: the rest
  loads, and the report names that class, as with classes in a module of their own. Anywhere else, and with no file,
  every class has to be there. When none of them is there, nothing loads, because the load came too early. Another
  program's name stays a blocker.

## Interface and failure modes
A load that was refused now completes, with the class named in the report.

## Validation
The owner's cases: deleted and renamed, at the saved path and elsewhere, with no file, and with every class gone.

## Unknowns
1. How the report names the class (the row's kind and reason). To be read from the code.
2. The design patch's sentence says the class has to be there. Whether it changes is melder_architect's.
