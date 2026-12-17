from tools import calculator, convert_temperature, get_weather, get_coordinates, get_weather_by_city
from unittest.mock import patch, MagicMock
import json
import urllib
from urllib.error import HTTPError
import pytest
from exceptions import TransientToolError, ExecutionTimeoutError, PermanentToolError

def test_calculator_add():
    result = calculator(10, 5, "add")

    assert result["success"] is True
    assert result["result"] == 15

def test_calculator_subtract():
    result = calculator(10, 5, "subtract")

    assert result["success"] is True
    assert result["result"] == 5

def test_calculator_multiply():
    result = calculator(10, 5, "multiply")

    assert result["success"] is True
    assert result["result"] == 50

def test_calculator_divide():
    result = calculator(10, 5, "divide")

    assert result["success"] is True
    assert result["result"] == 2

def test_calculator_divide_by_zero():
    result = calculator(10, 0, "divide")

    assert result["success"] is False
    assert result["error"] == "Cannot divide by zero"

def test_calculator_invalid_arguments():
    result = calculator("10", 5, "add")

    assert result["success"] is False
    assert result["error"] == "Invalid arguments: a and b must be numbers"

def test_calculator_unsupported_operation():
    result = calculator(10, 5, "modulus")

    assert result["success"] is False
    assert result["error"] == "Unsupported operation"

def test_convert_temperature_required_arguments():
    result = convert_temperature(None, "celsius", "fahrenheit")

    assert result["success"] is False
    assert result["error"] == "All arguments are required"

def test_convert_temperature_invalid_arguments():
    result = convert_temperature("100", "celsius", "fahrenheit")

    assert result["success"] is False
    assert result["error"] == "Value must be a number"

def test_convert_temperature_invalid_units():
    result = convert_temperature(100, 10, "fahrenheit")

    assert result["success"] is False
    assert result["error"] == "Units must be strings"

def test_convert_temperature_celsius_to_fahrenheit():
    result = convert_temperature(100, "celsius", "fahrenheit")
    assert result["success"] is True
    assert result["result"]["value"] == 212.0
    assert result["result"]["unit"] == "fahrenheit"

def test_convert_temperature_fahrenheit_to_celsius():
    result = convert_temperature(212, "fahrenheit", "celsius")

    assert result["success"] is True
    assert result["result"]["value"] == 100.0
    assert result["result"]["unit"] == "celsius"

def test_convert_temperature_same_unit_conversion():
    result = convert_temperature(100, "celsius", "celsius")

    assert result["success"] is True
    assert result["result"]["value"] == 100.0
    assert result["result"]["unit"] == "celsius"

def test_convert_temperature_unsupported_conversion():
    result = convert_temperature(212, "fahrenheit", "kelvin")

    assert result["success"] is False
    assert result["error"] == "Unsupported conversion"

def test_convert_temperature_boolean_value():
    result = convert_temperature(True, "celsius", "fahrenheit")

    assert result["success"] is False
    assert result["error"] == "Value must be a number"

mock_api_response = {
    "current": {
        "time": "2026-12-14T12:15",
        "interval": 900,
        "temperature_2m": 29.8,
        "relative_humidity_2m": 34,
        "wind_speed_10m": 6.3
    },
    "current_units": {
        "temperature_2m": "°C",
        "relative_humidity_2m": "%",
        "wind_speed_10m": "km/h"
    }
}

def test_get_weather_success():
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(mock_api_response).encode("utf-8")
    mock_response.__enter__.return_value = mock_response

    with patch("urllib.request.urlopen", return_value=mock_response) as mock_urlopen:
        result = get_weather(12.97, 77.59)

        mock_urlopen.assert_called_once()
        args, kwargs = mock_urlopen.call_args

        assert "latitude=12.97" in args[0]
        assert "longitude=77.59" in args[0]

    assert result["success"] is True
    assert result["result"]["time"] == "2026-12-14T12:15"
    assert result["result"]["temperature"]["value"] == 29.8
    assert result["result"]["temperature"]["unit"] == "°C"
    assert result["result"]["humidity"]["value"] == 34
    assert result["result"]["humidity"]["unit"] == "%"
    assert result["result"]["wind_speed"]["value"] == 6.3
    assert result["result"]["wind_speed"]["unit"] == "km/h"

def test_get_weather_missing_current_data():
    mock_api_response = {"error": "Weather data unavailable"}

    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(mock_api_response).encode("utf-8")
    mock_response.__enter__.return_value = mock_response

    with patch("urllib.request.urlopen", return_value=mock_response):
        result = get_weather(12.97, 77.59)

    assert result["success"] is False
    assert result["error"] == "Weather data not found"

def test_get_weather_transient_http_error():
    error = HTTPError(
        url="https://api.open-meteo.com",
        code=503,
        msg="Service Unavailable",
        hdrs=None,
        fp=None
    )

    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            get_weather(12.97, 77.59)

def test_get_weather_permanent_http_error():
    error = HTTPError(
            url="https://api.open-meteo.com",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=None
        )
    
    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(PermanentToolError):
            get_weather(12.97, 77.59)

def test_get_weather_timeout():
    error = TimeoutError("Request timed out")
    
    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            get_weather(12.97, 77.59)

def test_get_weather_url_error():
    error = urllib.error.URLError("Connection failed")
    
    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            get_weather(12.97, 77.59)

mock_coordinates_response = {
    "results": [
        {
            "name": "Bengaluru",
            "latitude": 12.97,
            "longitude": 77.59
        }
    ]
}

def test_get_coordinates_empty_city():
    result = get_coordinates("")

    assert result["success"] is False
    assert result["error"] == "City is missing"

