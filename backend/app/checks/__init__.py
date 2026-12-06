"""The 7 case checks (docs/product.md 4) as pure functions: code checks, the model never decides.

Input is a snapshot of the case (no database access here); app/services/checks.py builds it and stores the
findings. A check never passes on data it doesn't have: missing input is MISSING, unclear input is NEEDS_REVIEW.
"""

from app.checks.inputs import CaseSnapshot, DocView, Finding, RequirementView
from app.checks.requirements import applies
from app.checks.rules import run_all

__all__ = ["CaseSnapshot", "DocView", "Finding", "RequirementView", "applies", "run_all"]
