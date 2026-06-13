"""TXT, JSON, HTML, and PNG report output."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ollama_feedback import feedback_lines
from project_info import PROJECT_AUTHOR_LINE


def format_text_report(result: dict[str, Any], feedback: dict[str, Any] | None) -> str:
    input_label = "Git URL" if result.get("input_type") == "git_url" else "Repository"
    lines = [
        "AI-Assisted Open-Source Repository Readiness Checker",
        PROJECT_AUTHOR_LINE,
        f"{input_label}: {result['repository']}",
        f"Generated: {result['generated_at']}",
        f"Baseline score: {result['score']}/100",
        f"Category: {result['category']}",
        (
            f"Status totals: {result['counts']['passed']} passed, "
            f"{result['counts']['warnings']} warnings, "
            f"{result['counts']['failed']} failed"
        ),
        "",
        result["baseline_interpretation"],
        "",
        "Checklist:",
    ]

    current_group = None
    for check in result["checks"]:
        if check["group"] != current_group:
            current_group = check["group"]
            lines.extend(["", f"{current_group}:"])
        lines.append(
            f"[{check['status']}] {check['name']} "
            f"({check['points']}/{check['max_points']} pts)"
        )
        lines.append(f"  Evidence: {check['evidence']}")
        if check["recommendation"]:
            lines.append(f"  Recommendation: {check['recommendation']}")

    if result["recommendations"]:
        recommendation_lines = [f"- {item}" for item in result["recommendations"]]
    else:
        recommendation_lines = ["- All configured baseline checks passed."]

    lines.extend(["", "Rule-based recommendations:", *recommendation_lines])

    if feedback is not None:
        lines.extend(["", "Optional Ollama documentation feedback:", *feedback_lines(feedback)])

    return "\n".join(lines)


def save_html(result: dict[str, Any], feedback: dict[str, Any] | None, path: Path) -> None:
    rows = "".join(
        "<tr>"
        f"<td>{html.escape(check['status'])}</td>"
        f"<td>{html.escape(check['group'])}</td>"
        f"<td>{html.escape(check['name'])}</td>"
        f"<td>{check['points']}/{check['max_points']}</td>"
        f"<td>{html.escape(check['evidence'])}</td>"
        f"<td>{html.escape(check['recommendation'] or 'No action required.')}</td>"
        "</tr>"
        for check in result["checks"]
    )

    if feedback:
        ollama_html = "<br>".join(html.escape(line) for line in feedback_lines(feedback))
    else:
        ollama_html = "Ollama analysis skipped."

    path.write_text(
        f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Repository Readiness Report</title>
  <style>
    body {{ font-family: Arial; margin: 40px; background: #f5f7fa; color: #1f2937; }}
    main {{ max-width: 1200px; margin: auto; }}
    .meta {{ color: #5b6675; margin-bottom: 18px; }}
    .cards {{ display: flex; gap: 16px; flex-wrap: wrap; }}
    .card {{ background: white; padding: 18px; border: 1px solid #dbe2ea; border-radius: 10px; }}
    table {{ width: 100%; border-collapse: collapse; background: white; margin-top: 20px; }}
    th, td {{ border: 1px solid #dbe2ea; padding: 9px; text-align: left; vertical-align: top; }}
    th {{ background: #eef2f7; }}
  </style>
</head>
<body>
  <main>
    <h1>Repository Readiness Report</h1>
    <p class="meta">{html.escape(PROJECT_AUTHOR_LINE)}</p>
    <div class="cards">
      <div class="card"><b>Score</b><h2>{result['score']}/100</h2></div>
      <div class="card"><b>Category</b><h2>{html.escape(result['category'])}</h2></div>
      <div class="card"><b>Passed / Warnings / Failed</b>
        <h2>{result['counts']['passed']} / {result['counts']['warnings']} / {result['counts']['failed']}</h2>
      </div>
    </div>
    <p>{html.escape(result['baseline_interpretation'])}</p>
    <table>
      <tr>
        <th>Status</th><th>Group</th><th>Check</th><th>Points</th>
        <th>Evidence</th><th>Recommendation</th>
      </tr>
      {rows}
    </table>
    <div class="card">
      <h2>Optional Ollama feedback</h2>
      <p>{ollama_html}</p>
    </div>
  </main>
</body>
</html>""",
        encoding="utf-8",
    )


def save_chart(result: dict[str, Any], path: Path) -> None:
    labels = ["Passed", "Warnings", "Failed"]
    values = [
        result["counts"]["passed"],
        result["counts"]["warnings"],
        result["counts"]["failed"],
    ]

    figure, axis = plt.subplots(figsize=(8, 4.8))
    bars = axis.bar(labels, values)
    axis.set_ylabel("Number of checks")
    axis.set_title(
        f"{result['repository_name']}: {result['score']}/100 — {result['category']}"
    )

    for bar, value in zip(bars, values):
        axis.text(bar.get_x() + bar.get_width() / 2, value + 0.1, str(value), ha="center")

    figure.tight_layout()
    figure.savefig(path, dpi=180)
    plt.close(figure)


def safe_output_prefix(name: str) -> str:
    cleaned = re.sub(r"[^\w.-]+", "_", name.strip())
    return cleaned or "repository"


def save_reports(
    result: dict[str, Any],
    feedback: dict[str, Any] | None,
    output_dir: Path,
    prefix: str | None = None,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    file_prefix = safe_output_prefix(prefix or result["repository_name"])

    txt_path = output_dir / f"{file_prefix}_result.txt"
    json_path = output_dir / f"{file_prefix}_result.json"
    html_path = output_dir / f"{file_prefix}_result.html"
    png_path = output_dir / f"{file_prefix}_result_chart.png"

    txt_path.write_text(format_text_report(result, feedback), encoding="utf-8")
    json_path.write_text(
        json.dumps({**result, "ollama_feedback": feedback}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    save_html(result, feedback, html_path)
    save_chart(result, png_path)

    return {"txt": txt_path, "json": json_path, "html": html_path, "png": png_path}
