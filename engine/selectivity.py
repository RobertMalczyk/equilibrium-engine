"""Optional read-only context check for transfers resting on a single shared word."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from engine.affinity_field import finite_number
from engine.semantic import SemanticIndex

# English demo tokenizer. No list of safe or hazardous concepts.
_WORD = re.compile(r"[a-z]+", re.I)
_FUNCTION = set(
    "the and that this those these into with from for her his its their our your over under above through along onto off near between across without before after beside around out one two all other every while both each another".split()
)


def omissions(text):
    """What remains of a cue when a word is omitted. Never inspect a consequence."""
    words = _WORD.findall(text.casefold())
    for word in sorted(set(words) - _FUNCTION):
        if len(word) >= 3:
            rest = [w for w in words if w != word]
            if len(rest) >= 2:
                yield word, " ".join(rest)


def overlaps(index: SemanticIndex):
    """Yield unordered pairs sharing exactly one content term in a given view."""
    groups = defaultdict(list)
    for key, text in index.catalog["objects"].items():
        for word, rest in omissions(text):
            groups[word].append((key, rest))
    pairs = {}
    for group in groups.values():
        for (left, a), (right, b) in combinations(group, 2):
            pair = (left, right)
            pairs[pair] = None if pair in pairs else (a, b)
    for (left, right), parts in pairs.items():
        if parts is not None and parts[0] != parts[1]:
            yield left, right, *parts


@dataclass(frozen=True)
class ReadFilter:
    """Sparse, frozen similarities. A key contains a query and a semantic anchor name."""

    support: dict[tuple[str, str], float]
    cutoff: float | None = None
    narrow: float = 0.0

    def __post_init__(self):
        if self.cutoff is not None and abs(finite_number(self.cutoff, "cutoff")) > 1:
            raise ValueError("cutoff must be a cosine")
        if not 0 <= finite_number(self.narrow, "narrow") <= 1:
            raise ValueError("narrow must be in [0,1]")

    def apply(self, query, anchor, coefficient):
        # The optional narrower kernel affects only the low-similarity tail.
        if self.narrow and 0 < coefficient < 0.5:
            weighted = coefficient ** (1 + self.narrow)
            coefficient = weighted / (weighted + (1 - coefficient) ** (1 + self.narrow))
        if self.cutoff is not None:
            background = self.support.get((query, anchor))
            if background is not None:
                coefficient /= 1 + math.exp((self.cutoff - background) / 0.035)
        return coefficient


def context_support(
    perception: SemanticIndex, action: SemanticIndex, masked: SemanticIndex
):
    """Compile once outside tick. The masked index maps remainder text to its vector."""
    support = {}
    for side, index in enumerate((perception, action)):
        if (index.model, index.revision, index.dimensions) != (
            masked.model,
            masked.revision,
            masked.dimensions,
        ):
            raise ValueError("incompatible masked encoder")
        for left, right, a, b in overlaps(index):
            if a not in masked.vectors or b not in masked.vectors:
                raise ValueError("missing masked description")
            sim = masked.similarity(a, b)
            support[left, f"{side}/{right}"] = sim
            support[right, f"{side}/{left}"] = sim
    return support
