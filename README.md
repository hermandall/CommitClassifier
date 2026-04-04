# 🚀 CommitClassifier: Automated Software Maintenance Analysis

**CommitClassifier** is a high-performance, asynchronous API designed to categorize Git commits into maintenance types (Corrective, Adaptive, Perfective, Preventive) using **local inference models**.

This project transforms raw Git data into actionable insights, providing a modern, scalable, and dockerized backend for automated code review analysis.

---

## 🏗️ Technical Architecture

This system follows a clean, service-oriented architecture designed for heavy asynchronous workloads.

```mermaid
graph TD
    User[Developer / Analyst] -->|POST /analyze| API[FastAPI Server]
    API -->|Accepted 202| User
    API -->|Background Task| Worker[Async Processor]
    Worker -->|git clone/fetch| Git[Git Repository]
    Worker -->|Rule-based| Heuristics[Heuristic Engine]
    Worker -->|Inference| Model[Qwen 2.5 - Local Model]
    Worker -->|Store Result| SQL[SQLite / SQLModel]
    API -->|GET /commits| SQL
    API -->|GET /report| SQL
```

### Key Components:
- **FastAPI Core**: Handles requests and orchestration via `BackgroundTasks`.
- **Hybrid Classifier**: Combines fast regex heuristics with semantic analysis from a local Qwen 2.5 model.
- **SQL Persistence**: Structured relational database using SQLModel and SQLite.
- **Local Inference**: Uses `HuggingFace Transformers` for local execution, ensuring data privacy and offline capability.

---

## 🛠️ Tech Stack

- **Backend**: Python 3.12, FastAPI, Pydantic (Settings & Schemas)
- **Database**: SQLModel (SQLAlchemy + Pydantic)
- **Git**: GitPython for history extraction and diff analysis
- **Inference**: Qwen/Qwen2.5-1.5B-Instruct, HuggingFace Transformers, PyTorch
- **Infrastructure**: Docker, Docker Compose, Multi-layer caching

---

## ⚡ Plug & Play: How to Run

Running the entire analysis engine is as simple as:

### 1. Prerequisites
- Docker and Docker Compose installed.

### 2. Launch the application
```bash
# Clone this repository
git clone https://github.com/your-username/CommitClassifier.git
cd CommitClassifier

# Spin up the containers (it will download the Qwen model on the first run)
docker-compose up --build
```

### 3. Test the API & Visualizations
- **Interactive Documentation (Swagger UI)**: Open [http://localhost:8000/docs](http://localhost:8000/docs)
- **Start an analysis**: Use the `POST /analyze` endpoint with any public Git URL (e.g., `https://github.com/ArtifexSoftware/mujs.git`).
- **Retrieve results**: Call the `GET /commits` endpoint to see the categorization data.
- **View Insights**: Access the following endpoints in your browser:
    - `http://localhost:8000/report/distribution` - Maintenance type distribution (Pie Chart)
    - `http://localhost:8000/report/timeline` - Activity trends over time (Timeline Chart)

---

## 📊 Methodology & Performance

The core logic was validated through statistical analysis, demonstrating the following insights:
- **Model Efficiency**: Smaller optimized models provide a high accuracy-to-cost ratio for semantic tasks.
- **Hybridization**: Combining hard-coded heuristics with generative models ensures reliability and performance.
- **Prompt Engineering**: Structured instructions are essential for consistent classification outputs.

---

## 🛡️ Core Features
- **Security**: Containers run as non-root users (`appuser`).
- **Persistence**: Volumes map to host storage to persist database and model weights.
- **Efficiency**: Optimized Docker caching for fast deployment.
- **Scalability**: Decoupled background processing ensures the API remains responsive during heavy tasks.

---

*Developed by HDall*
