
weather_tool = {
    "type": "function",
    "function": {
        "name": "get_weather_by_city",
        "description": (
                    "Get current weather information for a city, including temperature, "
                    "humidity, wind speed, and weather conditions such as rain, clouds, "
                    "or sunshine. Use this tool when the user asks about the weather, "
                    "whether it will rain, or current weather conditions in a city.",
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "Name of the city"
                }
            },
            "required": ["city"]
        }
    }
}

calculator_tool = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": (
            "Perform addition, subtraction, multiplication, and division. "
            "Does not support exponentiation or other arithmetic operations."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "a": {
                    "type": "number",
                    "description": "First number"
                },
                "b": {
                    "type": "number",
                    "description": "Second number"
                },
                "operation": {
                    "type": "string",
                    "enum": ["add", "subtract", "multiply", "divide"],
                    "description": "Arithmetic operation"
                }
            },
            "required": ["a", "b", "operation"]
        }
    }
}

temperature_tool = {
    "type": "function",
    "function": {
        "name": "convert_temperature",
        "description": "Convert a temperature between Celsius and Fahrenheit",
        "parameters": {
            "type": "object",
            "properties": {
                "value": {
                    "type": "number",
                    "description": "Temperature value"
                },
                "from_unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "Original temperature unit"
                },
                "to_unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "Target temperature unit"
                }
            },
            "required": ["value", "from_unit", "to_unit"]
        }
    }
}
