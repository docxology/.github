# Changelog

All notable changes to this project are documented here.

## [Unreleased]

### Changed

- Simplified the public manifest to seven fields. Community defaults are unchanged.

### Added

- Added a public repository identifier and an empty Sidecar lock for this repository. Shared community defaults are unchanged.
- Added opt-in reusable Python CI and manuscript-check workflows, read-only hosted-check visibility monitor workflow/script, usage guide and regression tests.

### Verification

- `git diff --cached --check` passed.
- `python -m pytest -q` passed all four tests.
- `lychee --offline README.md CONTRIBUTING.md SECURITY.md 'docs/**/*.md'` passed the local link check.

## [2026.12.29] (planned)

### Changed

- Adopt calendar versions for development and preserve earlier release identifiers.

### Verification

- `python -m pytest -q` passed all four repository tests.

## [0.1.0] - 2026-12-25

### Added
- Standardized docxology public-repository documentation, release metadata, tests/CI records and verification.
