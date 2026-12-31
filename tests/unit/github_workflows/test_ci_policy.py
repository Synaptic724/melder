"""Behavioral regression tests for branch routes, required results, and release authorization."""

import json
import pathlib
import subprocess
import tomllib
from collections.abc import Sequence
from types import ModuleType

import pytest


def result_map() -> dict[str, object]:
    """Build the complete, successful dependency report emitted by the CI workflow."""
    return {name: {"result": "success"} for name in
            ("branch-policy", "hygiene", "source-assets", "repo-assets", "tests", "documentation",
             "source-qualification", "packages")}


def pr_event(base: str = "dev", head: str = "feature/example",
             head_repository: str = "owner/repo") -> dict[str, object]:
    """Build a minimal GitHub PR event with explicit head/base repository identities."""
    return {"pull_request": {
        "base": {"ref": base, "repo": {"full_name": "owner/repo"}},
        "head": {"ref": head, "repo": {"full_name": head_repository}},
    }}


def final_release() -> dict[str, object]:
    """Build a published, non-draft, non-prerelease event for a fixed tag."""
    return {"action": "published", "release": {
        "tag_name": "v0.3.0", "draft": False, "prerelease": False,
    }}


@pytest.mark.parametrize(("base", "head", "repository", "packages"), [
    ("dev", "feature/example", "owner/repo", False),
    ("dev", "feature/example", "fork/repo", False),
    ("dev", "dev", "fork/repo", False),
    ("dev", "preprod", "owner/repo", False),
    ("dev", "prod", "owner/repo", False),
    ("dev", "release_candidate", "owner/repo", False),
    ("preprod", "dev", "owner/repo", True),
    ("release_candidate", "preprod", "owner/repo", True),
    ("release_candidate", "release-fix/final-version", "owner/repo", True),
    ("prod", "release_candidate", "owner/repo", True),
])
def test_valid_routes_choose_the_package_requirement(policy: ModuleType, base: str,
                                                     head: str, repository: str,
                                                     packages: bool) -> None:
    """Allow contributions and authentic staged promotion while classifying package gates."""
    assert policy.validate_route(base, head, repository, "owner/repo") is packages


@pytest.mark.parametrize(("base", "head", "repository"), [
    ("main", "feature/example", "owner/repo"),
    ("dev", "dev", "owner/repo"),
    ("dev", "preprod", "fork/repo"),
    ("dev", "release_candidate", "fork/repo"),
    ("preprod", "feature/example", "owner/repo"),
    ("preprod", "dev", "fork/repo"),
    ("prod", "dev", "owner/repo"),
    ("prod", "preprod", "owner/repo"),
    ("prod", "preprod", "fork/repo"),
    ("prod", "release_candidate", "fork/repo"),
    ("release_candidate", "preprod", "fork/repo"),
    ("release_candidate", "dev", "owner/repo"),
    ("release_candidate", "release-fix/", "owner/repo"),
    ("release_candidate", "release-fix/patch", "fork/repo"),
    ("prod", "release/arbitrary", "owner/repo"),
    ("dev", "", "owner/repo"),
])
def test_invalid_or_forged_routes_are_refused(policy: ModuleType, base: str,
                                             head: str, repository: str) -> None:
    """Refuse stage skipping, forged fork promotions, ambiguous bases, and self-PRs."""
    with pytest.raises(ValueError):
        policy.validate_route(base, head, repository, "owner/repo")


def test_pr_payload_drives_route_and_rejects_missing_identity(policy: ModuleType) -> None:
    """Require complete event evidence instead of guessing repository or base identity."""
    assert policy.package_required("pull_request", pr_event("preprod", "dev"),
                                   "refs/pull/1/merge", "owner/repo") is True
    for event in ({}, {"pull_request": None}, {"pull_request": {"head": {}}}):
        with pytest.raises(ValueError):
            policy.package_required("pull_request", event, "refs/pull/1/merge", "owner/repo")
    with pytest.raises(ValueError, match="base repository"):
        policy.package_required("pull_request", pr_event(), "refs/pull/1/merge", "different/repo")


@pytest.mark.parametrize(("event", "ref", "packages"), [
    ("push", "refs/heads/dev", False),
    ("push", "refs/heads/preprod", True),
    ("push", "refs/heads/release_candidate", True),
    ("workflow_dispatch", "refs/heads/prod", True),
])
def test_permanent_refs_are_classified(policy: ModuleType, event: str,
                                      ref: str, packages: bool) -> None:
    """Validate dev pushes and promotion/manual revisions against their proper gates."""
    assert policy.package_required(event, {}, ref, "owner/repo") is packages


