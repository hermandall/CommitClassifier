import os
import re
from pathlib import PurePath
from typing import List, Tuple, Optional

from app.services.git_service import GitService


class ClassifierService:
    PRIMARY_TYPES = ["Corrective", "Adaptive", "Perfective", "Preventive"]
    SECONDARY_TAGS = ["Refactor", "Performance", "Security", "Test", "Documentation", "Build/CI", "Config", "Dependency", "Release", "Revert", "Style"]

    @staticmethod
    def _contains_any_word(text: str, words: List[str]) -> bool:
        return any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)

    @staticmethod
    def _message_matches(text: str, patterns: List[str]) -> bool:
        return any(re.search(pattern, text) for pattern in patterns)

    @classmethod
    def run_heuristics(cls, message: str, files: List[str], diff_text: str = "") -> Tuple[Optional[str], List[str]]:
        """Classify obvious commits using word-boundary message rules and file roles."""
        msg = message.lower()
        roles = {GitService.get_file_role(path) for path in files}
        sec = []

        role_tags = [
            ("TEST", "Test"),
            ("CI", "Build/CI"),
            ("DOC", "Documentation"),
            ("DEPS", "Dependency"),
            ("CONFIG", "Config"),
        ]
        for role, tag in role_tags:
            if role in roles:
                sec.append(tag)

        primary = None
        if cls._message_matches(msg, [r"\b(test|tests|testing|lint|pipeline)\b", r"\bci\b"]) or roles & {"TEST", "CI"}:
            primary = "Preventive"
        elif cls._message_matches(msg, [r"\b(fix|fixes|fixed|bug|crash|hotfix|patch|repair)\b"]):
            primary = "Corrective"
        elif cls._message_matches(msg, [r"\b(refactor|cleanup|clean\s*up|perf|performance|optimize|optimise|optimization|optimisation)\b"]):
            primary = "Perfective"
        elif cls._message_matches(msg, [r"\b(feat|feature|add|adds|added|implement|implements|implemented|migrate|migration)\b"]):
            primary = "Adaptive"

        return primary, sec

    @classmethod
    def generate_prompt(cls, commit_data: dict, diff_sketch: str) -> str:
        """Generate classification instructions."""
        return f"""
Classify this git commit.
Taxonomy: {', '.join(cls.PRIMARY_TYPES)}
Secondary Tags: {', '.join(cls.SECONDARY_TAGS)}

Message: {commit_data['message']}
Files Summary: {', '.join(commit_data['files'][:5])}
Diff Sketch:
{diff_sketch}

Respond with exactly two lines:
Primary: <type>
Secondary: <tags or None>
"""

    @classmethod
    def parse_response(cls, text: str) -> Tuple[Optional[str], List[str]]:
        """Parse classification results from text."""
        prim = None
        sec = []
        for line in text.splitlines():
            if line.lower().startswith("primary:"):
                cand = line.split(":", 1)[1].strip()
                for p in cls.PRIMARY_TYPES:
                    if p.lower() in cand.lower():
                        prim = p
                        break
            if line.lower().startswith("secondary:"):
                cand = line.split(":", 1)[1].strip()
                if "none" not in cand.lower():
                    for s in cls.SECONDARY_TAGS:
                        if s.lower() in cand.lower():
                            sec.append(s)
        return prim, sec
