"""Read monthly point averages from the TerraClimate v1.1 archive."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
import re
from statistics import fmean
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

ARCHIVE = "https://tds-proxy.nkn.uidaho.edu/thredds/dodsC"
START_YEAR = 1991
ARCHIVE_START_YEAR = 1950
EPOCH = date(1900, 1, 1)
# The v1.1 grid is ordered north to south and west to east, at 1/30 degree.
NORTH_CELL = 81.51652777766667
WEST_CELL = -179.98347222222134
CELLS_PER_DEGREE = 30
LATITUDE_CELLS = 4143
LONGITUDE_CELLS = 10800


def _read_text(url, variable):
    if not url.startswith(ARCHIVE + "/"):
        raise ValueError("Unsupported TerraClimate endpoint.")
    try:
        # Only requests under the official HTTPS archive root are permitted.
        response = urlopen(url, timeout=110)  # nosec B310
        with response:
            return response.read().decode("utf-8")
    except (URLError, TimeoutError) as error:
        raise RuntimeError(
            f"TerraClimate could not return {variable}. "
            f"Try again later or select ERA5 ({error})."
        ) from error


@lru_cache(maxsize=3)
def _packing(dataset_url, variable):
    attributes = _read_text(dataset_url + ".das", variable)
    match = re.search(rf"\b{variable}\s*\{{([^}}]+)\}}", attributes)
    if not match:
        raise ValueError(f"TerraClimate returned no packing metadata for {variable}.")
    fields = dict(
        re.findall(r"\b(scale_factor|add_offset|_FillValue)\s+([^;]+);", match[1])
    )
    if set(fields) != {"scale_factor", "add_offset", "_FillValue"}:
        raise ValueError(
            f"TerraClimate returned incomplete packing metadata for {variable}."
        )
    return (
        float(fields["scale_factor"]),
        float(fields["add_offset"]),
        int(fields["_FillValue"]),
    )


def _point_series(variable, row, column, start_year, end_year):
    first = (start_year - ARCHIVE_START_YEAR) * 12
    last = (end_year - ARCHIVE_START_YEAR + 1) * 12 - 1
    query = quote(f"{variable}[{first}:1:{last}][{row}][{column}]")
    dataset_url = f"{ARCHIVE}/agg_terraclimate_{variable}_1950_CurrentYear_GLOBE.nc"
    scale, offset, missing = _packing(dataset_url, variable)
    body = _read_text(dataset_url + ".ascii?" + query, variable)

    data = body.partition("---------------------------------------------")[2]
    matches = re.findall(r"^\[(\d+)\]\[0\],\s*(-?\d+)\s*$", data, re.MULTILINE)
    time = re.search(rf"^{variable}\.time\[\d+\]\s*\n([^\n]+)", data, re.MULTILINE)
    expected_dates = [
        date(year, month, 1)
        for year in range(start_year, end_year + 1)
        for month in range(1, 13)
    ]
    dates = (
        [EPOCH + timedelta(days=float(day)) for day in time[1].split(",")]
        if time
        else []
    )
    if dates != expected_dates or [int(index) for index, _ in matches] != list(
        range(len(expected_dates))
    ):
        raise ValueError(
            f"TerraClimate returned incomplete or unexpected dates for {variable}."
        )

    raw = [int(value) for _, value in matches]
    if missing in raw:
        raise ValueError(
            "The selected TerraClimate grid cell has missing land data. "
            "Try nearby inland coordinates or select ERA5."
        )
    return [value * scale + offset for value in raw]


def terraclimate_normals(latitude, longitude, end_year, *, start_year=START_YEAR):
    """Return 12 mean temperatures in °C and 12 precipitation totals in mm."""
    if not ARCHIVE_START_YEAR <= start_year <= end_year:
        raise ValueError(
            "TerraClimate requires an ordered year range starting in 1950 or later."
        )
    row = round((NORTH_CELL - latitude) * CELLS_PER_DEGREE)
    column = round((longitude - WEST_CELL) * CELLS_PER_DEGREE) % LONGITUDE_CELLS
    if not 0 <= row < LATITUDE_CELLS:
        raise ValueError(
            "The selected latitude is outside the TerraClimate grid. Select ERA5."
        )

    def series(variable):
        return _point_series(variable, row, column, start_year, end_year)

    with ThreadPoolExecutor(max_workers=3) as executor:
        low, high, precipitation = executor.map(series, ("tmin", "tmax", "ppt"))

    if any(low_value > high_value for low_value, high_value in zip(low, high)):
        raise ValueError("TerraClimate returned an invalid temperature range.")
    if any(total < 0 for total in precipitation):
        raise ValueError("TerraClimate returned negative precipitation.")

    temperature = [
        (low_value + high_value) / 2 for low_value, high_value in zip(low, high)
    ]
    return (
        [fmean(temperature[month::12]) for month in range(12)],
        [fmean(precipitation[month::12]) for month in range(12)],
    )
