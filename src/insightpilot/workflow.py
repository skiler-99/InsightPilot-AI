"""Closed offline routes and bounded references. No prompt or answer transcript."""

from dataclasses import dataclass
from enum import Enum, StrEnum

from insightpilot.ai.intent import QuestionError
from insightpilot.semantic.catalog import Plan


class Permission(Enum):
    CLASSIFY = "canonical intent or approved local sample proposal"
    SELECT = "validated aggregate"
    SEARCH = "local index"
    COMPARE = "bounded intervals"


class Route(StrEnum):
    METRIC = "Ask Data"
    NOTES = "Knowledge"
    STUDY = "Investigate"

    def require(self, permission: Permission) -> None:
        allowed = {
            Route.METRIC: (Permission.CLASSIFY, Permission.SELECT),
            Route.NOTES: (Permission.SEARCH,),
            Route.STUDY: (Permission.SELECT, Permission.COMPARE),
        }
        if permission not in allowed[self]:
            raise QuestionError("This operation is outside the selected view.")


def route_question(text: str) -> Route:
    normalized = " ".join(text.casefold().split()).removesuffix("?")
    if normalized in ("duplicates", "duplicate", "repeats", "periods"):
        raise QuestionError(
            "Choose Knowledge for policy or ask for revenue without duplicates for a calculation."
        )
    if normalized.startswith("notes:") or normalized in (
        "how are duplicates handled",
        "what is the duplicate policy",
        "duplicate policy",
        "what are the observed periods",
        "what is the refund policy",
        "refund policy",
    ):
        return Route.NOTES
    if normalized.startswith(("investigate ", "compare periods")):
        raise QuestionError(
            "Open Investigate and choose two intervals to start a comparison."
        )
    return Route.METRIC


@dataclass(frozen=True)
class Turn:
    route: Route
    plan: Plan | None = None
    citations: tuple[str, ...] = ()


@dataclass(frozen=True)
class History:
    turns: tuple[Turn, ...] = ()

    def append(self, turn: Turn) -> "History":
        return History((*self.turns[-5:], turn))
