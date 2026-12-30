"""Read-only analysis of loaded tables."""

from .interpret import Interpretation, interpret, is_identifier
from .profile import ColumnProfile, NumericSummary, TableProfile, profile

__all__ = [
    "ColumnProfile",
    "Interpretation",
    "NumericSummary",
    "TableProfile",
    "interpret",
    "is_identifier",
    "profile",
]
