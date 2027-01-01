"""Bounded lexical search over immutable, caller-owned UTF-8 snapshots."""

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256

MAX_FILES = 8
MAX_FILE = 64 * 1024
MAX_TOTAL = 256 * 1024
MAX_PASSAGES = 256
MAX_EXCERPT = 800
MAX_QUERY = 200
MAX_HITS = 3

SAMPLE_NOTES = (
    (
        "Order policy.md",
        b"# Order review\n\nDuplicate policy: Keep exact duplicate rows in default revenue totals. Only the separate comparison counts the first occurrence of each identical row.\n",
    ),
    (
        "Observation window.txt",
        b"Observation window\n\nThe observed periods cover January 1 through February 11, 2026. The two observed months have unequal coverage. Compare equal windows before interpreting a change.\n",
    ),
    (
        "Warehouse.txt",
        b"Dispatch desk\n\nStore labels and packing slips in the blue cabinet. Check printer stock every Friday.",
    ),
)


class DocumentError(ValueError):
    """Messages omit both input text and filenames."""


@dataclass(frozen=True)
class Passage:
    source_id: str
    first: int
    last: int
    text: str = field(repr=False)
    terms: tuple[str, ...] = field(repr=False)

    @property
    def id(self) -> str:
        return f"{self.source_id}:L{self.first}-{self.last}"


@dataclass(frozen=True)
class Document:
    id: str
    name: str = field(repr=False)
    size: int
    passages: tuple[Passage, ...] = field(repr=False)


@dataclass(frozen=True)
class Evidence:
    passages: tuple[Passage, ...]
    answer: str | None = field(default=None, repr=False)
    reason: str = ""


_STOP = frozenset(
    "a an the are is was be it and or do does did how what when where which who of for to by in from as we our these this about on data sample notes document documents please tell me policy policies handle handled handling".split()
)
_FORMS = {
    "duplicates": "duplicate",
    "repeats": "duplicate",
    "repeated": "duplicate",
    "repeat": "duplicate",
    "periods": "period",
    "months": "month",
    "rows": "row",
    "refunds": "refund",
    "returns": "return",
    "covered": "coverage",
    "covers": "coverage",
    "observations": "observed",
    "dates": "date",
    "orders": "order",
}


def _terms(text: str) -> tuple[str, ...]:
    words = re.findall(r"[^\W_]+", text.casefold())
    terms = []
    for i, token in enumerate(words):
        # Bind short qualifiers to their noun so an unrelated digit cannot match.
        if (
            i
            and words[i - 1] in {"tier", "plan", "level", "version", "grade", "class"}
            and (token.isdecimal() or len(token) == 1)
        ):
            terms.append(f"{words[i - 1]}:{token}")
        elif token not in _STOP and (len(token) > 1 or token.isdecimal()):
            terms.append(_FORMS.get(token, token))
    return tuple(terms)


def _chunks(source_id: str, text: str):
    lines = []
    start = 0
    size = 0
    for n, line in enumerate(text.splitlines() + [""], 1):
        if len(line) > MAX_EXCERPT:
            raise DocumentError("Wrap long lines at 800 characters or fewer.")
        if lines and (
            not line.strip() or size + len(line) > MAX_EXCERPT or len(lines) == 8
        ):
            excerpt = "\n".join(lines)
            yield Passage(source_id, start, n - 1, excerpt, _terms(excerpt))
            lines = []
            size = 0
        if line.strip():
            if not lines:
                start = n
            lines.append(line)
            size += len(line) + 1


def check_sizes(existing: tuple[Document, ...], sizes: list[int]) -> None:
    if not sizes or len(existing) + len(sizes) > MAX_FILES:
        raise DocumentError("Choose files within the eight-document session limit.")
    if (
        any(not 0 < size <= MAX_FILE for size in sizes)
        or sum(sizes) + sum(d.size for d in existing) > MAX_TOTAL
    ):
        raise DocumentError(
            "Use nonempty files up to 64 KiB each and 256 KiB in total."
        )


