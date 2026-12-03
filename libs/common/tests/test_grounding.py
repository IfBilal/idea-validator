from common.grounding import best_sentence, content_words


def test_content_words_drop_stopwords_short_words_and_plural_s() -> None:
    assert content_words("The students are struggling with schedules!") == {
        "student", "struggling", "schedule",
    }  # fmt: skip


def test_best_sentence_returns_the_share_and_the_sentence() -> None:
    score, sentence = best_sentence(
        "Notes export is slow", ["Other text. Exporting notes is slow and the export fails."]
    )
    assert sentence == "Exporting notes is slow and the export fails." and score >= 0.5


def test_nothing_in_common_or_empty_claim_scores_zero() -> None:
    assert best_sentence("Feasible within weekly hours", ["notes export is slow"])[0] == 0.0
    assert best_sentence("the of and", ["anything"]) == (0.0, "")
