"""Key-free current weather and forecast lookup using Open-Meteo.

Open-Meteo does not require an API key for these endpoints. Network access is
still required. No weather values are fabricated when a request fails.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT = 20


class WeatherError(RuntimeError):
    """A readable weather lookup error."""


WMO_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Light rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with light hail",
    99: "Thunderstorm with heavy hail",
}


def weather_description(code: Any) -> str:
    try:
        return WMO_DESCRIPTIONS.get(int(code), "Changing conditions")
    except (TypeError, ValueError):
        return "Changing conditions"


def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        raise WeatherError(
            f"Weather service could not be reached (HTTP {status}). Check internet access and try again."
        ) from exc
    except ValueError as exc:
        raise WeatherError("Weather service returned an invalid response.") from exc
    if not isinstance(data, dict):
        raise WeatherError("Weather service returned an unexpected response.")
    if data.get("error"):
        raise WeatherError(str(data.get("reason") or data["error"]))
    return data


def geocode_destination(destination: str) -> dict[str, Any]:
    """Resolve a destination to coordinates using Open-Meteo Geocoding."""
    if not destination.strip():
        raise WeatherError("Enter a destination for the weather report.")
    data = _get_json(
        GEOCODING_URL,
        {"name": destination.strip(), "count": 1, "language": "en", "format": "json"},
    )
    results = data.get("results") or []
    if not results:
        raise WeatherError(f"No matching location was found for {destination}. Try a city or region name.")
    result = results[0]
    return {
        "name": result.get("name") or destination.strip(),
        "country": result.get("country") or result.get("country_code") or "",
        "admin1": result.get("admin1") or "",
        "latitude": float(result["latitude"]),
        "longitude": float(result["longitude"]),
        "timezone": result.get("timezone") or "auto",
    }


def get_weather(
    latitude: float,
    longitude: float,
    start_date: date | None = None,
    num_days: int = 1,
    location: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch current conditions and a daily forecast from Open-Meteo."""
    start = start_date or date.today()
    days = max(1, min(int(num_days), 16))
    # Open-Meteo's free forecast endpoint supports up to 16 daily entries.
    forecast_days = min(16, max(1, (start - date.today()).days + days))
    if forecast_days < 1:
        forecast_days = 1
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max",
        "timezone": "auto",
        "forecast_days": forecast_days,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    data = _get_json(FORECAST_URL, params)
    current_raw = data.get("current") or {}
    if not current_raw:
        raise WeatherError("Weather service did not return current conditions.")
    current = {
        "time": current_raw.get("time", ""),
        "temperature_c": current_raw.get("temperature_2m"),
        "feels_like_c": current_raw.get("apparent_temperature"),
        "humidity": current_raw.get("relative_humidity_2m"),
        "precipitation_mm": current_raw.get("precipitation"),
        "weather_code": current_raw.get("weather_code"),
        "weather": weather_description(current_raw.get("weather_code")),
        "wind_kmh": current_raw.get("wind_speed_10m"),
        "is_day": current_raw.get("is_day"),
    }
    daily_raw = data.get("daily") or {}
    daily = []
    dates = daily_raw.get("time") or []
    for index, day in enumerate(dates):
        def at(key: str) -> Any:
            values = daily_raw.get(key) or []
            return values[index] if index < len(values) else None

        daily.append(
            {
                "date": day,
                "weather": weather_description(at("weather_code")),
                "weather_code": at("weather_code"),
                "max_c": at("temperature_2m_max"),
                "min_c": at("temperature_2m_min"),
                "precipitation_probability": at("precipitation_probability_max"),
                "wind_kmh": at("wind_speed_10m_max"),
            }
        )
    end = start + timedelta(days=days - 1)
    trip_days = [item for item in daily if start.isoformat() <= item["date"] <= end.isoformat()]
    if not trip_days:
        forecast_note = "The trip dates are outside Open-Meteo's available forecast window. Current conditions are shown; check the forecast closer to departure."
    elif len(trip_days) < days:
        forecast_note = "Only part of the trip is inside the available forecast window. Check later dates closer to departure."
    else:
        forecast_note = "Forecast covers the selected trip dates."
    return {
        "query": (location or {}).get("name") or f"{latitude},{longitude}",
        "location": location or {"name": f"{latitude},{longitude}", "country": ""},
        "current": current,
        "daily": daily,
        "trip_days": trip_days,
        "forecast_note": forecast_note,
        "source": "Open-Meteo",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "units": {"temperature": "°C", "wind": "km/h", "precipitation": "mm"},
    }


def weather_for_destination(
    destination: str,
    start_date: date | None = None,
    num_days: int = 1,
    location: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Geocode a destination if needed and return its weather report."""
    if location is None or location.get("latitude") is None or location.get("longitude") is None:
        location = geocode_destination(destination)
    report = get_weather(location["latitude"], location["longitude"], start_date, num_days, location)
    report["query"] = destination.strip()
    return report


def packing_tips(report: dict[str, Any]) -> list[str]:
    """Turn forecast values into a short, practical packing recommendation."""
    tips: list[str] = []
    temperatures = [item.get("min_c") for item in report.get("trip_days") or [] if item.get("min_c") is not None]
    if not temperatures and report.get("current", {}).get("temperature_c") is not None:
        temperatures = [report["current"]["temperature_c"]]
    if temperatures and min(temperatures) < 10:
        tips.append("Pack warm layers, a jacket, and closed walking shoes.")
    elif temperatures and max(temperatures) > 30:
        tips.append("Pack breathable clothing, a sun hat, and sunscreen.")
    else:
        tips.append("Pack light layers and comfortable walking shoes.")
    rain_chance = [item.get("precipitation_probability") or 0 for item in report.get("trip_days") or []]
    if rain_chance and max(rain_chance) >= 50:
        tips.append("Carry a rain jacket or compact umbrella; rain is likely on at least one trip day.")
    if report.get("current", {}).get("wind_kmh", 0) and report["current"]["wind_kmh"] >= 25:
        tips.append("Bring a wind-resistant outer layer for exposed sightseeing areas.")
    tips.append("Recheck the forecast 48 hours before departure and before outdoor activities.")
    return tips


def weather_to_markdown(report: dict[str, Any]) -> str:
    """Render a weather report for inclusion in downloaded trip briefings."""
    current = report.get("current") or {}
    lines = [
        f"## Current weather & forecast — {report.get('query', 'Destination')}",
        "",
        f"**{current.get('weather', 'Changing conditions')}** · {current.get('temperature_c')}°C "
        f"(feels like {current.get('feels_like_c')}°C) · Humidity {current.get('humidity')}% · "
        f"Wind {current.get('wind_kmh')} km/h · Precipitation {current.get('precipitation_mm')} mm",
        "",
        f"Source: {report.get('source', 'Open-Meteo')} · Retrieved: {report.get('fetched_at', '')}",
        "",
        "### Trip-day forecast",
        "",
    ]
    trip_days = report.get("trip_days") or []
    if trip_days:
        lines += ["| Date | Conditions | Min / Max | Rain chance | Wind |", "|---|---|---:|---:|---:|"]
        for item in trip_days:
            lines.append(
                f"| {item['date']} | {item['weather']} | {item['min_c']}–{item['max_c']}°C | "
                f"{item['precipitation_probability'] or 0}% | {item['wind_kmh']} km/h |"
            )
    else:
        lines.append(report.get("forecast_note", "Trip forecast is not currently available."))
    lines += ["", report.get("forecast_note", ""), "", "### Packing recommendations", ""]
    lines.extend(f"- {tip}" for tip in packing_tips(report))
    lines.append("")
    return "\n".join(lines)
