from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException
from sqlmodel import Session, select
from app.db.session import init_db, engine
from app.models.commit import Commit
from app.services.git_service import GitService
from app.services.classifier import ClassifierService
from app.services.llm_service import LLMService
from app.core.config import settings
import os
from git import Repo

app = FastAPI(title=settings.PROJECT_NAME)

@app.on_event("startup")
def on_startup():
    init_db()
    if os.environ.get("PRELOAD_MODEL", "false").lower() == "true":
        LLMService.get_instance()

def process_repository(repo_url: str, local_path: str):
    """Background task for repository analysis and storage."""
    try:
        if not os.path.exists(local_path):
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            Repo.clone_from(repo_url, local_path)
        
        git_svc = GitService(local_path)
        llm_svc = LLMService.get_instance()
        
        commits_data = git_svc.extract_commits(limit=20)
        
        with Session(engine) as session:
            for c_data in commits_data:
                existing = session.exec(select(Commit).where(Commit.hash == c_data['hash'])).first()
                if existing and not settings.RECLASSIFY_ALL:
                    continue
                
                primary, secondary = ClassifierService.run_heuristics(
                    c_data['message'], c_data['files']
                )
                heuristic_labeled = False
                
                if not primary:
                    diff_sketch = git_svc.make_diff_sketch(c_data['files'], c_data['diffs'])
                    prompt = ClassifierService.generate_prompt(c_data, diff_sketch)
                    raw_out = llm_svc.predict(prompt)
                    primary, secondary = ClassifierService.parse_response(raw_out)
                else:
                    heuristic_labeled = True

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
            
    except Exception as e:
        print(f"Error processing repository: {e}")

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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
