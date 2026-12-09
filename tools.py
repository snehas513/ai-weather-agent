import json
import urllib.request

def get_coordinates(city):
    if not city.strip():
        return {"success": False, "error": "City is missing"}

    url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=en&format=json"

    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.loads(response.read())

    if not data.get("results"):
        return {"success": False, "error": "City not found"}

    city_data = data["results"][0]

    return {
        "success": True,
        "city": city_data["name"],
        "latitude": city_data["latitude"],
        "longitude": city_data["longitude"]
    }

def get_weather(latitude, longitude):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={latitude}&longitude={longitude}&current=temperature_2m,relative_humidity_2m,wind_speed_10m&timezone=auto"

    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.loads(response.read())

    if "current" not in data:
        return {"success": False, "error": "Weather data not found"}

    current_data = data["current"]

    return {
        "success": True,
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

def get_weather_by_city(city):
    coordinates = get_coordinates(city)

    if coordinates["success"]:
        weather = get_weather(
            coordinates["latitude"],
            coordinates["longitude"]
        )
        weather["city"] = coordinates["city"]
        return weather
    else:
        return coordinates

def calculator(a, b, operation):
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return {"success": False, "error": "Invalid arguments: a and b must be numbers"}
    
    if operation == "add":
        return a + b
    elif operation == "subtract":
        return a - b
    elif operation == "multiply":
        return a * b
    elif operation == "divide":
        if b == 0:
            return {"success": False, "error": "Cannot divide by zero"}
        return a / b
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
            "value": (value * 9/5) + 32,
            "unit": "fahrenheit"
        }

    elif from_unit == "fahrenheit" and to_unit == "celsius":
        return {
            "value": (value - 32) * 5/9,
            "unit": "celsius"
        }

    elif from_unit == to_unit and from_unit in ["celsius", "fahrenheit"]:
        return {
            "value": value,
            "unit": to_unit
        }

    else:
        return {"success": False, "error": "Unsupported conversion"}