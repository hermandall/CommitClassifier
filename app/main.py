import datetime
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, BackgroundTasks, HTTPException, Response
from git import Repo
from sqlmodel import Session, select

from app.core.config import settings
from app.db.session import init_db, engine
from app.models.analysis_job import AnalysisJob, AnalysisStatus
from app.models.commit import Commit
from app.models.repository import Repository
from app.services.classifier import ClassifierService
from app.services.git_service import GitService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("CommitClassifier")

app = FastAPI(title=settings.PROJECT_NAME)


CLONE_OPTIONS = ["--depth=1", "--single-branch", "--no-tags"]
GITHUB_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class InvalidRepositoryURL(ValueError):
    pass


@dataclass(frozen=True)
class RepositorySpec:
    original_url: str
    normalized_url: str
    clone_url: str
    owner: str
    name: str


@app.on_event("startup")
def on_startup():
    init_db()
    if os.environ.get("PRELOAD_MODEL", "false").lower() == "true":
        logger.info("Pre-loading model into memory...")
        LLMService.get_instance()


def validate_repo_url(repo_url: str) -> RepositorySpec:
    """Allow only canonical HTTPS GitHub repository URLs.

    This intentionally rejects SSH, file/local paths, arbitrary hosts, and GitHub
    web pages such as /tree/main. The clone surface should be narrow, boring,
    and unsurprising.
    """
    parsed = urlparse(repo_url.strip())
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        raise InvalidRepositoryURL("Only https://github.com/<owner>/<repo>[.git] URLs are supported")
    if parsed.params or parsed.query or parsed.fragment:
        raise InvalidRepositoryURL("Repository URL must not include params, query, or fragment")

    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise InvalidRepositoryURL("Repository URL must be exactly https://github.com/<owner>/<repo>[.git]")

    owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        raise InvalidRepositoryURL("Repository owner and name are required")
    if not GITHUB_SEGMENT_RE.fullmatch(owner) or not GITHUB_SEGMENT_RE.fullmatch(repo):
        raise InvalidRepositoryURL("Repository owner/name contains unsupported characters")
    if owner in {".", ".."} or repo in {".", ".."}:
        raise InvalidRepositoryURL("Repository owner/name cannot be path traversal segments")

    normalized_url = f"https://github.com/{owner}/{repo}"
    return RepositorySpec(
        original_url=repo_url,
        normalized_url=normalized_url,
        clone_url=f"{normalized_url}.git",
        owner=owner,
        name=repo,
    )


def local_path_for_repo(spec: RepositorySpec) -> str:
    repos_root = Path(settings.REPOS_PATH).resolve()
    local_path = (repos_root / spec.owner / spec.name).resolve()
    if not local_path.is_relative_to(repos_root):
        raise InvalidRepositoryURL("Repository path escapes configured repository storage")
    return str(local_path)


def normalize_repo_url(repo_url: str) -> str:
    """Normalize repository identity for DB uniqueness."""
    return validate_repo_url(repo_url).normalized_url


def repository_name_from_url(repo_url: str) -> str:
    """Derive a display name from the repository URL."""
    return validate_repo_url(repo_url).name


def get_or_create_repository(session: Session, repo_url: str, local_path: str) -> Repository:
    normalized_url = normalize_repo_url(repo_url)
    repository = session.exec(
        select(Repository).where(Repository.normalized_url == normalized_url)
    ).first()
    if repository:
        repository.url = repo_url
        repository.local_path = local_path
    else:
        repository = Repository(
            url=repo_url,
            normalized_url=normalized_url,
            local_path=local_path,
        )
        session.add(repository)
    session.commit()
    session.refresh(repository)
    return repository


