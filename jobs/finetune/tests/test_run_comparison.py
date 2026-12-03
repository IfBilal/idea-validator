import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_comparison import split_by_label


def row(label: float | None) -> dict[str, object]:
    return {"meta": {"final_label": label}}


def test_numbers_and_abstentions_are_scored_separately() -> None:
    rows = [row(3.0), row(2.0), row(None), row(None), row(4.0)]
    outputs = [
        '{"score": 3.5}',  # within 1 of 3.0
        '{"score": null}',  # abstains where the label has a number: a miss
        '{"score": null}',  # abstains where the label does: agrees
        '{"score": 2.0}',  # a number where the label abstains: disagrees
        "not json",  # invalid: a miss, no agreement
    ]
    got = split_by_label(rows, outputs)
    assert got["rows_with_number"] == 3 and got["rows_with_abstain_label"] == 2
    assert got["mae_on_numbers"] == 0.5
    assert abs(got["within_1_on_numbers"] - 1 / 3) < 1e-9
    assert got["no_number_given_where_label_has_one"] == 2
    assert got["abstain_agreement_all_rows"] == 2 / 5


def test_two_parts_with_different_models_combine_and_a_repeated_model_is_refused() -> None:
    import pytest
    from combine_comparison import combine

    a = {
        "n_test": 2,
        "max_tokens": 800,
        "models": {"base": {"per_dimension": {}}},
        "raw_outputs": {"base": ["x"]},
    }
    b = {
        "n_test": 2,
        "max_tokens": 800,
        "models": {"hosted": {"per_dimension": {}}},
        "raw_outputs": {"hosted": ["y"]},
        "hosted_model": "m",
        "hosted_errors": [],
    }
    got = combine([a, b])
    assert set(got["models"]) == {"base", "hosted"} and got["hosted_model"] == "m"
    with pytest.raises(ValueError, match="two parts"):
        combine([a, a])
    with pytest.raises(ValueError, match="different test sets"):
        combine([a, {**b, "n_test": 3}])
