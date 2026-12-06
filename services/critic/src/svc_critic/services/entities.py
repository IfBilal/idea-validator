"""Named entities in a claim must also appear in the cited evidence (CLAUDE.md hard rule 2).

The lexical judge ignores proper nouns, so "Asana charges $10" could be "supported" by a quote
about Trello. This check closes that gap for every claim, whatever its dimension: a capitalised
token (a likely product or company) or a name after a competition cue ("such as asana") must be
found, as a whole word or phrase, in a cited evidence text or card name (a card name may also
match fuzzily, ratio >= 0.9, as in the competitor rule).

It is a heuristic that errs on the side of rejection, the safe direction for a claim checker: an
unsupported claim is dropped, never rewritten.
"""

import re
from collections.abc import Iterable
from functools import cache
from importlib import resources

from .competitors import matches_any

_WORD = r"[A-Za-z][A-Za-z0-9&'-]*"
_CAPITALISED = re.compile(r"(?<![A-Za-z0-9])[A-Z][A-Za-z0-9&'-]*(?: [A-Z][A-Za-z0-9&'-]*)*")
_MIXED_CASE = re.compile(r"(?<![A-Za-z0-9])[a-z]+[A-Z][A-Za-z0-9]*")  # iPhone, eBay, macOS
_MITIGATION_CUE = re.compile(
    r"\b(?:mitigations?|measures?|safeguards?|controls?|practices?|steps?)\s*$"
)
_CUE_NAME = re.compile(
    r"\b(?:such as|including|like|versus|vs\.?|instead of|rather than|alternatives? to"
    rf"|competitors? (?:like|such as|include|are))\s+({_WORD})",
    re.IGNORECASE,
)
# A lower-case product name after a verb that picks or compares products ("prefer notion",
# "use trello", "the leader is asana", "competes with docker"). Only words of data/brand_words.txt
# (known products) count: any other lower-case word after "use" or "prefer" ("simple", "cases") is
# ordinary English, and without a dictionary a broader rule would reject true claims.
_LOWER_CUE_NAME = re.compile(
    r"\b(?:prefers?|preferred|uses?|using|switch(?:ed|es)? to|compet(?:es|ing) with"
    r"|leaders? (?:is|are)|(?:better|worse|cheaper|faster) than)\s+([a-z][a-z0-9&'-]{2,})\b",
    re.IGNORECASE,
)


def _words(block: str) -> frozenset[str]:
    return frozenset(re.split(r"\s+", block.strip()))


_COMMON = _words(
    """
    i in on at the a an and or of by for to from with it its this that these those my our we you
    they he she is are was were be been has have had do does did not no yes if as but so than then
    there here when where which who whom what why how all any both each few more most other some
    such only own same too very can will just also many much users user people students teams
    team companies company customers customer developers tools tool products product apps app
    services service competitors competitor over under about after before during between among
    founders founder freelancers owners managers engineers designers parents teachers learners
    consumers buyers sellers creators makers marketers businesses market markets demand pricing
    price prices competition complaints complaint reviews review feedback requests request
    problems problem solutions solution features feature plans plan costs cost fees fee growth
    trend trends adoption interest evidence data results result reports report studies study
    several every none one two three four five six seven eight nine ten first second third
    go pivot insufficient verdict score scores
    however additionally moreover furthermore therefore thus hence overall similarly meanwhile
    instead otherwise consequently nevertheless nonetheless besides finally firstly secondly
    specifically particularly generally typically notably essentially currently especially
    primarily mainly ultimately importantly basically usually likewise accordingly namely indeed
    occasionally frequently roughly approximately clearly arguably presumably evidently
    skills skill existing current several various multiple additional another others
    january february march april may june july august september october november december
    monday tuesday wednesday thursday friday saturday sunday
    pakistan pakistani urdu english hindi punjabi arabic chinese american european british indian
    german french spanish japanese korean russian turkish bangladeshi africa asia europe
    """
)
_ACRONYMS = _words(
    """
    ai ml api ui ux cli crud pdf html css json sql url usd us uk eu cv id it b2b b2c mvp roi hn gpu
    cpu ram os pr saas sdk ide csv xml http https ok faq qa ci cd vs
    """
)
# languages and frameworks a student lists as skills: a claim about the student's OWN stack
# (feasibility, learning) must not be rejected for naming them. They are also real products and
# competitors (Docker, Kubernetes, Git), so everywhere else they are checked like any other name.
PROFILE_DIMENSIONS = frozenset({"feasibility", "learning"})
_STACK = _words(
    """
    python javascript typescript react node nodejs java rust kotlin php ruby docker kubernetes linux
    git vue angular django flask fastapi postgres postgresql mysql sqlite
    """
)
_GENERIC_AFTER_CUE = _COMMON | _words(
    """
    existing similar alternative alternatives incumbent incumbents rival rivals current popular
    major leading big small new old free paid open several various certain them one ones another
    others
    """
)


