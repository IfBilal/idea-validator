import pytest
from pydantic import ValidationError

from common.schemas import ClaimCheckRequest


@pytest.mark.parametrize("run_id", ["r", "run_0123456789ab", "x" * 64])
def test_a_sane_run_id_is_accepted(run_id: str) -> None:
    assert ClaimCheckRequest(run_id=run_id, claims=[]).run_id == run_id


@pytest.mark.parametrize("run_id", ["", "x" * 65, " "])
def test_an_empty_or_oversized_run_id_is_refused(run_id: str) -> None:
    with pytest.raises(ValidationError):
        ClaimCheckRequest(run_id=run_id, claims=[])
