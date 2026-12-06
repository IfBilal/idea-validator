"""Hard rule 2: no product or company may be named unless the cited evidence names it too."""

from collections.abc import Sequence

import pytest

from common.schemas import Claim, ClaimCheckRequest
from svc_critic.models.evidence import EvidenceRecord
from svc_critic.services.claims import ClaimChecker
from svc_critic.services.entailment import LexicalOverlapJudge
from svc_critic.services.entities import find_unsupported_entities

TRELLO = "card_aaaaaaaa#c1"
BODY = "Trello charges $10 per user monthly."


class Source:
    def __init__(self, records: dict[str, EvidenceRecord]) -> None:
        self.records = records

    async def fetch_evidence(self, ids: Sequence[str]) -> dict[str, EvidenceRecord]:
        return {i: self.records[i] for i in ids if i in self.records}


def checker(body: str = BODY, name: str | None = "Trello") -> ClaimChecker:
    record = EvidenceRecord(evidence_id=TRELLO, card_name=name, text=body)
    return ClaimChecker(Source({TRELLO: record}), LexicalOverlapJudge())


async def check(text: str, dimension: str | None = None, **kw: str) -> tuple[bool, str]:
    claim = Claim(claim_id="c1", text=text, evidence_ids=[TRELLO], dimension=dimension)
    (r,) = (await checker(**kw).check(ClaimCheckRequest(run_id="r", claims=[claim]))).results
    return r.supported, r.reason


# ---- the reproduced defect, exactly as reported
@pytest.mark.parametrize("dimension", [None, "feasibility", "competition", "demand_pain"])
async def test_a_claim_about_another_product_is_not_supported_by_a_quote_about_trello(
    dimension: str | None,
) -> None:
    supported, reason = await check("Asana charges $10 per user monthly.", dimension)
    assert supported is False
    assert "Asana" in reason


@pytest.mark.parametrize(
    "text",
    [
        "competitors like asana charge $10 per user monthly",
        "Competitors such as Asana charge $10 per user monthly.",
        "alternatives including jira charge $10 per user monthly",
        "Tools versus jira charge $10 per user monthly",
    ],
)
async def test_brands_named_after_a_competition_cue_are_checked_even_in_lowercase(
    text: str,
) -> None:
    supported, reason = await check(text)
    assert supported is False
    assert "not in" in reason


# ---- the same claims about the cited product still pass
@pytest.mark.parametrize(
    "text",
    [
        "Trello charges $10 per user monthly.",
        "trello charges $10 per user monthly",
        "TRELLO charges $10 per user monthly.",
        "Competitors like Trello charge $10 per user monthly.",
    ],
)
async def test_claims_naming_only_the_cited_product_are_supported(text: str) -> None:
    supported, reason = await check(text)
    assert (supported, reason) == (True, "ok")


async def test_a_name_that_appears_in_the_evidence_text_but_not_the_card_name_is_fine() -> None:
    body = "Asana and Trello both charge $10 per user monthly."
    assert await check("Asana charges $10 per user monthly.", body=body, name="Trello") == (
        True,
        "ok",
    )


async def test_every_unknown_name_is_reported() -> None:
    _, reason = await check("Asana and Jira charge $10 per user monthly.")
    assert "Asana" in reason and "Jira" in reason


# ---- ordinary text must not be rejected for capital letters alone
@pytest.mark.parametrize(
    "text",
    [
        "Users pay $10 per user monthly.",
        "Most teams pay $10 per user monthly.",
        "The tool charges $10 per user monthly.",
        "In 2025 Trello charges $10 per user monthly.",
        "Trello charges $10 per user monthly via the API.",
        "On Monday Trello charges $10 per user monthly.",
    ],
)
async def test_common_words_dates_and_acronyms_are_not_mistaken_for_brands(text: str) -> None:
    supported, reason = await check(text)
    assert supported is True, reason


# ---- unit level
def test_the_helper_compares_against_card_names_and_every_evidence_text() -> None:
    assert find_unsupported_entities("Asana is pricey.", ["Trello is cheap."], ["Trello"]) == [
        "Asana"
    ]
    assert find_unsupported_entities("Asana is pricey.", ["Trello is cheap."], ["Asana"]) == []
    assert find_unsupported_entities("Asana is pricey.", ["asana is pricey too."], []) == []


def test_matching_is_whole_word_not_substring() -> None:
    assert find_unsupported_entities("Cal charges more.", ["Calendly charges more."], []) == ["Cal"]


