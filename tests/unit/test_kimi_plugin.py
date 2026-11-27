import json
import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
LEGACY_RUNTIME_PATTERNS = (
    "/Users/strigov",
    "vassal-litigator-cc",
    "CLAUDE_PLUGIN_ROOT",
    "Task(",
    "arbitrum-docx",
    "subagent-dispatch.md",
    "validate_opus_output.py",
)


def test_native_manifest_declares_existing_plugin_components():
    manifest = json.loads((ROOT / "kimi.plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "vassal-litigator"
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"])
    assert not (ROOT / ".claude-plugin" / "plugin.json").exists()

    for field in ("skills", "agents", "commands"):
        component = ROOT / manifest[field]
        assert component.is_dir(), field

    assert len(list((ROOT / "commands").glob("*.md"))) == 15
    assert len(list((ROOT / "skills").glob("*/SKILL.md"))) == 14
    assert {path.stem for path in (ROOT / "agents").glob("*.md")} == {
        "legal-analyst",
        "document-classifier",
        "vision-ocr",
    }


def test_commands_and_agents_use_kimi_contracts():
    for command in (ROOT / "commands").glob("*.md"):
        text = command.read_text(encoding="utf-8")
        if command.stem != "init-case":
            assert f"vassal-litigator:{command.stem}" in text
        assert "vassal-litigator-cc" not in text

    for agent in (ROOT / "agents").glob("*.md"):
        text = agent.read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(text.split("---", 2)[1])
        assert frontmatter["name"] == agent.stem
        assert frontmatter["description"]
        assert "model" not in frontmatter
        assert frontmatter["subagents"] == []


def test_skills_have_no_legacy_runtime_or_broken_script_paths():
    script_reference = re.compile(r"\$\{KIMI_SKILL_DIR\}/\.\./\.\./scripts/([A-Za-z0-9_]+\.py)")
    for skill in (ROOT / "skills").glob("*/SKILL.md"):
        text = skill.read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(text.split("---", 2)[1])
        assert frontmatter["name"] == skill.parent.name
        assert frontmatter["description"]
        for pattern in LEGACY_RUNTIME_PATTERNS:
            assert pattern not in text, f"{skill}: {pattern}"
        assert "check_dependencies.py" in text
        for script_name in script_reference.findall(text):
            assert (ROOT / "scripts" / script_name).is_file(), f"{skill}: {script_name}"
