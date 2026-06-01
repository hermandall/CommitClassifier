import datetime
from pathlib import Path

from sqlmodel import SQLModel, Session, create_engine

from app import main as main_module
from app.models.commit import Commit
from app.services.report_service import ReportService


def make_test_engine(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(main_module, "engine", engine)
    monkeypatch.setattr("app.services.report_service.engine", engine)
    return engine


def add_commit(session, *, repository_id, hash, category, tags, days_ago=0, heuristic=True, author="Ada"):
    commit = Commit(
        repository_id=repository_id,
        hash=hash,
        author=author,
        date=datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=days_ago),
        message=f"{category} change",
        files=["app.py"],
        primary_category=category,
        secondary_tags=tags,
        heuristic_labeled=heuristic,
        model_id="test-model",
        diffs={"app.py": "+change"},
    )
    session.add(commit)
    session.commit()
    return commit


def seed_commits(engine):
    with Session(engine) as session:
        add_commit(session, repository_id=1, hash="a1", category="Corrective", tags=["Test"], days_ago=0, heuristic=True)
        add_commit(session, repository_id=1, hash="a2", category="Adaptive", tags=["Dependency"], days_ago=1, heuristic=False)
        add_commit(session, repository_id=1, hash="a3", category="Preventive", tags=["Build/CI"], days_ago=2, heuristic=True)
        add_commit(session, repository_id=2, hash="b1", category="Corrective", tags=["Documentation"], days_ago=3, heuristic=True)


def test_get_commits_paginates_and_filters_by_category_tag_and_repository(tmp_path, monkeypatch):
    engine = make_test_engine(tmp_path, monkeypatch)
    seed_commits(engine)

    page = main_module.get_commits(repository_id=1, limit=2, offset=0)
    next_page = main_module.get_commits(repository_id=1, limit=2, offset=2)
    corrective = main_module.get_commits(repository_id=1, primary_category="Corrective", limit=50, offset=0)
    dependency = main_module.get_commits(repository_id=1, secondary_tag="Dependency", limit=50, offset=0)
    model_labeled = main_module.get_commits(repository_id=1, heuristic_labeled=False, limit=50, offset=0)

    assert [commit.hash for commit in page] == ["a1", "a2"]
    assert [commit.hash for commit in next_page] == ["a3"]
    assert [commit.hash for commit in corrective] == ["a1"]
    assert [commit.hash for commit in dependency] == ["a2"]
    assert [commit.hash for commit in model_labeled] == ["a2"]


def test_get_commits_rejects_excessive_limit():
    try:
        main_module.get_commits(limit=501, offset=0)
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 400
    else:
        raise AssertionError("Expected excessive limit to be rejected")


def test_report_service_scopes_distribution_and_timeline_by_repository(tmp_path, monkeypatch):
    engine = make_test_engine(tmp_path, monkeypatch)
    seed_commits(engine)

    distribution = ReportService.get_category_distribution(repository_id=1)
    other_distribution = ReportService.get_category_distribution(repository_id=2)
    timeline = ReportService.get_timeline_counts(repository_id=1)

    assert distribution == {"Adaptive": 1, "Corrective": 1, "Preventive": 1}
    assert other_distribution == {"Corrective": 1}
    assert set(timeline) == {"Adaptive", "Corrective", "Preventive"}
    assert all(sum(weeks.values()) == 1 for weeks in timeline.values())


def test_report_endpoints_pass_repository_scope(monkeypatch):
    calls = []

    def fake_pie(repository_id=None):
        calls.append(("pie", repository_id))
        return None

    def fake_timeline(repository_id=None):
        calls.append(("timeline", repository_id))
        return None

    monkeypatch.setattr(main_module.ReportService, "generate_pie_chart", fake_pie)
    monkeypatch.setattr(main_module.ReportService, "generate_timeline", fake_timeline)

    for endpoint in (main_module.get_pie_chart, main_module.get_timeline):
        try:
            endpoint(repository_id=42)
        except Exception:
            pass

    assert calls == [("pie", 42), ("timeline", 42)]


def test_requirements_are_pinned():
    unpinned = []
    for line in Path("requirements.txt").read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "==" not in stripped:
            unpinned.append(stripped)

    assert unpinned == []