@pytest.mark.parametrize(("event", "ref"), [
    ("release", "refs/tags/v0.3.0"), ("push", "refs/heads/random"),
    ("workflow_dispatch", "refs/tags/dev"), ("pull_request_target", "refs/heads/dev"),
])
def test_unsupported_ci_events_fail_closed(policy: ModuleType, event: str, ref: str) -> None:
    """Prevent unsupported event contexts from accidentally obtaining a merge-ready result."""
    with pytest.raises(ValueError):
        policy.package_required(event, {}, ref, "owner/repo")


@pytest.mark.parametrize("job", ["branch-policy", "hygiene", "source-assets", "repo-assets", "tests", "documentation"])
@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "skipped", "timed_out", "neutral", None])
def test_any_unsuccessful_mandatory_job_blocks_merge(policy: ModuleType, job: str,
                                                    conclusion: object) -> None:
    """A skipped/cancelled dependency must not count as successful mandatory CI."""
    results = result_map()
    results[job] = {"result": conclusion}
    with pytest.raises(ValueError, match="Required CI did not succeed"):
        policy.require_success(results, False)


def test_package_skip_is_allowed_only_for_dev(policy: ModuleType) -> None:
    """Accept the planned dev-only package omission, but block the same omission on promotion."""
    results = result_map()
    policy.require_success(results, True)
    results["packages"] = {"result": "skipped"}
    policy.require_success(results, False)
    with pytest.raises(ValueError, match="packages"):
        policy.require_success(results, True)
    results["packages"] = {"result": "failure"}
    with pytest.raises(ValueError, match="packages"):
        policy.require_success(results, False)


@pytest.mark.parametrize("job", ["authorize", "source-qualification", "build", "publish", "provenance", "install"])
@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped", "neutral", None])
def test_candidate_requires_all_upload_and_install_stages(policy: ModuleType, job: str, result: object) -> None:
    """Neither a skipped publisher, an unverified provenance nor one failing platform yields package-ready."""
    results = {name: {"result": "success"} for name in policy.CIPolicy.CANDIDATE_JOBS}
    policy.require_candidate_success(results)
    results[job] = {"result": result}
    with pytest.raises(ValueError, match="failed or was skipped"):
        policy.require_candidate_success(results)


def test_candidate_rejects_missing_or_extra_stage_evidence(policy: ModuleType) -> None:
    """A partial result map cannot omit a failing stage or introduce an unreviewed stage."""
    results = {name: {"result": "success"} for name in policy.CIPolicy.CANDIDATE_JOBS}
    for name in results:
        with pytest.raises(ValueError, match="Incomplete"):
            policy.require_candidate_success({key: value for key, value in results.items() if key != name})
    with pytest.raises(ValueError, match="Incomplete"):
        policy.require_candidate_success({**results, "extra": {"result": "success"}})


@pytest.mark.parametrize("event", ["push", "workflow_dispatch"])
def test_current_candidate_branch_can_publish(policy: ModuleType, event: str) -> None:
    """Both automatic pushes and explicit retries authorize the exact live candidate commit."""
    sha = "a" * 40
    ref = "refs/heads/release_candidate"
    policy.validate_candidate_head(event, ref, sha, sha, f"{sha}\t{ref}\n")


@pytest.mark.parametrize(("event", "ref", "checkout", "advertisement"), [
    ("pull_request", "refs/heads/release_candidate", "a" * 40, "a" * 40 + "\trefs/heads/release_candidate"),
    ("workflow_dispatch", "refs/heads/prod", "a" * 40, "a" * 40 + "\trefs/heads/release_candidate"),
    ("push", "refs/heads/release_candidate", "b" * 40, "a" * 40 + "\trefs/heads/release_candidate"),
    ("push", "refs/heads/release_candidate", "a" * 40, "b" * 40 + "\trefs/heads/release_candidate"),
    ("push", "refs/heads/release_candidate", "a" * 40, ""),
    ("push", "refs/heads/release_candidate", "a" * 40, "a" * 40 + "\trefs/heads/other"),
])
def test_stale_or_wrong_context_candidate_cannot_publish(policy: ModuleType, event: str, ref: str,
                                                        checkout: str, advertisement: str) -> None:
    """Refuse PR events, manual wrong refs, stale checkouts, moved/deleted branches, and wrong names."""
    with pytest.raises(ValueError):
        policy.validate_candidate_head(event, ref, "a" * 40, checkout, advertisement)


