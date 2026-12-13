from unittest.mock import patch

import pytest
import requests

from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.ApiClient import ApiClient


def test_ping_passes_host_as_one_argument():
    client = ApiClient("http://localhost")
    with (
        patch("shutil.which", return_value="/usr/bin/ping"),
        patch("subprocess.Popen") as popen,
    ):
        popen.return_value.wait.side_effect = [1, 0]
        assert client.ping("-untrusted host", 1)
        assert popen.call_count == 2
        popen.assert_called_with(
            ["/usr/bin/ping", "-c", "1", "-W", "3", "--", "-untrusted host"]
        )


def test_deposit_timeout():
    client = ApiClient("https://example.org/")
    with patch("requests.post", side_effect=requests.Timeout) as post:
        response = client.deposit("user", 0, 8.0)
        post.assert_called_once_with(
            "https://example.org/account/deposit",
            json={"login": "user", "session": 0, "amount": 8.0},
            timeout=10,
        )
        assert response.code == OperationResponse.CONNECTION_ERROR


@pytest.mark.parametrize("text", ["invalid", "0|2|!", "0|9|unknown", "0|1"])
def test_malformed_response(text):
    response = OperationResponse.from_string(text)
    assert response.code == OperationResponse.UNDEFINED_ERROR
    assert response.body == text


def test_nested_response_with_separator():
    text = "4|3|5|1|left|right"
    response = OperationResponse.from_string(text)
    assert response.to_result_string() == text
    assert "left|right" in str(response)