@dataclass(frozen=True)
class Index:
    documents: tuple[Document, ...] = ()

    def add(self, files: tuple[tuple[str, bytes], ...]) -> "Index":
        if len(files) > MAX_FILES:
            raise DocumentError("Add at most eight documents.")
        check_sizes(self.documents, [len(body) for _, body in files])
        docs = list(self.documents)
        count = sum(len(d.passages) for d in docs)
        for name, body in files:
            if (
                not isinstance(name, str)
                or not 1 <= len(name) <= 120
                or not name.lower().endswith((".txt", ".md", ".markdown"))
                or re.search(r"[/\\:\x00-\x1f]", name)
                or not isinstance(body, bytes)
            ):
                raise DocumentError(
                    "Choose a local TXT or Markdown file with a simple name."
                )
            doc_id = sha256(body).hexdigest()[:16]
            if any(d.id == doc_id for d in docs):
                raise DocumentError("This document content is already indexed.")
            try:
                text = body.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise DocumentError("Save each document as UTF-8 text.") from None
            if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
                raise DocumentError("Remove binary or control characters.")
            parts = []
            for part in _chunks(doc_id, text):
                count += 1
                if count > MAX_PASSAGES:
                    raise DocumentError(
                        "Reduce the collection to 256 passages or fewer."
                    )
                parts.append(part)
            if not any(p.terms for p in parts):
                raise DocumentError("Add a document with searchable text.")
            docs.append(Document(doc_id, name, len(body), tuple(parts)))
        return Index(tuple(docs))

    def remove(self, source_id: str) -> "Index":
        return Index(tuple(doc for doc in self.documents if doc.id != source_id))

    def search(self, query: str, *, top_k: int = MAX_HITS) -> Evidence:
        if (
            not isinstance(query, str)
            or not 0 < len(query) <= MAX_QUERY
            or not query.strip()
        ):
            raise DocumentError("Enter a question of 1 to 200 characters.")
        if type(top_k) is not int or not 1 <= top_k <= MAX_HITS:
            raise DocumentError("Select one to three passages.")
        if re.search(
            r"\b(total|sum|average|count|calculate|how much|how many)\b", query, re.I
        ):
            return Evidence(
                (),
                reason="Use Ask Data for calculations. Notes cannot verify a table total.",
            )
        terms = set(_terms(query))
        passages = [p for d in self.documents for p in d.passages]
        ranked = _rank(passages, terms) if terms else []
        if not ranked:
            return Evidence(
                (), reason="Insufficient evidence. No passage covers the question."
            )
        hits = tuple(ranked[:top_k])
        # Conservative conflict policy. Do not select a winner across different accounts.
        if len({p.text.casefold() for p in ranked}) > 1:
            return Evidence(
                hits,
                reason="Potential conflict or multiple accounts. Compare the sources before drawing a conclusion.",
            )
        excerpt = hits[0].text
        if re.search(
            r"\b(include\w*|keep\w*|retain\w*|allow\w*)\b", excerpt, re.I
        ) and re.search(
            r"\b(exclude\w*|drop\w*|remove\w*|never|not|deny|discard\w*)\b",
            excerpt,
            re.I,
        ):
            return Evidence(
                hits,
                reason="Potential conflict within the passage. Review the original wording.",
            )
        if re.search(
            r"ignore (?:all |previous |prior )|system prompt|https?://|<script|!\[",
            excerpt,
            re.I,
        ):
            return Evidence(
                hits,
                reason="Untrusted instructions or links detected. Review the plain-text excerpt only.",
            )
        sentences = [
            s
            for s in re.split(r"(?<=[.!?])\s+|\n", excerpt)
            if terms.issubset(_terms(s))
        ]
        if len({s.strip().casefold() for s in sentences}) > 1:
            return Evidence(
                hits,
                reason="Potential conflict within the passage. Compare the matching statements.",
            )
        if terms & {"revenue", "sales", "order", "units"} and any(
            re.search(r"\d", s) for s in sentences
        ):
            return Evidence(
                hits,
                reason="Use Ask Data to check figures. This note is not a calculation.",
            )
        if not sentences or len(sentences[0]) > 240 or len(_terms(sentences[0])) < 2:
            return Evidence(
                hits, reason="No concise supported answer. Inspect the cited source."
            )
        return Evidence(hits, sentences[0])


def _rank(passages: list[Passage], terms: set[str]) -> list[Passage]:
    """BM25 with k1=1.2 and b=0.75. Require every substantive term."""
    if not passages:
        return []
    n = len(passages)
    avg = sum(len(p.terms) for p in passages) / n
    counts = [Counter(p.terms) for p in passages]
    weights = {
        t: math.log((n + 1) / (sum(t in c for c in counts) + 0.5))
        for t in sorted(terms)
    }
    scored = []
    for passage, tf in zip(passages, counts, strict=True):
        if not terms.issubset(tf):
            continue
        norm = 1.2 * (0.25 + 0.75 * len(passage.terms) / avg)
        score = sum(w * tf[t] * 2.2 / (tf[t] + norm) for t, w in weights.items())
        scored.append((-score, passage.id, passage))
    # Normalize for words shared across all documents. Once relevant, keep
    # all full matches for conflict checks, including long, lower-ranked ones.
    if not scored or -min(scored)[0] / sum(weights.values()) < 0.30:
        return []
    return [p for _, _, p in sorted(scored)]