@pytest.mark.parametrize("job", ["branch-policy", "hygiene", "source-assets", "repo-assets", "tests",
                                "documentation", "source-qualification", "packages"])
def test_missing_dependency_evidence_never_passes(policy: ModuleType, job: str) -> None:
    """Deleting a failed job from the report must not conceal its absence."""
    results = result_map()
    del results[job]
    with pytest.raises(ValueError, match="Incomplete"):
        policy.require_success(results, False)


def test_malformed_or_unknown_dependency_reports_are_refused(policy: ModuleType) -> None:
    """Require intentional policy updates when the workflow's dependency set changes."""
    results = result_map()
    results["unexpected"] = {"result": "success"}
    with pytest.raises(ValueError, match="unexpected"):
        policy.require_success(results, False)
    results = result_map()
    results["tests"] = "success"
    with pytest.raises(ValueError, match="JSON object"):
        policy.require_success(results, False)


def test_case_collision_reports_are_deterministic(policy: ModuleType) -> None:
    """Expose names that can coexist on Linux but overwrite one another on Windows."""
    assert policy.case_collisions(["src/A.py", "src/a.py", "docs/readme.md"]) == [
        ["src/A.py", "src/a.py"],
    ]
    assert policy.case_collisions(["src/a.py", "src/b.py"]) == []


def test_release_and_manual_prod_accept_equal_commit_ids(policy: ModuleType) -> None:
    """Preserve final published releases and explicit manual-prod publication."""
    sha = "a" * 40
    policy.validate_release("release", "refs/tags/v0.3.0", final_release(), sha, sha, sha,
                            tag_sha=sha)
    policy.validate_release("workflow_dispatch", "refs/heads/prod", {}, sha, sha, sha)


@pytest.mark.parametrize("position", [0, 1, 2])
def test_stale_event_checkout_or_prod_prevents_publication(policy: ModuleType, position: int) -> None:
    """A prod movement during validation or an alternate checkout must refuse upload."""
    shas = ["a" * 40] * 3
    shas[position] = "b" * 40
    with pytest.raises(ValueError, match="current prod HEAD"):
        policy.validate_release("workflow_dispatch", "refs/heads/prod", {}, *shas)


@pytest.mark.parametrize(("event", "ref"), [
    ("push", "refs/heads/prod"), ("pull_request", "refs/pull/1/merge"),
    ("workflow_dispatch", "refs/heads/dev"), ("release", "refs/tags/wrong"),
])
def test_unapproved_publication_contexts_are_refused(policy: ModuleType, event: str, ref: str) -> None:
    """Neither ordinary CI nor a mismatched release tag can authorize publication."""
    with pytest.raises(ValueError):
        policy.validate_release(event, ref, final_release(), *("a" * 40,) * 3)


@pytest.mark.parametrize("field", ["draft", "prerelease"])
def test_draft_or_prerelease_is_not_final_publication(policy: ModuleType, field: str) -> None:
    """Publishing an RC in GitHub must not silently upload a final release package."""
    event = {"action": "published", "release": {
        "tag_name": "v0.3.0", "draft": False, "prerelease": False, field: True,
    }}
    with pytest.raises(ValueError, match="Draft/prerelease"):
        policy.validate_release("release", "refs/tags/v0.3.0", event, *("a" * 40,) * 3)


def test_abbreviated_sha_is_not_release_identity(policy: ModuleType) -> None:
    """Require resolved immutable identity even when three abbreviated values happen to match."""
    with pytest.raises(ValueError, match="full, resolved"):
        policy.validate_release("workflow_dispatch", "refs/heads/prod", {}, "abc", "abc", "abc")


def test_release_cli_refuses_a_retargeted_tag(policy: ModuleType,
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """A moved remote release tag must block upload even when event, checkout, and prod agree."""
    sha = "a" * 40

    def remote_state(arguments: Sequence[str]) -> str:
        """Model Git's external process boundary with a retargeted lightweight tag."""
        if arguments[0] == "ls-remote":
            return f"{'b' * 40}\trefs/tags/v0.3.0\n"
        if arguments[0] == "fetch":
            return ""
        if arguments[0] == "rev-parse":
            return sha
        raise AssertionError(f"Unexpected Git command: {arguments}")

    monkeypatch.setattr(policy, "git_output", remote_state)
    monkeypatch.setattr(policy, "read_event", final_release)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "release")
    monkeypatch.setenv("GITHUB_REF", "refs/tags/v0.3.0")
    monkeypatch.setenv("GITHUB_SHA", sha)
    assert policy.main(["release-head"]) == 1