@cache
def _vocabulary() -> frozenset[str]:
    """Ordinary English words, built from the card corpus (scripts/build_common_words.py)."""
    text = (resources.files("svc_critic") / "data" / "common_words.txt").read_text(encoding="utf-8")
    verbs = (resources.files("svc_critic") / "data" / "ordinary_verbs.txt").read_text(
        encoding="utf-8"
    )
    words = text.split()
    for verb in (v for v in verbs.splitlines() if v and not v.startswith("#")):
        words += [verb, verb + "s", verb + "es", verb + "ed", verb + "d", verb + "ing"]
        words += [verb[:-1] + "ing"] if verb.endswith("e") else []
        words += [verb + verb[-1] + "ing", verb + verb[-1] + "ed"]  # scan -> scanning, scanned
    return frozenset(stem for word in words for stem in _stems(word))


@cache
def _brand_words() -> frozenset[str]:
    text = (resources.files("svc_critic") / "data" / "brand_words.txt").read_text(encoding="utf-8")
    lines = (ln.strip() for ln in text.splitlines())
    return frozenset(ln for ln in lines if ln and not ln.startswith("#"))


def _stems(word: str) -> set[str]:
    low = word.lower()
    out = {low}
    for suffix, add in (
        ("ing", ""),
        ("ing", "e"),
        ("ed", ""),
        ("ed", "e"),
        ("es", ""),
        ("s", ""),
        ("ers", ""),
        ("er", ""),
    ):
        if low.endswith(suffix) and len(low) - len(suffix) >= 3:
            out.add(low[: -len(suffix)] + add)
    return out


def _ordinary_sentence_word(word: str) -> bool:
    """A word that only looks like a name because a sentence starts with it ("Effort fits.")."""
    low = word.lower()
    if low in _brand_words():
        return False
    return not _stems(word).isdisjoint(_vocabulary())


# words the corpus vocabulary leaves out because products carry them ("Apple Health"), but that
# are ordinary as the first part of a compound ("health-related"); shortcut: extend when a live
# run shows another
_COMPOUND_HEADS = _words(
    "health real user open data cloud mobile web time self cross multi non low high long short full"
)


def is_stack_name(name: str) -> bool:
    """A technology the student works with ("React", "Python"): never a competitor."""
    low = name.lower()
    return low in _STACK or (low.endswith("s") and low[:-1] in _STACK)


def _ordinary_compound(token: str) -> bool:
    """A hyphenated token whose every part is an ordinary word is not a product name."""
    parts = token.split("-")
    return len(parts) > 1 and all(
        p
        and (
            p.lower() in _COMMON
            or p.lower() in _COMPOUND_HEADS
            or not _stems(p).isdisjoint(_vocabulary())
        )
        for p in parts
    )


def _ordinary(word: str, stack_ok: bool = False) -> bool:
    low = word.lower()
    plural_acronym = low.endswith("s") and low[:-1] in _ACRONYMS  # APIs, PDFs
    if low in _COMMON or low in _ACRONYMS or plural_acronym:
        return True
    return stack_ok and (low in _STACK or (low.endswith("s") and low[:-1] in _STACK))


_EVIDENCE_LABEL = re.compile(
    r"(?:E\d{1,3}|E(?=[0-9a-f]*\d)[0-9a-f]{6,}(?:c\d{1,2})?|EVIDENCE)", re.I
)
_SENTENCE_START = re.compile(r"(?:^|[.!?:;\n]\s*|\s[-*#]\s+)$")


