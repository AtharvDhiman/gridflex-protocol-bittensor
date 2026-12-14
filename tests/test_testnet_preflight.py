import pytest

from scripts.testnet_preflight import funding_summary


def test_registration_cost_alone_is_not_enough():
    result = funding_summary(1_000_000_000, 1_000_000_000, 1_731_779, 500, [])
    assert result["target_balance_rao"] == 1_001_732_279
    assert result["shortfall_rao"] == 1_732_279
    assert not result["covers_estimate"]


def test_exact_balance_is_distinct_from_sdk_permission():
    result = funding_summary(900, 925, 20, 5, ["rate limited"])
    assert result["covers_estimate"]
    assert result["shortfall_rao"] == 0
    assert result["sdk_blocks"] == ["rate limited"]


@pytest.mark.parametrize("fee", [None, -1, 1.5, False])
def test_invalid_fee_is_never_treated_as_free(fee):
    with pytest.raises(ValueError):
        funding_summary(100, 500, fee, 1, [])
