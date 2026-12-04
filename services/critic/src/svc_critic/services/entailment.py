"""Support judging: does the cited evidence back the claim?

The judge only says supported / unsupported and may propose a verbatim quote. It never rewrites a
claim and never produces a verdict. The default judge is deterministic (lexical overlap). An LLM
judge (M5 ``/llm``, prompt ``critic@v1``) can implement the same Protocol later; the checker
re-verifies any quote it returns, so a model cannot invent one.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from common.grounding import best_sentence, content_words

from ..models.evidence import EvidenceRecord

REASON_OK = "ok"
REASON_NO_SUPPORT = "quote does not support"
REASON_EMPTY_CLAIM = "claim has no checkable content"


@dataclass(frozen=True, slots=True)
class JudgeVerdict:
    supported: bool
    quote: str | None
    reason: str


class EntailmentJudge(Protocol):
    async def judge(self, claim: str, evidence: Sequence[EvidenceRecord]) -> JudgeVerdict: ...


class LexicalOverlapJudge:
    """Supported iff one sentence contains >= ``threshold`` of the claim's content words."""

    def __init__(self, threshold: float = 0.5, max_quote_chars: int = 200) -> None:
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold must be between 0 and 1")
        if max_quote_chars < 1:
            raise ValueError("max_quote_chars must be positive")
        self._threshold = threshold
        self._max_quote = max_quote_chars

    async def judge(self, claim: str, evidence: Sequence[EvidenceRecord]) -> JudgeVerdict:
        if not content_words(claim):
            return JudgeVerdict(False, None, REASON_EMPTY_CLAIM)
        best_score, sentence = best_sentence(claim, (r.body for r in evidence))
        if best_score > 0.0 and best_score >= self._threshold:
            return JudgeVerdict(True, sentence[: self._max_quote], REASON_OK)
        return JudgeVerdict(False, None, REASON_NO_SUPPORT)
