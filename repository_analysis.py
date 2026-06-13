"""Deterministic repository readiness checks."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any


def read_text(path: Path, max_chars: int | None = None) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    if max_chars:
        return text[:max_chars]
    return text


def file_nonempty(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def rel(path: Path, repo: Path) -> str:
    try:
        return path.relative_to(repo).as_posix()
    except ValueError:
        return path.as_posix()


def collect_files(repo: Path, ignored: set[str]) -> list[Path]:
    files = []
    for path in repo.rglob("*"):
        parts = path.relative_to(repo).parts
        if any(part in ignored for part in parts):
            continue
        if path.is_file():
            files.append(path)
    return sorted(files)


def add_check(
    checks: list[dict[str, Any]],
    group: str,
    name: str,
    passed: bool,
    weight: int,
    severity: str,
    evidence: str,
    recommendation: str,
) -> None:
    checks.append(
        {
            "group": group,
            "name": name,
            "status": "PASS" if passed else severity.upper(),
            "passed": passed,
            "points": weight if passed else 0,
            "max_points": weight,
            "severity": severity,
            "evidence": evidence,
            "recommendation": "" if passed else recommendation,
        }
    )


def category_for_score(score: int, config: dict[str, Any]) -> str:
    ready = int(config["thresholds"]["ready"])
    needs_improvement = int(config["thresholds"]["needs_improvement"])
    if score >= ready:
        return "Ready"
    if score >= needs_improvement:
        return "Needs Improvement"
    return "Not Ready"


def _check_required_files(
    repo: Path,
    files: list[Path],
    config: dict[str, Any],
    checks: list[dict[str, Any]],
) -> None:
    for filename, details in config["required_file_checks"].items():
        path = repo / filename
        passed = file_nonempty(path)
        if passed:
            evidence = f"{filename} exists and contains content."
        elif path.exists():
            evidence = f"{filename} exists but is empty."
        else:
            evidence = f"{filename} was not found in the repository root."

        add_check(
            checks,
            "Required files",
            f"{filename} exists and is not empty",
            passed,
            int(details["weight"]),
            details["severity"],
            evidence,
            details["recommendation"],
        )

    python_files = [path for path in files if path.suffix.lower() == ".py"]
    source_check = config["python_source_check"]
    add_check(
        checks,
        "Required files",
        "Python source files exist",
        bool(python_files),
        int(source_check["weight"]),
        source_check["severity"],
        (
            f"Detected {len(python_files)} Python source file(s)."
            if python_files
            else "No Python source files were detected."
        ),
        "Add at least one Python source file.",
    )


def _check_readme_sections(
    readme: str,
    config: dict[str, Any],
    checks: list[dict[str, Any]],
) -> None:
    critical_sections = {"Project title", "Purpose or description"}

    for name, details in config["readme_checks"].items():
        matched = None
        for pattern in details["patterns"]:
            if re.search(pattern, readme):
                matched = pattern
                break

        severity = "fail" if name in critical_sections else "warning"
        evidence = (
            f"Matched README pattern: {matched}"
            if matched
            else "No matching heading or keyword was found in README.md."
        )
        add_check(
            checks,
            "README",
            name,
            matched is not None,
            int(details["weight"]),
            severity,
            evidence,
            details["recommendation"],
        )


def _check_repository_hygiene(
    repo: Path,
    files: list[Path],
    config: dict[str, Any],
    checks: list[dict[str, Any]],
) -> None:
    env_files = [
        rel(path, repo)
        for path in files
        if (
            path.name.lower() == ".env"
            or path.name.lower().startswith(".env.")
        )
        and path.name.lower() not in {".env.example", ".env.sample", ".env.template"}
    ]

    cache_files = sorted(
        {
            rel(path, repo)
            for path in repo.rglob("*")
            if path.name == "__pycache__"
            or (path.is_file() and path.suffix.lower() in {".pyc", ".pyo"})
        }
    )

    venv_dirs = sorted(
        {
            rel(path, repo)
            for path in repo.rglob("*")
            if path.is_dir() and path.name.lower() in {".venv", "venv", "env", ".envdir"}
        }
    )

    max_mb = float(config["maximum_file_size_mb"])
    large_files = []
    for path in files:
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > max_mb * 1024 * 1024:
            large_files.append(f"{rel(path, repo)} ({size / 1024 / 1024:.1f} MB)")

    tests_present = (repo / "tests").is_dir() or any(
        path.name.startswith("test_") and path.suffix == ".py" for path in files
    )

    workflows = repo / ".github" / "workflows"
    ci_present = workflows.is_dir() and any(
        path.is_file() and path.suffix.lower() in {".yml", ".yaml"}
        for path in workflows.iterdir()
    )

    github_dir = repo / ".github"
    templates_present = any(
        path.exists()
        for path in [
            github_dir / "ISSUE_TEMPLATE",
            github_dir / "PULL_REQUEST_TEMPLATE.md",
            github_dir / "pull_request_template.md",
        ]
    )

    hygiene_results = [
        (
            "No exposed environment files",
            not env_files,
            (
                "No committed .env files were detected."
                if not env_files
                else "Detected: " + ", ".join(env_files)
            ),
            "Remove committed environment files, ignore them, and provide .env.example.",
        ),
        (
            "No committed cache artifacts",
            not cache_files,
            (
                "No Python cache artifacts were detected."
                if not cache_files
                else "Detected: " + ", ".join(cache_files[:8])
            ),
            "Remove cache artifacts and ensure they are ignored.",
        ),
        (
            "No committed virtual environment",
            not venv_dirs,
            (
                "No local virtual environment was detected."
                if not venv_dirs
                else "Detected: " + ", ".join(venv_dirs)
            ),
            "Remove virtual-environment folders and ignore them.",
        ),
        (
            "No unusually large files",
            not large_files,
            (
                f"No files larger than {max_mb:g} MB were detected."
                if not large_files
                else "Detected: " + ", ".join(large_files[:8])
            ),
            "Remove unnecessary large files or use a large-file solution.",
        ),
        (
            "Tests are present",
            tests_present,
            (
                "A tests directory or test file was found."
                if tests_present
                else "No tests directory or test_*.py file was found."
            ),
            "Add a small automated test suite.",
        ),
        (
            "Continuous integration is configured",
            ci_present,
            (
                "A GitHub Actions workflow was found."
                if ci_present
                else "No .github/workflows YAML file was found."
            ),
            "Add a lightweight GitHub Actions workflow.",
        ),
        (
            "Issue or pull-request templates are present",
            templates_present,
            (
                "A GitHub issue or pull-request template was found."
                if templates_present
                else "No GitHub issue or pull-request template was found."
            ),
            "Add a simple issue or pull-request template.",
        ),
    ]

    hygiene_config = config["hygiene_checks"]
    for name, passed, evidence, recommendation in hygiene_results:
        details = hygiene_config[name]
        add_check(
            checks,
            "Repository hygiene",
            name,
            passed,
            int(details["weight"]),
            details["severity"],
            evidence,
            recommendation,
        )


def analyze_repository(repo: Path, config: dict[str, Any]) -> dict[str, Any]:
    repo = repo.expanduser().resolve()
    if not repo.is_dir():
        raise ValueError(
            f"Repository path does not exist or is not a directory: {repo}"
        )

    ignored = set(config["ignored_directories"])
    files = collect_files(repo, ignored)
    python_files = [path for path in files if path.suffix.lower() == ".py"]
    checks: list[dict[str, Any]] = []

    _check_required_files(repo, files, config, checks)

    readme = read_text(repo / "README.md")
    _check_readme_sections(readme, config, checks)
    _check_repository_hygiene(repo, files, config, checks)

    score = sum(check["points"] for check in checks)
    counts = {
        "passed": sum(check["status"] == "PASS" for check in checks),
        "warnings": sum(check["status"] == "WARNING" for check in checks),
        "failed": sum(check["status"] == "FAIL" for check in checks),
    }

    return {
        "repository": str(repo),
        "repository_name": repo.name,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "score": score,
        "maximum_score": 100,
        "category": category_for_score(score, config),
        "baseline_interpretation": (
            "The score measures configured baseline readiness. "
            "A score of 100 means every configured check passed; "
            "it does not mean the repository is perfect."
        ),
        "counts": counts,
        "summary": {
            "file_count": len(files),
            "python_file_count": len(python_files),
            "readme_character_count": len(readme),
        },
        "checks": checks,
        "recommendations": [check["recommendation"] for check in checks if check["recommendation"]],
        "readme_excerpt": readme[: int(config["maximum_readme_characters_for_llm"])],
    }
