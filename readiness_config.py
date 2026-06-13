"""Load and validate the readiness scoring configuration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "thresholds": {"ready": 80, "needs_improvement": 50},
    "ignored_directories": [
        ".git", ".idea", ".vscode", ".venv", "venv", "env",
        "__pycache__", "node_modules", "dist", "build",
    ],
    "maximum_file_size_mb": 10,
    "maximum_readme_characters_for_llm": 1800,
    "required_file_checks": {
        "README.md": {
            "weight": 15,
            "severity": "fail",
            "recommendation": "Add a non-empty README.md that explains the project.",
        },
        "LICENSE": {
            "weight": 7,
            "severity": "fail",
            "recommendation": "Add an open-source license such as MIT.",
        },
        ".gitignore": {
            "weight": 5,
            "severity": "warning",
            "recommendation": "Add a .gitignore for generated files and local environments.",
        },
        "requirements.txt": {
            "weight": 5,
            "severity": "warning",
            "recommendation": "Add requirements.txt when external Python packages are used.",
        },
        "CONTRIBUTING.md": {
            "weight": 4,
            "severity": "warning",
            "recommendation": "Add basic contribution instructions.",
        },
    },
    "python_source_check": {"weight": 4, "severity": "fail"},
    "readme_checks": {
        "Project title": {
            "weight": 5,
            "patterns": [r"(?m)^#\s+\S+"],
            "recommendation": "Add a clear level-one title at the top of README.md.",
        },
        "Purpose or description": {
            "weight": 8,
            "patterns": [
                r"(?i)\bpurpose\b",
                r"(?i)\bdescription\b",
                r"(?i)\boverview\b",
                r"(?i)\bwhy this project\b",
            ],
            "recommendation": "Explain what the project does and why it exists.",
        },
        "Features": {
            "weight": 5,
            "patterns": [r"(?im)^#{1,6}\s+.*features?", r"(?i)\bcapabilities\b"],
            "recommendation": "Add a short section describing the main features.",
        },
        "Installation": {
            "weight": 5,
            "patterns": [
                r"(?im)^#{1,6}\s+.*installation",
                r"(?im)^#{1,6}\s+.*setup",
                r"(?i)\bpip install\b",
            ],
            "recommendation": "Add installation or setup instructions.",
        },
        "Usage": {
            "weight": 5,
            "patterns": [
                r"(?im)^#{1,6}\s+.*usage",
                r"(?im)^#{1,6}\s+.*how to run",
                r"(?i)\bpython\s+[\w.-]+\.py\b",
            ],
            "recommendation": "Add commands showing how another user can run the project.",
        },
        "Requirements or dependencies": {
            "weight": 3,
            "patterns": [
                r"(?im)^#{1,6}\s+.*requirements?",
                r"(?im)^#{1,6}\s+.*dependencies",
                r"(?i)\btools and libraries\b",
                r"(?i)\brequirements\.txt\b",
            ],
            "recommendation": "Document the required Python version and dependencies.",
        },
        "License information": {
            "weight": 4,
            "patterns": [
                r"(?im)^#{1,6}\s+.*license",
                r"(?i)\bMIT License\b",
                r"(?i)\blicensed under\b",
            ],
            "recommendation": "Mention the repository license in README.md.",
        },
    },
    "hygiene_checks": {
        "No exposed environment files": {"weight": 6, "severity": "fail"},
        "No committed cache artifacts": {"weight": 4, "severity": "warning"},
        "No committed virtual environment": {"weight": 4, "severity": "warning"},
        "No unusually large files": {"weight": 3, "severity": "warning"},
        "Tests are present": {"weight": 4, "severity": "warning"},
        "Continuous integration is configured": {"weight": 2, "severity": "warning"},
        "Issue or pull-request templates are present": {"weight": 2, "severity": "warning"},
    },
}


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def calculate_total_weight(config: dict[str, Any]) -> int:
    required = sum(int(item["weight"]) for item in config["required_file_checks"].values())
    python_source = int(config["python_source_check"]["weight"])
    readme = sum(int(item["weight"]) for item in config["readme_checks"].values())
    hygiene = sum(int(item["weight"]) for item in config["hygiene_checks"].values())
    return required + python_source + readme + hygiene


def load_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        config = DEFAULT_CONFIG
    else:
        user_config = json.loads(path.read_text(encoding="utf-8"))
        config = deep_merge(DEFAULT_CONFIG, user_config)

    total = calculate_total_weight(config)
    if total != 100:
        raise ValueError(f"Configured weights total {total}, but must total 100.")
    return config
