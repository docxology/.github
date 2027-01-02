# Changelog

All notable changes to this project are documented here.

## [Unreleased]

### Changed

- Separated the Python and manuscript concurrency groups so one check cannot cancel the other or a caller using the documented group.
- Simplified the public manifest to seven fields. Community defaults are unchanged.
- Cancelled superseded pull-request runs in this repository's CI and cached pip downloads keyed on `pyproject.toml`.
- Pinned `actions/checkout` and `actions/setup-python` in this repository's CI to reviewed commit SHAs.

### Added

- Added a public repository identifier and an empty Sidecar lock for this repository. Shared community defaults are unchanged.
- Added opt-in reusable Python CI and manuscript-check workflows, read-only hosted-check visibility monitor workflow/script, usage guide and regression tests.
- Added `.github/dependabot.yml` for weekly grouped GitHub Actions pin updates, regression tests for workflow hardening, and a repository hardening checklist in the reusable-workflows guide.

### Verification

- `git diff --cached --check` passed.
- `python -m pytest -q` passed all 15 tests, including the check for distinct concurrency groups.
- `actionlint .github/workflows/*.yml` passed for all four workflows.
- `lychee --offline README.md CONTRIBUTING.md SECURITY.md 'docs/**/*.md'` passed the local link check.

## [2026.12.29] (planned)

### Changed

- Adopt calendar versions for development and preserve earlier release identifiers.

### Verification

- `python -m pytest -q` passed all four repository tests.

## [0.1.0] - 2026-12-25

### Added
- Standardized docxology public-repository documentation, release metadata, tests/CI records and verification.
