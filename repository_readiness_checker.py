#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ollama_feedback import request_ollama_feedback
from project_info import PROJECT_AUTHOR_LINE, STUDENT_ID, STUDENT_NAME
from readiness_config import DEFAULT_CONFIG, calculate_total_weight, load_config
from report_outputs import format_text_report, save_reports
from repository_analysis import analyze_repository, category_for_score
from repository_input import (
    CloneError,
    GitNotInstalledError,
    InvalidGitUrlError,
    RepositoryInputError,
    ResolvedRepository,
    apply_input_metadata,
    clone_public_repository,
    is_git_url,
    repository_name_from_git_url,
    resolve_repository_input,
)

"""AI-Assisted Open-Source Repository Readiness Checker.

OSS Final Project
Student ID: 22013143
Student Name: Azizbek

Command-line entry point. The analysis logic lives in the smaller modules
imported below so each file stays focused and readable.
"""

# Re-exported so existing tests can keep importing from this module.
__all__ = [
    "DEFAULT_CONFIG",
    "PROJECT_AUTHOR_LINE",
    "STUDENT_ID",
    "STUDENT_NAME",
    "CloneError",
    "GitNotInstalledError",
    "InvalidGitUrlError",
    "RepositoryInputError",
    "ResolvedRepository",
    "analyze_repository",
    "apply_input_metadata",
    "calculate_total_weight",
    "category_for_score",
    "clone_public_repository",
    "format_text_report",
    "is_git_url",
    "load_config",
    "repository_name_from_git_url",
    "request_ollama_feedback",
    "resolve_repository_input",
    "run_analysis",
    "save_reports",
]


def run_analysis(
    repository_input: str,
    config: dict[str, Any],
    *,
    use_ollama: bool = True,
    model: str = "qwen2.5:3b",
    ollama_timeout: int = 120,
    clone_timeout: int = 60,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    with resolve_repository_input(repository_input, clone_timeout=clone_timeout) as resolved:
        result = apply_input_metadata(analyze_repository(resolved.path, config), resolved)

        if use_ollama:
            feedback = request_ollama_feedback(result, model, ollama_timeout)
        else:
            feedback = None

        report_files = None
        if output_dir is not None:
            report_files = save_reports(result, feedback, output_dir)

        return {
            "result": result,
            "feedback": feedback,
            "report_files": report_files,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze a Python repository's open-source readiness. "
            "Accepts a local directory path or a public Git repository URL."
        )
    )
    parser.add_argument(
        "repository_input",
        help="Local repository folder or public http(s) Git URL",
    )
    parser.add_argument("--config", type=Path, default=Path("readiness_config.json"))
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--skip-ollama", action="store_true")
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Ollama request timeout in seconds",
    )
    parser.add_argument(
        "--clone-timeout",
        type=int,
        default=60,
        help="Git clone timeout in seconds",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("generated_outputs"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config_path = args.config if args.config.exists() else None
    config = load_config(config_path)

    try:
        analysis = run_analysis(
            args.repository_input,
            config,
            use_ollama=not args.skip_ollama,
            model=args.model,
            ollama_timeout=args.timeout,
            clone_timeout=args.clone_timeout,
            output_dir=args.output_dir,
        )
    except RepositoryInputError as exc:
        raise SystemExit(str(exc)) from exc

    result = analysis["result"]
    feedback = analysis["feedback"]
    print(format_text_report(result, feedback))

    files = analysis["report_files"] or {}
    if files:
        print(
            "\nSaved outputs:\n"
            f"- {files['txt']}\n"
            f"- {files['json']}\n"
            f"- {files['html']}\n"
            f"- {files['png']}"
        )


if __name__ == "__main__":
    main()
