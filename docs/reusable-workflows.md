# Reusable CI and manuscript workflows

This repository publishes opt-in reusable workflows for public `docxology`
projects. They are intentionally conservative: permissions default to
`contents: read`, pull-request runs cancel superseded runs, every job has a
timeout, and the heavy manuscript render remains opt-in.

## Run both checks from one workflow

Give callers names that are unique even when case is ignored. A caller can run both
checks on the same pull request and cancel its superseded runs with this
top-level setting.

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```

[GitHub passes the caller's workflow name to reusable workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations).
The Python and manuscript checks prefix the group above with `docxology-python-ci-`
and `docxology-manuscript-check-` respectively. Reserve both prefixes across all workflow
and job concurrency groups in the repository, including caller names. GitHub
compares groups regardless of case. Each check can then cancel an older run of
the same check without cancelling its sibling or the caller.

Call each reusable workflow once per caller and ref. Use `python-versions`
for a Python matrix. For independent calls to the same check, use separately
named caller workflows.

## `reusable-python-ci.yml`

Use one fast Python lane by default, or pass a JSON array to widen the matrix on
a schedule or manual dispatch. Callers should pin the reusable workflow to a
reviewed full commit SHA and keep their existing required checks until the new
path is green.

```yaml
name: Reusable Python CI caller

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  python:
    uses: docxology/.github/.github/workflows/reusable-python-ci.yml@REPLACE_WITH_FULL_COMMIT_SHA
    with:
      python-versions: '["3.12"]'
      test-command: uv run --no-sync pytest -q
```

Supported inputs: `python-versions` (JSON array, default `["3.15"]`),
`sync-command` (default `uv sync --locked --extra dev`), `test-command`
(default `uv run --no-sync pytest -q`), `working-directory` (default `.`), and
`timeout-minutes` (default `20`). The workflow enables the uv cache keyed on
`**/uv.lock`, uploads bounded failure logs only when a job fails, and does not
request write permissions.

## `reusable-manuscript-check.yml`

The manuscript workflow runs `uv sync --locked` in the caller’s
`working-directory` before `uv run --no-sync python scripts/check_manuscript.py`.
Commit `pyproject.toml` and a current `uv.lock` there. A missing or stale lock
stops the job before validation. The uv cache speeds up downloads. Each fresh
runner still needs its own environment.

Set `sync-command` to `uv sync --locked --extra docs` if the validator uses a
`docs` extra. For a project without a uv lock, set `sync-command: ""` and
supply a self-contained `validate-command`. Both commands run in the same
directory. Use trusted commands defined in the caller’s workflow.

PDF, LaTeX, or browser rendering runs only when the caller explicitly sets
`render: true` and supplies `render-command`. Gate that request by path,
label, schedule, or manual dispatch.

```yaml
name: Reusable manuscript caller

on:
  pull_request:
    paths:
      - "docs/manuscript/**"
      - "scripts/**"
      - "pyproject.toml"
      - "uv.lock"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  manuscript:
    uses: docxology/.github/.github/workflows/reusable-manuscript-check.yml@REPLACE_WITH_FULL_COMMIT_SHA
    with:
      render: false
```

The other defaults are `working-directory: "."`, `python-version: "3.15"`,
`render: false`, an empty `render-command`, and `timeout-minutes: 20`.

Run `python -m pytest tests/test_reusable_workflows.py` with pytest, PyYAML
and uv installed to exercise the defaults. The fresh caller test uses a
temporary project and needs PyYAML from the uv cache or package index.

## Hosted-check visibility monitor

`.github/workflows/visibility-monitor.yml` runs weekly and on
`workflow_dispatch` with read-only permissions. It calls
`scripts/check_hosted_visibility.py` to report Actions-disabled repositories,
enabled repositories without custom workflows or recorded runs, manually
disabled workflows, and latest non-success runs in the job summary. The script
performs only GET requests and exits without blocking merges; an unavailable
observation is listed in the report rather than treated as green.

## Repository hardening checklist

This repository's own CI follows the same low-cost, read-only baseline. For a
repository adopting it:

- Limit `push` triggers to the default branch when `pull_request` is also
  present, and add the pull-request-cancelling `concurrency` group shown above.
- Set `permissions: contents: read` at workflow level, grant extra scopes only
  to the job that needs them, and give every job a `timeout-minutes` value.
- Enable dependency caching (`enable-cache: true` with `setup-uv`, or
  `cache: pip` with `cache-dependency-path` for `actions/setup-python`).
- Keep one fast pull-request Python lane; widen the version matrix and
  platform-specific runners on `schedule` or `workflow_dispatch`.
- Gate heavy manuscript, PDF, LaTeX, or browser jobs behind `render: true` plus
  a path filter, label, schedule, or manual dispatch.
- Pin every third-party action to a full commit SHA with a trailing release
  comment. This repository's `.github/dependabot.yml` refreshes its own
  `github-actions` pins weekly in a single grouped pull request.
- Keep existing required checks until a replacement workflow has passed on the
  repository; pair a path-filtered required check with an always-run fallback
  job so required statuses cannot stay pending.

Rolling these items out across the other public repositories remains
per-repository follow-up work; this repository's CI does not enforce them on
other repositories.

## Adoption guidance

- Keep a repository's current workflow working until the reusable caller passes.
- Do not make a reusable workflow a required status until the repository has
  used it successfully.
- Do not enable heavy render inputs on every pull request.
- Pin third-party actions inside reusable workflows to reviewed commit SHAs and
  update them through reviewed changes.
