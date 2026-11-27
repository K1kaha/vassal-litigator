#!/usr/bin/env python3
"""Check local Python and optional system dependencies without changing the host."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_MODULES = {
    "yaml": "PyYAML",
    "openpyxl": "openpyxl",
    "docx": "python-docx",
    "fitz": "pymupdf",
    "PIL": "Pillow",
}
OPTIONAL_COMMANDS = {
    "tesseract": "OCR изображений и сканов",
    "ocrmypdf": "OCR PDF без текстового слоя",
    "7z": "архивы 7z",
    "unrar": "архивы RAR",
    "libreoffice": "повторный OCR DOCX/XLSX с --force",
}
PROBE = """
import importlib.util, json, sys
modules = {name: importlib.util.find_spec(name) is not None for name in sys.argv[1:]}
print(json.dumps({"version": list(sys.version_info[:3]), "modules": modules}))
"""


def _probe_python(candidate: Path) -> dict | None:
    try:
        result = subprocess.run(
            [str(candidate), "-c", PROBE, *REQUIRED_MODULES],
            text=True,
            capture_output=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    payload["path"] = str(candidate)
    payload["missing"] = [
        package for module, package in REQUIRED_MODULES.items() if not payload["modules"].get(module)
    ]
    payload["supported"] = tuple(payload["version"]) >= (3, 10)
    return payload


def _system_dependencies() -> dict[str, dict[str, str | bool]]:
    return {
        command: {
            "available": shutil.which(command) is not None,
            "path": shutil.which(command) or "",
            "purpose": purpose,
        }
        for command, purpose in OPTIONAL_COMMANDS.items()
    }


def collect() -> dict:
    local_python = PLUGIN_ROOT / ".venv" / "bin" / "python"
    candidates = [local_python, Path(sys.executable)]
    probes = []
    seen = set()
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        probe = _probe_python(candidate)
        if probe:
            probes.append(probe)
    usable = next(
        (probe for probe in probes if probe["supported"] and not probe["missing"]),
        None,
    )
    return {
        "ready": usable is not None,
        "python": usable["path"] if usable else "",
        "plugin_root": str(PLUGIN_ROOT),
        "setup_command": f"bash {PLUGIN_ROOT / 'scripts' / 'setup.sh'}",
        "python_candidates": probes,
        "required_packages": sorted(REQUIRED_MODULES.values()),
        "system_dependencies": _system_dependencies(),
    }


def _print_human(report: dict) -> None:
    print(f"Python environment: {'OK' if report['ready'] else 'NOT READY'}")
    if report["ready"]:
        print(f"Python: {report['python']}")
    else:
        print(f"Run after user approval: {report['setup_command']}")
        for probe in report["python_candidates"]:
            missing = ", ".join(probe["missing"]) or "none"
            print(f"- {probe['path']}: version {'.'.join(map(str, probe['version']))}, missing: {missing}")
    print("Optional system dependencies:")
    for command, details in report["system_dependencies"].items():
        status = "OK" if details["available"] else "missing"
        print(f"- {command}: {status} ({details['purpose']})")
    if sys.platform == "darwin":
        print("macOS packages, if needed: brew install tesseract tesseract-lang ocrmypdf sevenzip rar")
    elif sys.platform.startswith("linux"):
        print("Ubuntu/Debian packages, if needed: sudo apt-get install tesseract-ocr tesseract-ocr-rus ocrmypdf p7zip-full unrar")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("human", "json"), default="human")
    parser.add_argument("--strict", action="store_true", help="Return 1 when Python dependencies are unavailable")
    args = parser.parse_args()
    report = collect()
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_human(report)
    return 1 if args.strict and not report["ready"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
