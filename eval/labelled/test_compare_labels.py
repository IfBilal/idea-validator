import pytest
from compare_labels import confusion, kappa


def test_identical_labels_agree_fully() -> None:
    a = ["GO", "NO-GO", "PIVOT", "INSUFFICIENT_EVIDENCE"]
    assert kappa(a, a) == (1.0, 1.0)


def test_chance_level_agreement_has_kappa_zero() -> None:
    a = ["GO", "GO", "NO-GO", "NO-GO"]
    b = ["GO", "NO-GO", "GO", "NO-GO"]
    observed, k = kappa(a, b)
    assert observed == 0.5 and k == pytest.approx(0.0)


def test_the_confusion_matrix_counts_human_rows_against_other_columns() -> None:
    m = confusion(["GO", "GO", "NO-GO"], ["GO", "PIVOT", "NO-GO"])
    assert m["GO"] == [1, 1, 0, 0] and m["NO-GO"] == [0, 0, 1, 0]