def test_multi_word_names_must_appear_as_a_phrase() -> None:
    assert find_unsupported_entities("Google Docs is free.", ["Docs are free."], []) == [
        "Google Docs"
    ]
    assert find_unsupported_entities("Google Docs is free.", ["Google Docs is free."], []) == []


def test_camel_case_and_mixed_case_brands_count_even_at_the_sentence_start() -> None:
    assert find_unsupported_entities("GitHub is free.", ["Trello is free."], []) == ["GitHub"]
    assert find_unsupported_entities("iPhone sales rose.", ["Sales rose."], []) == ["iPhone"]


def test_the_result_is_deduplicated_and_ordered() -> None:
    claim = "Asana beats Jira, and Asana beats Zoho."
    assert find_unsupported_entities(claim, ["nothing"], []) == ["Asana", "Jira", "Zoho"]


def test_empty_inputs_are_safe() -> None:
    assert find_unsupported_entities("", [], []) == []
    assert find_unsupported_entities("no names here", [], []) == []


# ---- ordinary words that merely start a sentence are not brands (found on the first real run) -----
@pytest.mark.parametrize(
    "text",
    [
        "Effort fits within the available hours.",
        "Detecting API keys in commits is a local check.",
        "Teaches Git hygiene to students.",
        "Requires only a laptop and Python.",
        "Scanning APIs and PDFs is out of scope.",
    ],
)
def test_a_capitalised_ordinary_word_at_the_start_of_a_sentence_is_not_a_name(text: str) -> None:
    evidence = ["a note about hooks, Git and Python"]
    assert find_unsupported_entities(text, evidence, []) == []


@pytest.mark.parametrize("text", ["Asana charges $10.", "Zoom charges $10.", "Notion charges $10."])
def test_a_product_at_the_start_of_a_sentence_is_still_checked(text: str) -> None:
    assert find_unsupported_entities(text, ["Trello charges $10."], ["Trello"]) == [text.split()[0]]


def test_plural_acronyms_are_acronyms() -> None:
    assert find_unsupported_entities("Most APIs and PDFs are fine.", ["x"], []) == []


# ---- review of #112: the sentence-initial exemption must not open a hole in hard rule 2 ----------
@pytest.mark.parametrize(
    "text",
    [
        "Buffer charges $5.",
        "Medium charges $5.",
        "Gitlab charges $5.",
        "Later charges $5.",
        "Focus charges $5.",
        "Threads charges $5.",
        "Remember charges $5.",
    ],
)
def test_ordinary_looking_product_names_stay_checked_at_the_start_of_a_sentence(text: str) -> None:
    assert find_unsupported_entities(text, ["Trello charges $5."], ["Trello"]) != []


@pytest.mark.parametrize("text", ["Habit Tracker charges $5.", "Focus Keeper charges $5."])
def test_multi_word_product_names_made_of_ordinary_words_are_still_checked(text: str) -> None:
    assert find_unsupported_entities(text, ["Trello charges $5."], ["Trello"]) != []


def test_every_brand_word_is_never_ordinary() -> None:
    from importlib import resources

    lines = (resources.files("svc_critic") / "data" / "brand_words.txt").read_text().splitlines()
    words = [w.strip() for w in lines if w.strip() and not w.startswith("#")]
    assert len(words) >= 40
    for word in words:
        assert find_unsupported_entities(f"{word.title()} charges $5.", ["x"], []) != [], word