def test_get_coordinates_whitespace_city():
    result = get_coordinates("   ")

    assert result["success"] is False
    assert result["error"] == "City is missing"

def test_get_coordinates_success():
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        mock_coordinates_response
    ).encode("utf-8")
    mock_response.__enter__.return_value = mock_response

    with patch("urllib.request.urlopen", return_value=mock_response) as mock_urlopen:
        result = get_coordinates("Bengaluru")

    assert result["success"] is True
    assert result["city"] == "Bengaluru"
    assert result["latitude"] == 12.97
    assert result["longitude"] == 77.59
    mock_urlopen.assert_called_once()

    args, kwargs = mock_urlopen.call_args
    assert "name=Bengaluru" in args[0]

def test_get_coordinates_city_not_found():
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        {"results": []}
    ).encode("utf-8")
    mock_response.__enter__.return_value = mock_response

    with patch("urllib.request.urlopen", return_value=mock_response):
        result = get_coordinates("UnknownCity")

    assert result["success"] is False
    assert result["error"] == "City not found"

def test_get_coordinates_transient_http_error():
    error = HTTPError(
        url="https://geocoding-api.open-meteo.com",
        code=503,
        msg="Service Unavailable",
        hdrs=None,
        fp=None
    )

    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            get_coordinates("Bengaluru")

def test_get_coordinates_permanent_http_error():
    error = HTTPError(
        url="https://geocoding-api.open-meteo.com",
        code=404,
        msg="Not Found",
        hdrs=None,
        fp=None
    )

    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(PermanentToolError):
            get_coordinates("Bengaluru")

def test_get_coordinates_timeout():
    error = TimeoutError("Request timed out")

    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            get_coordinates("Bengaluru")

def test_get_coordinates_url_error():
    error = urllib.error.URLError("Connection failed")

    with patch("urllib.request.urlopen", side_effect=error):
        with pytest.raises(TransientToolError):
            get_coordinates("Bengaluru")

def test_get_weather_by_city_success():
    mock_coordinates = {
        "success": True,
        "city": "Bengaluru",
        "latitude": 12.97,
        "longitude": 77.59
    }

    mock_weather = {
        "success": True,
        "result": {
            "time": "2026-12-14T12:15",
            "temperature": {"value": 29.8, "unit": "°C"},
            "humidity": {"value": 34, "unit": "%"},
            "wind_speed": {"value": 6.3, "unit": "km/h"}
        }
    }

    with patch("tools.get_coordinates", return_value=mock_coordinates) as mock_get_coordinates, \
        patch("tools.get_weather", return_value=mock_weather) as mock_get_weather, \
        patch("tools.time.monotonic", return_value=100):
            result = get_weather_by_city("Bengaluru", deadline=110)

    assert result["success"] is True
    assert result["result"]["city"] == "Bengaluru"
    assert result["result"]["temperature"]["value"] == 29.8

def test_get_weather_by_city_not_found():
    mock_coordinates = {
        "success": False,
        "error": "City not found"
    }

    with patch("tools.get_coordinates", return_value=mock_coordinates) as mock_get_coordinates, \
        patch("tools.get_weather") as mock_get_weather, \
        patch("tools.time.monotonic", return_value=100):
            result = get_weather_by_city("UnknownCity", deadline=110)

            mock_get_weather.assert_not_called()

    assert result["success"] is False
    assert result["error"] == "City not found"

def test_get_weather_by_city_coordinates_failure():
    with patch(
        "tools.get_coordinates",
        side_effect=TransientToolError("Geocoding service unavailable")
    ) as mock_get_coordinates, \
            patch("tools.get_weather") as mock_get_weather, \
            patch("tools.time.monotonic", return_value=100):
                with pytest.raises(TransientToolError):
                    get_weather_by_city("Bengaluru", deadline=110)
                
                mock_get_weather.assert_not_called()

def test_get_weather_by_city_weather_failure():
    mock_coordinates = {
        "success": True,
        "city": "Bengaluru",
        "latitude": 12.97,
        "longitude": 77.59
    }

    with patch("tools.get_coordinates", return_value=mock_coordinates) as mock_get_coordinates, \
        patch(
            "tools.get_weather",
            side_effect=TransientToolError("Weather service unavailable")
        ) as mock_get_weather, \
        patch("tools.time.monotonic", return_value=100):

            with pytest.raises(TransientToolError):
                get_weather_by_city("Bengaluru", deadline=110)

            mock_get_coordinates.assert_called_once()
                        
def test_get_weather_by_city_deadline_expired():
    with patch("tools.get_coordinates") as mock_get_coordinates, \
         patch("tools.get_weather") as mock_get_weather, \
         patch("tools.time.monotonic", return_value=100):
        
        with pytest.raises(ExecutionTimeoutError):
            get_weather_by_city("Bengaluru", deadline=90)

        mock_get_coordinates.assert_not_called()
        mock_get_weather.assert_not_called()

def test_get_weather_by_city_deadline_expires_between_calls():          
    mock_coordinates = {
        "success": True,
        "city": "Bengaluru",
        "latitude": 12.97,
        "longitude": 77.59
    }

    with patch("tools.get_coordinates", return_value=mock_coordinates) as mock_get_coordinates, \
     patch("tools.get_weather") as mock_get_weather, \
     patch("tools.time.monotonic", side_effect=[100, 120]):
        with pytest.raises(ExecutionTimeoutError):
            get_weather_by_city("Bengaluru", deadline=110)

        mock_get_coordinates.assert_called_once()
        mock_get_weather.assert_not_called()