def test_remote_tag_resolution_supports_lightweight_and_annotated_tags(policy: ModuleType) -> None:
    """An annotated tag's object ID is not its release commit; use the peeled identity."""
    commit = "a" * 40
    tag_object = "b" * 40
    assert policy.remote_tag_commit(f"{commit}\trefs/tags/v0.3.0\n", "v0.3.0") == commit
    annotated = f"{tag_object}\trefs/tags/v0.3.0\n{commit}\trefs/tags/v0.3.0^{{}}\n"
    assert policy.remote_tag_commit(annotated, "v0.3.0") == commit
    # ls-remote matches tails too; a similarly suffixed ref cannot replace the exact tag.
    extra = f"{'c' * 40}\trefs/tags/archive/refs/tags/v0.3.0\n"
    assert policy.remote_tag_commit(extra + annotated, "v0.3.0") == commit


@pytest.mark.parametrize("advertisement", [
    "", "malformed", "abc\trefs/tags/v0.3.0\n",
    f"{'a' * 40}\trefs/tags/other\n",
    f"{'a' * 40}\trefs/tags/v0.3.0^{{}}\n",
    f"{'a' * 40}\trefs/tags/archive/refs/tags/v0.3.0\n",
    f"{'a' * 40}\trefs/tags/v0.3.0\n{'b' * 40}\trefs/tags/v0.3.0\n",
])
def test_missing_or_ambiguous_remote_tag_evidence_is_refused(policy: ModuleType,
                                                           advertisement: str) -> None:
    """Missing/deleted/ambiguous remote tags must never fall back to a cached local tag."""
    with pytest.raises(ValueError):
        policy.remote_tag_commit(advertisement, "v0.3.0")


def test_release_requires_live_tag_identity(policy: ModuleType) -> None:
    """Matching event/checkout/prod alone cannot authorize a named release anymore."""
    sha = "a" * 40
    with pytest.raises(ValueError, match="Live remote"):
        policy.validate_release("release", "refs/tags/v0.3.0", final_release(), sha, sha, sha)
    with pytest.raises(ValueError, match="no longer points"):
        policy.validate_release("release", "refs/tags/v0.3.0", final_release(), sha, sha, sha,
                                tag_sha="b" * 40)


@pytest.mark.parametrize("deleted", [False, True])
def test_release_cli_reads_tag_then_prod_and_handles_deletion(policy: ModuleType,
                                                             monkeypatch: pytest.MonkeyPatch,
                                                             deleted: bool) -> None:
    """Accept a correctly peeled tag and refuse a deleted tag while preserving final prod order."""
    sha = "a" * 40
    commands: list[tuple[str, ...]] = []

    def remote_state(arguments: Sequence[str]) -> str:
        """Model remote Git identity reads without changing any actual repository."""
        commands.append(tuple(arguments))
        if arguments[0] == "ls-remote":
            if deleted:
                raise subprocess.CalledProcessError(2, ["git", *arguments])
            return f"{'b' * 40}\trefs/tags/v0.3.0\n{sha}\trefs/tags/v0.3.0^{{}}\n"
        if arguments[0] == "fetch":
            return ""
        if arguments[0] == "rev-parse":
            return sha
        raise AssertionError(f"Unexpected Git command: {arguments}")

    monkeypatch.setattr(policy, "git_output", remote_state)
    monkeypatch.setattr(policy, "read_event", final_release)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "release")
    monkeypatch.setenv("GITHUB_REF", "refs/tags/v0.3.0")
    monkeypatch.setenv("GITHUB_SHA", sha)
    assert policy.main(["release-head"]) == (1 if deleted else 0)
    assert commands[0] == ("ls-remote", "--exit-code", "--tags", "origin",
                            "refs/tags/v0.3.0", "refs/tags/v0.3.0^{}")
    if not deleted:
        assert commands[1][0] == "fetch"
        assert [command[0] for command in commands[2:]] == ["rev-parse", "rev-parse"]


