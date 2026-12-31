#!/usr/bin/env python3
"""Build a read-only, non-blocking GitHub Actions visibility report.

The script only performs GET requests. It reports repository Actions settings,
custom workflow states, zero-run enabled repositories, and latest non-success
runs so silent no-check states do not look green.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_VERSION = "2022-11-28"
DEFAULT_OWNER = "docxology"
DEFAULT_API_URL = "https://api.github.com"
MAX_PAGES = 20


def _request_json(url: str, token: str, timeout: float = 20.0) -> Any:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "docxology-visibility-monitor",
            "X-GitHub-Api-Version": API_VERSION,
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed HTTPS API
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 404:
            raise LookupError(f"not found: {url}") from error
        raise


def paginate(
    api_url: str,
    path: str,
    token: str,
    *,
    params: dict[str, str] | None = None,
    key: str | None = None,
    fetcher: Callable[[str, str, float], Any] | None = None,
) -> list[Any]:
    """Collect bounded pages for one REST list endpoint."""
    fetch = fetcher or _request_json
    query = {"per_page": "100", **(params or {})}
    rows: list[Any] = []
    for page in range(1, MAX_PAGES + 1):
        query["page"] = str(page)
        payload = fetch(f"{api_url}{path}?{urlencode(query)}", token, 20.0)
        items = payload.get(key, []) if isinstance(payload, dict) and key else payload
        if not isinstance(items, list):
            break
        rows.extend(items)
        if len(items) < 100:
            break
    return rows


def custom_workflows(workflows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep repository-owned workflow files and exclude dynamic provider workflows."""
    result = []
    for workflow in workflows:
        path = str(workflow.get("path", ""))
        if path.startswith("dynamic/"):
            continue
        result.append(workflow)
    return result


