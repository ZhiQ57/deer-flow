"""Reuse the native skill review and its public deterministic scanner.

The precise local analyzer diff switches only the scanner import from its
orchestrator implementation to this public export. Profiles, review defaults,
findings and scanning behavior already belong to the official baseline.
"""

from deerflow.skills.review.analyzer import analyze_skill_package
from deerflow.skills.skillscan import scan_skill_dir

__all__ = ["analyze_skill_package", "scan_skill_dir"]
