# Branch CI and release workflow

Contributions enter `dev` through a pull request. Promotion proceeds through
`dev -> preprod -> release_candidate -> prod`, with the merge result checked at every boundary.

Agents: `.github/ci_cd/` explains every workflow, script, ruleset and Python manifest, how they fit together
and how to extend them. Read it before changing CI.

`central_features` is the working branch: work is committed and pushed to it directly, feature branches and
worktrees merge into it, it can't be deleted, and a push to it starts no CI. It reaches `dev` by pull request.

## Required checks

`CI / merge-ready` remains the stable required status. The branch route selects
which checks must run; the final gate independently verifies that selection.

| Event | Full runtime matrix | Other required work |
| --- | --- | --- |
| Feature PR into `dev` | Yes | Hygiene, source/repository assets and documentation |
| `dev` PR into `preprod` | Yes | The same checks plus distribution verification; the three speed tests run beside CI and block nothing |
| `preprod` PR into `release_candidate` | No | Hygiene and exact-tree full preprod proof |
| `release-fix/*` PR into `release_candidate` | Yes | Full checks and distribution verification for changed contents |
| `release_candidate` PR into `prod` | No | Hygiene and exact-source successful TestPyPI qualification |
| Manual `CI` on a permanent branch | Yes | Full checks; distributions on every branch except dev |
| Ordinary branch push | No source CI | RC pushes retain their dedicated package workflow |
| Final publication | No | Hygiene, asset checks, a fresh package build and final tag/prod checks; the exact tree already passed the full matrix and the release candidate |

The checks enforce these contracts:

- Branch policy: contributions target dev; preprod accepts this repository's dev,
  release_candidate accepts preprod, and prod accepts release_candidate. Forks
  cannot impersonate promotion branches. Permanent-branch synchronization PRs
  may return to dev. Same-repository `release-fix/*` PRs can prepare or fix the
  frozen candidate; keep their scope narrow and carry fixes back to dev.
- Source assets in full CI: the existing build-asset runner verifies committed manifests.
- Repository assets in full CI: the LLM builder verifies committed bundles and indexes.
- Repository hygiene: tracked filenames must not collide case-insensitively.
- Documentation in full CI: the shared documentation validation workflow must succeed.
- Full runtime tests: unit, component, and integration tiers on Linux, Windows, and macOS,
  on every Python release that has a test manifest, with the GIL disabled
  in the actual pytest process.
  The macOS job uses `macos-latest` on native Apple Silicon (arm64). Linux jobs
  run on a pinned `ubuntu-24.04`, so GitHub moving `ubuntu-latest` to Ubuntu
  26.04 changes nothing until a commit moves them.
- Distribution verification in full CI outside dev: wheel and sdist boundaries,
  source/metadata/asset versions, and an isolated installed-wheel smoke test.
- Prod candidate proof: the exact source head must have successful TestPyPI
  qualification, a final package version, and the same tree as the merge result.
  This runs last inside `CI / merge-ready`, after the other required checks succeed.
- Source qualification: unchanged preprod promotions must prove that their entire
  merge tree passed full CI before the source suite may be skipped.
- Speed tests: not a required check. The Speed workflow (speed-tests.yml) runs the three
  benchmarks beside CI on dev-to-preprod PRs; a failure is red on the PR and blocks neither
  the merge nor a later promotion (owner, 2026-10-06).

The final status fails for missing evidence, failure, cancellation, or an
unexpected skipped job. Optional jobs may succeed or be explicitly skipped, never
fail or disappear from the result map. Profile flags are derived from the event;
repository variables cannot waive a required check. Helpers remain
manually runnable. `ci.yml` owns source CI; `release-candidate.yml` owns candidate pushes.

Scope `PYTHON_GIL=0` to the runtime-test and installed-package probe steps. Do not
set it for the whole job: macOS Python setup runs a standard-Python certificate
installer that cannot start with the GIL disabled. The test driver and wheel probe
still reject an unsupported interpreter or an enabled GIL during qualification.

## Real-world gauntlet

