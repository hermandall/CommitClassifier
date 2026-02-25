import re
from typing import List, Tuple, Optional
from app.core.config import settings

class ClassifierService:
    PRIMARY_TYPES = ["Corrective", "Adaptive", "Perfective", "Preventive"]
    SECONDARY_TAGS = ["Refactor", "Performance", "Security", "Test", "Documentation", "Build/CI", "Config", "Dependency", "Release", "Revert", "Style"]

    @classmethod
    def run_heuristics(cls, message: str, files: List[str], diff_text: str = "") -> Tuple[Optional[str], List[str]]:
        """Keyword and file extension based classification."""
        msg = message.lower()
        sec = set()
        
        if any(x in files for x in ['package.json', 'requirements.txt']): sec.add("Dependency")
        if any('.test.' in f or 'tests/' in f for f in files): sec.add("Test")
        if any(f.endswith(('.md', '.txt')) for f in files): sec.add("Documentation")
        
        primary = None
        if any(k in msg for k in ["fix", "bug", "crash", "hotfix"]): primary = "Corrective"
        elif any(k in msg for k in ["feat", "add", "implement", "migrate"]): primary = "Adaptive"
        elif any(k in msg for k in ["refactor", "cleanup", "perf", "optimi"]): primary = "Perfective"
        elif any(k in msg for k in ["test", "ci", "pipeline", "lint"]): primary = "Preventive"
        
        return primary, list(sec)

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
