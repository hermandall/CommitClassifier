from app.models.analysis_job import AnalysisJob, AnalysisStatus
from app.models.commit import Commit
from app.models.repository import Repository


def test_repository_model_tracks_normalized_url_and_storage_path():
    repository = Repository(
        url="https://github.com/hermandall/CommitClassifier.git",
        normalized_url="github.com/hermandall/CommitClassifier",
        local_path="/storage/repos/github.com/hermandall/CommitClassifier",
    )

    assert repository.url == "https://github.com/hermandall/CommitClassifier.git"
    assert repository.normalized_url == "github.com/hermandall/CommitClassifier"
    assert repository.local_path.endswith("CommitClassifier")


def test_analysis_job_model_tracks_repository_status_and_errors():
    job = AnalysisJob(repository_id=7)

    assert job.repository_id == 7
    assert job.status == AnalysisStatus.QUEUED
    assert job.error_message is None
    assert job.started_at is None
    assert job.finished_at is None


def test_commit_belongs_to_repository():
    commit = Commit(
        repository_id=3,
        hash="abc123",
        author="Test User <test@example.com>",
        date="2026-01-01T00:00:00",
        message="fix bug",
    )

    assert commit.repository_id == 3