def summarize_repositories(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Build deterministic findings from collected repository observations."""
    rows = sorted(records, key=lambda row: str(row.get("repository", "")))
    disabled: list[str] = []
    no_workflows: list[str] = []
    zero_runs: list[str] = []
    disabled_workflows: list[tuple[str, str]] = []
    latest_non_success: list[dict[str, Any]] = []
    for row in rows:
        repository = str(row.get("repository", ""))
        enabled = row.get("actions_enabled")
        if row.get("error"):
            continue
        workflows = custom_workflows(row.get("workflows") or [])
        if enabled is False:
            disabled.append(repository)
        if enabled is not False and not workflows:
            no_workflows.append(repository)
        runs = row.get("runs") or []
        if enabled is not False and not runs:
            zero_runs.append(repository)
        for workflow in workflows:
            if workflow.get("state") == "disabled_manually":
                disabled_workflows.append((repository, str(workflow.get("path", ""))))
        if runs:
            latest = runs[0]
            conclusion = latest.get("conclusion")
            if conclusion not in (None, "", "success", "neutral", "cancelled"):
                latest_non_success.append(
                    {
                        "repository": repository,
                        "workflow": latest.get("name") or latest.get("path") or "",
                        "conclusion": conclusion,
                        "status": latest.get("status"),
                        "url": latest.get("html_url"),
                        "event": latest.get("event"),
                    }
                )
    return {
        "repositories": len(rows),
        "actions_disabled": disabled,
        "enabled_no_custom_workflows": no_workflows,
        "enabled_zero_runs": zero_runs,
        "disabled_workflows": disabled_workflows,
        "latest_non_success": latest_non_success,
        "unavailable": [row["repository"] for row in rows if row.get("error")],
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Render the report as a concise GitHub step summary."""
    lines = [
        "## Hosted check visibility monitor",
        "",
        f"Observed **{report['repositories']}** public repositories (read-only; non-blocking).",
        "",
        f"- Actions disabled: **{len(report['actions_disabled'])}**",
        f"- Enabled with no custom workflows: **{len(report['enabled_no_custom_workflows'])}**",
        f"- Enabled with zero recorded runs: **{len(report['enabled_zero_runs'])}**",
        f"- Manually disabled custom workflows: **{len(report['disabled_workflows'])}**",
        f"- Latest workflow run non-success: **{len(report['latest_non_success'])}**",
        f"- Unavailable observations: **{len(report['unavailable'])}**",
        "",
    ]
    sections = (
        ("Actions disabled", report["actions_disabled"], "repository"),
        ("Enabled with no custom workflows", report["enabled_no_custom_workflows"], "repository"),
        ("Enabled with zero recorded runs", report["enabled_zero_runs"], "repository"),
    )
    for title, values, _ in sections:
        lines.append(f"### {title}")
        lines.append("")
        if values:
            lines.extend(f"- `{value}`" for value in values)
        else:
            lines.append("- None")
        lines.append("")
    lines.append("### Latest non-success runs")
    lines.append("")
    if report["latest_non_success"]:
        lines.append("| Repository | Workflow | Conclusion | Event |")
        lines.append("| --- | --- | --- | --- |")
        for item in report["latest_non_success"]:
            lines.append(
                "| `{}` | [{}]({}) | `{}` | `{}` |".format(
                    item["repository"],
                    item["workflow"].replace("|", "\\|"),
                    item["url"] or "",
                    item["conclusion"],
                    item.get("event") or "",
                )
            )
    else:
        lines.append("- None")
    lines.append("")
    lines.append("### Manually disabled workflows")
    lines.append("")
    if report["disabled_workflows"]:
        lines.extend(f"- `{repo}` — `{path}`" for repo, path in report["disabled_workflows"])
    else:
        lines.append("- None")
    if report["unavailable"]:
        lines.extend(("", "### Unavailable observations", ""))
        lines.extend(f"- `{repo}`" for repo in report["unavailable"])
    lines.append("")
    return "\n".join(lines)


def _list_repositories(api_url: str, owner: str, token: str) -> list[dict[str, Any]]:
    try:
        return paginate(api_url, f"/orgs/{owner}/repos", token, params={"type": "public"})
    except LookupError:
        return paginate(api_url, f"/users/{owner}/repos", token, params={"type": "public"})


def collect(owner: str, token: str, api_url: str = DEFAULT_API_URL, limit: int | None = None) -> list[dict[str, Any]]:
    """Collect bounded observations for public repositories owned by ``owner``."""
    repositories = _list_repositories(api_url, owner, token)
    if limit is not None:
        repositories = repositories[:limit]
    records: list[dict[str, Any]] = []
    for repository in repositories:
        full_name = str(repository.get("full_name", ""))
        row: dict[str, Any] = {"repository": full_name, "actions_enabled": None, "workflows": [], "runs": [], "error": None}
        try:
            permission = _request_json(f"{api_url}/repos/{full_name}/actions/permissions", token)
            row["actions_enabled"] = bool(permission.get("enabled")) if isinstance(permission, dict) else None
            workflow_payload = _request_json(
                f"{api_url}/repos/{full_name}/actions/workflows?{urlencode({'per_page': 100})}", token
            )
            row["workflows"] = custom_workflows(workflow_payload.get("workflows", []) if isinstance(workflow_payload, dict) else [])
            run_payload = _request_json(
                f"{api_url}/repos/{full_name}/actions/runs?{urlencode({'per_page': 1})}", token
            )
            row["runs"] = run_payload.get("workflow_runs", []) if isinstance(run_payload, dict) else []
        except (HTTPError, URLError, TimeoutError, LookupError, ValueError) as error:
            row["error"] = f"{type(error).__name__}: {error}"
        records.append(row)
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default=os.environ.get("GITHUB_REPOSITORY_OWNER") or DEFAULT_OWNER)
    parser.add_argument("--api-url", default=os.environ.get("GITHUB_API_URL") or DEFAULT_API_URL)
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--summary-path", type=Path, default=None)
    args = parser.parse_args(argv)
    if not args.token:
        print("GITHUB_TOKEN is required for the read-only visibility monitor", file=sys.stderr)
        return 2
    records = collect(args.owner, args.token, api_url=args.api_url, limit=args.limit)
    markdown = render_markdown(summarize_repositories(records))
    if args.summary_path:
        with args.summary_path.open("a", encoding="utf-8") as stream:
            stream.write(markdown)
    else:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