def _starts_a_sentence(text: str, index: int) -> bool:
    return _SENTENCE_START.search(text[max(0, index - 8) : index]) is not None  # bounded window


def _trim(words: list[str], stack_ok: bool = False) -> list[str]:
    """Drop ordinary words at the edges. A stack word is only dropped when the whole phrase is
    ordinary or stack words ("Python and Docker"): "Docker Compose" or "Python Anywhere" stay whole,
    because the rest of a product name alone ("Anywhere") proves nothing about the product."""
    while words and _ordinary(words[0]):
        words = words[1:]
    while words and _ordinary(words[-1]):
        words = words[:-1]
    if stack_ok and all(_ordinary(w, True) for w in words):
        return []
    return words


def extract_entities(text: str, dimension: str | None = None) -> list[str]:
    """Likely product or company names in ``text``, de-duplicated, in order of appearance.

    ``dimension``: only a claim on a profile dimension may name the student's own stack for free.
    """
    stack_ok = dimension in PROFILE_DIMENSIONS
    found: list[tuple[int, str]] = []
    for match in _CAPITALISED.finditer(text):
        words = _trim(match.group(0).split(" "), stack_ok)
        if words and _starts_a_sentence(text, match.start()):
            kept = list(words)
            while len(kept) > 1 and _ordinary_sentence_word(kept[0]):
                kept = kept[1:]  # "Teaches Git" -> "Git": the first word is sentence case
            if len(kept) == 1 and len(words) == 1 and _ordinary_sentence_word(kept[0]):
                continue  # a lone "Effort" / "Detecting": sentence case, not a brand
            words = (
                kept  # "Habit Tracker" stays whole: a phrase of ordinary words is a product name
            )
        phrase = " ".join(words)
        if len(words) == 1 and _ordinary_compound(words[0]):
            continue  # "Health-related", "Real-time": ordinary words joined by a hyphen
        if _EVIDENCE_LABEL.fullmatch(phrase):
            continue  # "E1": the label of an evidence block in the scorer prompt, not a name
        if words and len(phrase) >= 2:
            found.append((match.start(), phrase))
    found.extend((m.start(), m.group(0)) for m in _MIXED_CASE.finditer(text))
    for match in _CUE_NAME.finditer(text):
        word = match.group(1)
        before = text[max(0, match.start() - 24) : match.start()].lower()
        if dimension == "risk" and not word[0].isupper() and _MITIGATION_CUE.search(before):
            continue  # "mitigations such as proper consent": a risk claim lists rules, not products
        if word.lower() not in _GENERIC_AFTER_CUE:
            found.append((match.start(1), word))
    for match in _LOWER_CUE_NAME.finditer(text):
        word = match.group(1)
        low = word.lower()
        if low in _brand_words() and not (stack_ok and low in _STACK):
            found.append((match.start(1), word))
    seen: set[str] = set()
    ordered: list[str] = []
    for _, name in sorted(found):
        if name.lower() not in seen:
            seen.add(name.lower())
            ordered.append(name)
    return ordered


def _contains(haystack: str, needle: str) -> bool:
    body = r"\s+".join(re.escape(p) for p in needle.split())
    return re.search(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", haystack, re.IGNORECASE) is not None


def find_unsupported_entities(
    claim: str,
    evidence_texts: Iterable[str],
    card_names: Iterable[str | None],
    dimension: str | None = None,
    policy_card_names: Iterable[str | None] = (),
) -> list[str]:
    """Names in ``claim`` that appear in none of the evidence texts or card names.

    ``policy_card_names``: titles of cited policy pages ("US Code: FERPA, 20 USC 1232g"); the law
    or platform a policy page is named after may be used in a claim though the passage omits it.

    A card name counts only as a whole name or alias (``matches_any``), never as a haystack: a
    word inside "notion-enhancer/notion-enhancer" does not make "Notion" a KB card.
    """
    texts = [t for t in evidence_texts if t] + [t for t in policy_card_names if t]
    names = [n for n in card_names if n]
    return [
        e
        for e in extract_entities(claim, dimension)
        if not (any(_contains(t, e) for t in texts) or matches_any(e, names))
    ]