The Speed workflow (speed-tests.yml) starts real-world-gauntlet.yml for this repository's
dev-to-preprod promotion PRs, beside CI. Nothing waits for it (owner, 2026-10-06):
CI / merge-ready does not need it, and the CI run that later promotions reuse does not
contain it, so a failure shows red on the PR and blocks neither the merge nor the
release-candidate promotion. Merging or closing the PR does not cancel it; a newer commit
on the PR does.
The gauntlet workflow itself remains manually runnable for a one-off test. Its YAML
iteration-counts input defaults to [500, 1000, 2500, 5000, 10000] for both reusable calls
and manual runs; local pytest defaults remain unchanged.

Edit the configuration block at the top of benchmarks/testing_other_di/test_real_world_gauntlet.py:
iteration counts default to [5,000, 10,000, 15,000, 25,000, 50,000], thread counts to
[3, 5, 7, 9], and rounds to 1. Run that test
normally through pytest; no separate launcher or environment variables are needed. Every
library/iteration-count/thread-count/round runs in a fresh child with PYTHON_GIL=0 and -X gil=0, and the
measured process refuses an enabled GIL. Request/A/B workloads repeat into distinct C, D, E
and later lanes; threads synchronize their start and are joined each workload iteration.
This is a synchronized burst, with independent scope work rather than a producer/consumer queue.

The gauntlet uses the speed manifest's Python release (3.14.7 free-threaded today) and pinned dependencies
on Ubuntu x64, Windows x64 and macOS Intel x64 for comparison. This fixed benchmark baseline is separate
from the compatibility test matrix below. Setup helpers do not inherit PYTHON_GIL=0. The optional manual
thread-counts input overrides the file's list; iteration-counts overrides the smaller CI iteration budgets.
An explicitly blank input uses the corresponding local file setting. The CI default relay
has 60 fresh child runs per round on each OS: five iteration counts, four thread counts,
and three libraries. It totals 228,000 workload iterations per OS at one round.
The job permits six hours, with the measured step bounded at 345 minutes to leave upload time;
the pytest wrapper has a six-hour timeout when pytest-timeout is active.

Each OS job publishes timings by iteration and thread count in its summary and retains gauntlet-results
for 30 days: JUnit, full log, summary, outcome JSON, dependency pins/install report and source
hashes/runtime provenance. Results must include every requested count and library, even when
pytest exits zero. There is no speed threshold; compare matching counts within the same OS
and account for hosted hardware variation. A short correctness run is not a performance ranking.

## Persistent runtime series

The Speed workflow also starts persistent-runtime-gauntlet.yml on the dev-to-preprod PR. It
depends only on the speed route, just like the real-world gauntlet, so they may run concurrently
on separate GitHub-hosted runner VMs. Each uses its own Ubuntu, Windows and Intel macOS jobs;
runner availability may queue them. Like the real-world gauntlet, it blocks nothing.

Run benchmarks/testing_other_di/test_persistent_runtime_gauntlet_series.py with pytest -s.
Edit persistent_runtime_gauntlet_series_runner.py for local settings and aggregation:
measurement windows [60, 180, 300] seconds (300 maximum), thread counts [3, 5], both existing
scenarios and all three libraries. This is 36 isolated processes per OS, 108 minutes of
measured work plus six minutes of warmup and setup/cleanup. The two original benchmark
files retain their existing defaults and workloads. CI/manual workflow inputs duration-seconds
and thread-counts select the same smaller series independently of local edits.

Every cell starts a fresh GIL-off interpreter and reuses the original persistent runtime,
its scope-semantic checks, workers and cleanup. Local logs and result files are retained in a
new directory beneath benchmarks/testing_other_di/persistent_gauntlet_results; optional
PERSISTENT_SERIES_OUTPUT_DIR changes that destination. Durations and thread counts are
printed before launch. Per-cell logs/JSON and aggregate results.json, results.csv and summary.md
keep every duration/thread/scenario/library result separate, including completed rows after
a later failure. CI publishes these reports, JUnit, source/runtime provenance and the summary
under its own persistent-gauntlet artifact. The standalone workflow also supports a manual run.

## Shallow thread scaling

