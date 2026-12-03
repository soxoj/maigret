import pytest

from utils.site_check import parse_headers_arg


def test_parse_headers_arg_accepts_a_json_object():
    assert parse_headers_arg('{"Cookie": "a=b"}') == {"Cookie": "a=b"}


def test_parse_headers_arg_rejects_broken_json():
    with pytest.raises(ValueError, match="not valid JSON"):
        parse_headers_arg("{not json")


@pytest.mark.parametrize("value", ['["a"]', '"a"', "1", "null"])
def test_parse_headers_arg_rejects_non_objects(value):
    with pytest.raises(ValueError, match="must be a JSON object"):
        parse_headers_arg(value)
