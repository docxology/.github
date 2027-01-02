"""Regression checks for reusable workflows and the read-only visibility monitor."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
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


def test_reusable_checks_do_not_cancel_the_caller_or_each_other():
    # Both calls see the caller's workflow name. GitHub ignores group case.
    caller = "${{ github.workflow }}-${{ github.ref }}"
    groups = {caller.casefold()}
    prefixes = {
        "reusable-python-ci.yml": "docxology-python-ci-",
        "reusable-manuscript-check.yml": "docxology-manuscript-check-",
    }
    for name, prefix in prefixes.items():
        policy = load_workflow(name)["concurrency"]
        assert policy["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
        group = policy["group"]
        assert group == prefix + caller
        assert group.casefold() not in groups, name
        groups.add(group.casefold())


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


def test_manuscript_sync_precedes_validation_in_caller_directory():
    data = load_workflow("reusable-manuscript-check.yml")
    job = data["jobs"]["validate"]
    assert job["defaults"]["run"]["working-directory"] == "${{ inputs.working-directory }}"
    steps = job["steps"]
    sync, = [step for step in steps if step.get("run") == "${{ inputs.sync-command }}"]
    assert sync["if"] == "${{ inputs.sync-command != '' }}"
    assert not sync.get("continue-on-error")
    assert steps[steps.index(sync) - 1]["uses"].startswith("astral-sh/setup-uv@")
    assert steps[steps.index(sync) + 1]["run"] == "${{ inputs.validate-command }}"


def test_default_manuscript_commands_install_declared_dependency(tmp_path):
    inputs = workflow_call(load_workflow("reusable-manuscript-check.yml"))["inputs"]
    assert inputs["sync-command"]["default"] == "uv sync --locked"
    assert inputs["validate-command"]["default"] == "uv run --no-sync python scripts/check_manuscript.py"
    project = tmp_path / "caller"
    (project / "scripts").mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "caller"\nversion = "1.0"\nrequires-python = ">=3.11"\n'
        'dependencies = ["PyYAML>=6,<7"]\n',
        encoding="utf-8",
    )
    (project / "scripts/check_manuscript.py").write_text(
        'import yaml\nassert yaml.safe_load("paper: ready")["paper"] == "ready"\n',
        encoding="utf-8",
    )
    env = dict(os.environ, UV_PYTHON=sys.executable, UV_PYTHON_DOWNLOADS="never")
    for key in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "PYTHONPATH", "UV_NO_SYNC"):
        env.pop(key, None)
    subprocess.run(["uv", "lock"], cwd=project, env=env, check=True, timeout=90)
    assert not (project / ".venv").exists()
    lock = (project / "uv.lock").read_bytes()
    for name in ("sync-command", "validate-command"):
        command = inputs[name]["default"].split()
        subprocess.run(command, cwd=project, env=env, check=True, timeout=90)
    assert (project / "uv.lock").read_bytes() == lock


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


def test_own_ci_workflow_applies_hardening_defaults():
    data = load_workflow("ci.yml")
    triggers = data.get("on", data.get(True))
    assert triggers["push"]["branches"] == ["main"]
    assert "pull_request" in triggers
    assert data["permissions"] == {"contents": "read"}
    assert "pull_request" in data["concurrency"]["cancel-in-progress"]
    job = data["jobs"]["validate"]
    assert isinstance(job["timeout-minutes"], int)
    assert 0 < job["timeout-minutes"] <= 30
    steps = job["steps"]
    checkout = next(step for step in steps if step.get("uses", "").startswith("actions/checkout@"))
    setup_python = next(step for step in steps if step.get("uses", "").startswith("actions/setup-python@"))
    assert checkout["with"]["fetch-depth"] == 1
    assert checkout["with"]["persist-credentials"] is False
    assert setup_python["with"]["cache"] == "pip"
    assert "pyproject.toml" in setup_python["with"]["cache-dependency-path"]
    for reference in uses_values(data):
        assert PINNED_USES.match(reference), reference


def test_all_published_workflows_pin_third_party_actions():
    workflows = sorted(WORKFLOWS.glob("*.yml"))
    assert workflows
    for path in workflows:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for reference in uses_values(data):
            if reference.startswith("./"):
                continue
            assert PINNED_USES.match(reference), f"{path.name}: {reference}"


def test_dependabot_tracks_github_actions_pins():
    data = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    assert data["version"] == 2
    updates = data["updates"]
    assert isinstance(updates, list) and updates
    action_update = next(item for item in updates if item.get("package-ecosystem") == "github-actions")
    assert action_update["directory"] == "/"
    assert action_update["schedule"]["interval"] == "weekly"
    assert "*" in action_update["groups"]["actions"]["patterns"]


def test_reusable_workflows_are_documented():
    guide = (ROOT / "docs" / "reusable-workflows.md").read_text(encoding="utf-8")
    for name in (
        "reusable-python-ci.yml",
        "reusable-manuscript-check.yml",
        "visibility-monitor.yml",
        "dependabot.yml",
        "concurrency",
        "timeout-minutes",
        "cache: pip",
    ):
        assert name in guide
    assert "REPLACE_WITH_FULL_COMMIT_SHA" in guide
    index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    assert "reusable-workflows.md" in index
