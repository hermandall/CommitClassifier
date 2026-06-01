import re
from dataclasses import dataclass
from typing import List, Tuple, Optional

from app.services.git_service import GitService


@dataclass(frozen=True)
class HeuristicResult:
    primary: Optional[str]
    secondary_tags: List[str]
    confidence: float
    reason: str = ""


class ClassifierService:
    PRIMARY_TYPES = ["Corrective", "Adaptive", "Perfective", "Preventive"]
    SECONDARY_TAGS = ["Refactor", "Performance", "Security", "Test", "Documentation", "Build/CI", "Config", "Dependency", "Release", "Revert", "Style"]

    @staticmethod
    def _message_matches(text: str, patterns: List[str]) -> bool:
        return any(re.search(pattern, text) for pattern in patterns)

    @classmethod
    def run_heuristics_with_confidence(cls, message: str, files: List[str], diff_text: str = "") -> HeuristicResult:
        """Classify only obvious commits and expose confidence for pipeline gating.

        The heuristic layer is intentionally conservative. It may attach secondary
        tags from file roles, but it only emits a primary category when the signal
        is strong enough to skip model inference safely.
        """
        msg = message.lower()
        roles = {GitService.get_file_role(path) for path in files}
        secondary = []

        role_tags = [
            ("TEST", "Test"),
            ("CI", "Build/CI"),
            ("DOC", "Documentation"),
            ("DEPS", "Dependency"),
            ("CONFIG", "Config"),
        ]
        for role, tag in role_tags:
            if role in roles:
                secondary.append(tag)

        if roles & {"TEST", "CI"} or cls._message_matches(
            msg, [r"\b(test|tests|testing|lint|pipeline)\b", r"\bci\b"]
        ):
            return HeuristicResult("Preventive", secondary, 0.95, "test_or_ci_signal")

        if cls._message_matches(
            msg, [r"\b(fix|fixes|fixed|bug|crash|hotfix|repair|regression|broken)\b"]
        ):
            return HeuristicResult("Corrective", secondary, 0.95, "corrective_keyword")

        if cls._message_matches(
            msg, [r"\b(refactor|cleanup|clean\s*up)\b"]
        ):
            return HeuristicResult("Preventive", secondary + ["Refactor"] if "Refactor" not in secondary else secondary, 0.90, "refactor_keyword")

        if cls._message_matches(
            msg, [r"\b(perf|performance|optimize|optimise|optimization|optimisation)\b"]
        ):
            return HeuristicResult("Perfective", secondary + ["Performance"] if "Performance" not in secondary else secondary, 0.90, "performance_keyword")

        if cls._message_matches(msg, [r"\b(security|cve|vulnerability|xss|csrf)\b"]):
            return HeuristicResult("Preventive", secondary + ["Security"] if "Security" not in secondary else secondary, 0.90, "security_keyword")

        # Broad verbs such as "add" or "update" are deliberately not primary
        # classifications. They are common, vague, and better handled by the LLM.
        return HeuristicResult(None, secondary, 0.0, "no_high_confidence_primary")

    @classmethod
    def run_heuristics(cls, message: str, files: List[str], diff_text: str = "") -> Tuple[Optional[str], List[str]]:
        result = cls.run_heuristics_with_confidence(message, files, diff_text)
        return result.primary, result.secondary_tags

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