def test_the_vocabulary_file_is_exactly_what_the_build_script_makes_from_the_snapshot() -> None:
    """Reproducible, and the script excludes every rare word that appears in a card name."""
    import gzip
    import importlib.util
    import json
    import re
    from importlib import resources
    from pathlib import Path

    root = Path(__file__).resolve().parents[4]
    spec = importlib.util.spec_from_file_location("bcw", root / "scripts" / "build_common_words.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    snapshot = module.VOCAB_SNAPSHOT
    with gzip.open(snapshot, "rt", encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle]
    texts = [f"{r['name']}. {r['text']}" for r in rows]
    names = frozenset(w.lower() for r in rows for w in re.findall(r"[A-Za-z]{3,}", r["name"]))
    shipped = (resources.files("svc_critic") / "data" / "common_words.txt").read_text().split()
    assert shipped == module.build(texts, names)


def test_the_students_own_stack_is_not_an_unsupported_product_name() -> None:
    assert (
        find_unsupported_entities(
            "A new domain for the student's Python and React stack.",
            ["Secret scanning is a CI task."],
            [],
            dimension="feasibility",
        )
        == []
    )


def test_an_evidence_block_label_is_not_a_name() -> None:
    assert find_unsupported_entities("The leaks recur (E1, E4).", ["Leaked keys recur."], []) == []


# ---- review of PR 127: loosening the matching must not open a hole in hard rule 2 ------------------
@pytest.mark.parametrize(
    "text",
    [
        "Kubernetes is a rival",
        "Docker charges $5 a month.",
        "Git is a competitor",
        "Postgres already does this.",
        "Docker Compose charges $5.",
        "Python Anywhere charges $5.",
        "Flask Admin charges $5.",
    ],
)
@pytest.mark.parametrize("dimension", ["competition", "differentiation", "demand_pain", None])
def test_a_stack_word_is_still_checked_outside_the_students_own_skills(
    text: str, dimension: str | None
) -> None:
    out = find_unsupported_entities(text, ["a note about nothing"], [], dimension=dimension)
    assert out, f"{text!r} must be reported"


def test_a_stack_word_phrase_is_kept_whole_not_trimmed_to_the_generic_rest() -> None:
    assert find_unsupported_entities("Docker Compose charges $5.", ["x"], []) == ["Docker Compose"]
    assert find_unsupported_entities("Python Anywhere charges $5.", ["x"], []) == [
        "Python Anywhere"
    ]
    # a generic leftover in the evidence must not rescue the real product
    assert find_unsupported_entities("Docker Desktop charges $5.", ["the Desktop app"], []) == [
        "Docker Desktop"
    ]


@pytest.mark.parametrize("dimension", ["feasibility", "learning"])
def test_the_students_own_stack_words_are_fine_in_profile_dimension_claims(dimension: str) -> None:
    text = "You already know Python and Docker, and Postgres is familiar."
    assert find_unsupported_entities(text, ["x"], [], dimension=dimension) == []


@pytest.mark.parametrize("dimension", ["feasibility", "learning"])
def test_even_in_a_profile_claim_a_phrase_with_a_real_product_word_is_checked(
    dimension: str,
) -> None:
    out = find_unsupported_entities("Python Anywhere charges $5.", ["x"], [], dimension=dimension)
    assert out == ["Python Anywhere"]


@pytest.mark.parametrize(
    ("text", "card"),
    [
        ("Notion charges $10 a month.", "notion-enhancer/notion-enhancer"),
        ("Buffer charges $10.", "bufferapp/buffer-js"),
        ("Apple charges $10.", "Google/Apple partnership"),
    ],
)
def test_a_name_cannot_ride_on_a_similar_card_name(text: str, card: str) -> None:
    assert find_unsupported_entities(text, ["x"], [card]), text


@pytest.mark.parametrize(
    ("text", "card"),
    [
        ("Keyshade charges $5.", "keyshade-xyz/keyshade"),
        ("Blur charges $5.", "Blur - hide secrets in screenshots"),
        ("Notion Calendar charges $5.", "Notion Calendar"),
        ("notion-enhancer charges $5.", "notion-enhancer/notion-enhancer"),
    ],
)
def test_the_real_aliases_of_a_card_still_count(text: str, card: str) -> None:
    assert find_unsupported_entities(text, ["x"], [card]) == []


@pytest.mark.parametrize(
    "claim",
    [
        "Users prefer notion over spreadsheets.",
        "They use trello instead.",
        "The leader is asana.",
        "It competes with docker.",
        "Switch to notion for notes.",
    ],
)
def test_a_lowercase_product_name_after_a_picking_verb_needs_evidence(claim: str) -> None:
    # judgment-day audit M1: the capital-letter heuristic let these through
    assert find_unsupported_entities(claim, ["Teams track tasks."], []) != []


@pytest.mark.parametrize(
    "claim",
    ["Users prefer simple tools.", "Many use cases exist.", "It competes with existing tools."],
)
def test_ordinary_words_after_those_verbs_are_not_names(claim: str) -> None:
    assert find_unsupported_entities(claim, ["x"], []) == []


def test_a_lowercase_product_named_by_the_evidence_is_supported() -> None:
    assert (
        find_unsupported_entities("Users prefer trello.", ["Many teams prefer trello boards."], [])
        == []
    )


@pytest.mark.parametrize("dimension", ["feasibility", "learning"])
def test_a_stack_tool_named_in_a_profile_claim_is_not_a_competitor(dimension: str) -> None:
    # regression guard for the lowercase-name rule: the student's own stack is not a product claim
    assert find_unsupported_entities("The student already uses docker.", ["x"], [], dimension) == []


def test_the_same_stack_tool_in_a_market_claim_still_needs_evidence() -> None:
    claim = "Users prefer docker over spreadsheets."
    assert find_unsupported_entities(claim, ["x"], [], "demand_pain") != []


# ---- #271: discourse words are not names; invented facts about a named product stay removed
@pytest.mark.parametrize("word", ["However", "Additionally", "Moreover", "Therefore"])
def test_discourse_words_that_start_a_sentence_are_not_product_names(word: str) -> None:
    from svc_critic.services.entities import extract_entities

    assert extract_entities(f"A tool exists. {word}, it charges ten dollars.") == []


TAIL = ", and a tool converts notes into clean markdown files for students"


@pytest.mark.parametrize(
    ("claim", "dimension"),
    [
        ("Students hate Notion because it deleted their files", "demand_pain"),
        ("Notion lacks any export", "demand_pain"),
        ("Notion shut down last year", "demand_pain"),
        ("Asana bans third party tools", "risk"),
        ("Notion charges twenty dollars per seat", "demand_pain"),
        ("Developers hate that Notion exports pages to broken Markdown", "demand_pain"),
        ("Notion exports pages to Markdown badly for developers", "demand_pain"),
        ("Notion leaked user data in a breach", "risk"),
    ],
)
async def test_planted_invented_facts_about_a_named_product_are_removed(
    claim: str, dimension: str
) -> None:
    supported, _ = await check(claim + TAIL, dimension, body="A tool that converts notes.")
    assert supported is False, claim


def test_evidence_ids_are_not_names_but_an_invented_product_still_is() -> None:
    from svc_critic.services.entities import extract_entities

    assert extract_entities("The effort fits (E8f3e1b92c0, E8f3e1b92c1, E3) per EVIDENCE.") == []
    assert extract_entities("Asana (E8f3e1b92c0) charges $10.") == ["Asana"]


def test_a_risk_claim_may_name_the_law_a_cited_policy_page_is_titled_after() -> None:
    # Live run, tag 22e8082: the FERPA passage never repeats "FERPA", the page title does
    claim = "The product deals with student records under regulations like FERPA."
    title = "US Code: FERPA, 20 USC 1232g (student education records, schools)"
    passage = "personal information shall only be transferred to a third party on the condition of consent."
    assert (
        find_unsupported_entities(claim, [passage], [title], "risk", policy_card_names=[title])
        == []
    )
    # a market card named like that does not give the same freedom
    assert find_unsupported_entities(claim, [passage], ["ferpa-tool/ferpa-tool"], "risk") == [
        "FERPA"
    ]


def test_a_lower_case_word_after_such_as_is_not_a_product_in_a_risk_claim() -> None:
    claim = "A moderate concern with known mitigations such as proper consent and secure storage."
    assert find_unsupported_entities(claim, ["consent and storage"], [], "risk") == []


def test_after_a_competitor_cue_a_lower_case_name_is_still_a_name_in_a_risk_claim() -> None:
    claim = "Competitors such as notion handle the privacy rules for you."
    assert "notion" in [
        e.lower() for e in find_unsupported_entities(claim, ["consent and storage"], [], "risk")
    ]


def test_a_risk_claim_naming_a_product_the_evidence_never_names_is_removed() -> None:
    claim = "Stripe will take care of the payment rules."
    assert find_unsupported_entities(claim, ["Personal data must be protected."], [], "risk") == [
        "Stripe"
    ]


def test_a_lower_case_name_after_tools_such_as_is_still_a_name_in_a_risk_claim() -> None:
    claim = "Tools such as notion already dominate."
    assert "notion" in [
        e.lower() for e in find_unsupported_entities(claim, ["consent and storage"], [], "risk")
    ]
    claim = "Apps such as notion already dominate."
    assert "notion" in [
        e.lower() for e in find_unsupported_entities(claim, ["consent and storage"], [], "risk")
    ]


@pytest.mark.parametrize(
    "word", ["Specifically", "Particularly", "Generally", "Typically", "Notably", "Currently"]
)
def test_sentence_opening_adverb_is_not_a_name(word: str) -> None:
    """Seen live on 2026-12-06: "Specifically, ..." removed a competition claim as "name not in cited evidence"."""
    claim = f"{word}, several open-source tools already cover this job."
    assert find_unsupported_entities(claim, ["Several open-source tools cover this job."], []) == []


def test_a_real_name_after_an_adverb_is_still_checked() -> None:
    claim = "Specifically, Notion already covers this job."
    assert find_unsupported_entities(claim, ["Several open-source tools cover this job."], []) == [
        "Notion"
    ]
