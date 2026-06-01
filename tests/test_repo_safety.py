from pathlib import Path

import pytest
from fastapi import BackgroundTasks, HTTPException
from git import Repo
from sqlmodel import SQLModel, Session, create_engine, select

from app import main as main_module
from app.models.analysis_job import AnalysisJob
from app.models.repository import Repository


def make_test_engine(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(main_module, "engine", engine)
    return engine


def test_validate_repo_url_allows_only_https_github_repositories():
    spec = main_module.validate_repo_url("https://github.com/hermandall/CommitClassifier.git")

    assert spec.normalized_url == "https://github.com/hermandall/CommitClassifier"
    assert spec.owner == "hermandall"
    assert spec.name == "CommitClassifier"
    assert spec.clone_url == "https://github.com/hermandall/CommitClassifier.git"


@pytest.mark.parametrize(
    "repo_url",
    [
        "git@github.com:hermandall/CommitClassifier.git",
        "ssh://github.com/hermandall/CommitClassifier.git",
        "file:///tmp/repo",
        "/tmp/repo",
        "https://evil.example.com/hermandall/CommitClassifier.git",
        "https://github.com/hermandall/CommitClassifier/tree/main",
        "https://github.com/hermandall/../CommitClassifier.git",
    ],
)
def test_validate_repo_url_rejects_unsafe_or_unsupported_urls(repo_url):
    with pytest.raises(main_module.InvalidRepositoryURL):
        main_module.validate_repo_url(repo_url)


def test_local_path_uses_owner_and_repo_inside_repos_path(tmp_path, monkeypatch):
    monkeypatch.setattr(main_module.settings, "REPOS_PATH", str(tmp_path / "repos"))

    spec = main_module.validate_repo_url("https://github.com/hermandall/CommitClassifier.git")
    local_path = main_module.local_path_for_repo(spec)

    assert local_path == str(tmp_path / "repos" / "hermandall" / "CommitClassifier")
    assert Path(local_path).resolve().is_relative_to((tmp_path / "repos").resolve())


def test_start_analysis_rejects_invalid_url_before_creating_repository(tmp_path, monkeypatch):
    engine = make_test_engine(tmp_path, monkeypatch)
    monkeypatch.setattr(main_module.settings, "REPOS_PATH", str(tmp_path / "repos"))

    with pytest.raises(HTTPException) as exc:
        main_module.start_analysis(
            repo_url="file:///tmp/repo",
            background_tasks=BackgroundTasks(),
        )

    assert exc.value.status_code == 400
    with Session(engine) as session:
        assert session.exec(select(Repository)).all() == []
        assert session.exec(select(AnalysisJob)).all() == []


def test_process_repository_clones_with_safe_options(tmp_path, monkeypatch):
    engine = make_test_engine(tmp_path, monkeypatch)
    source = tmp_path / "source"
    source.mkdir()
    Repo.init(source)
    local_path = tmp_path / "repos" / "owner" / "repo"

    calls = []

    def fake_clone_from(repo_url, destination, multi_options=None):
        calls.append((repo_url, destination, multi_options))
        repo = Repo.init(destination)
        with repo.config_writer() as config:
            config.set_value("user", "email", "test@example.com")
            config.set_value("user", "name", "Test User")
        app_py = Path(destination) / "app.py"
        app_py.write_text("print('hello')\n")
        repo.index.add(["app.py"])
        repo.index.commit("fix app skeleton")

    monkeypatch.setattr(main_module.Repo, "clone_from", fake_clone_from)

    main_module.process_repository(
        "https://github.com/owner/repo.git",
        str(local_path),
    )

    assert calls == [
        (
            "https://github.com/owner/repo.git",
            str(local_path),
            ["--depth=1", "--single-branch", "--no-tags"],
        )
    ]
    with Session(engine) as session:
        job = session.exec(select(AnalysisJob)).first()
    assert job.status == main_module.AnalysisStatus.SUCCEEDED


def test_docker_healthcheck_uses_python_not_missing_curl():
    dockerfile = Path("Dockerfile").read_text()

    assert "HEALTHCHECK" in dockerfile
    assert "python" in dockerfile
    assert "urllib.request" in dockerfile
    assert "curl -f" not in dockerfile