def create_analysis_job(session: Session, repository_id: int) -> AnalysisJob:
    job = AnalysisJob(repository_id=repository_id, status=AnalysisStatus.QUEUED)
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def process_repository(repo_url: str, local_path: str, repository_id: int | None = None, job_id: int | None = None):
    """Background analysis worker with detailed logging."""
    job = None
    try:
        os.makedirs(os.path.dirname(local_path), exist_ok=True)

        with Session(engine) as session:
            repository = session.get(Repository, repository_id) if repository_id else None
            if repository is None:
                repository = get_or_create_repository(session, repo_url, local_path)
            if job_id:
                job = session.get(AnalysisJob, job_id)
            if repository.id is None:
                raise RuntimeError("Repository was not persisted")
            if job is None:
                job = create_analysis_job(session, repository.id)
            job.status = AnalysisStatus.RUNNING
            job.started_at = datetime.datetime.now(datetime.UTC)
            job.error_message = None
            session.add(job)
            session.commit()
            session.refresh(job)
            session.refresh(repository)
            repository_id = repository.id
            job_id = job.id

        if not os.path.exists(local_path):
            spec = validate_repo_url(repo_url)
            logger.info(f"Cloning repository: {spec.clone_url}")
            Repo.clone_from(spec.clone_url, local_path, multi_options=CLONE_OPTIONS)

        git_svc = GitService(local_path)

        commits_data = git_svc.extract_commits(limit=settings.COMMIT_LIMIT)
        logger.info(f"Starting analysis of {len(commits_data)} commits from {repo_url}")

        with Session(engine) as session:
            for i, c_data in enumerate(commits_data):
                existing = session.exec(
                    select(Commit).where(
                        Commit.repository_id == repository_id,
                        Commit.hash == c_data['hash'],
                    )
                ).first()
                if existing and not settings.RECLASSIFY_ALL:
                    continue

                logger.info(f"[{i+1}/{len(commits_data)}] Processing commit {c_data['hash'][:8]}: {c_data['message'][:50]}...")

                # Step 1: Conservative heuristics. Only high-confidence primary
                # classifications skip the model; ambiguous commits fall through.
                primary = None
                secondary = []
                heuristic_labeled = False
                if settings.USE_HEURISTICS:
                    heuristic = ClassifierService.run_heuristics_with_confidence(
                        c_data['message'], c_data['files']
                    )
                    secondary = heuristic.secondary_tags
                    if heuristic.primary and heuristic.confidence >= settings.HEURISTIC_CONFIDENCE_THRESHOLD:
                        primary = heuristic.primary
                        heuristic_labeled = True
                        logger.info(
                            f"Heuristics successful for {c_data['hash'][:8]}: "
                            f"{primary} ({heuristic.confidence:.2f}, {heuristic.reason})"
                        )

                if not heuristic_labeled:
                    logger.info(f"Heuristics uncertain for {c_data['hash'][:8]}. Invoking model...")
                    diff_sketch = git_svc.make_diff_sketch(c_data['files'], c_data['diffs'])
                    prompt = ClassifierService.generate_prompt(c_data, diff_sketch)

                    # Step 2: Model Inference
                    llm_svc = LLMService.get_instance()
                    raw_out = llm_svc.predict(prompt)
                    logger.info(f"Model raw output for {c_data['hash'][:8]}:\n{raw_out.strip()}")

                    primary, secondary = ClassifierService.parse_response(raw_out)

                # Step 3: Persistence
                commit_record = existing or Commit(
                    repository_id=repository_id,
                    hash=c_data['hash'],
                    author=c_data['author'],
                    date=c_data['date'],
                    message=c_data['message'],
                )
                commit_record.author = c_data['author']
                commit_record.date = c_data['date']
                commit_record.message = c_data['message']
                commit_record.files = c_data['files']
                commit_record.diffs = c_data['diffs']
                commit_record.primary_category = primary or "Uncertain"
                commit_record.secondary_tags = secondary
                commit_record.heuristic_labeled = heuristic_labeled
                commit_record.model_id = settings.MODEL_ID
                session.add(commit_record)
                session.commit()
                logger.info(f"Saved results for commit {c_data['hash'][:8]} to database.")

            job = session.get(AnalysisJob, job_id)
            job.status = AnalysisStatus.SUCCEEDED
            job.finished_at = datetime.datetime.now(datetime.UTC)
            session.add(job)
            session.commit()
            logger.info(f"Analysis completed for {repo_url}")

    except Exception as e:
        logger.error(f"Error processing repository {repo_url}: {e}", exc_info=True)
        if job_id:
            with Session(engine) as session:
                job = session.get(AnalysisJob, job_id)
                if job:
                    job.status = AnalysisStatus.FAILED
                    job.error_message = str(e)
                    job.finished_at = datetime.datetime.now(datetime.UTC)
                    session.add(job)
                    session.commit()


@app.post("/analyze", status_code=202)
def start_analysis(repo_url: str, background_tasks: BackgroundTasks):
    try:
        spec = validate_repo_url(repo_url)
        local_path = local_path_for_repo(spec)
    except InvalidRepositoryURL as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    repo_name = spec.name
    with Session(engine) as session:
        repository = get_or_create_repository(session, repo_url, local_path)
        if repository.id is None:
            raise RuntimeError("Repository was not persisted")
        job = create_analysis_job(session, repository.id)
        if job.id is None:
            raise RuntimeError("Analysis job was not persisted")
        repository_id = repository.id
        job_id = job.id
        job_status = job.status
    background_tasks.add_task(process_repository, repo_url, local_path, repository_id, job_id)
    return {
        "message": "Analysis queued in background",
        "repo": repo_name,
        "repository_id": repository_id,
        "job_id": job_id,
        "status": job_status,
    }


@app.get("/repositories", response_model=list[Repository])
def get_repositories():
    with Session(engine) as session:
        return session.exec(select(Repository)).all()


@app.get("/jobs/{job_id}", response_model=AnalysisJob)
def get_job(job_id: int):
    with Session(engine) as session:
        job = session.get(AnalysisJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return job


@app.get("/commits", response_model=list[Commit])
def get_commits(
    repository_id: int | None = None,
    primary_category: str | None = None,
    secondary_tag: str | None = None,
    heuristic_labeled: bool | None = None,
    limit: int = 50,
    offset: int = 0,
):
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 500")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be non-negative")

    with Session(engine) as session:
        query = select(Commit)
        if repository_id is not None:
            query = query.where(Commit.repository_id == repository_id)
        if primary_category is not None:
            query = query.where(Commit.primary_category == primary_category)
        if heuristic_labeled is not None:
            query = query.where(Commit.heuristic_labeled == heuristic_labeled)
        query = query.order_by(Commit.date.desc(), Commit.id.desc())
        commits = session.exec(query).all()

    if secondary_tag is not None:
        commits = [commit for commit in commits if secondary_tag in commit.secondary_tags]
    return commits[offset:offset + limit]


@app.get("/report/distribution")
def get_pie_chart(repository_id: int | None = None):
    buf = ReportService.generate_pie_chart(repository_id=repository_id)
    if not buf:
        raise HTTPException(status_code=404, detail="Not enough data yet")
    return Response(content=buf.getvalue(), media_type="image/png")


@app.get("/report/timeline")
def get_timeline(repository_id: int | None = None):
    buf = ReportService.generate_timeline(repository_id=repository_id)
    if not buf:
        raise HTTPException(status_code=404, detail="Not enough data yet")
    return Response(content=buf.getvalue(), media_type="image/png")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
