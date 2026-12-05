"""Competitor-name rule (docs/harness/09 §3): no competitor may be named unless it is a KB card.

Names are found heuristically (capitalised words / phrases that are not sentence openers) and only
checked for claims that talk about competition, so ordinary capitalised words do not cause
false rejections. Matching against KB card names is case-insensitive and fuzzy (ratio >= 0.9).
"""

import re
from collections.abc import Iterable
from difflib import SequenceMatcher

FUZZY_THRESHOLD = 0.9

_CANDIDATE = re.compile(r"(?<![A-Za-z0-9])[A-Z][A-Za-z0-9]*(?: [A-Z][A-Za-z0-9]*)*")
_SENTENCE_START = re.compile(r"(?:^|[.!?]\s+|\n\s*)$")
_CUES = re.compile(
    r"\b(?:competitors?|competing|alternatives?|rivals?|incumbents?"
    r"|existing (?:tools?|products?|apps?)|such as|similar to|versus|vs\.?|instead of"
    r"|rather than)\b",
    re.IGNORECASE,
)
_COMPETITION_DIMENSIONS = frozenset({"competition", "differentiation"})
# countries, nationalities and languages: a place or a language is never a competitor
_PLACES = frozenset(
    "pakistan pakistani urdu english hindi punjabi arabic chinese american european british indian "  # noqa: SIM905
    "german french spanish japanese korean russian turkish bangladeshi africa asia europe".split()
)
_EDGE_WORDS = frozenset(
    "i in on at the a an and or of by for to from with it its this that these those my our "  # noqa: SIM905
    "january february march april may june july august september october november december "
    "monday tuesday wednesday thursday friday saturday sunday".split()
)
# data sources, not competitors (GitHub is deliberately absent: it is also a real product)
_IGNORED_PHRASES = frozenset({"hacker news", "product hunt", "y combinator", "yc", "reddit", "hn"})
# generic technical acronyms are not competitors ("a secret-scanning API", "a CI check")
_GENERIC_ACRONYMS = frozenset(
    {
        *("api", "apis", "ui", "ux", "ai", "ml", "ci", "cd", "cli", "sdk", "ide", "os", "pdf"),
        *("saas", "sql", "css", "html", "json", "url", "http", "https", "csv", "xml", "crud"),
    }
)


# what the scorer prompt calls a passage: "E1".."E99", or an evidence id with its '#' dropped
# ("E8f3e1b92c0" for card_8f3e1b92#c0), and the heading word "EVIDENCE". They label evidence, they
# are never a product (dev set 2026-12-04: 14 of 34 competitor removals named only these).
_EVIDENCE_REF = re.compile(r"(?:E\d{1,3}|E(?=[0-9a-f]*\d)[0-9a-f]{6,}(?:c\d{1,2})?|EVIDENCE)", re.I)


def _trim(words: list[str]) -> list[str]:
    while words and words[0].lower() in _EDGE_WORDS:
        words = words[1:]
    while words and words[-1].lower() in _EDGE_WORDS:
        words = words[:-1]
    return words


_ORDINARY_COMPOUND = re.compile(r"^[A-Za-z]+(?:-[a-z]+)+$")


def extract_names(text: str) -> list[str]:
    """Candidate product/company names in ``text``, de-duplicated, in order of appearance."""
    found: list[str] = []
    for match in _CANDIDATE.finditer(text):
        words = _trim(match.group(0).split(" "))
        if not words:
            continue
        at_sentence_start = _SENTENCE_START.search(text[: match.start()]) is not None
        if at_sentence_start and len(match.group(0).split(" ")) == 1:
            continue
        phrase = " ".join(words)
        if _EVIDENCE_REF.fullmatch(phrase) or phrase.lower() in _PLACES:
            continue
        if phrase.lower() in _IGNORED_PHRASES | _GENERIC_ACRONYMS or len(phrase) < 2:
            continue
        if phrase not in found:
            found.append(phrase)
    return found


def _normalise(name: str) -> str:
    return " ".join(name.lower().split())


_TITLE_SEPARATORS = re.compile(r"\s+[\u2013\u2014|-]\s+|:\s+|\s*\(")
# the first words of a Hacker News title are a label, not the name of a product
_GENERIC_HEADS = frozenset({"show hn", "ask hn", "tell hn", "launch hn", "poll", "ask", "show"})
MIN_FUZZY_CHARS = 6  # a shorter name must match exactly: "Gos" is not "Go"
_DOMAIN_SUFFIX = re.compile(r"\.(?:com|co|io|app|dev|ai|org|net|me|so|sh)$", re.IGNORECASE)
_OWNER_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def aliases(card_name: str) -> list[str]:
    """How a card is called in prose: GitHub "owner/repo" is "repo"; a Hacker News title
    "Blur - hide secrets in screenshots" is "Blur". The whole name always counts too."""
    names = [card_name]
    if _OWNER_REPO.match(card_name):  # exactly one "/", no spaces: not "Google/Apple partnership"
        names.append(card_name.rsplit("/", 1)[1])
    # "Kept, a local-first habit tracker" is "Kept": only when what follows the comma describes the
    # card itself ("a ...", "an ...", "the ..."). "Notion, but for small teams" is not Notion.
    lead, _, rest = card_name.partition(",")
    lead = lead.strip()
    describes_itself = rest.strip().lower().startswith(("a ", "an ", "the "))
    if describes_itself and 0 < len(lead.split()) <= 3 and lead.lower() not in _GENERIC_HEADS:
        names.append(lead)
    for known in list(names):  # "operational.co" is "operational" in prose
        stem = _DOMAIN_SUFFIX.sub("", known)
        if stem != known and stem not in names:
            names.append(stem)
    head = _TITLE_SEPARATORS.split(card_name, maxsplit=1)[0].strip()
    if head and head != card_name and head.lower() not in _GENERIC_HEADS:
        names.append(head)
    return names


def matches_any(name: str, kb_names: Iterable[str]) -> bool:
    """True when ``name`` equals (or is within fuzzy ratio 0.9 of) some KB card name or alias."""
    wanted = _normalise(name)
    for card in kb_names:
        for candidate in aliases(card):
            other = _normalise(candidate)
            if wanted == other:
                return True
            if min(len(wanted), len(other)) < MIN_FUZZY_CHARS:
                continue
            if SequenceMatcher(None, wanted, other).ratio() >= FUZZY_THRESHOLD:
                return True
    return False


def names_competitors(text: str, dimension: str | None) -> list[str]:
    """Names that must be KB cards: only for competition-flavoured claims, else nothing."""
    if dimension not in _COMPETITION_DIMENSIONS and _CUES.search(text) is None:
        return []
    return extract_names(text)
