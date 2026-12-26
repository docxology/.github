# Getting started

Organization-wide community health defaults, issue and pull-request templates, and shared maintenance guidance for docxology repositories.

## Install and run local checks

```bash
This repository contains Markdown templates and GitHub configuration; no build step is required.
```

## Verification

```bash
python -m pip install pytest pyyaml
python -m pytest -q
```

Inspect [../verification.md](../verification.md) for what each check proves and
[../repository-standard.md](../repository-standard.md) for the repository
contract. See [../README.md](../README.md) for the documentation front door.
