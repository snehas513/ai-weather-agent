import json
from unittest.mock import patch, MagicMock

from llm import call_llm
from urllib.error import HTTPError
import pytest

from config import MAX_RETRIES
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
        result = call_llm("Hello")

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
            call_llm("Hello")

def test_call_llm_http_500():
    error = HTTPError(
        url="https://api.groq.com/openai/v1/chat/completions",
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=None
    )

    with patch("llm.urllib.request.urlopen", side_effect=error) as mock_urlopen, \
         patch("llm.time.sleep") as mock_sleep:

        with pytest.raises(TransientToolError):
            call_llm("Hello")

    assert mock_urlopen.call_count == MAX_RETRIES + 1
    assert mock_sleep.call_count == MAX_RETRIES

def test_call_llm_connection_error():
    error = URLError("Connection refused")

    with patch("llm.urllib.request.urlopen", side_effect=error) as mock_urlopen, \
         patch("llm.time.sleep") as mock_sleep:

        with pytest.raises(TransientToolError):
            call_llm("Hello")

    assert mock_urlopen.call_count == MAX_RETRIES + 1
    assert mock_sleep.call_count == MAX_RETRIES

def test_call_llm_timeout():
    with patch(
        "llm.urllib.request.urlopen",
        side_effect=TimeoutError("Request timed out")
    ) as mock_urlopen, patch("llm.time.sleep") as mock_sleep:

        with pytest.raises(TransientToolError):
            call_llm("Hello")

    assert mock_urlopen.call_count == MAX_RETRIES + 1
    assert mock_sleep.call_count == MAX_RETRIES

def test_call_llm_invalid_json():
    mock_response = MagicMock()
    mock_response.read.return_value = b"invalid json"
    mock_response.__enter__.return_value = mock_response

    with patch(
        "llm.urllib.request.urlopen",
        return_value=mock_response
    ) as mock_urlopen, patch("llm.time.sleep") as mock_sleep:

        with pytest.raises(TransientToolError):
            call_llm("Hello")

    assert mock_urlopen.call_count == MAX_RETRIES + 1
    assert mock_sleep.call_count == MAX_RETRIES

def test_call_llm_retries_then_succeeds():
    error = HTTPError(
        url="https://api.groq.com/openai/v1/chat/completions",
        code=429,
        msg="Too Many Requests",
        hdrs=None,
        fp=None
    )

    expected_response = {"choices": [{"message": {"content": "Hello!"}}]}

    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(expected_response).encode()
    mock_response.__enter__.return_value = mock_response

    with patch(
        "llm.urllib.request.urlopen",
        side_effect=[error, mock_response]
    ) as mock_urlopen, patch("llm.time.sleep") as mock_sleep:

        result = call_llm("Hello")

    assert result == expected_response
    assert mock_urlopen.call_count == 2
    assert mock_sleep.call_count == 1

def test_call_llm_http_429_retry_exhausted():
    error = HTTPError(
        url="https://api.groq.com/openai/v1/chat/completions",
        code=429,
        msg="Too Many Requests",
        hdrs=None,
        fp=None
    )

    with patch(
        "llm.urllib.request.urlopen",
        side_effect=error
    ) as mock_urlopen, patch("llm.time.sleep") as mock_sleep:

        with pytest.raises(TransientToolError):
            call_llm("Hello")

    assert mock_urlopen.call_count == MAX_RETRIES + 1
    assert mock_sleep.call_count == MAX_RETRIES