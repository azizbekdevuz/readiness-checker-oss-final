from pathlib import Path

import pytest

import web_app
from repository_readiness_checker import DEFAULT_CONFIG, ResolvedRepository


@pytest.fixture
def client():
    web_app.app.config["TESTING"] = True
    with web_app.app.test_client() as client:
        yield client


def test_home_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Repository Readiness Checker" in response.data


def test_empty_form_shows_validation_message(client):
    response = client.post("/", data={"repository_input": "", "model": "qwen2.5:3b"})
    assert response.status_code == 200
    assert b"Enter a local repository path" in response.data


def test_local_repository_analysis(client, basic_repository, monkeypatch, tmp_path):
    def fake_run_analysis(repository_input, config, **kwargs):
        kwargs.setdefault("output_dir", tmp_path)
        from repository_readiness_checker import analyze_repository, apply_input_metadata, save_reports

        resolved = ResolvedRepository(
            path=basic_repository,
            input_type="local",
            input_value=str(basic_repository),
            repository_name=basic_repository.name,
        )
        result = apply_input_metadata(analyze_repository(basic_repository, config), resolved)
        report_files = save_reports(result, None, kwargs["output_dir"])
        return {"result": result, "feedback": None, "report_files": report_files}

    monkeypatch.setattr(web_app, "run_analysis", fake_run_analysis)
    monkeypatch.setattr(web_app, "WEB_OUTPUT_DIR", tmp_path)

    response = client.post(
        "/",
        data={
            "repository_input": str(basic_repository),
            "model": "qwen2.5:3b",
        },
    )
    assert response.status_code == 200
    assert b"Baseline score" in response.data
    assert b"Passed" in response.data


def test_ollama_can_be_skipped(client, basic_repository, monkeypatch, tmp_path):
    calls = {"ollama": 0}

    def fake_run_analysis(repository_input, config, **kwargs):
        from repository_readiness_checker import analyze_repository, apply_input_metadata, save_reports

        resolved = ResolvedRepository(
            path=basic_repository,
            input_type="local",
            input_value=str(basic_repository),
            repository_name=basic_repository.name,
        )
        result = apply_input_metadata(analyze_repository(basic_repository, config), resolved)
        report_files = save_reports(result, None, tmp_path)
        return {"result": result, "feedback": None, "report_files": report_files}

    def fake_ollama(*args, **kwargs):
        calls["ollama"] += 1
        return {"available": False, "status": "connection_error", "message": "down"}

    monkeypatch.setattr(web_app, "run_analysis", fake_run_analysis)
    monkeypatch.setattr(web_app, "WEB_OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(web_app, "request_ollama_feedback", fake_ollama)

    response = client.post(
        "/",
        data={"repository_input": str(basic_repository), "model": "qwen2.5:3b"},
    )
    assert response.status_code == 200
    assert calls["ollama"] == 0
    assert b"Ollama feedback was skipped" in response.data


def test_analysis_error_is_shown_cleanly(client, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("Repository path does not exist: missing")

    monkeypatch.setattr(web_app, "run_analysis", boom)
    response = client.post(
        "/",
        data={"repository_input": "missing", "model": "qwen2.5:3b"},
    )
    assert response.status_code == 200
    assert b"Repository path does not exist" in response.data
    assert b"Traceback" not in response.data


def test_route_reuses_analysis_layer(client, basic_repository, monkeypatch, tmp_path):
    captured = {}

    def fake_run_analysis(repository_input, config, **kwargs):
        captured["repository_input"] = repository_input
        captured["config"] = config
        from repository_readiness_checker import analyze_repository, apply_input_metadata, save_reports

        resolved = ResolvedRepository(
            path=basic_repository,
            input_type="local",
            input_value=str(basic_repository),
            repository_name=basic_repository.name,
        )
        result = apply_input_metadata(analyze_repository(basic_repository, config), resolved)
        report_files = save_reports(result, None, tmp_path)
        return {"result": result, "feedback": None, "report_files": report_files}

    monkeypatch.setattr(web_app, "run_analysis", fake_run_analysis)
    monkeypatch.setattr(web_app, "WEB_OUTPUT_DIR", tmp_path)

    response = client.post(
        "/",
        data={"repository_input": str(basic_repository), "model": "qwen2.5:3b"},
    )
    assert response.status_code == 200
    assert captured["repository_input"] == str(basic_repository)
    assert captured["config"] == DEFAULT_CONFIG
