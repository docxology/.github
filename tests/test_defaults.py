"""Regression checks for shared community-health defaults and manuscript metadata."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_community_health_files_exist():
    for name in ("README.md", "LICENSE", "CITATION.cff", "CONTRIBUTING.md", "SECURITY.md", "PULL_REQUEST_TEMPLATE.md", "docs/community-defaults.md"):
        assert (ROOT / name).is_file() and (ROOT / name).stat().st_size > 0, name


def test_issue_forms_are_valid_yaml():
    forms = sorted((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*.yml"))
    assert forms, "expected issue form templates"
    for path in forms:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict)


def test_manuscript_config_is_valid():
    config = yaml.safe_load((ROOT / "docs" / "manuscript" / "config.yaml").read_text(encoding="utf-8"))
    assert isinstance(config, dict)
    assert config.get("paper", {}).get("title")


def test_documentation_links_exist():
    assert (ROOT / "docs" / "README.md").is_file()
    assert (ROOT / "docs" / "documentation-index.md").is_file()
    assert (ROOT / "docs" / "verification.md").is_file()
