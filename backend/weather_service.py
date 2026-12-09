import logging
import re

import httpx


logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WEATHER_PATTERN = re.compile(
    r"\b("
    r"weather|forecast|temperature|humid|"
    r"raining|rain|snowing|snow|windy|"
    r"how hot|how cold"
    r")\b",
    re.IGNORECASE
)

PLACE_AFTER = re.compile(
    r"\b(?:in|at|for|around|near)\s+"
    r"([A-Za-z][A-Za-z .'\-]{1,60})",
    re.IGNORECASE
)

TRAILING_WORDS = {
    "today",
    "tomorrow",
    "tonight",
    "now",
    "please",
    "currently",
    "right",
    "outside",
    "there",
    "here"
}


WEATHER_CODES = {
    0: "clear",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "foggy",
    48: "foggy",
    51: "light drizzle",
    53: "drizzle",
    55: "heavy drizzle",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    71: "light snow",
    73: "snow",
    75: "heavy snow",
    80: "light rain showers",
    81: "rain showers",
    82: "heavy rain showers",
    85: "snow showers",
    95: "thunderstorms",
    96: "thunderstorms with hail",
    99: "thunderstorms with hail"
}


def is_weather_question(question: str) -> bool:
    """
    Detect a live weather request.
    """

    return bool(WEATHER_PATTERN.search(question or ""))


def extract_place(question: str) -> str | None:
    """
    Pull a city name out of a weather question.
    """

    match = PLACE_AFTER.search(question or "")

    if not match:
        return None

    words = []

    for word in match.group(1).split():

        bare = word.strip(".,!?").lower()

        if bare in TRAILING_WORDS:
            break

        words.append(word.strip(".,!?"))

    place = " ".join(words).strip(" -'")

    return place or None


def _weather_label(code: int | None) -> str:
    """
    Turn an Open-Meteo weather code into plain English.
    """

    if code is None:
        return "unknown conditions"

    return WEATHER_CODES.get(int(code), "mixed conditions")


def _lookup_place(place: str) -> dict:
    """
    Resolve a city name to coordinates.
    """

    with httpx.Client(timeout=12.0) as client:

        response = client.get(
            GEOCODING_URL,
            params={
                "name": place,
                "count": 1,
                "language": "en",
                "format": "json"
            }
        )

        response.raise_for_status()

        results = response.json().get("results") or []

    if not results:
        raise LookupError(
            f"I could not find a place named {place}."
        )

    hit = results[0]

    label_parts = [
        hit.get("name"),
        hit.get("admin1"),
        hit.get("country")
    ]

    label = ", ".join(
        part for part in label_parts if part
    )

    return {
        "latitude": hit["latitude"],
        "longitude": hit["longitude"],
        "label": label
    }


def _forecast(
    latitude: float,
    longitude: float
) -> dict:
    """
    Fetch the current conditions and today's range.
    """

    with httpx.Client(timeout=12.0) as client:

        response = client.get(
            FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": ",".join([
                    "temperature_2m",
                    "apparent_temperature",
                    "relative_humidity_2m",
                    "weather_code",
                    "wind_speed_10m"
                ]),
                "daily": ",".join([
                    "weather_code",
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "precipitation_probability_max"
                ]),
                "temperature_unit": "fahrenheit",
                "wind_speed_unit": "mph",
                "timezone": "auto",
                "forecast_days": 1
            }
        )

        response.raise_for_status()

        return response.json()


def _format_report(
    place_label: str,
    report: dict
) -> str:
    """
    Write a short spoken-friendly weather answer.
    """

    current = report.get("current") or {}
    daily = report.get("daily") or {}

    temperature = current.get("temperature_2m")
    feels_like = current.get("apparent_temperature")
    humidity = current.get("relative_humidity_2m")
    wind = current.get("wind_speed_10m")
    condition = _weather_label(
        current.get("weather_code")
    )

    highs = daily.get("temperature_2m_max") or []
    lows = daily.get("temperature_2m_min") or []
    rain = daily.get("precipitation_probability_max") or []

    parts = [
        f"In {place_label}, it is {condition}"
    ]

    if temperature is not None:
        parts[0] += f" and {round(temperature)} degrees Fahrenheit"

    parts[0] += "."

    if feels_like is not None:
        parts.append(
            f"It feels like {round(feels_like)} degrees."
        )

    if humidity is not None and wind is not None:
        parts.append(
            f"Humidity is {round(humidity)} percent "
            f"and the wind is {round(wind)} miles per hour."
        )

    if highs and lows:
        sentence = (
            f"Today's high is {round(highs[0])} "
            f"and the low is {round(lows[0])}."
        )

        if rain:
            sentence = (
                f"Today's high is {round(highs[0])} "
                f"and the low is {round(lows[0])}, "
                f"with a {round(rain[0])} percent "
                "chance of precipitation."
            )

        parts.append(sentence)

    return " ".join(parts)


def answer_weather_question(
    question: str,
    latitude: float | None = None,
    longitude: float | None = None
) -> str | None:
    """
    Answer a live weather question.

    A city in the question wins over browser coordinates.
    Returns None when the question is not about weather.
    """

    if not is_weather_question(question):
        return None

    place = extract_place(question)

    try:

        if place:
            located = _lookup_place(place)

        elif latitude is not None and longitude is not None:
            located = {
                "latitude": latitude,
                "longitude": longitude,
                "label": "your location"
            }

        else:
            return (
                "Tell me a city and I can check the live weather. "
                "For example: What is the weather in Chicago?"
            )

        report = _forecast(
            located["latitude"],
            located["longitude"]
        )

        return _format_report(
            located["label"],
            report
        )

    except LookupError as error:
        return str(error)

    except httpx.HTTPError:
        logger.exception("Weather request failed")

        return (
            "I could not reach the weather service just now. "
            "Please try again in a moment."
        )
