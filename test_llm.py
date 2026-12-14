import json
from unittest.mock import patch, MagicMock

from llm import call_llm
from urllib.error import HTTPError
import pytest

from exceptions import PermanentToolError, TransientToolError
from urllib.error import URLError

def test_call_llm_success():
    expected_response = {
        "message": {
            "content": "Hello!"
        }
    }

    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(expected_response).encode()
    mock_response.__enter__.return_value = mock_response

    with patch("llm.urllib.request.urlopen", return_value=mock_response):
        result = call_llm({"model": "qwen2.5:3b"})

    assert result == expected_response

def test_call_llm_http_400():
    error = HTTPError(
        url="http://localhost:11434/api/chat",
        code=400,
        msg="Bad Request",
        hdrs=None,
        fp=None
    )

    with patch("llm.urllib.request.urlopen", side_effect=error):
        with pytest.raises(PermanentToolError):
            call_llm({"model": "qwen2.5:3b"})

def test_call_llm_http_500():
    error = HTTPError(
        url="http://localhost:11434/api/chat",
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=None
    )

    with patch("llm.urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            call_llm({"model": "qwen2.5:3b"})

def test_call_llm_connection_error():
    error = URLError("Connection refused")

    with patch("llm.urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            call_llm({"model": "qwen2.5:3b"})

def test_call_llm_timeout():
    with patch(
        "llm.urllib.request.urlopen",
        side_effect=TimeoutError("Request timed out")
    ):
        with pytest.raises(TransientToolError):
            call_llm({"model": "qwen2.5:3b"})

def test_call_llm_invalid_json():
    mock_response = MagicMock()
    mock_response.read.return_value = b"invalid json"
    mock_response.__enter__.return_value = mock_response

    with patch("llm.urllib.request.urlopen", return_value=mock_response):
        with pytest.raises(TransientToolError):
            call_llm({"model": "qwen2.5:3b"})