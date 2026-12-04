"""Lexical grounding: is a claim's wording found in one sentence of the cited text?

The one definition shared by M12 (the claim checker removes a score whose reason is not grounded)
and M10 (a local answer whose reason is not grounded is asked again on the hosted model, so M12
does not have to remove it afterwards). Deterministic, no model.
"""

import re
from collections.abc import Iterable

_WORD = re.compile(r"[a-z0-9][a-z0-9'-]*")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_STOPWORDS = frozenset(
    "the and for are was were with that this from have has had not but you your can will "  # noqa: SIM905
    "would should could they them their there then than into onto over under about also just "
    "very more most some any all its our out who whom what when where which while why how too "
    "own same such been being does did doing both each few other only so is it of to in on at "
    "by as an or if be do no up we he she his her him".split()
)


def _stem(word: str) -> str:
    word = word.strip("'-")
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def content_words(text: str) -> set[str]:
    """Lower-cased, lightly de-pluralised words of length >= 3 that are not stopwords."""
    words = (_stem(w) for w in _WORD.findall(text.lower()))
    return {w for w in words if len(w) >= 3 and w not in _STOPWORDS}


def best_sentence(claim: str, texts: Iterable[str]) -> tuple[float, str]:
    """(share of the claim's content words, sentence) for the best sentence of ``texts``."""
    wanted = content_words(claim)
    best_score, best = 0.0, ""
    if not wanted:
        return best_score, best
    for text in texts:
        for raw in SENTENCE_SPLIT.split(text):
            sentence = raw.strip()
            if not sentence:
                continue
            score = len(wanted & content_words(sentence)) / len(wanted)
            if score > best_score:
                best_score, best = score, sentence
    return best_score, best
