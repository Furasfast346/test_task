import pytest
from app.integrations.deribit import parse_index_price


@pytest.mark.parametrize("value", [0, -1, "NaN", "inf", None, True, "bad"])
def test_reject_invalid_quote(value):
    with pytest.raises(ValueError, match="btc_usd"):
        parse_index_price({"result": {"index_price": value}}, "btc_usd")


def test_parse_quote():
    assert parse_index_price({"result": {"index_price": "123.45"}}, "btc_usd") == 123.45


def test_missing_result():
    with pytest.raises(ValueError):
        parse_index_price({"error": "unavailable"}, "btc_usd")
