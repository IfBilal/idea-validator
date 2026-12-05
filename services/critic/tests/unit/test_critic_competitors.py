import pytest

from svc_critic.services.competitors import extract_names, matches_any, names_competitors


def test_extracts_named_products_after_cue_phrases() -> None:
    names = extract_names("Competitors such as Notion and Todoist already exist.")
    assert names == ["Notion", "Todoist"]


def test_extracts_multiword_and_camelcase_names() -> None:
    assert extract_names("Students use Google Docs and GitHub for planning") == [
        "Google Docs",
        "GitHub",
    ]


def test_sentence_initial_words_are_not_names() -> None:
    assert extract_names("Students struggle. Planning is hard.") == []


def test_names_after_a_sentence_boundary_are_still_found_mid_sentence() -> None:
    assert extract_names("It is slow. Many switch to Trello instead.") == ["Trello"]


@pytest.mark.parametrize(
    "text",
    [
        "Posts on Hacker News and Reddit show demand",
        "In March the thread peaked",
        "On Monday users complained",
        "I think the idea is fine and I like it",
        "Product Hunt launches are rare",
    ],
)
def test_sources_dates_and_pronouns_are_not_competitors(text: str) -> None:
    assert extract_names(text) == []


def test_duplicates_are_removed_preserving_order() -> None:
    assert extract_names("like Notion, then Trello, then Notion again") == ["Notion", "Trello"]


@pytest.mark.parametrize(
    ("name", "kb", "expected"),
    [
        ("Notion", ["Notion"], True),
        ("notion", ["NOTION"], True),
        ("Notionn", ["Notion"], True),  # ratio 0.92
        ("Notely", ["Notion"], False),
        ("Trello", ["Notion", "Trello"], True),
        ("Trello", [], False),
        ("Google Docs", ["Google  Docs"], True),
    ],
)
def test_fuzzy_match_against_kb_names(name: str, kb: list[str], expected: bool) -> None:
    assert matches_any(name, kb) is expected


def test_fuzzy_threshold_boundary() -> None:
    # ratio("abcdefghij", "abcdefghix") == 0.9 -> accepted; one more edit -> rejected
    assert matches_any("Abcdefghij", ["Abcdefghix"])
    assert not matches_any("Abcdefghij", ["Abcdefghxx"])


@pytest.mark.parametrize(
    ("text", "dimension", "expected"),
    [
        ("Competitors like Notion exist", None, True),
        ("An alternative is Trello", None, True),
        ("Students want cheaper tools than Notion", "competition", True),
        ("Students use Notion daily", "differentiation", True),
        ("Students use Notion daily", "demand_pain", False),
        ("Students use Notion daily", None, False),
        ("Students are frustrated", "competition", False),
    ],
)
def test_competitor_check_applies_to_cues_or_competition_dimensions(
    text: str, dimension: str | None, expected: bool
) -> None:
    assert bool(names_competitors(text, dimension)) is expected


def test_a_github_owner_repo_card_is_known_by_its_repo_name() -> None:
    assert matches_any("Keyshade", ["keyshade-xyz/keyshade"])
    assert not matches_any("Passbolt", ["keyshade-xyz/keyshade"])


def test_a_titled_card_is_known_by_the_name_before_the_separator() -> None:
    assert matches_any("Blur", ["Blur \u2013 hide secrets in screenshots"])
    assert matches_any("Pgseal", ["Pgseal: schema drift guard"])
    assert not matches_any(
        "Secrets", ["Blur \u2013 hide secrets in screenshots"]
    )  # a middle word is not a name


def test_a_generic_acronym_is_not_a_competitor_name() -> None:
    assert extract_names("Existing tools like Keyshade offer an API and a CI check.") == [
        "Keyshade"
    ]


# ---- review of PR 127: aliases must not turn generic words into "KB cards" ----------------------
@pytest.mark.parametrize(
    "card", ["Show HN: my tool", "Ask HN: what do you use?", "Tell HN: a launch"]
)
def test_a_generic_hacker_news_prefix_is_not_an_alias(card: str) -> None:
    assert not matches_any("Show HN", [card]) or not matches_any("Ask HN", [card])
    assert not matches_any("Show HN", ["Show HN: my tool"])
    assert not matches_any("Ask HN", ["Ask HN: what do you use?"])
    assert not matches_any("Tell HN", ["Tell HN: a launch"])


def test_the_slash_alias_applies_only_to_owner_repo_names() -> None:
    assert matches_any("keyshade", ["keyshade-xyz/keyshade"])
    assert not matches_any("Apple", ["Google/Apple partnership"])
    assert not matches_any("Apple", ["Apple/Google and others/more"])


@pytest.mark.parametrize(
    ("name", "card", "ok"), [("Gos", "Go", False), ("Goo", "Go", False), ("Go", "Go", True)]
)
def test_short_names_must_match_exactly_not_fuzzily(name: str, card: str, ok: bool) -> None:
    assert matches_any(name, [card]) is ok


def test_longer_names_keep_the_fuzzy_tolerance_for_plurals_and_typos() -> None:
    assert matches_any("Keyshades", ["keyshade-xyz/keyshade"])


def test_evidence_labels_and_ids_are_not_competitors_but_a_real_name_next_to_them_is() -> None:
    # live dev set 2026-12-04: "(E1, E2)", "E8f3e1b92c0" (card_8f3e1b92#c0 without the '#') and the
    # heading word EVIDENCE were removed as unknown competitors
    assert extract_names("Several tools exist (E1, E2, E10) and see E8f3e1b92c0 in EVIDENCE.") == []
    # planted: a name that is not a card is still found, with or without a label next to it
    assert extract_names("The same is done by Asana (E1).") == ["Asana"]
    assert extract_names("Competitors such as Asana (E1) and Trello (E2).") == ["Asana", "Trello"]


def test_a_repo_named_like_a_domain_is_known_by_its_stem() -> None:
    # Live run D021: the card was "operational-co/operational.co" and the claim said "Operational"
    assert matches_any("Operational", ["operational-co/operational.co"])
    assert not matches_any("Operations", ["operational-co/operational.co"])


@pytest.mark.parametrize(
    "card", ["Notion, but for small teams", "Obsidian, but open source", "Notion, but free"]
)
def test_a_card_that_only_starts_with_a_famous_name_does_not_make_that_product_a_kb_card(
    card: str,
) -> None:
    # review of the C PR: "Notion, but for small teams" is not Notion
    name = card.split(",")[0]
    assert not matches_any(name, [card])


def test_a_comma_lead_counts_when_the_rest_describes_the_card_itself() -> None:
    assert matches_any("Kept", ["Kept, a local-first habit tracker"])
    assert matches_any("Marginnote", ["Marginnote, an app for readers"])
    assert matches_any("Typst", ["Typst, the markup typesetter"])
