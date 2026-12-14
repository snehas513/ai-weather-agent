
import json
import urllib.request
import urllib.error
from urllib.error import HTTPError
from exceptions import (
    TransientToolError,
    PermanentToolError,
    ExecutionTimeoutError
)
import time


def get_coordinates(city, timeout=30):
    if not city.strip():
        return {"success": False, "error": "City is missing"}

    url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=en&format=json"

    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            data = json.loads(response.read())

    except HTTPError as e:
        if e.code in (408, 429) or 500 <= e.code < 600:
            raise TransientToolError(str(e)) from e
        else:
            raise PermanentToolError(str(e)) from e

    except (TimeoutError, urllib.error.URLError) as error:
        raise TransientToolError(str(error)) from error

    except json.JSONDecodeError as error:
        raise TransientToolError(str(error)) from error

    if not data.get("results"):
        return {"success": False, "error": "City not found"}

    city_data = data["results"][0]

    return {
        "success": True,
        "city": city_data["name"],
        "latitude": city_data["latitude"],
        "longitude": city_data["longitude"]
    }


def get_weather(latitude, longitude, timeout=30):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={latitude}&longitude={longitude}&current=temperature_2m,relative_humidity_2m,wind_speed_10m&timezone=auto"

    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            data = json.loads(response.read())

    except HTTPError as e:
        if e.code in (408, 429) or 500 <= e.code < 600:
            raise TransientToolError(str(e)) from e
        else:
            raise PermanentToolError(str(e)) from e

    except (TimeoutError, urllib.error.URLError) as error:
        raise TransientToolError(str(error)) from error

    except json.JSONDecodeError as error:
        raise TransientToolError(str(error)) from error
    
    if "current" not in data:
        return {"success": False, "error": "Weather data not found"}

    current_data = data["current"]

    return {
        "success": True,
        "result": {
            "time": current_data["time"],
            "temperature": {
                "value": current_data["temperature_2m"],
                "unit": data["current_units"]["temperature_2m"]
            },
            "humidity": {
                "value": current_data["relative_humidity_2m"],
                "unit": data["current_units"]["relative_humidity_2m"]
            },
            "wind_speed": {
                "value": current_data["wind_speed_10m"],
                "unit": data["current_units"]["wind_speed_10m"]
            }
        }
    }


def get_weather_by_city(city, deadline):
    remaining = deadline - time.monotonic()

    if remaining <= 0:
        raise ExecutionTimeoutError("Execution deadline exceeded")

    coordinates = get_coordinates(city, timeout=remaining)

    if coordinates["success"]:
        remaining = deadline - time.monotonic()

        if remaining <= 0:
            raise ExecutionTimeoutError("Execution deadline exceeded")

        weather = get_weather(
            coordinates["latitude"],
            coordinates["longitude"],
            timeout=remaining
        )

        if weather["success"]:
            weather["result"]["city"] = coordinates["city"]

        return weather

    else:
        return coordinates


def calculator(a, b, operation):
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return {
            "success": False,
            "error": "Invalid arguments: a and b must be numbers"
        }

    if operation == "add":
        return {"success": True, "result": a + b}

    elif operation == "subtract":
        return {"success": True, "result": a - b}

    elif operation == "multiply":
        return {"success": True, "result": a * b}

    elif operation == "divide":
        if b == 0:
            return {"success": False, "error": "Cannot divide by zero"}

        return {"success": True, "result": a / b}

    else:
        return {"success": False, "error": "Unsupported operation"}


def convert_temperature(value, from_unit, to_unit):
    if value is None or from_unit is None or to_unit is None:
        return {"success": False, "error": "All arguments are required"}

    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return {"success": False, "error": "Value must be a number"}

    if not isinstance(from_unit, str) or not isinstance(to_unit, str):
        return {"success": False, "error": "Units must be strings"}

    from_unit = from_unit.lower()
    to_unit = to_unit.lower()

    if from_unit == "celsius" and to_unit == "fahrenheit":
        return {
            "success": True,
            "result": {
                "value": (value * 9 / 5) + 32,
                "unit": "fahrenheit"
            }
        }

    elif from_unit == "fahrenheit" and to_unit == "celsius":
        return {
            "success": True,
            "result": {
                "value": (value - 32) * 5 / 9,
                "unit": "celsius"
            }
        }

    elif from_unit == to_unit and from_unit in ["celsius", "fahrenheit"]:
        return {
            "success": True,
            "result": {
                "value": value,
                "unit": to_unit
            }
        }

    else:
        return {"success": False, "error": "Unsupported conversion"}