def test_merge_cli_propagates_failure_and_missing_stage(policy: ModuleType,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    """Return a failing process result for skipped tests or missing branch-policy outputs."""
    monkeypatch.setenv("CI_JOB_RESULTS", json.dumps(result_map()))
    monkeypatch.setenv("CI_PACKAGE_REQUIRED", "false")
    monkeypatch.setenv("CI_RUNTIME_REQUIRED", "true")
    monkeypatch.setenv("CI_SOURCE_REQUIRED", "false")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setattr(policy, "read_event", pr_event)
    assert policy.main(["merge-ready"]) == 0
    failed = result_map()
    failed["tests"] = {"result": "skipped"}
    monkeypatch.setenv("CI_JOB_RESULTS", json.dumps(failed))
    assert policy.main(["merge-ready"]) == 1
    monkeypatch.delenv("CI_PACKAGE_REQUIRED")
    assert policy.main(["merge-ready"]) == 1


def test_branch_cli_writes_the_actual_package_requirement(policy: ModuleType,
                                                         tmp_path: pathlib.Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """Emit a GitHub output only after the promotion payload passes route validation."""
    event = tmp_path / "event.json"
    output = tmp_path / "output.txt"
    event.write_text(json.dumps(pr_event("preprod", "dev")), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("GITHUB_REF", "refs/pull/1/merge")
    assert policy.main(["branch"]) == 0
    assert output.read_text(encoding="utf-8") == (
        "runtime-required=true\npackage-required=true\nsource-required=false\n"
    )


@pytest.mark.parametrize(("base", "head", "expected"), [
    ("dev", "feature/work", (True, False, False)),
    ("dev", "codex_features2", (True, False, False)),
    ("preprod", "dev", (True, True, False)),
    ("release_candidate", "preprod", (False, False, True)),
    ("release_candidate", "release-fix/correction", (True, True, False)),
    ("prod", "release_candidate", (False, False, False)),
])
def test_pr_stages_select_full_or_proven_promotion(policy: ModuleType, base: str, head: str,
                                                   expected: tuple[bool, bool, bool]) -> None:
    """Only dev/preprod and changed candidate PRs run full CI; unchanged promotions require evidence."""
    assert policy.validation_requirements(
        "pull_request", pr_event(base, head), "refs/pull/1/merge", "owner/repo",
    ) == expected


@pytest.mark.parametrize("branch", ["dev", "preprod", "release_candidate", "prod"])
def test_manual_ci_always_requalifies_the_selected_branch(policy: ModuleType, branch: str) -> None:
    """Manual CI can establish fresh full evidence, including historical/expired candidate proof."""
    assert policy.validation_requirements(
        "workflow_dispatch", {}, f"refs/heads/{branch}", "owner/repo",
    ) == (True, branch != "dev", False)
    with pytest.raises(ValueError, match="not pushes"):
        policy.validation_requirements("push", {}, f"refs/heads/{branch}", "owner/repo")


@pytest.mark.parametrize("source_required", [False, True])
def test_light_ci_accepts_only_intentional_skips_and_required_proof(policy: ModuleType,
                                                                 source_required: bool) -> None:
    """Skipping runtime never waives source proof when that is the promotion's mandatory evidence."""
    results = result_map()
    for name in policy.CIPolicy.FULL_JOBS:
        results[name] = {"result": "skipped"}
    results["packages"] = {"result": "skipped"}
    results["source-qualification"] = {"result": "success" if source_required else "skipped"}
    policy.require_success(results, False, False, source_required)
    if source_required:
        results["source-qualification"] = {"result": "skipped"}
        with pytest.raises(ValueError, match="source-qualification"):
            policy.require_success(results, False, False, True)
    results["tests"] = {"result": "failure"}
    with pytest.raises(ValueError, match="tests"):
        policy.require_success(results, False, False, source_required)


@pytest.mark.parametrize(("flag", "value"), [
    ("RUNTIME", "false"), ("PACKAGE", "false"), ("SOURCE", "true"), ("RUNTIME", ""), ("SOURCE", ""),
])
def test_reported_flags_cannot_waive_event_requirements(policy: ModuleType,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       flag: str, value: str) -> None:
    """The final gate derives policy independently of branch-job output strings."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setattr(policy, "read_event", lambda: pr_event("preprod", "dev"))
    monkeypatch.setenv("CI_RUNTIME_REQUIRED", "true")
    monkeypatch.setenv("CI_PACKAGE_REQUIRED", "true")
    monkeypatch.setenv("CI_SOURCE_REQUIRED", "false")
    monkeypatch.setenv(f"CI_{flag}_REQUIRED", value)
    monkeypatch.setenv("CI_JOB_RESULTS", json.dumps(result_map()))
    with pytest.raises(ValueError, match="Missing/invalid"):
        policy.require_ci_results()


@pytest.mark.parametrize(("version", "supported", "gil", "valid"), [
    ((3, 14), 1, False, True), ((3, 15), 1, False, True),
    ((3, 13), 1, False, False), ((3, 14), 0, False, False),
    ((3, 14), None, False, False), ((3, 14), 1, True, False),
])
def test_runtime_guard_checks_actual_free_threading(runtime: ModuleType, version: tuple[int, int],
                                                   supported: object, gil: bool, valid: bool) -> None:
    """Checking the Python version alone must not admit a GIL-enabled runtime."""
    if valid:
        runtime.require_free_threading(version, supported, gil)
    else:
        with pytest.raises(RuntimeError, match="GIL disabled"):
            runtime.require_free_threading(version, supported, gil)


def test_test_driver_preserves_tiers_failure_code_and_runtime_checks(runtime: ModuleType,
                                                                  tmp_path: pathlib.Path,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """The shared driver must propagate pytest failure and verify this process on both sides."""
    calls: list[object] = []

    def fake_pytest(arguments: list[str]) -> int:
        """Record the invocation boundary without recursively running pytest."""
        calls.append(arguments)
        return 1

    def runtime_check(*arguments: object) -> None:
        """Record each before/after runtime check; its predicate has separate behavioral tests."""
        calls.append("runtime-check")

    monkeypatch.setattr(pytest, "main", fake_pytest)
    monkeypatch.setattr(runtime, "require_free_threading", runtime_check)
    report = tmp_path / "reports/runtime.xml"
    assert runtime.main(["--report", str(report)]) == 1
    assert calls == ["runtime-check", [
        "-q", "tests/unit", "tests/component", "tests/integration",
        "UX_and_AIX_experiences/pytest_examples", f"--junitxml={report}",
    ], "runtime-check"]


@pytest.mark.parametrize("exit_code", [0, 1, 2, 5])
def test_coverage_driver_preserves_runtime_contract_and_pytest_exit(runtime: ModuleType,
                                                                 tmp_path: pathlib.Path,
                                                                 monkeypatch: pytest.MonkeyPatch,
                                                                 exit_code: int) -> None:
    """Optional coverage adds one XML report without rerunning tests or masking pytest outcomes."""
    calls: list[object] = []

    def fake_pytest(arguments: list[str]) -> int:
        """Capture pytest's invocation boundary without starting a nested test session."""
        calls.append(arguments)
        return exit_code

    def runtime_check(*arguments: object) -> None:
        """Observe both runtime checks; the guard predicate is validated independently."""
        calls.append("runtime-check")

    monkeypatch.setattr(pytest, "main", fake_pytest)
    monkeypatch.setattr(runtime, "require_free_threading", runtime_check)
    junit = tmp_path / "junit/runtime.xml"
    coverage = tmp_path / "coverage reports/coverage.xml"
    assert runtime.main(["--report", str(junit), "--coverage-report", str(coverage)]) == exit_code
    assert calls == ["runtime-check", [
        "-q", "tests/unit", "tests/component", "tests/integration",
        "UX_and_AIX_experiences/pytest_examples", f"--junitxml={junit}",
        "--cov=melder", "--cov-branch", f"--cov-report=xml:{coverage}",
    ], "runtime-check"]
    assert junit.parent.is_dir() and coverage.parent.is_dir()


def test_a_plain_pytest_run_includes_the_lessons() -> None:
    """A lesson that breaks shows up without naming its folder (GitHub #505).

    `norecursedirs` still lists the lessons' parent folder, so pytest reaches the harness only because
    `testpaths` names it. Without that entry eight checks stayed red for weeks and nobody saw them.
    """
    root = pathlib.Path(__file__).resolve().parents[3]
    settings = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    paths = settings["tool"]["pytest"]["ini_options"]["testpaths"]
    assert paths == ["tests", "UX_and_AIX_experiences/pytest_examples"]
    assert all((root / path).is_dir() for path in paths)


@pytest.mark.parametrize("job", ["real-world-gauntlet", "persistent-runtime-gauntlet", "shallow-all-thread-scaling"])
@pytest.mark.parametrize("result", ["success", "skipped", "failure"])
def test_speed_tests_are_not_merge_evidence(policy: ModuleType, result: object, job: str) -> None:
    """The speed tests run in their own workflow and never gate a merge (owner, 2026-10-06).

    A speed job in merge-ready's dependency report would mean ci.yml runs it again: the CI run that later
    promotions reuse would then stay open until it finished and fail when it failed. Refuse it as unexpected
    evidence, whatever it reported.
    """
    results = result_map()
    results[job] = {"result": result}
    with pytest.raises(ValueError, match=f"unexpected=.*{job}"):
        policy.require_success(results, True)


@pytest.mark.parametrize(("base", "head", "package"), [
    ("dev", "codex_features2", False),
    ("preprod", "dev", True),
])
def test_merge_gate_passes_without_speed_results(policy: ModuleType, monkeypatch: pytest.MonkeyPatch,
                                                 base: str, head: str, package: bool) -> None:
    """Exercise the real CLI gate: a full run passes with no speed result and refuses one that carries one."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setattr(policy, "read_event", lambda: pr_event(base, head))
    monkeypatch.setenv("CI_RUNTIME_REQUIRED", "true")
    monkeypatch.setenv("CI_PACKAGE_REQUIRED", str(package).lower())
    monkeypatch.setenv("CI_SOURCE_REQUIRED", "false")
    results = result_map()
    results["source-qualification"] = {"result": "skipped"}
    monkeypatch.setenv("CI_JOB_RESULTS", json.dumps(results))
    assert policy.main(["merge-ready"]) == 0
    results["shallow-all-thread-scaling"] = {"result": "success"}
    monkeypatch.setenv("CI_JOB_RESULTS", json.dumps(results))
    assert policy.main(["merge-ready"]) == 1


@pytest.mark.parametrize(("base", "head", "expected"), [
    ("preprod", "dev", True),
    ("dev", "feature/work", False),
    ("dev", "preprod", False),
    ("release_candidate", "preprod", False),
    ("release_candidate", "release-fix/correction", False),
    ("prod", "release_candidate", False),
])
def test_speed_tests_start_only_for_the_dev_to_preprod_pull_request(policy: ModuleType, base: str, head: str,
                                                                    expected: bool) -> None:
    """The speed workflow's route comes from the same validated pull request event as CI's flags."""
    assert policy.speed_required(
        "pull_request", pr_event(base, head), "refs/pull/1/merge", "owner/repo",
    ) is expected


@pytest.mark.parametrize(("event_name", "event", "ref"), [
    ("pull_request", pr_event("preprod", "feature/example"), "refs/pull/1/merge"),
    ("pull_request", pr_event("preprod", "dev", "fork/repo"), "refs/pull/1/merge"),
    ("workflow_dispatch", {}, "refs/heads/preprod"),
    ("push", {}, "refs/heads/preprod"),
])
def test_speed_route_refuses_forged_routes_and_other_events(policy: ModuleType, event_name: str,
                                                            event: dict[str, object], ref: str) -> None:
    """A skipped or forked promotion never starts the speed tests, and only a pull request starts them."""
    with pytest.raises(ValueError):
        policy.speed_required(event_name, event, ref, "owner/repo")


@pytest.mark.parametrize(("base", "head", "expected"), [
    ("preprod", "dev", "true"),
    ("dev", "feature/work", "false"),
])
def test_speed_route_cli_writes_one_output_and_refuses_an_invalid_route(policy: ModuleType,
                                                                        tmp_path: pathlib.Path,
                                                                        monkeypatch: pytest.MonkeyPatch,
                                                                        base: str, head: str,
                                                                        expected: str) -> None:
    """The speed workflow's route job writes its answer only after the event passes route validation."""
    event = tmp_path / "event.json"
    output = tmp_path / "output.txt"
    event.write_text(json.dumps(pr_event(base, head)), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("GITHUB_REF", "refs/pull/1/merge")
    assert policy.main(["speed-route"]) == 0
    assert output.read_text(encoding="utf-8") == f"speed-required={expected}\n"
    output.unlink()
    event.write_text(json.dumps(pr_event("preprod", "feature/example")), encoding="utf-8")
    assert policy.main(["speed-route"]) == 1
    assert not output.exists()
