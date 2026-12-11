import requests
from datetime import datetime, timezone


_KNOWN_NEW = datetime(2000, 1, 6, tzinfo=timezone.utc)
_CYCLE = 29.53058867



def _to_24h(t: str) -> str:
    """wttr.in gives '07:58 AM'; convert to '07:58'. Leave anything else as is."""
    try:
        return datetime.strptime(t.strip(), "%I:%M %p").strftime("%H:%M")
    except ValueError:
        return t

def _moon_fraction(date: datetime) -> float:
    """Position in the lunar cycle: 0 = new, 0.25 = first quarter, 0.5 = full, 0.75 = last quarter."""
    days = (date.replace(tzinfo=timezone.utc) - _KNOWN_NEW).total_seconds() / 86400
    return (days % _CYCLE) / _CYCLE


def _moon_phase(date: datetime) -> str:
    cycle = _CYCLE
    phase = _moon_fraction(date) * cycle
    if phase < 1.85:   return "New Moon"
    if phase < 7.38:   return "Waxing Crescent"
    if phase < 9.22:   return "First Quarter"
    if phase < 14.76:  return "Waxing Gibbous"
    if phase < 16.61:  return "Full Moon"
    if phase < 22.15:  return "Waning Gibbous"
    if phase < 23.99:  return "Last Quarter"
    if phase < 29.53:  return "Waning Crescent"
    return "New Moon"


def _condition_key(description: str, icon_code: str = "") -> str:
    d = description.lower()
    if "thunderstorm" in d:  return "thunderstorm"
    if "snow" in d:          return "snow"
    if "sleet" in d or "freezing" in d: return "sleet"
    if "rain" in d or "drizzle" in d:   return "rain"
    if "fog" in d or "mist" in d or "haze" in d: return "fog"
    if "overcast" in d:      return "overcast"
    if "cloud" in d:
        return "partly_cloudy" if "few" in d or "scattered" in d else "cloudy"
    if "clear" in d or "sun" in d: return "sunny"
    return "cloudy"


def fetch_openweathermap(location: str, api_key: str) -> dict:
    url = "https://api.openweathermap.org/data/2.5/weather"
    resp = requests.get(url, params={"q": location, "appid": api_key, "units": "imperial"}, timeout=10)
    resp.raise_for_status()
    d = resp.json()

    desc = d["weather"][0]["description"].capitalize()
    icon = d["weather"][0].get("icon", "")

    sunrise = datetime.fromtimestamp(d["sys"]["sunrise"]).strftime("%H:%M")
    sunset  = datetime.fromtimestamp(d["sys"]["sunset"]).strftime("%H:%M")
    moon    = _moon_phase(datetime.now())

    return {
        "condition_key": _condition_key(desc, icon),
        "description":   desc,
        "temp":          round(d["main"]["temp"]),
        "feels_like":    round(d["main"]["feels_like"]),
        "temp_high":     round(d["main"]["temp_max"]),
        "temp_low":      round(d["main"]["temp_min"]),
        "humidity":      d["main"]["humidity"],
        "wind_speed":    round(d["wind"]["speed"]),
        "wind_dir":      _wind_dir(d["wind"].get("deg", 0)),
        "visibility":    round(d.get("visibility", 0) / 1609.34, 1),
        "pressure":      round(d["main"]["pressure"] * 0.02953, 2),
        "uv_index":      None,  # requires separate OWM call
        "precip_chance": None,  # requires OWM forecast API
        "sunrise":       sunrise,
        "sunset":        sunset,
        "moon":          moon,
        "moon_fraction": _moon_fraction(datetime.now()),
    }


def fetch_wttr(location: str) -> dict:
    url = f"https://wttr.in/{location}?format=j1"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    d = resp.json()

    cur = d["current_condition"][0]
    today = d["weather"][0]
    desc = cur["weatherDesc"][0]["value"]
    moon = d["weather"][0].get("astronomy", [{}])[0]
    hourly = today.get("hourly", [])
    precip = max(
        (max(int(h.get("chanceofrain", 0)), int(h.get("chanceofsnow", 0))) for h in hourly),
        default=None,
    )

    return {
        "condition_key": _condition_key(desc),
        "description":   desc,
        "temp":          int(cur["temp_F"]),
        "feels_like":    int(cur["FeelsLikeF"]),
        "temp_high":     int(today["maxtempF"]),
        "temp_low":      int(today["mintempF"]),
        "humidity":      int(cur["humidity"]),
        "wind_speed":    int(cur["windspeedMiles"]),
        "wind_dir":      cur["winddir16Point"],
        "visibility":    float(cur["visibility"]),
        "pressure":      round(int(cur["pressure"]) * 0.02953, 2),
        "uv_index":      int(cur.get("uvIndex", 0)),
        "precip_chance": precip,
        "sunrise":       _to_24h(moon.get("sunrise", "")),
        "sunset":        _to_24h(moon.get("sunset", "")),
        "moon":          _moon_phase(datetime.now()),
        "moon_fraction": _moon_fraction(datetime.now()),
    }


def fetch(config: dict) -> dict:
    provider = config.get("provider", "wttr.in")
    location = config.get("location", "")
    try:
        if provider == "openweathermap":
            return fetch_openweathermap(location, config["api_key"])
        return fetch_wttr(location)
    except Exception as e:
        return {"error": str(e), "condition_key": "cloudy", "description": "Unavailable"}


def _wind_dir(deg: float) -> str:
    dirs = ["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"]
    return dirs[round(deg / 22.5) % 16]
