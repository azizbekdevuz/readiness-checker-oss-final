"""Resolve a local folder path or public Git URL to a readable repository path."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse


class RepositoryInputError(ValueError):
    """Raised when repository input cannot be resolved."""


class GitNotInstalledError(RepositoryInputError):
    pass


class InvalidGitUrlError(RepositoryInputError):
    pass


class CloneError(RepositoryInputError):
    pass


_GIT_URL_PATTERN = re.compile(r"^https?://[^\s/]+/.+", re.IGNORECASE)


def is_git_url(value: str) -> bool:
    candidate = value.strip()
    if not _GIT_URL_PATTERN.match(candidate):
        return False

    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        return False
    if not parsed.netloc or not parsed.path or parsed.path == "/":
        return False
    return True


def repository_name_from_git_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    if cleaned.lower().endswith(".git"):
        cleaned = cleaned[:-4]
    name = cleaned.rsplit("/", 1)[-1]
    return name or "repository"


def _interpret_clone_failure(stderr: str, stdout: str) -> str:
    combined = f"{stderr}\n{stdout}".lower()

    private_phrases = (
        "authentication failed",
        "could not read username",
        "permission denied",
        "access rights",
        "403",
        "401",
        "terminal prompts disabled",
    )
    if any(phrase in combined for phrase in private_phrases):
        return "This appears to be a private repository. Only public repositories are supported."

    missing_phrases = (
        "repository not found",
        "not found",
        "does not exist",
        "404",
    )
    if any(phrase in combined for phrase in missing_phrases):
        return "Repository not found. Check the URL and try again."

    network_phrases = (
        "could not resolve host",
        "unable to access",
        "connection timed out",
        "failed to connect",
        "network is unreachable",
        "name or service not known",
    )
    if any(phrase in combined for phrase in network_phrases):
        detail = (stderr or stdout).strip()
        return f"Network error while cloning the repository. {detail}".strip()

    detail = (stderr or stdout).strip() or "Unknown git clone error."
    return f"Git clone failed: {detail}"


def clone_public_repository(url: str, destination: Path, timeout: int = 60) -> None:
    if not is_git_url(url):
        raise InvalidGitUrlError(
            "Invalid Git repository URL. Use a public http:// or https:// URL."
        )

    if shutil.which("git") is None:
        raise GitNotInstalledError(
            "Git is not installed or not available on PATH. "
            "Install Git to analyze remote repositories."
        )

    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        completed = subprocess.run(
            ["git", "clone", "--depth", "1", url.strip(), str(destination)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CloneError(
            f"Git clone timed out after {timeout} seconds. "
            "Try again or increase --clone-timeout."
        ) from exc
    except OSError as exc:
        raise CloneError(f"Failed to run git clone: {exc}") from exc

    if completed.returncode != 0:
        raise CloneError(_interpret_clone_failure(completed.stderr, completed.stdout))


@dataclass(frozen=True)
class ResolvedRepository:
    path: Path
    input_type: str
    input_value: str
    repository_name: str


@contextmanager
def resolve_repository_input(
    value: str,
    clone_timeout: int = 60,
) -> Iterator[ResolvedRepository]:
    candidate = value.strip()
    if not candidate:
        raise RepositoryInputError("Repository input is empty.")

    if is_git_url(candidate):
        with tempfile.TemporaryDirectory(prefix="readiness_clone_") as tmp:
            clone_path = Path(tmp) / "repo"
            clone_public_repository(candidate, clone_path, timeout=clone_timeout)
            if not clone_path.is_dir():
                raise CloneError(
                    "Git clone completed but the destination folder was not created."
                )
            yield ResolvedRepository(
                path=clone_path,
                input_type="git_url",
                input_value=candidate,
                repository_name=repository_name_from_git_url(candidate),
            )
        return

    local_path = Path(candidate).expanduser()
    if not local_path.exists():
        raise RepositoryInputError(f"Repository path does not exist: {candidate}")
    if not local_path.is_dir():
        raise RepositoryInputError(f"Repository path is not a directory: {candidate}")

    resolved = local_path.resolve()
    yield ResolvedRepository(
        path=resolved,
        input_type="local",
        input_value=str(resolved),
        repository_name=resolved.name,
    )


def apply_input_metadata(result: dict, resolved: ResolvedRepository) -> dict:
    updated = dict(result)
    updated["input_type"] = resolved.input_type
    updated["input_value"] = resolved.input_value
    updated["repository_name"] = resolved.repository_name
    updated["repository"] = resolved.input_value
    return updated
