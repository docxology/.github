# Runtime upgrades and profiling

Use the repository's contributor guide for installation and the manuscript guide for rendering. A contributor pin selects the working environment. A package declaration defines the versions users can install. A renderer pin identifies the Template environment used to build the document. Record and verify each where it applies.

## Select a supported runtime

- Prefer CPython 3.15 for Python contributor tools and profiling once the project's lock and tests pass. Keep a qualified 3.14 lane where a publication toolchain or supported dependency needs it. Preserve existing Python support until a deliberate compatibility change is qualified.
- For Node projects, prefer the current LTS series once the package manager, locked install, tests, and production build pass. Use the same runtime pin in local development and hosted jobs that build the same application. Follow the repository's own runtime for Bun, Go, Rust, Julia, or other languages.
- Coordinate shared dependency upgrades across projects with compatible resolver constraints. Record the exact runtime patch and lockfile revision for each tested project. Update the pin, workflow, lockfile, and contributor guide together wherever they express the same runtime choice.

Check the installed interpreter and package manager before running the repository's normal locked install. Run its native tests, build or render, and compare representative output values or rendered sections with the previous revision. Include the supported platforms each changed workflow runs on. Record the specific dependency or platform that constrains an older lane. Use the manuscript's [pinned Template guide](manuscript/README.md#render-and-validate) when checking this repository's reader. [Node release schedule](https://nodejs.org/en/about/previous-releases) · [Pinned renderer Python version](https://github.com/docxology/template/blob/a3b72e74b11c6f6a9ab7e734715bdc92e58ca962/.python-version)

## Profile a reproducible workload

Use a local fixture that exercises a documented entry point. Save the command, interpreter version, dependencies, and fixture revision with the profile. For a fixture script in a CPython 3.15 environment, run `python -m profiling.sampling run --mode cpu -r 200hz -d 2 --pstats -o workload.pstats profile_fixture.py`. Choose a duration that covers the relevant work. Use wall-clock sampling when latency includes waiting on I/O.

Inspect the successful samples and the reported sampling errors. Compare repeated unprofiled baseline and candidate timings using the same workload and runtime. Check that outputs or test assertions match before describing a speedup. Describe the measured workload and environment with any performance claim. [CPython sampling profiler](https://docs.python.org/3.15/library/profiling.sampling.html) · [Example benchmark and parity evidence](https://github.com/docxology/QuadMath/pull/30)
