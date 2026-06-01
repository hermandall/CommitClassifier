# CommitClassifier

CommitClassifier is a FastAPI service that analyzes public GitHub repositories and classifies commits by software maintenance intent.

It clones a repository, extracts commit metadata and diffs, applies fast rule-based heuristics, optionally falls back to a local instruction model for ambiguous commits, stores the results in SQLite, and exposes query/report endpoints.

## What It Classifies

CommitClassifier uses a maintenance-oriented taxonomy:

- Corrective: bug fixes and fault correction.
- Adaptive: dependency, compatibility, platform, or environment changes.
- Perfective: feature, readability, performance, and usability improvements.
- Preventive: refactoring, testing, CI, cleanup, and maintainability work.

Secondary tags add more detail, such as Test, Documentation, Dependency, Build/CI, Refactor, Security, Performance, and Configuration.

## Features

- FastAPI backend with OpenAPI documentation.
- Background repository analysis jobs.
- Repository/job tracking with SQLModel and SQLite.
- Safe GitHub HTTPS repository validation.
- Contained shallow clones using `--depth=1`, `--single-branch`, and `--no-tags`.
- Per-repository commit isolation.
- Configurable commit analysis limit, defaulting to 100 commits.
- Query filtering and pagination for classified commits.
- PNG report endpoints for category distribution and timeline charts.
- Dockerized CPU-only runtime for portable deployment.

## Architecture

```mermaid
graph TD
    User[User] -->|POST /analyze| API[FastAPI API]
    API -->|202 Accepted| User
    API -->|Background task| Worker[Analysis Worker]
    Worker -->|safe shallow clone| GitHub[GitHub Repository]
    Worker --> Extractor[Git Service]
    Extractor --> Heuristics[Heuristic Classifier]
    Heuristics -->|uncertain| LLM[Local LLM Classifier]
    Worker --> DB[(SQLite / SQLModel)]
    API -->|GET /commits| DB
    API -->|GET /repositories| DB
    API -->|GET /jobs/:id| DB
    API -->|GET /report/*| Reports[Matplotlib Reports]
```

## Requirements

For Docker usage:

- Docker
- Docker Compose plugin

For local development:

- Python 3.12
- Git
- A virtual environment tool such as `venv` or `uv`

## Quick Start With Docker

Clone the project:

```bash
git clone https://github.com/hermandall/CommitClassifier.git
cd CommitClassifier
```

Build and run:

```bash
docker compose up --build
```

Open the API documentation:

```text
http://localhost:8000/docs
```

The Docker image installs CPU-only PyTorch by default. This avoids CUDA runtime dependencies and keeps the image portable across ordinary Linux hosts.

## Configuration

Configuration is read from environment variables.

Common settings:

| Variable | Default | Description |
| --- | --- | --- |
| `MODEL_ID` | `Qwen/Qwen2.5-1.5B-Instruct` | Hugging Face model used for uncertain commits. |
| `PRELOAD_MODEL` | `false` in Docker Compose | If `true`, loads the model at startup. If `false`, loads it only when needed. |
| `COMMIT_LIMIT` | `100` | Maximum number of recent commits to analyze per repository run. |
| `USE_HEURISTICS` | `true` | Enables the conservative heuristic fast path. If `false`, every commit goes to the model. |
| `HEURISTIC_CONFIDENCE_THRESHOLD` | `0.85` | Minimum heuristic confidence required to skip model inference. |
| `REPOS_PATH` | `/storage/repos` in Docker | Directory used for cloned repositories. |
| `DATABASE_URL` | `sqlite:////storage/sql_app.db` in Docker | SQLModel/SQLAlchemy database URL. |
| `HF_HOME` | `/storage/huggingface` in Docker | Hugging Face model cache directory. |

Example override:

```bash
COMMIT_LIMIT=50 docker compose up --build
```

Or edit `docker-compose.yml`:

```yaml
environment:
  - MODEL_ID=Qwen/Qwen2.5-1.5B-Instruct
  - PRELOAD_MODEL=false
  - COMMIT_LIMIT=100
  - USE_HEURISTICS=true
  - HEURISTIC_CONFIDENCE_THRESHOLD=0.85
```

## Classification Pipeline

CommitClassifier uses heuristics as a conservative fast path, not as a mandatory classifier for every commit.

The pipeline is:

