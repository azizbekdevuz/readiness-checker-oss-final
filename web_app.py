#!/usr/bin/env python3
from __future__ import annotations

import re
import uuid
from pathlib import Path

from flask import Flask, abort, render_template, request, send_from_directory, url_for

from project_info import PROJECT_AUTHOR_LINE, STUDENT_ID, STUDENT_NAME
from readiness_config import load_config
from repository_readiness_checker import (
    CloneError,
    GitNotInstalledError,
    InvalidGitUrlError,
    RepositoryInputError,
    request_ollama_feedback,
    run_analysis,
)

"""Local web dashboard for the repository readiness checker.

OSS Final Project — Azizbek (Student ID 22013143)
"""

APP_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = APP_ROOT / "readiness_config.json"
WEB_OUTPUT_DIR = APP_ROOT / "web_outputs"
DEFAULT_MODEL = "qwen2.5:3b"
RUN_ID_PATTERN = re.compile(r"^[a-f0-9]{12}$")
SAFE_FILENAME_PATTERN = re.compile(r"^[\w.-]+_result(?:_chart)?\.(?:txt|json|html|png)$")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024


@app.context_processor
def inject_student_info():
    return {
        "student_id": STUDENT_ID,
        "student_name": STUDENT_NAME,
        "project_author_line": PROJECT_AUTHOR_LINE,
    }


def load_project_config():
    return load_config(CONFIG_PATH if CONFIG_PATH.exists() else None)


def friendly_error(exc: Exception) -> str:
    if isinstance(exc, GitNotInstalledError):
        return str(exc)
    if isinstance(exc, InvalidGitUrlError):
        return str(exc)
    if isinstance(exc, CloneError):
        return str(exc)
    if isinstance(exc, RepositoryInputError):
        return str(exc)
    if isinstance(exc, ValueError):
        return str(exc)
    return "Analysis failed. Check the input and try again."


def feedback_summary(feedback: dict | None) -> list[str]:
    if feedback is None:
        return ["Ollama feedback was skipped."]
    if not feedback.get("available"):
        return [feedback.get("message", "Ollama feedback unavailable.")]
    if feedback.get("status") != "structured":
        return [feedback.get("message", "Ollama returned an unexpected response.")]
    data = feedback["feedback"]
    lines = [
        f"Documentation clarity: {data['documentation_clarity']}",
        "Main weaknesses:",
    ]
    lines.extend(f"- {item}" for item in data["main_weaknesses"][:3] or ["None identified."])
    lines.append("Suggested improvements:")
    lines.extend(
        f"- {item}" for item in data["suggested_improvements"][:3] or ["None suggested."]
    )
    lines.append(f"Readiness opinion: {data['readiness_opinion']}")
    return lines


@app.route("/", methods=["GET", "POST"])
def index():
    form_defaults = {
        "repository_input": "",
        "use_ollama": False,
        "model": DEFAULT_MODEL,
    }

    if request.method == "GET":
        return render_template("index.html", **form_defaults)

    repository_input = request.form.get("repository_input", "").strip()
    use_ollama = request.form.get("use_ollama") == "on"
    model = request.form.get("model", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    form_defaults.update(
        {
            "repository_input": repository_input,
            "use_ollama": use_ollama,
            "model": model,
        }
    )

    if not repository_input:
        return render_template(
            "index.html",
            error="Enter a local repository path or a public Git repository URL.",
            **form_defaults,
        )

    run_id = uuid.uuid4().hex[:12]
    output_dir = WEB_OUTPUT_DIR / run_id

    try:
        analysis = run_analysis(
            repository_input,
            load_project_config(),
            use_ollama=False,
            model=model,
            output_dir=output_dir,
        )
        result = analysis["result"]
        feedback = (
            request_ollama_feedback(result, model, 120) if use_ollama else None
        )
        report_files = analysis["report_files"] or {}
        downloads = {
            label: url_for("serve_output", run_id=run_id, filename=path.name)
            for label, path in {
                "TXT": report_files.get("txt"),
                "JSON": report_files.get("json"),
                "HTML": report_files.get("html"),
                "PNG": report_files.get("png"),
            }.items()
            if path is not None
        }
        return render_template(
            "index.html",
            result=result,
            feedback=feedback,
            feedback_lines=feedback_summary(feedback),
            downloads=downloads,
            run_id=run_id,
            **form_defaults,
        )
    except Exception as exc:
        return render_template(
            "index.html",
            error=friendly_error(exc),
            **form_defaults,
        )


@app.route("/outputs/<run_id>/<filename>")
def serve_output(run_id: str, filename: str):
    if not RUN_ID_PATTERN.fullmatch(run_id):
        abort(404)
    if not SAFE_FILENAME_PATTERN.fullmatch(filename):
        abort(404)
    directory = WEB_OUTPUT_DIR / run_id
    if not directory.is_dir():
        abort(404)
    return send_from_directory(directory, filename, as_attachment=False)


if __name__ == "__main__":
    WEB_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    app.run(host="127.0.0.1", port=5000, debug=False)