The Speed workflow also starts shallow-all-thread-scaling.yml on the dev-to-preprod PR. Like the
other two benchmarks it depends only on the speed route, so all three may run concurrently on
separate GitHub-hosted runner VMs; runner availability may queue them. It blocks nothing either.
The workflow itself remains manually runnable.

It runs benchmarks/testing_other_di/test_shallow_all_thread_scaling.py on the speed manifest's release
(3.14.7 today; free-threaded, GIL off) with the same pinned dependencies as the other benchmarks, on Ubuntu x64,
Windows x64 and macOS Intel x64. Each library (dependency-injector, dishka and melder) gets its
own fresh pytest process through DI_LIBS, because a library measured second or third in one
process runs 5-12% slower (benchmarks/testing_other_di/benchmarks.md). The thread-counts input
(default 1,2,3,4,5; each from 1 to 5; the first count is the speedup baseline) and the
duration-seconds input (default 15, at most 120) map to DI_THREAD_COUNTS and DI_DURATION_S; a
blank input uses the benchmark default. The default is 225 seconds of measured work per OS.

Each OS job lists steps/s, speedup and efficiency for every library and thread count in its
summary and retains the shallow-thread-scaling artifact for 30 days: a JUnit file and log per
library, results and outcome JSON, dependency pins/install report and source hashes/runtime
provenance. Every requested thread count must report work, zero errors and a disabled GIL for
every library, even when pytest exits zero. There is no speed threshold; compare matching thread
counts within the same OS and account for hosted hardware variation.

## Supported Python versions

CI runs only the Python releases the repository names. Each one has a manifest: a TOML file named after
the exact release, holding `python` (that release), `freethreaded = true` and `dependencies`, the exact
`name==version` pins installed with it (a pin may carry a `; marker`, as colorama does for Windows).
Nothing is looked up on the network, so a new Python release runs only after a manifest adds it.

- `.github/python/tests/` holds one manifest per release the runtime tests cover: today 3.14.0 through
  3.14.9, 3.15.0 and 3.15.1. A user's other dependencies can hold them on an older patch, and `>=3.14`
  claims that patch too, so each release is its own matrix entry. The floor release from
  `project.requires-python` (`>=3.14`, so 3.14.0) must have a manifest, and a manifest below the floor
  is refused: raising the floor means deleting the retired manifests in the same change.
- `.github/python/speed/` holds exactly one manifest: the release the three speed tests measure (3.14.7),
  Melder's runtime dependency (pip) and the benchmark libraries' pins. Its `build_from_source` list
  names pins built from their source distribution because no free-threaded wheel exists
  (dependency-injector); everything else installs as a wheel. The speed release must also have a test
  manifest.

To add a release, copy the newest test manifest to `<release>.toml`, change `python`, and adjust any pin
that does not install on that release. To move the speed tests, replace the speed manifest in one change;
their first run afterwards is the new baseline. When Melder gains a runtime dependency, pin it in every
test manifest and in the speed manifest; a contract test refuses a manifest that leaves one out, and the
installed-package probes install it beside the wheel from the test manifest's pins.

Every test release runs on Linux x64, Windows x64 and macOS arm64. Each cell installs exactly its
manifest's pins plus Melder from the checkout with `uv pip install --no-deps`, so nothing unpinned enters.
A pin with no free-threaded wheel for a release (PyYAML on 3.15) is listed in that manifest's
`build_from_source`, and uv builds it from its sdist; the build's own tools (setuptools, Cython) stay in
that isolated build.
Release-candidate installation probes run the same releases. Runtime tests and RC probes use
`freethreaded: true`. The test driver verifies free-threading support and GIL-off state before and after
pytest; the installed-package probe also verifies GIL-off state. Discovery, asset and policy tooling
may use ordinary Python because those jobs do not qualify Melder's runtime behavior.

