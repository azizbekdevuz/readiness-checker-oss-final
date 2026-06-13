from pathlib import Path
from unittest.mock import MagicMock

import pytest

from repository_readiness_checker import (
    CloneError,
    GitNotInstalledError,
    ResolvedRepository,
    clone_public_repository,
    is_git_url,
    repository_name_from_git_url,
    resolve_repository_input,
    run_analysis,
)


def test_is_git_url_accepts_https():
    assert is_git_url("https://github.com/example/project.git")


def test_is_git_url_accepts_http():
    assert is_git_url("http://gitlab.com/example/project.git")


def test_local_path_is_not_git_url():
    assert not is_git_url("./sample_repositories/complete_project")
    assert not is_git_url("complete_project")
    assert not is_git_url("ftp://example.com/repo.git")


def test_repository_name_from_git_url():
    assert repository_name_from_git_url("https://github.com/example/project.git") == "project"


def test_clone_requires_git(monkeypatch, tmp_path):
    monkeypatch.setattr("repository_input.shutil.which", lambda _: None)
    with pytest.raises(GitNotInstalledError):
        clone_public_repository("https://github.com/example/project.git", tmp_path / "repo")


def test_successful_clone_command(monkeypatch, tmp_path):
    destination = tmp_path / "repo"
    destination.mkdir()

    def fake_run(cmd, **kwargs):
        assert cmd[:4] == ["git", "clone", "--depth", "1"]
        assert str(destination) in cmd
        return MagicMock(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("repository_input.shutil.which", lambda _: "/usr/bin/git")
    monkeypatch.setattr("repository_input.subprocess.run", fake_run)
    clone_public_repository("https://github.com/example/project.git", destination)


def test_failed_clone_command(monkeypatch, tmp_path):
    def fake_run(cmd, **kwargs):
        return MagicMock(returncode=1, stdout="", stderr="repository not found")

    monkeypatch.setattr("repository_input.shutil.which", lambda _: "/usr/bin/git")
    monkeypatch.setattr("repository_input.subprocess.run", fake_run)
    with pytest.raises(CloneError, match="not found"):
        clone_public_repository("https://github.com/example/project.git", tmp_path / "repo")


def test_clone_timeout(monkeypatch, tmp_path):
    import subprocess

    def fake_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=kwargs.get("timeout", 60))

    monkeypatch.setattr("repository_input.shutil.which", lambda _: "/usr/bin/git")
    monkeypatch.setattr("repository_input.subprocess.run", fake_run)
    with pytest.raises(CloneError, match="timed out"):
        clone_public_repository("https://github.com/example/project.git", tmp_path / "repo", timeout=5)


def test_private_repository_message(monkeypatch, tmp_path):
    def fake_run(cmd, **kwargs):
        return MagicMock(
            returncode=1,
            stdout="",
            stderr="fatal: Authentication failed for 'https://github.com/private/repo.git'",
        )

    monkeypatch.setattr("repository_input.shutil.which", lambda _: "/usr/bin/git")
    monkeypatch.setattr("repository_input.subprocess.run", fake_run)
    with pytest.raises(CloneError, match="private repository"):
        clone_public_repository("https://github.com/private/repo.git", tmp_path / "repo")


def test_resolve_repository_input_local(basic_repository):
    with resolve_repository_input(str(basic_repository)) as resolved:
        assert isinstance(resolved, ResolvedRepository)
        assert resolved.input_type == "local"
        assert resolved.path == basic_repository.resolve()
        assert resolved.repository_name == basic_repository.name


def test_resolve_repository_input_cleans_up_clone(monkeypatch, tmp_path):
    clone_root = tmp_path / "clone"
    clone_root.mkdir()
    created_paths: list[Path] = []

    class FakeTemporaryDirectory:
        def __init__(self, prefix=""):
            self.name = str(clone_root)

        def __enter__(self):
            created_paths.append(Path(self.name))
            return self.name

        def __exit__(self, exc_type, exc, tb):
            import shutil

            shutil.rmtree(self.name, ignore_errors=True)
            return False

    def fake_clone(url, destination, timeout=60):
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "README.md").write_text("# Cloned", encoding="utf-8")

    monkeypatch.setattr(
        "repository_input.tempfile.TemporaryDirectory",
        FakeTemporaryDirectory,
    )
    monkeypatch.setattr("repository_input.clone_public_repository", fake_clone)

    with resolve_repository_input("https://github.com/example/project.git") as resolved:
        assert resolved.input_type == "git_url"
        assert resolved.input_value == "https://github.com/example/project.git"
        assert resolved.repository_name == "project"
        assert resolved.path.name == "repo"

    assert not clone_root.exists()


def test_run_analysis_preserves_git_url_metadata(monkeypatch, basic_repository, tmp_path):
    def fake_resolve(value, clone_timeout=60):
        from contextlib import contextmanager

        @contextmanager
        def _inner():
            yield ResolvedRepository(
                path=basic_repository,
                input_type="git_url",
                input_value="https://github.com/example/project.git",
                repository_name="project",
            )

        return _inner()

    monkeypatch.setattr("repository_readiness_checker.resolve_repository_input", fake_resolve)
    analysis = run_analysis(
        "https://github.com/example/project.git",
        __import__("repository_readiness_checker").DEFAULT_CONFIG,
        use_ollama=False,
        output_dir=tmp_path,
    )
    result = analysis["result"]
    assert result["input_type"] == "git_url"
    assert result["input_value"] == "https://github.com/example/project.git"
    assert result["repository"] == "https://github.com/example/project.git"
    assert "Temporary" not in result["repository"]
