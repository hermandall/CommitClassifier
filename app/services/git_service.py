import os, re
from git import Repo, NULL_TREE
from typing import List, Dict, Tuple
from app.models.commit import Commit
from app.core.config import settings

class GitService:
    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.repo = Repo(repo_path)
        
    def extract_commits(self, limit: int = 100) -> List[dict]:
        """Extract commit data and filtered diffs."""
        commits_data = []
        commits = list(self.repo.iter_commits('HEAD', max_count=limit))
        
        for commit in commits:
            if commit.parents:
                diffs = commit.parents[0].diff(commit, create_patch=True)
            else:
                diffs = commit.diff(NULL_TREE, create_patch=True)
            files_diffs = {}
            for d in diffs:
                try:
                    raw = getattr(d, 'diff', b'')
                    text = raw.decode('utf-8', errors='replace') if isinstance(raw, bytes) else str(raw)
                    files_diffs[d.a_path or d.b_path] = self._filter_diff_lines(text)
                except:
                    continue
                    
            commits_data.append({
                "hash": commit.hexsha,
                "author": f"{commit.author.name} <{commit.author.email}>",
                "date": commit.authored_datetime,
                "message": commit.message.strip(),
                "files": list(commit.stats.files.keys()),
                "diffs": files_diffs
            })
        return commits_data

    @staticmethod
    def _filter_diff_lines(diff_text: str) -> str:
        """Keep only added or removed lines."""
        return "\n".join([l for l in diff_text.splitlines() if (l.startswith('+') or l.startswith('-')) and not l.startswith(('+++', '---'))])

    @staticmethod
    def get_file_role(path: str) -> str:
        """Classify file role based on path and extension."""
        p = path.lower()
        if any(x in p for x in ['test', 'spec', '__tests__']): return "TEST"
        if any(x in p for x in ['.github', 'gitlab-ci', 'jenkins']): return "CI"
        if any(x in p for x in ['requirements.txt', 'package.json', 'package-lock.json', 'poetry.lock', 'go.sum', 'go.mod']): return "DEPS"
        if p.endswith(('.md', '.rst', '.txt')): return "DOC"
        if p.endswith(('.yml', '.yaml', '.toml', '.ini', '.cfg')): return "CONFIG"
        return "CODE"

    def make_diff_sketch(self, commit_files: List[str], diffs: Dict[str, str], max_files=10) -> str:
        """Generate a compact summary of changes."""
        lines = []
        for i, path in enumerate(commit_files[:max_files]):
            diff = diffs.get(path, "")
            adds = len([l for l in diff.splitlines() if l.startswith('+')])
            dels = len([l for l in diff.splitlines() if l.startswith('-')])
            role = self.get_file_role(path)
            lines.append(f"- {path} ({role}): +{adds}/-{dels}")
        return "\n".join(lines)
