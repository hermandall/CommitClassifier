from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException, Response
from sqlmodel import Session, select
from app.db.session import init_db, engine
from app.models.commit import Commit
from app.services.git_service import GitService
from app.services.classifier import ClassifierService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.core.config import settings
import os, logging
from git import Repo

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("CommitClassifier")

app = FastAPI(title=settings.PROJECT_NAME)

@app.on_event("startup")
def on_startup():
    init_db()
    if os.environ.get("PRELOAD_MODEL", "false").lower() == "true":
        logger.info("Pre-loading model into memory...")
        LLMService.get_instance()

def process_repository(repo_url: str, local_path: str):
    """Background analysis worker with detailed logging."""
    try:
        if not os.path.exists(local_path):
            logger.info(f"Cloning repository: {repo_url}")
            Repo.clone_from(repo_url, local_path)
        
        git_svc = GitService(local_path)
        llm_svc = LLMService.get_instance()
        
        commits_data = git_svc.extract_commits(limit=20)
        logger.info(f"Starting analysis of {len(commits_data)} commits from {repo_url}")
        
        with Session(engine) as session:
            for i, c_data in enumerate(commits_data):
                existing = session.exec(select(Commit).where(Commit.hash == c_data['hash'])).first()
                if existing and not settings.RECLASSIFY_ALL:
                    continue
                
                logger.info(f"[{i+1}/{len(commits_data)}] Processing commit {c_data['hash'][:8]}: {c_data['message'][:50]}...")
                
                # Step 1: Heuristics
                primary, secondary = ClassifierService.run_heuristics(
                    c_data['message'], c_data['files']
                )
                heuristic_labeled = False
                
                if not primary:
                    logger.info(f"Heuristics uncertain for {c_data['hash'][:8]}. Invoking model...")
                    diff_sketch = git_svc.make_diff_sketch(c_data['files'], c_data['diffs'])
                    prompt = ClassifierService.generate_prompt(c_data, diff_sketch)
                    
                    # Step 2: Model Inference
                    raw_out = llm_svc.predict(prompt)
                    logger.info(f"Model raw output for {c_data['hash'][:8]}:\n{raw_out.strip()}")
                    
                    primary, secondary = ClassifierService.parse_response(raw_out)
                else:
                    logger.info(f"Heuristics successful for {c_data['hash'][:8]}: {primary}")
                    heuristic_labeled = True

                # Step 3: Persistence
                new_commit = Commit(
                    hash=c_data['hash'],
                    author=c_data['author'],
                    date=c_data['date'],
                    message=c_data['message'],
                    files=c_data['files'],
                    diffs=c_data['diffs'],
                    primary_category=primary or "Uncertain",
                    secondary_tags=secondary,
                    heuristic_labeled=heuristic_labeled,
                    model_id=settings.MODEL_ID
                )
                session.add(new_commit)
                session.commit()
                logger.info(f"Saved results for commit {c_data['hash'][:8]} to database.")
            
            logger.info(f"Analysis completed for {repo_url}")

    except Exception as e:
        logger.error(f"Error processing repository {repo_url}: {e}", exc_info=True)

@app.post("/analyze", status_code=202)
def start_analysis(repo_url: str, background_tasks: BackgroundTasks):
    repo_name = repo_url.split("/")[-1].replace(".git", "")
    local_path = os.path.join(settings.REPOS_PATH, repo_name)
    background_tasks.add_task(process_repository, repo_url, local_path)
    return {"message": "Analysis started in background", "repo": repo_name}

@app.get("/commits", response_model=list[Commit])
def get_commits():
    with Session(engine) as session:
        return session.exec(select(Commit)).all()

@app.get("/report/distribution")
def get_pie_chart():
    buf = ReportService.generate_pie_chart()
    if not buf:
        raise HTTPException(status_code=404, detail="Not enough data yet")
    return Response(content=buf.getvalue(), media_type="image/png")

@app.get("/report/timeline")
def get_timeline():
    buf = ReportService.generate_timeline()
    if not buf:
        raise HTTPException(status_code=404, detail="Not enough data yet")
    return Response(content=buf.getvalue(), media_type="image/png")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
