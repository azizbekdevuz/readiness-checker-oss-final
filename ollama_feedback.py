"""Optional local Ollama documentation feedback."""

from __future__ import annotations

import json
import re
import textwrap
from typing import Any

import requests


def build_ollama_prompt(result: dict[str, Any]) -> str:
    findings = [
        {
            "check": check["name"],
            "status": check["status"],
            "evidence": check["evidence"],
        }
        for check in result["checks"]
    ]

    return textwrap.dedent(
        f"""
        Review the supplied repository documentation evidence.

        Strict rules:
        - Use only the supplied findings and README excerpt.
        - Do not claim that you scanned the repository.
        - Do not invent missing files, features, risks, or requirements.
        - A PASS result means that baseline requirement was satisfied.
        - Do not describe a passed check as missing or failed.
        - Regex match text only proves that a section was detected.
        - Do not use regex patterns themselves as evidence of poor quality.
        - Do not modify or recalculate the deterministic score.
        - Suggest improvements only when supported by the supplied content.
        - Keep every string short.
        - Return one valid JSON object only.
        - Do not use Markdown fences.
        - Arrays must contain strings only, never objects.

        Baseline score: {result["score"]}/{result["maximum_score"]}
        Category: {result["category"]}

        Deterministic findings:
        {json.dumps(findings, ensure_ascii=False)}

        README excerpt:
        {result["readme_excerpt"]}

        Return exactly this structure:
        {{
          "documentation_clarity": "one short sentence",
          "main_weaknesses": [
            "short weakness supported by evidence"
          ],
          "suggested_improvements": [
            "short practical improvement"
          ],
          "readiness_opinion": "one short sentence"
        }}

        If no clear weakness is supported, return an empty main_weaknesses list.
        If no improvement is necessary, return an empty suggested_improvements list.
        """
    ).strip()


def extract_json_object(text: str) -> dict[str, Any] | None:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        return None

    try:
        data = json.loads(cleaned[start : end + 1])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def validate_ollama_feedback(data: dict[str, Any]) -> bool:
    required_keys = {
        "documentation_clarity",
        "main_weaknesses",
        "suggested_improvements",
        "readiness_opinion",
    }
    if set(data.keys()) != required_keys:
        return False
    if not isinstance(data["documentation_clarity"], str):
        return False
    if not isinstance(data["readiness_opinion"], str):
        return False
    if not isinstance(data["main_weaknesses"], list):
        return False
    if not isinstance(data["suggested_improvements"], list):
        return False
    if not all(isinstance(item, str) for item in data["main_weaknesses"]):
        return False
    if not all(isinstance(item, str) for item in data["suggested_improvements"]):
        return False
    return True


def _ollama_unavailable(status: str, message: str) -> dict[str, Any]:
    return {
        "available": False,
        "status": status,
        "message": (
            "Ollama feedback unavailable. "
            "Rule-based analysis completed successfully. "
            f"{message}"
        ),
    }


def request_ollama_feedback(
    result: dict[str, Any],
    model: str,
    timeout: int,
) -> dict[str, Any]:
    payload = {
        "model": model.strip(),
        "prompt": build_ollama_prompt(result),
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1, "num_predict": 500},
    }

    try:
        response = requests.post(
            "http://127.0.0.1:11434/api/generate",
            json=payload,
            timeout=(5, timeout),
        )

        if response.status_code != 200:
            details = response.text.strip() or "No error details returned."
            return _ollama_unavailable("api_error", f"HTTP {response.status_code}: {details}")

        api_data = response.json()
        raw_feedback = str(api_data.get("response", "")).strip()
        if not raw_feedback:
            return _ollama_unavailable("empty_response", "The model returned an empty response.")

        structured_feedback = extract_json_object(raw_feedback)
        if structured_feedback is not None and validate_ollama_feedback(structured_feedback):
            return {
                "available": True,
                "status": "structured",
                "model": model.strip(),
                "feedback": structured_feedback,
            }

        return {
            "available": True,
            "status": "invalid_structure",
            "model": model.strip(),
            "message": (
                "Ollama responded, but the JSON structure did not match "
                "the required schema."
            ),
            "raw_feedback": raw_feedback,
        }

    except requests.Timeout:
        return _ollama_unavailable(
            "timeout",
            f"The local model did not finish within {timeout} seconds.",
        )
    except requests.RequestException as exc:
        return _ollama_unavailable("connection_error", str(exc))
    except (ValueError, json.JSONDecodeError) as exc:
        return _ollama_unavailable("invalid_response", f"Invalid Ollama response: {exc}")


def feedback_lines(feedback: dict[str, Any]) -> list[str]:
    if not feedback.get("available"):
        return [feedback.get("message", "Ollama feedback unavailable.")]

    if feedback.get("status") == "unstructured":
        return [feedback.get("message", ""), feedback.get("raw_feedback", "")]

    data = feedback["feedback"]
    weaknesses = [f"- {item}" for item in data["main_weaknesses"][:3]] or ["- None identified."]
    improvements = [f"- {item}" for item in data["suggested_improvements"][:3]] or ["- None suggested."]

    return [
        f"Documentation clarity: {data['documentation_clarity']}",
        "",
        "Main weaknesses:",
        *weaknesses,
        "",
        "Suggested improvements:",
        *improvements,
        "",
        f"Readiness opinion: {data['readiness_opinion']}",
    ]
