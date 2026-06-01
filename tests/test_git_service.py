import subprocess

from app.services.git_service import GitService


def run(cmd, cwd):
    subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True)


def init_repo(repo):
    repo.mkdir()
    run(["git", "init", "-q"], repo)
    run(["git", "config", "user.email", "test@example.com"], repo)
    run(["git", "config", "user.name", "Test User"], repo)


def test_extract_commits_reports_forward_diff_for_regular_commit(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)

    app_py = repo / "app.py"
    app_py.write_text("print('hello')\n")
    run(["git", "add", "app.py"], repo)
    run(["git", "commit", "-q", "-m", "add app skeleton"], repo)

    app_py.write_text("print('hello')\n# fix\n")
    run(["git", "add", "app.py"], repo)
    run(["git", "commit", "-q", "-m", "fix crash on startup"], repo)

    commits = GitService(str(repo)).extract_commits(limit=1)

    assert len(commits) == 1
    assert commits[0]["message"] == "fix crash on startup"
    assert commits[0]["diffs"]["app.py"] == "+# fix"


def test_extract_commits_reports_root_commit_added_lines(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)

    app_py = repo / "app.py"
    app_py.write_text("print('hello')\n")
    run(["git", "add", "app.py"], repo)
    run(["git", "commit", "-q", "-m", "add app skeleton"], repo)

    commits = GitService(str(repo)).extract_commits(limit=1)

    assert len(commits) == 1
    assert commits[0]["message"] == "add app skeleton"
    assert commits[0]["diffs"]["app.py"] == "+print('hello')"
