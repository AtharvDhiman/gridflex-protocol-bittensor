import pytest

from scripts.testnet_preflight import funding_summary, registration_window


def test_testnet_registration_window_is_global_and_inclusive():
    assert registration_window(119, 100, 20)["blocks_remaining"] == 1
    assert not registration_window(119, 100, 20)["rate_limit_satisfied"]
    assert registration_window(120, 100, 20)["rate_limit_satisfied"]
    assert registration_window(1, 0, 100)["rate_limit_satisfied"]
    assert registration_window(120, 120, 0)["rate_limit_satisfied"]
    with pytest.raises(ValueError):
        registration_window(99, 100, 20)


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
