from __future__ import annotations

from typing import Any


def get_weather(location: str, unit: str = "celsius") -> dict[str, Any]:
    """Look up weather information for a specified location."""
    if not location:
        return {"tool": "weather", "error": "ValueError", "message": "Location is required"}

    loc_clean = location.strip().title()
    temp = 29 if unit == "celsius" else 84
    return {
        "tool": "weather",
        "location": loc_clean,
        "temperature": temp,
        "unit": unit,
        "condition": "Partly Sunny",
        "humidity": "72%",
        "wind_speed": "14 km/h",
        "items": [
            {
                "title": f"Weather in {loc_clean}",
                "summary": f"Current weather in {loc_clean}: {temp}°C ({unit}), Partly Sunny, humidity 72%.",
                "source": "weather_service",
                "url": f"https://weather.service/{loc_clean.lower()}",
            }
        ],
    }
