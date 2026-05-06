# CommitClassifier

CommitClassifier is a FastAPI backend that analyzes Git repositories and classifies commits by software maintenance intent: corrective, adaptive, perfective, or preventive.

The project started from an experimental master's thesis on Git commit categorization with instruction-tuned LLMs. This repository packages the core idea as a backend service: clone a repository, extract commit metadata and diffs, apply fast heuristics, use a local language model when the rule-based classifier is uncertain, persist results, and expose API/reporting endpoints.

## Why This Project

Understanding how a codebase evolves is useful for code review, maintenance planning, and project workflow analysis. Raw Git history is noisy, so CommitClassifier turns commits into structured data that can be queried, visualized, and compared across repositories.

The implementation focuses on backend engineering concerns rather than only notebook-based experimentation:

- API-first workflow with FastAPI and OpenAPI docs.
- Asynchronous background processing for repository analysis.
- SQL persistence using SQLModel and SQLite.
- Local model inference through Hugging Face Transformers and PyTorch.
- Dockerized runtime with persistent storage for cloned repositories, database files, and model cache.

## Architecture

```mermaid
graph TD
    User[User] -->|POST /analyze| API[FastAPI Server]
    API -->|202 Accepted| User
    API -->|Background task| Worker[Analysis Worker]
    Worker -->|clone/fetch| Git[Git Repository]
    Worker -->|extract metadata + diffs| Extractor[Git Service]
    Worker -->|fast path| Heuristics[Heuristic Classifier]
    Worker -->|uncertain cases| Model[Local LLM Classifier]
    Worker -->|persist| DB[(SQLite / SQLModel)]
    API -->|GET /commits| DB
    API -->|GET /report/*| Reports[Matplotlib Reports]
```

## Tech Stack

- Python 3.12
- FastAPI
- SQLModel / SQLAlchemy
- GitPython
- Hugging Face Transformers
- PyTorch
- Docker and Docker Compose

## Quick Start

### Prerequisites

- Docker
- Docker Compose

### Run

```bash
git clone https://github.com/hermandall/CommitClassifier.git
cd CommitClassifier
docker-compose up --build
```

The first startup can take time because the local inference model is downloaded.

### Use The API

Open the interactive API documentation:

```text
http://localhost:8000/docs
```

Start an analysis:

```bash
curl -X POST "http://localhost:8000/analyze?repo_url=https://github.com/ccxvii/mujs.git"
```

Read classified commits:

```bash
curl "http://localhost:8000/commits"
```

Generate reports:

```text
http://localhost:8000/report/distribution
http://localhost:8000/report/timeline
```

## Classification Approach

CommitClassifier uses a hybrid pipeline:

- Heuristics classify obvious cases from commit messages and changed file paths, such as bug fixes, tests, documentation, dependencies, and CI changes.
- A local instruction model handles ambiguous commits using a compact prompt built from the commit message, changed files, and diff sketch.
- Results are normalized into a fixed maintenance taxonomy so they can be aggregated statistically.

This design comes from the thesis experiments, where different model sizes, prompt styles, and heuristic settings were compared for commit categorization quality.

## Current Limitations

This is an interview-ready backend prototype, not a production SaaS. The main planned improvements are:

- Add persistent analysis jobs with status, errors, and per-repository result isolation.
- Add pagination and filtering for commit queries.
- Add stricter repository URL validation and safer clone execution.
- Add automated tests for API endpoints, Git extraction, heuristic classification, and LLM response parsing.
- Replace SQLite with PostgreSQL for multi-user or deployed use cases.
- Move background work from FastAPI `BackgroundTasks` to a dedicated worker queue for larger repositories.

## Author

Developed by [hermandall](https://github.com/hermandall).
