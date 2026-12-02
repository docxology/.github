# Shared GitHub Community Defaults for docxology Repositories

Read the [abstract](00_abstract.md), [purpose](01_purpose.md), [source review](02_design.md), [contributor workflow](03_workflow.md), and [limitations](04_limitations.md). The numbered files set the reading order. [`config.yaml`](config.yaml) controls metadata and formats. [`references.bib`](references.bib) records the audit snapshot and GitHub documentation used in the text.

## Render and validate

Use a clean, committed checkout of this repository and an unused location for
[Template](https://github.com/docxology/template/tree/a3b72e74b11c6f6a9ab7e734715bdc92e58ca962).
Install Python 3.14, uv, Pandoc with matching pandoc-crossref, XeLaTeX, and the
document dependencies from the [Template setup guide](https://github.com/docxology/template/blob/a3b72e74b11c6f6a9ab7e734715bdc92e58ca962/docs/RUN_GUIDE.md).
Set `COMMUNITY_DEFAULTS_CHECKOUT` to the absolute path of the source checkout.
Run these commands from the directory that will hold the Template checkout.

```sh
set -eu
git clone https://github.com/docxology/template.git docxology-template
cd docxology-template
git switch --detach a3b72e74b11c6f6a9ab7e734715bdc92e58ca962
uv sync --locked --no-dev --python 3.14
mkdir -p projects/working
git -C "$COMMUNITY_DEFAULTS_CHECKOUT" worktree add --detach \
  "$PWD/projects/working/community-defaults" HEAD
export TEMPLATE_SKIP_LINK_SYNC=1
uv run --no-sync python scripts/pipeline/stage_03_render.py --project working/community-defaults
uv run --no-sync python scripts/pipeline/stage_04_validate.py --project working/community-defaults
```

Open the PDF at `projects/working/community-defaults/output/pdf/community-defaults_combined.pdf`
and the HTML at `projects/working/community-defaults/output/web/index.html`.
Check the abstract, design review, contributor workflow, limitations, and
citations. The validation and provenance reports are under
`projects/working/community-defaults/output/reports/`.