Single-version helper jobs (discovery, hygiene, assets, docs, source qualification, publication, RC
bookkeeping, distribution builds, the speed route and the speed tests' manifest jobs) request exactly
`python-version: "3.14.7"`, a release with a test manifest; none uses `check-latest` or a version file.
The three speed tests (real-world gauntlet, persistent runtime series, shallow thread scaling) are not
part of the matrix: each runs once, on the speed manifest's release, never across versions, and only on
dev-to-preprod pull requests. Each asserts that it is running that release before measuring.

The discovery helper refuses a missing or empty manifest folder, a file that is not a valid manifest, an
inexact or repeated pin, a missing floor release, a release below the floor and a matrix over its job
limit. Setup errors on the actual runner also fail the matrix. No missing version/platform silently
disappears. Each runtime/RC run retains its selected OS/version matrix as a JSON artifact for 90 days.
Tests, coverage and installed-package reports include OS, exact Python version and run/attempt.

Distribution building still produces one wheel/sdist pair, on free-threaded Python 3.14.7; the full
compatibility matrix belongs to runtime tests and RC installed-package checks. Existing full-test stages
stay unchanged. Historical source proof refers to its recorded full-CI run; final publication does
not run the tests again, because it publishes only the tree that run and the release candidate
qualified (see Final publication checks).

## Coverage reporting and README badges

The existing OS/version runtime runs also produce line/branch coverage XML for Melder.
They do not run the suite a second time. Successful cells retain coverage artifacts for 14 days;
JUnit results remain available even when tests fail. One reporting job uploads coverage after
the full matrix succeeds. It selects the newest available report for every current OS/Python cell
within the same workflow run. Partial reruns may therefore use Ubuntu attempt 2 with Windows and
macOS attempt 1: GitHub preserves the original event commit/ref across attempts of that run.

The XML filename itself carries OS, Python version, run ID and attempt. Downloads explicitly select
the current repository/run through the read-only Actions API, merge those unique filenames, and
copy only the verified selection into `selected-coverage/` for Codecov. This works with singleton
downloads as well as multiple artifacts. Superseded attempts and obsolete Python-version reports
are excluded from upload; missing cells, foreign runs, future attempts and empty newest reports fail.
The `selected-coverage-<run>-<attempt>` artifact records which original filenames were selected.

Older workflow revisions using plain `coverage.xml` payloads still need **Re-run all jobs** to create
a complete same-attempt set. The corrected layout takes effect in a new run after this change is
committed and promoted. This reporting reuse does not relax publication artifacts or source proof.
Tests and the current source/release checks remain required. Coverage delivery is nonblocking,
and codecov.yml disables extra coverage statuses and PR comments; no percentage threshold is added.

When the first Codecov upload attempt fails, for example because Codecov's download host
cli.codecov.io cannot be reached, one retry installs the same uploader from PyPI (`use_pypi: true`)
and uploads again. That retry skips the signed-download check of the uploader; if it fails too,
the reporting job fails without blocking CI.

One-time setup:

1. Sign into Codecov with GitHub and enable the public Synaptic724/melder repository.
2. Copy that repository's Codecov upload token.
3. In GitHub, open Settings -> Secrets and variables -> Actions -> New repository secret.
4. Use the name CODECOV_TOKEN and paste the Codecov token as its value.

This is a repository Actions secret, not an environment secret or variable. No new GitHub
environment or id-token permission is needed. Do not reuse either PyPI token or store the token
in the checkout. CI explicitly passes only CODECOV_TOKEN to the reusable workflow; only its
credential check and Codecov upload steps receive it.
If the token is absent, a setup warning is emitted and reporting is skipped. Fork PRs retain
their test/coverage artifacts but skip credentialed uploads.

The README coverage badge tracks prod. It shows no percentage until a prod report is processed.
Final publication does not run the tests, so prod receives a report only from a manual run: after
a release reaches prod, run Actions -> Runtime tests -> Run workflow on prod to refresh the badge.
Publish Python Package uploads no coverage.

The CI badge uses GitHub's default-branch/latest-run behavior, not a hardcoded passing label.
Reference: https://github.com/codecov/codecov-action#usage

## Working on a feature

Create a short-lived branch from current dev and explicitly target dev when
opening the PR; prod remains the repository's default branch. Run:

```bash
uv sync --locked --python 3.14t
uv run --locked python -X gil=0 .github/scripts/run_runtime_tests.py --report reports/runtime.xml
uv run --locked python src/melder/_build_assets/_build_asset_runner.py --check
uv run --locked python llm_support/_builder.py --check
```

`uv.lock` pins the development dependency resolution; in CI only the distribution jobs use it. Runtime
test cells install their release's manifest pins instead (see Supported Python versions). Distribution
jobs sync only the build group and build without isolation, using those locked tools. Their wheel
probe installs the exact built wheel in a separate environment beside the test-manifest pins of Melder's
runtime dependencies, with no resolver, and `uv pip check` proves the set consistent. Cache keys include the
lockfile or manifest and the runtime/build context. The documentation toolchain retains
`docs/requirements.lock`. See [contributor setup](../CONTRIBUTING.md) for optional groups and
deliberate lock updates.

If generated assets are stale, regenerate locally and commit them. Stage newly
added input files before running the repository builder so its tracked-file
inventory includes them. Never hand-merge generated bundles. After updating a
feature from dev, regenerate again when the combined source changed.

CI runs on PR updates, including a changed PR base, and explicit manual dispatch.
It does not repeat source CI after pushes to dev/preprod/prod. Candidate pushes
run the slim package workflow below. New PR
commits supersede old CI runs. Reusable helpers have no concurrency group that
could accidentally cancel their caller or a final release.

## Promotion and merge history

Prefer squash for disposable feature branches, and start the next feature from
current dev. Use merge commits between permanent branches. Do not repeatedly
squash between the permanent branches. Prod must preserve a normal two-parent
promotion merge so the final publisher can verify the candidate source.

The supplied dev ruleset requires an up-to-date branch. Promotion rulesets use
the current PR merge result with the one permitted source branch and merge
commits. They deliberately do not require dev to contain every preprod-only
merge commit, which otherwise creates a perpetual merge-back requirement.
Resolve conflicts on the source branch and rerun CI; carry release/hotfix changes
back into dev through a reviewed synchronization PR.

## Reusing full qualification

A successful full CI run retains `source-qualification-<run-id>-<attempt>` for
90 days. Its JSON record binds the repository, run/attempt, event/PR identity and
the actual tested checkout and Git tree. A PR run's head SHA is not assumed to
be its tested merge SHA.

Checkout verification requires an unchanged Git index and rejects actual tracked content or mode
changes. Git can report older committed CRLF files as modified under a newer LF attribute policy
even when their bytes are identical. Only matching unfiltered blob identity and unchanged regular-file
mode clear that false positive. This does not ignore whitespace or exclude documentation directories;
real changes fail with affected path names. A skipped source-qualification job is expected for
dev-to-preprod full CI: that run creates fresh evidence instead of reusing an earlier run.

`verify-source-qualification.yml` finds the full run behind the actual preprod
promotion, downloads one immutable artifact ID with read-only credentials, and
checks its record against the current tree. It refreshes the selection after
download so a changed attempt cannot reuse an old record. Light CI does not issue
full-runtime evidence. Historical GitHub run records may omit their PR association;
the downloaded record must still prove the correct PR, head and base.

Any difference in the Git tree—including source, dependencies, tests, workflow
configuration or generated assets—requires qualification of those contents.
Release-fix PRs therefore run full CI. An exact-commit manual CI run on the
expected branch provides explicit fresh evidence and takes precedence over
historical PR evidence; its latest failed or pending run cannot be bypassed.

For rollout, commit the new workflows, helpers, tests and regenerated bundles
together and promote through dev and preprod. Older green runs without the new
record do not qualify. If proof is absent, expired, or no longer matches the
historical merge, run **CI → Run workflow** with the updated workflow installed.
Choose `preprod` for its promotion PR, or `release_candidate` for the frozen
candidate's package workflow. Wait for full CI to pass, then retry the blocked step.
This manual CI builds/tests only; it does not upload to PyPI or TestPyPI.

A tree mismatch requires resolving the differing contents in preprod or a reviewed
release-fix PR. Repeating qualification of the old source cannot approve a different merge.

## Release candidate and TestPyPI

Select a green preprod revision through a PR into `release_candidate`. Keep
this branch on one candidate while preprod continues receiving new work.
The PR verifies full preprod qualification and identical merge contents. Merging it pushes the chosen
revision onto release_candidate and starts `release-candidate.yml`; no GitHub Release
or tag is required. Manual dispatch must select the same branch.

| Boundary | Work performed |
| --- | --- |
| `preprod -> release_candidate` PR | Verify the previously qualified preprod tree. |
| Merge lands on `release_candidate` | Recheck source proof, build, upload to TestPyPI by Trusted Publishing, verify each file's provenance, and run installed-package probes. |
| `release_candidate -> prod` PR | Verify exact-source RC success in the final merge-ready check. |

TestPyPI publication belongs to the RC stage. The prod promotion check does not
upload to TestPyPI; it blocks promotion until the earlier RC qualification succeeds.

Branch-route validation stays at the start. The lighter prod PR can finish before
RC upload/probes, so its final candidate check waits up to ten minutes for an
authentic pending run. Completed failure, wrong identity, missing evidence and API
errors still refuse. If the wait expires, finish/fix RC and rerun the failed CI
jobs. Elapsed time never substitutes for successful exact-source qualification.

The workflow reuses the package builder, uploads to TestPyPI, verifies every uploaded file's provenance
(`RC / provenance`, below), then checks a
fresh installation on every no-GIL OS/release cell built from the test manifests. It does not run the whole
source suite again after upload. The probe requires the expected package version,
metadata, import origin in site-packages, packaged assets, and a small public
bind/conjure/resolve/cleanup scenario. The exact downloaded wheel SHA256 must
match this run's built wheel. Melder's runtime dependencies come from PyPI at that release's test-manifest
pins and install beside it with `--no-deps --no-index`; `pip check` must pass before the probe runs. No
editable installation or repository conftest is used.

TestPyPI uploads by Trusted Publishing, with no stored credential (owner, 2026-10-24). Add the
publisher before this workflow reaches `release_candidate`: on TestPyPI, the `melder` project ->
Manage -> Publishing -> add a GitHub publisher with exactly these values.

| Field | Value |
| --- | --- |
| Owner | `Synaptic724` |
| Repository name | `melder` |
| Workflow name | `release-candidate.yml` |
| Environment name | `pypitest` |

Create `pypitest` under repository Settings -> Environments and allow deployments
only from the branch `release_candidate`. It holds no secret. The upload job alone
requests a short-lived OIDC token (`id-token: write`); TestPyPI exchanges it for an
upload credential when the token's claims match the publisher above, and
`pypa/gh-action-pypi-publish`, pinned to its commit, signs each uploaded file with
Sigstore and uploads its PEP 740 attestation. A failed-jobs re-run of the upload
asks for a fresh token. Once a run has published this way, the old
`melder_api_token` environment secret can be deleted and its token revoked on
TestPyPI: no workflow reads it. Production publishes the same way, through its
own `pypi` environment and PyPI Trusted Publisher (Final publication checks).

An `invalid-publisher` error from the upload means the publisher's values and the
job's claims disagree; an earlier OIDC attempt failed that way, so compare all four
values before the first run. That first run needs a version TestPyPI has never
seen: files uploaded by a token carry no attestation, and the provenance check
refuses them.

`RC / provenance` runs after the upload and before any probe installs a file. For
every built file it reads the provenance TestPyPI holds and requires: a provenance
exists; its publisher is this workflow in `pypitest`; Sigstore verifies the
attestation on the production trust root; the signing certificate names this
repository and its owner (with their numeric ids), the workflow on
`release_candidate`, this commit, a GitHub-hosted runner, public visibility and the
`pypitest` environment, and, for a file this run uploaded, this run and attempt;
and the attested statement names exactly the file and its sha256. The verifier is
the publishing action's own signing toolchain (pypi-attestations and sigstore at
the action's versions, with a few transitive pins raised to security floors),
installed from a hash-pinned lock, and it must first verify a recorded genuine
attestation and refuse two tampered copies of it, so a tool that cannot check
fails the run instead of passing it.

Commit and promote this workflow into release_candidate to switch. Wait for
package-ready to succeed, then rerun any prod PR check that already failed
while qualification was missing. The prod error includes the inspected RC run URL and status.

The package version comes from `src/melder/__version__.py`; CI does not rewrite
it or create version commits. For example, use `0.2.4rc1`, then `0.2.4rc2` for
changed candidates. Regenerate source and repository assets after version changes.
The version metadata test accepts the canonical `rcN` suffix.
The build uses the commit timestamp and normalizes sdist timestamp/ownership
headers so unchanged package contents do not acquire different hashes on retry.

When finalizing, use a reviewed `release-fix/*` PR from the frozen candidate to
set the final version, for example `0.2.4`, and regenerate assets. The release-fix
PR runs full CI; its merge triggers TestPyPI qualification again.
Only the final-version candidate may enter prod.
The final Git tag, for example `v0.2.4`, must match the package version; a tag
cannot turn an rc1 wheel into a final wheel.

TestPyPI filenames are immutable. A changed package requires a new version.
An identical retry is verified by filename, size, and hash; a partial upload
stages only missing files after checking the existing ones. Different remote
bytes fail rather than being hidden by `skip-existing`. After a failed upload,
provenance check or install, **Re-run failed jobs** reuses this run's verified build:
the build job reports the artifact it made, and the upload job verifies the files
again first. A re-run that does not repeat the upload keeps its record of which
files it uploaded in which attempt, so the provenance check still expects that
attempt's signature. **Re-run all jobs** builds fresh. The TestPyPI release lookup
retries HTTP 429 and 5xx answers, timeouts and failed connections up to six times,
ten seconds apart, and the provenance lookup also retries a 404, which TestPyPI can
answer just after an upload. Download retries are bounded for index propagation;
failed consumer tests are not retried or ignored.

`RC / package-ready` reports explicit success only when authorization, source proof, build,
upload, the provenance check and every selected OS/version probe succeeded. Prod's existing required CI gate
queries that exact candidate workflow revision; it never substitutes an older
green run for a newer failed or pending one. The upload/install reports include
source commit/tree, version, run/attempt, and both distribution hashes; the
provenance report adds each file's verified signer, run and trigger.

## Final publication checks

Publishing a final GitHub release, or manually dispatching the publication
workflow on prod, starts a fresh qualification chain:

1. Require the event and checkout commit to equal fetched current prod HEAD.
   For release events, also require the live remote tag to resolve to that commit.
   Verify the prod merge's candidate parent has the same tree and successful
   TestPyPI qualification for its exact SHA. Direct/squashed prod commits refuse.
2. Rerun hygiene and both asset checkers. The runtime matrix does not run again: step 1 admits only
   the tree that full CI and the release candidate already tested (owner, 2026-10-24).
3. Build and inspect the wheel/sdist and smoke-test an isolated wheel install.
4. Enter the pypi environment and download this run attempt's verified artifacts.
5. Recheck distribution identity and candidate qualification, then the live release tag,
   fetch/check prod again immediately before the PyPI upload action. Annotated
   tags use their peeled target; missing or moved tags refuse publication.
6. Upload by Trusted Publishing: `pypa/gh-action-pypi-publish`, pinned to its
   commit, signs every file with Sigstore and uploads its PEP 740 attestation.
7. `Release / provenance` then checks every released file's provenance on PyPI
   in the release candidate's five layers: a provenance exists; its publisher is
   `python-publish.yml` in `pypi`; Sigstore verifies the attestation on the
   production trust root; the signing certificate names this repository and its
   owner (with their numeric ids), the workflow at the release tag (or `prod`, for
   a manual dispatch), the released commit, this run and the attempt that
   uploaded, its event, a GitHub-hosted runner, public visibility and the `pypi`
   environment; and the attested statement names exactly the file and its
   sha256. The files are on PyPI by then, so a refusal fails the run before the
   release is announced but cannot unpublish anything; `.github/ci_cd/validating.md`
   says what each refusal means. Its report, `release-provenance-<run>-<attempt>`,
   keeps each file's verified signer, run and trigger.

Earlier dev/preprod success does not replace these checks. A prod movement during
the checks or environment approval refuses publication. GitHub prerelease events do
not trigger final publication. All publication runs share a serialization group.
Production builds and validates fresh final distributions; it does not relabel
or claim byte identity with an earlier rcN package.

Only the upload job uses the pypi environment, and PyPI publication has no
stored credential (owner, 2026-10-24). Add the publisher before the first final
release made with this workflow: on PyPI, the `melder` project -> Manage ->
Publishing -> add a GitHub publisher with exactly these values.

| Field | Value |
| --- | --- |
| Owner | `Synaptic724` |
| Repository name | `melder` |
| Workflow name | `python-publish.yml` |
| Environment name | `pypi` |

The upload job alone requests a short-lived OIDC token (`id-token: write`); PyPI
exchanges it for an upload credential when the token's claims match the
publisher above. An `invalid-publisher` error means they disagree and nothing
was uploaded: compare the four values, then **Re-run all jobs**. Once a release
has published this way, delete the `PYPI_API_TOKEN` environment secret and
revoke its token on PyPI: no workflow reads it, and a contract test refuses a
workflow that names either retired token.

Artifacts include the workflow run and attempt in their names. After a failed
publication, use **Re-run all jobs** to obtain fresh qualification and fresh
artifacts; rerunning only a failed upload must not reuse an earlier attempt's
unqualified artifact implicitly, so a failed-jobs re-run of the upload stops
before downloading anything, with an error naming **Re-run all jobs**. Confirm
PyPI state before retrying an upload whose outcome is uncertain; existing
package versions are never silently skipped. A `Release / provenance` check that
failed only because PyPI or the verifier's trust root could not be reached is
rerun alone with **Re-run failed jobs**: it reads the same build and still
expects the attempt that uploaded, and it uploads nothing.

## Landing page on GitHub Pages

`pages/` holds the landing page at https://synaptic724.github.io/melder/. It is an added site: the documentation
stays on Read the Docs, built from `docs/`. Change the page like any other file, through a pull request into `dev`;
it goes live when the change reaches `prod`, through `.github/workflows/pages.yml`. To see it locally, run
`python -m http.server --directory pages` and open http://localhost:8000/.

The first deployment needs one repository setting: **Settings > Pages > Build and deployment > Source: GitHub
Actions**. Set it before the page first reaches `prod`, or that run fails; after setting it, start **Pages** by hand
on `prod` from the Actions tab.

## Activating GitHub enforcement

The JSON files in `.github/rulesets/` are reviewed configuration payloads;
checking them into Git does not activate GitHub rules. They require PRs and
`CI / merge-ready` from the verified GitHub Actions app (ID 15368), forbid force
pushes and branch deletion, and grant no bypass actors. Human approvals default
to zero so a sole maintainer can merge their own tested PR; review policy can be
strengthened separately.

Deploy the workflows first, run a PR through them, and confirm the exact status
name appears before applying these rules. Otherwise a missing required check
will block every merge. Inspect existing rulesets and update a matching one by
ID rather than creating duplicates. For an initial installation:

```bash
gh api repos/Synaptic724/melder/rulesets
gh api --method POST repos/Synaptic724/melder/rulesets --input .github/rulesets/dev.json
gh api --method POST repos/Synaptic724/melder/rulesets --input .github/rulesets/preprod.json
gh api --method POST repos/Synaptic724/melder/rulesets --input .github/rulesets/release_candidate.json
gh api --method POST repos/Synaptic724/melder/rulesets --input .github/rulesets/prod.json
```

Confirm a failing PR is blocked and a passing PR can merge. Removing or renaming
the required status later requires a coordinated ruleset change.

## Continuous staging and dated candidates

Candidate qualification is automated; selection and prod promotion remain
deliberate PR operations. Automatic dev-to-preprod PR maintenance and dated
publication are future work. A dated release must select an explicit green
candidate SHA, version, approval, and timestamp; advancing preprod must not
change that selected release. No scheduler is enabled by these workflows.
