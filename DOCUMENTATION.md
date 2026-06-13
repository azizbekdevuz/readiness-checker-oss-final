# Documentation

**Project:** AI-Assisted Open-Source Repository Readiness Checker  
**Author:** Azizbek  
**Student ID:** 22013143  
**Course:** OSS Final Project

This document explains how the project is organised and how each part of the system works. For a shorter overview, see `README.md`.

## What the tool does

The checker inspects a Python repository and answers one question: does this project look ready to share as open source?

It does **not** run repository code. It only reads files and README content, then produces:

- A score out of 100
- PASS, WARNING, and FAIL findings with evidence
- TXT, JSON, HTML, and PNG reports
- Optional qualitative feedback from a local Ollama model

The score always comes from the deterministic Python checks. Ollama never changes the score.

## How analysis flows

```text
User input (local folder or public Git URL)
        |
        v
repository_input.py
        |
        v
repository_analysis.py
        |
        v
report_outputs.py
        |
        +--> optional ollama_feedback.py
        |
        v
CLI terminal output or web dashboard
```

### Step 1: Input resolution

`repository_input.py` accepts either:

- A local directory path
- A public `http://` or `https://` Git URL

For Git URLs, the tool runs a shallow clone into a temporary folder, analyses it, then deletes the clone automatically.

### Step 2: Deterministic analysis

`repository_analysis.py` scans the repository and runs three groups of checks:

1. **Required files** — `README.md`, `LICENSE`, `.gitignore`, and related root files
2. **README sections** — title, purpose, installation, usage, and similar headings or keywords
3. **Repository hygiene** — committed `.env` files, cache folders, large files, tests, CI, and templates

Each check has a configured weight. The total must equal 100.

### Step 3: Report generation

`report_outputs.py` writes the four output formats and includes the author line from `project_info.py`.

### Step 4: Optional Ollama review

`ollama_feedback.py` sends only:

- The calculated score and category
- Deterministic findings and evidence
- A short README excerpt

If Ollama is unavailable, analysis still completes normally.

## Module reference

| Module | Responsibility |
|---|---|
| `repository_readiness_checker.py` | CLI entry point and `run_analysis()` |
| `project_info.py` | Author name and student ID used in reports |
| `readiness_config.py` | Default config, JSON loading, weight validation |
| `repository_input.py` | Local path validation and public Git cloning |
| `repository_analysis.py` | File scanning and readiness checks |
| `ollama_feedback.py` | Local Ollama request and JSON validation |
| `report_outputs.py` | TXT, JSON, HTML, and PNG output |
| `web_app.py` | Local Flask dashboard |

## Configuration

The main configuration file is `readiness_config.json`.

You can change:

- Score thresholds (`Ready`, `Needs Improvement`, `Not Ready`)
- Required files and their weights
- README pattern matching rules
- Ignored directories during scanning
- Large-file size limit
- README excerpt length sent to Ollama

All configured weights must total exactly 100. The program raises an error if they do not.

## Command-line usage

### Analyse a local repository

```bash
python repository_readiness_checker.py ./sample_repositories/complete_project
```

### Analyse a public Git repository

```bash
python repository_readiness_checker.py https://github.com/example/project.git
```

### Skip Ollama

```bash
python repository_readiness_checker.py ./sample_repositories/complete_project --skip-ollama
```

### Common options

| Option | Purpose |
|---|---|
| `--config` | Path to a custom JSON config file |
| `--model` | Ollama model name |
| `--timeout` | Ollama timeout in seconds |
| `--clone-timeout` | Git clone timeout in seconds |
| `--output-dir` | Folder for generated reports |

## Web dashboard

Start the local dashboard:

```bash
python web_app.py
```

Open `http://127.0.0.1:5000`.

The dashboard uses the same `run_analysis()` function as the CLI. Reports are saved under `web_outputs/` in a unique folder for each run.

## Output files

A standard run creates:

```text
generated_outputs/
├── repository_name_result.txt
├── repository_name_result.json
├── repository_name_result.html
└── repository_name_result_chart.png
```

The JSON file includes input metadata:

```json
{
  "input_type": "local",
  "input_value": "./sample_repositories/complete_project",
  "repository": "...",
  "repository_name": "complete_project"
}
```

For Git URL analysis, `input_type` is `git_url` and `repository` stores the original URL.

## Scoring categories

| Category | Score range |
|---|---|
| Ready | 80–100 |
| Needs Improvement | 50–79 |
| Not Ready | 0–49 |

A score of 100 means every configured baseline check passed. It does not mean the repository is perfect or secure.

## Testing

Run all tests:

```bash
pytest
```

Run with verbose output:

```bash
pytest -v
```

Important test groups:

- `test_repository_analysis.py` — scoring and categories
- `test_hygiene_checks.py` — `.env`, cache, and hygiene rules
- `test_git_url.py` — Git URL handling with mocked clone commands
- `test_web_app.py` — Flask form handling and shared analysis layer
- `test_ollama_fallback.py` — Ollama connection failure handling

## Security limitations

- Only public Git repositories are supported
- No GitHub OAuth or API tokens are used
- Repository source code is never executed
- Dependencies from analysed repositories are never installed
- Git clone uses `subprocess` without `shell=True`
- The web dashboard does not allow arbitrary filesystem paths from user input

## Sample repositories

The `sample_repositories/` folder contains three examples:

| Folder | Purpose |
|---|---|
| `complete_project/` | Example of a repository that passes all checks |
| `partial_project/` | Example with missing documentation |
| `poor_project/` | Example with several readiness problems |

These are useful for demos, assignments, and manual testing.

## Related documents

- `README.md` — project overview and setup
- `CONTRIBUTING.md` — contribution notes
- `CODE_OF_CONDUCT.md` — community expectations