1. Extract commit metadata, changed files, and a filtered diff sketch.
2. If `USE_HEURISTICS=true`, run conservative heuristic checks.
3. If a heuristic primary category reaches `HEURISTIC_CONFIDENCE_THRESHOLD`, persist it with `heuristic_labeled=true` and skip model inference.
4. If the heuristic signal is ambiguous, invoke the local model and persist the model result with `heuristic_labeled=false`.

Broad messages such as `add app skeleton` or `update code` are intentionally not treated as high-confidence heuristic classifications. Obvious messages such as `fix crash on startup`, test/CI changes, refactors, performance work, and security fixes may use the heuristic fast path.

## API Usage

### Start an analysis

Only canonical public GitHub HTTPS repository URLs are accepted:

```bash
curl -X POST "http://localhost:8000/analyze?repo_url=https://github.com/hermandall/CommitClassifier.git"
```

Response example:

```json
{
  "message": "Analysis queued in background",
  "repo": "CommitClassifier",
  "repository_id": 1,
  "job_id": 1,
  "status": "queued"
}
```

Rejected examples:

```text
git@github.com:owner/repo.git
file:///tmp/repo
https://example.com/owner/repo.git
https://github.com/owner/repo/tree/main
```

### Check job status

```bash
curl "http://localhost:8000/jobs/1"
```

### List repositories

```bash
curl "http://localhost:8000/repositories"
```

### Query commits

Basic query:

```bash
curl "http://localhost:8000/commits"
```

Filter by repository:

```bash
curl "http://localhost:8000/commits?repository_id=1"
```

Pagination:

```bash
curl "http://localhost:8000/commits?repository_id=1&limit=20&offset=0"
```

Filter by category:

```bash
curl "http://localhost:8000/commits?primary_category=Corrective"
```

Filter by secondary tag:

```bash
curl "http://localhost:8000/commits?secondary_tag=Dependency"
```

Filter by whether the commit was classified by heuristics:

```bash
curl "http://localhost:8000/commits?heuristic_labeled=true"
```

`limit` must be between 1 and 500. `offset` must be non-negative.

### Reports

Category distribution:

```text
http://localhost:8000/report/distribution
```

Category distribution for one repository:

```text
http://localhost:8000/report/distribution?repository_id=1
```

Timeline:

```text
http://localhost:8000/report/timeline
```

Timeline for one repository:

```text
http://localhost:8000/report/timeline?repository_id=1
```

Reports return PNG images. If no matching data exists yet, the API returns `404 Not enough data yet`.

## Local Development Setup

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install CPU-only PyTorch:

```bash
pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cpu
```

Install project dependencies:

```bash
pip install -r requirements.txt
```

Run the test suite:

```bash
pytest -q
```

Run the API locally:

```bash
PRELOAD_MODEL=false COMMIT_LIMIT=100 uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Docker Image Notes

The default Dockerfile installs CPU-only PyTorch from:

```text
https://download.pytorch.org/whl/cpu
```

This keeps the image smaller and avoids requiring NVIDIA drivers or CUDA runtime libraries. If GPU inference is required, build a separate image that installs CUDA-enabled PyTorch wheels and runs on a host configured with the NVIDIA container runtime.

## Storage

In Docker Compose, persistent data is stored in the `storage_data` volume and mounted at `/storage`.

It contains:

- cloned repositories under `/storage/repos`
- SQLite database at `/storage/sql_app.db`
- Hugging Face model cache under `/storage/huggingface`

To reset local Docker data:

```bash
docker compose down -v
```

## Testing

Run all tests:

```bash
pytest -q
```

The test suite covers:

- Git diff extraction, including root commits.
- Heuristic classification and file-role detection.
- Repository/job persistence.
- Safe repository URL validation.
- Shallow clone policy.
- Query pagination and filtering.
- Report scoping.
- Docker dependency policy.

## Project Structure

```text
app/
  core/config.py           Application configuration
  db/session.py            Database engine and initialization
  models/                  SQLModel entities
  services/                Git, classifier, LLM, and report services
  main.py                  FastAPI routes and background analysis flow
tests/                     Regression and API/service tests
Dockerfile                 CPU-only Docker runtime
docker-compose.yml         Local container orchestration
requirements.txt           Pinned Python dependencies except PyTorch
requirements-docker.txt    Docker dependency entrypoint
```

## Limitations

- The service currently accepts only public GitHub HTTPS repository URLs.
- Background work uses FastAPI `BackgroundTasks`; a dedicated queue would be better for larger deployments.
- SQLite is suitable for local/small deployments; PostgreSQL is a better fit for concurrent multi-user usage.
- CPU inference is portable but slower than GPU inference for ambiguous commits that require the local language model.
