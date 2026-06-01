from sqlmodel import SQLModel, create_engine, Session, select

from app import main as main_module
from app.models.analysis_job import AnalysisJob, AnalysisStatus
from app.models.commit import Commit
from app.models.repository import Repository


def create_two_commit_repo(path):
    path.mkdir()
    main_module.Repo.init(path)
    git_repo = main_module.Repo(str(path))
    with git_repo.config_writer() as config:
        config.set_value("user", "email", "test@example.com")
        config.set_value("user", "name", "Test User")

    app_py = path / "app.py"
    app_py.write_text("print('hello')\n")
    git_repo.index.add(["app.py"])
    git_repo.index.commit("add app skeleton")
    app_py.write_text("print('hello')\n# fix\n")
    git_repo.index.add(["app.py"])
    git_repo.index.commit("fix crash on startup")
    return git_repo


def make_test_engine(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(main_module, "engine", engine)
    return engine


def test_process_repository_does_not_load_llm_for_heuristic_commit(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    create_two_commit_repo(repo)
    engine = make_test_engine(tmp_path, monkeypatch)

    calls = {"count": 0}

    def fail_if_loaded():
        calls["count"] += 1
        raise AssertionError("LLM should not be loaded for heuristic commits")

    monkeypatch.setattr(main_module.LLMService, "get_instance", fail_if_loaded)
    monkeypatch.setattr(main_module.settings, "COMMIT_LIMIT", 1)

    main_module.process_repository("https://github.com/test/repo.git", str(repo))

    assert calls["count"] == 0
    with Session(engine) as session:
        commits = session.exec(select(Commit)).all()
    assert len(commits) == 1
    assert commits[0].primary_category == "Corrective"
    assert commits[0].heuristic_labeled is True


def test_process_repository_falls_back_to_llm_for_ambiguous_commit(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    create_two_commit_repo(repo)
    engine = make_test_engine(tmp_path, monkeypatch)
    monkeypatch.setattr(main_module.settings, "COMMIT_LIMIT", 2)

    calls = {"count": 0}

    class FakeLLM:
        def predict(self, prompt):
            calls["count"] += 1
            return "Primary: Adaptive\nSecondary: None"

    monkeypatch.setattr(main_module.LLMService, "get_instance", lambda: FakeLLM())

    main_module.process_repository("https://github.com/test/repo.git", str(repo))

    with Session(engine) as session:
        commits = session.exec(select(Commit)).all()

    assert calls["count"] == 1
    ambiguous = next(commit for commit in commits if commit.message == "add app skeleton")
    corrective = next(commit for commit in commits if commit.message == "fix crash on startup")
    assert ambiguous.primary_category == "Adaptive"
    assert ambiguous.heuristic_labeled is False
    assert corrective.primary_category == "Corrective"
    assert corrective.heuristic_labeled is True


def test_process_repository_creates_repository_job_and_links_commits(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    create_two_commit_repo(repo)
    engine = make_test_engine(tmp_path, monkeypatch)

    monkeypatch.setattr(main_module.settings, "COMMIT_LIMIT", 1)
    main_module.process_repository("https://github.com/test/repo.git", str(repo))

    with Session(engine) as session:
        repositories = session.exec(select(Repository)).all()
        jobs = session.exec(select(AnalysisJob)).all()
        commits = session.exec(select(Commit)).all()

    assert len(repositories) == 1
    assert repositories[0].url == "https://github.com/test/repo.git"
    assert repositories[0].local_path == str(repo)
    assert len(jobs) == 1
    assert jobs[0].repository_id == repositories[0].id
    assert jobs[0].status == AnalysisStatus.SUCCEEDED
    assert jobs[0].error_message is None
    assert {commit.repository_id for commit in commits} == {repositories[0].id}


def test_reclassify_all_updates_existing_commits_without_duplicate_insert(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    create_two_commit_repo(repo)
    engine = make_test_engine(tmp_path, monkeypatch)

    class FakeLLM:
        def predict(self, prompt):
            return "Primary: Adaptive\nSecondary: None"

    monkeypatch.setattr(main_module.LLMService, "get_instance", lambda: FakeLLM())

    main_module.process_repository("https://github.com/test/repo.git", str(repo))

    with Session(engine) as session:
        commits = session.exec(select(Commit)).all()
        assert len(commits) == 2
        first_commit = commits[0]
        first_commit.primary_category = "Uncertain"
        first_commit.secondary_tags = ["Stale"]
        session.add(first_commit)
        session.commit()
        stale_hash = first_commit.hash

    monkeypatch.setattr(main_module.settings, "RECLASSIFY_ALL", True)

    main_module.process_repository("https://github.com/test/repo.git", str(repo))

    with Session(engine) as session:
        commits = session.exec(select(Commit)).all()
        matching_commit = session.exec(
            select(Commit).where(Commit.hash == stale_hash)
        ).first()
        jobs = session.exec(select(AnalysisJob)).all()

    assert len(commits) == 2
    assert matching_commit.primary_category != "Uncertain"
    assert matching_commit.secondary_tags != ["Stale"]
    assert len(jobs) == 2
    assert all(job.status == AnalysisStatus.SUCCEEDED for job in jobs)


def test_start_analysis_returns_ids_without_detached_sqlmodel_instances(tmp_path, monkeypatch):
    from fastapi import BackgroundTasks

    engine = make_test_engine(tmp_path, monkeypatch)
    monkeypatch.setattr(main_module.settings, "REPOS_PATH", str(tmp_path / "repos"))

    response = main_module.start_analysis(
        repo_url="https://github.com/hermandall/CommitClassifier.git",
        background_tasks=BackgroundTasks(),
    )

    assert response["repository_id"] == 1
    assert response["job_id"] == 1
    assert response["status"] == AnalysisStatus.QUEUED
    with Session(engine) as session:
        assert len(session.exec(select(Repository)).all()) == 1
        assert len(session.exec(select(AnalysisJob)).all()) == 1


def test_process_repository_uses_configured_commit_limit(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    create_two_commit_repo(repo)
    engine = make_test_engine(tmp_path, monkeypatch)
    monkeypatch.setattr(main_module.settings, "COMMIT_LIMIT", 1)

    main_module.process_repository("https://github.com/test/repo.git", str(repo))

    with Session(engine) as session:
        commits = session.exec(select(Commit)).all()

    assert len(commits) == 1
