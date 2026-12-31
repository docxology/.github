"""Regression checks for reusable workflows and the read-only visibility monitor."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
PINNED_USES = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def load_workflow(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def workflow_call(data: dict) -> dict:
    return data.get("on", data.get(True))["workflow_call"]


def uses_values(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "uses" and isinstance(item, str):
                found.append(item)
            else:
                found.extend(uses_values(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(uses_values(item))
    return found


def load_visibility_script():
    path = ROOT / "scripts" / "check_hosted_visibility.py"
    spec = importlib.util.spec_from_file_location("check_hosted_visibility", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_reusable_python_ci_contract():
    data = load_workflow("reusable-python-ci.yml")
    inputs = workflow_call(data)["inputs"]
    assert inputs["python-versions"]["default"] == '["3.15"]'
    assert inputs["timeout-minutes"]["default"] == 20
    assert data["permissions"] == {"contents": "read"}
    assert "pull_request" in data["concurrency"]["cancel-in-progress"]
    job = data["jobs"]["python"]
    assert job["timeout-minutes"] == "${{ inputs.timeout-minutes }}"
    assert job["strategy"]["matrix"]["python-version"] == "${{ fromJSON(inputs.python-versions) }}"
    serialized = json.dumps(data)
    assert "enable-cache" in serialized and "**/uv.lock" in serialized
    assert "if: failure()" in yaml.safe_dump(data["jobs"]["python"]["steps"][-1])
    assert "persist-credentials" in serialized and "false" in serialized
    for reference in uses_values(data):
        assert PINNED_USES.match(reference), reference


def test_reusable_manuscript_check_is_opt_in_for_rendering():
    data = load_workflow("reusable-manuscript-check.yml")
    inputs = workflow_call(data)["inputs"]
    assert inputs["render"]["type"] == "boolean"
    assert inputs["render"]["default"] is False
    assert inputs["render-command"]["default"] == ""
    steps = data["jobs"]["validate"]["steps"]
    render_steps = [step for step in steps if step.get("name") == "Render manuscript outputs"]
    assert len(render_steps) == 1
    assert "inputs.render" in render_steps[0]["if"]
    assert data["permissions"] == {"contents": "read"}
    for reference in uses_values(data):
        assert PINNED_USES.match(reference), reference


def test_visibility_monitor_workflow_is_read_only_and_non_blocking():
    data = load_workflow("visibility-monitor.yml")
    triggers = data.get("on", data.get(True))
    assert "schedule" in triggers and "workflow_dispatch" in triggers
    assert data["permissions"] == {"actions": "read", "contents": "read"}
    steps = data["jobs"]["monitor"]["steps"]
    assert any("check_hosted_visibility.py" in step.get("run", "") for step in steps)
    assert any("actions: read" in f"{k}: {v}" for k, v in data["permissions"].items())
    for reference in uses_values(data):
        assert PINNED_USES.match(reference), reference


def test_visibility_monitor_summarizes_findings_without_network():
    module = load_visibility_script()
    records = [
        {
            "repository": "docxology/b",
            "actions_enabled": False,
            "workflows": [{"path": ".github/workflows/ci.yml", "state": "disabled_manually"}],
            "runs": [],
            "error": None,
        },
        {
            "repository": "docxology/a",
            "actions_enabled": True,
            "workflows": [
                {"path": ".github/workflows/ci.yml", "state": "active"},
                {"path": "dynamic/dependabot/dependabot-updates", "state": "active"},
            ],
            "runs": [
                {
                    "name": "CI",
                    "path": ".github/workflows/ci.yml",
                    "status": "completed",
                    "conclusion": "failure",
                    "html_url": "https://example.invalid/run",
                    "event": "push",
                }
            ],
            "error": None,
        },
        {
            "repository": "docxology/c",
            "actions_enabled": True,
            "workflows": [
                {"path": ".github/workflows/test.yml", "state": "disabled_manually"},
                {"path": "dynamic/copilot-swe-agent/copilot", "state": "active"},
            ],
            "runs": [],
            "error": None,
        },
        {"repository": "docxology/d", "actions_enabled": True, "workflows": [], "runs": [], "error": None},
        {"repository": "docxology/e", "actions_enabled": None, "workflows": [], "runs": [], "error": "HTTPError"},
    ]
    report = module.summarize_repositories(records)
    assert report["repositories"] == 5
    assert report["actions_disabled"] == ["docxology/b"]
    assert report["enabled_no_custom_workflows"] == ["docxology/d"]
    assert report["enabled_zero_runs"] == ["docxology/c", "docxology/d"]
    assert report["disabled_workflows"] == [
        ("docxology/b", ".github/workflows/ci.yml"),
        ("docxology/c", ".github/workflows/test.yml"),
    ]
    assert report["latest_non_success"][0]["repository"] == "docxology/a"
    assert report["unavailable"] == ["docxology/e"]
    markdown = module.render_markdown(report)
    assert "Hosted check visibility monitor" in markdown
    assert "docxology/a" in markdown and "failure" in markdown
    assert "docxology/e" in markdown


def test_reusable_workflows_are_documented():
    guide = (ROOT / "docs" / "reusable-workflows.md").read_text(encoding="utf-8")
    for name in ("reusable-python-ci.yml", "reusable-manuscript-check.yml", "visibility-monitor.yml"):
        assert name in guide
    assert "REPLACE_WITH_FULL_COMMIT_SHA" in guide
    index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    assert "reusable-workflows.md" in index
