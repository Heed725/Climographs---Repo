"""Location search and monthly climate averages for the CLI and QGIS plugin."""

import calendar
from datetime import date, timedelta
import json
import math
from statistics import fmean
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from .terraclimate import terraclimate_normals

__all__ = [
    "START",
    "STANDARD_END_YEAR",
    "EXTENDED_END_YEAR",
    "era5_normals",
    "location_label",
    "search_locations",
    "terraclimate_normals",
]

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
START = date(1991, 1, 1)
STANDARD_END_YEAR = 2020
EXTENDED_END_YEAR = 2025
ERA5_START_YEAR = 1940


def fetch_json(endpoint, **parameters):
    if endpoint not in {GEOCODING_URL, ARCHIVE_URL}:
        raise ValueError("Unsupported Open-Meteo endpoint.")
    url = f"{endpoint}?{urlencode(parameters)}"
    try:
        # The endpoint is allowlisted HTTPS, and parameters are URL-encoded.
        response = urlopen(url, timeout=75)  # nosec B310
        with response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 429:
            raise RuntimeError(
                "Open-Meteo rate limit reached. Try again later."
            ) from error
        raise RuntimeError(
            f"Open-Meteo returned HTTP {error.code}. Try again shortly."
        ) from error
    except (URLError, TimeoutError) as error:
        raise RuntimeError(
            "Could not connect to Open-Meteo. "
            f"Check your internet connection ({error})."
        ) from error


def search_locations(query, country_code=None):
    parameters = {"name": query, "count": 8, "language": "en"}
    if country_code:
        parameters["countryCode"] = country_code
    return fetch_json(GEOCODING_URL, **parameters).get("results", [])


def location_label(location):
    parts = dict.fromkeys(location.get(key) for key in ("name", "admin1", "country"))
    name = ", ".join(part for part in parts if part)
    return f"{name} ({location['latitude']:.3f}, {location['longitude']:.3f})"


def monthly_normals(daily, end_date, start_date=START):
    temperatures = [[] for _ in range(12)]
    precipitation = [[] for _ in range(12)]
    days = daily["time"]
    temperature_daily = daily["temperature_2m_mean"]
    precipitation_daily = daily["precipitation_sum"]
    if not (
        len(days)
        == len(temperature_daily)
        == len(precipitation_daily)
        == (end_date - start_date).days + 1
    ):
        raise ValueError(
            f"The archive returned incomplete data for "
            f"{start_date.year}–{end_date.year}."
        )

    position = 0
    for year in range(start_date.year, end_date.year + 1):
        for month in range(1, 13):
            number_of_days = calendar.monthrange(year, month)[1]
            end = position + number_of_days
            expected_dates = [
                (date(year, month, 1) + timedelta(days=i)).isoformat()
                for i in range(number_of_days)
            ]
            monthly_t = temperature_daily[position:end]
            monthly_p = precipitation_daily[position:end]
            if (
                days[position:end] != expected_dates
                or any(v is None or not math.isfinite(v) for v in monthly_t)
                or any(v is None or not math.isfinite(v) or v < 0 for v in monthly_p)
            ):
                raise ValueError(
                    f"The archive returned missing or invalid values "
                    f"for {year}-{month:02d}."
                )
            temperatures[month - 1].append(fmean(monthly_t))
            precipitation[month - 1].append(math.fsum(monthly_p))
            position = end

    return [fmean(values) for values in temperatures], [
        fmean(values) for values in precipitation
    ]


def era5_normals(latitude, longitude, end_year, *, start_year=START.year):
    if not ERA5_START_YEAR <= start_year <= end_year:
        raise ValueError(
            "ERA5 requires an ordered year range starting in 1940 or later."
        )

    start_date, end_date = date(start_year, 1, 1), date(end_year, 12, 31)
    daily = {"time": [], "temperature_2m_mean": [], "precipitation_sum": []}
    # Keep individual archive requests to at most 35 complete years.
    for first in range(start_year, end_year + 1, 35):
        last = min(end_year, first + 34)
        archive = fetch_json(
            ARCHIVE_URL,
            latitude=latitude,
            longitude=longitude,
            start_date=date(first, 1, 1).isoformat(),
            end_date=date(last, 12, 31).isoformat(),
            daily="temperature_2m_mean,precipitation_sum",
            models="era5",
            timezone="auto",
            temperature_unit="celsius",
            precipitation_unit="mm",
        )
        for key in daily:
            daily[key].extend(archive["daily"][key])
    return monthly_normals(daily, end_date, start_date)
