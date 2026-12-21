"""Download climate data through 2020 or 2025 and draw a climograph for a location."""

import calendar
from datetime import date, timedelta
import json
import math
from pathlib import Path
import re
from statistics import fmean
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from terraclimate import terraclimate_normals

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.ticker import MaxNLocator
import numpy as np
from scipy.interpolate import PchipInterpolator

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
START = date(1991, 1, 1)
STANDARD_END_YEAR = 2020
EXTENDED_END_YEAR = 2025
PAPER = "#f8f4eb"
INK = "#242420"
MUTED = "#55544b"
FRAME = "#5c574e"
RAIN_INK = "#225668"
GOLD = "#e9b658"
SOURCE_LABELS = {
    "terraclimate": "TerraClimate v1.1 · Climatology Lab",
    "era5": "ERA5 reanalysis via Open-Meteo",
}


def fetch_json(endpoint, **parameters):
    try:
        with urlopen(f"{endpoint}?{urlencode(parameters)}", timeout=75) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 429:
            raise RuntimeError("Open-Meteo rate limit reached. Try again later.") from error
        raise RuntimeError(f"Open-Meteo returned HTTP {error.code}. Try again shortly.") from error
    except (URLError, TimeoutError) as error:
        raise RuntimeError(f"Could not connect to Open-Meteo. Check your internet connection ({error}).") from error


def choose_location(query):
    if query.casefold() == "coords":
        coordinates = input("Latitude, longitude (decimal degrees): ").split(",")
        try:
            latitude, longitude = map(float, coordinates)
        except ValueError as error:
            raise ValueError("Enter two numbers separated by a comma, e.g. -6.82, 39.27.") from error
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Latitude must be within ±90 and longitude within ±180.")
        name = input("Name for your chart: ").strip() or "Custom location"
        return name, "", latitude, longitude

    matches = fetch_json(GEOCODING_URL, name=query, count=8, language="en").get("results", [])
    if not matches:
        raise ValueError("No match. Try another spelling or enter coords to use latitude and longitude.")
    print("\nChoose the location:")
    for number, location in enumerate(matches, 1):
        parts = dict.fromkeys(location.get(key) for key in ("name", "admin1", "country"))
        label = ", ".join(part for part in parts if part)
        print(f"  {number}. {label}  ({location['latitude']:.3f}, {location['longitude']:.3f})")
    while True:
        answer = input("Number [1], or Enter for first match: ").strip() or "1"
        if answer.isdecimal() and len(answer) <= 2 and 1 <= int(answer) <= len(matches):
            location = matches[int(answer) - 1]
            return location["name"], location.get("country", ""), location["latitude"], location["longitude"]
        print("Choose a number from the list.")


def monthly_normals(daily, end_date):
    temperatures = [[] for _ in range(12)]
    precipitation = [[] for _ in range(12)]
    days = daily["time"]
    temperature_daily = daily["temperature_2m_mean"]
    precipitation_daily = daily["precipitation_sum"]
    if not (len(days) == len(temperature_daily) == len(precipitation_daily) == (end_date - START).days + 1):
        raise ValueError(f"The archive returned incomplete data for {START.year}–{end_date.year}.")

    position = 0
    for year in range(START.year, end_date.year + 1):
        for month in range(1, 13):
            number_of_days = calendar.monthrange(year, month)[1]
            end = position + number_of_days
            expected_dates = [(date(year, month, 1) + timedelta(days=i)).isoformat()
                              for i in range(number_of_days)]
            monthly_t = temperature_daily[position:end]
            monthly_p = precipitation_daily[position:end]
            if (days[position:end] != expected_dates
                or any(v is None or not math.isfinite(v) for v in monthly_t)
                or any(v is None or not math.isfinite(v) or v < 0 for v in monthly_p)):
                raise ValueError(f"The archive returned missing or invalid values for {year}-{month:02d}.")
            temperatures[month - 1].append(fmean(monthly_t))
            precipitation[month - 1].append(math.fsum(monthly_p))
            position = end

    return [fmean(values) for values in temperatures], [fmean(values) for values in precipitation]


def era5_normals(latitude, longitude, end_year):
    end_date = date(end_year, 12, 31)
    archive = fetch_json(
        ARCHIVE_URL, latitude=latitude, longitude=longitude,
        start_date=START.isoformat(), end_date=end_date.isoformat(),
        daily="temperature_2m_mean,precipitation_sum", models="era5",
        timezone="auto", temperature_unit="celsius", precipitation_unit="mm",
    )
    return monthly_normals(archive["daily"], end_date)


def choose_dataset():
    while True:
        choice = input("Data source [1 TerraClimate, 2 ERA5, Enter for TerraClimate]: ").strip()
        if choice in ("", "1"):
            return "terraclimate", terraclimate_normals
        if choice == "2":
            return "era5", era5_normals
        print("Choose 1 or 2.")


def choose_end_year():
    while True:
        choice = input("End year [2020 standard, 2025 extended, Enter for 2020]: ").strip()
        if choice in ("", str(STANDARD_END_YEAR)):
            return STANDARD_END_YEAR
        if choice == str(EXTENDED_END_YEAR):
            return EXTENDED_END_YEAR
        print("Enter 2020 or 2025.")


def draw_chart(name, country, latitude, longitude, temperatures, precipitation, output, dataset, end_year):
    installed = {font.name for font in fontManager.ttflist}
    display = "Playfair Display" if "Playfair Display" in installed else "DejaVu Serif"
    sans = "DM Sans" if "DM Sans" in installed else "DejaVu Sans"
    condensed = "Barlow Condensed" if "Barlow Condensed" in installed else sans
    body_fonts = [sans, "DejaVu Sans"]
    for regional_font in ("Microsoft YaHei", "Yu Gothic", "Malgun Gothic", "Nirmala UI"):
        if regional_font in installed:
            body_fonts.append(regional_font)
    plt.rcParams.update({"font.family": body_fonts, "pdf.fonttype": 42, "text.color": INK})

    fig = plt.figure(figsize=(297 / 25.4, 210 / 25.4), facecolor=PAPER)
    ax = fig.add_axes([0.128, 0.256, 0.744, 0.487], facecolor=PAPER)
    wet_ax = ax.twinx()
    positions = np.arange(12)
    curve_x = np.linspace(-0.5, 11.5, 361)
    curve_y = PchipInterpolator(np.arange(-1, 13), [temperatures[-1], *temperatures, temperatures[0]])(curve_x)
    temp_ticks = MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(
        min(0, min(temperatures) - 1), max(0, max(temperatures) + 1))
    wet_ticks = MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(
        0, max(1, max(precipitation) * 1.07))

    ax.set(xlim=(-0.5, 11.5), ylim=(temp_ticks[0], temp_ticks[-1]), yticks=temp_ticks)
    wet_ax.set(ylim=(wet_ticks[0], wet_ticks[-1]), yticks=wet_ticks)
    ax.fill_between(curve_x, temp_ticks[0], curve_y, color=GOLD, linewidth=0)
    ax.yaxis.grid(color=FRAME, alpha=0.38, linewidth=0.65)
    ax.plot(curve_x, curve_y, color=INK, linewidth=1.55)
    wet_ax.bar(positions, precipitation, width=0.54, color=INK)
    ax.set_xticks(positions, list(calendar.month_abbr)[1:])
    ax.tick_params(axis="x", labelsize=10.5, length=0, pad=6)
    ax.tick_params(axis="y", labelsize=10, length=0, pad=5, labelcolor=MUTED)
    wet_ax.tick_params(axis="y", labelsize=10, length=0, pad=5, labelcolor=RAIN_INK)
    for spine in ax.spines.values():
        spine.set_color(FRAME)
        spine.set_linewidth(0.8)
    for spine in wet_ax.spines.values():
        spine.set_visible(False)
    ax.set_ylabel("TEMPERATURE (°C)", family=condensed, weight="bold", size=12, labelpad=10, color=MUTED)
    wet_ax.set_ylabel("PRECIPITATION (mm)", family=condensed, weight="bold", size=12,
                      labelpad=16, rotation=270, color=RAIN_INK)

    for y in (0.94, 0.151):
        fig.add_artist(plt.Line2D([0.075, 0.925], [y, y], color=FRAME, alpha=0.55,
                                 linewidth=0.65, transform=fig.transFigure))
    title = fig.text(0.075, 0.868, name, family=[display, *body_fonts], weight="bold", size=37,
                     va="center")
    fig.canvas.draw()
    title_width = title.get_window_extent().transformed(fig.transFigure.inverted()).width
    if title_width > 0.85:
        title.set_fontsize(37 * 0.85 / title_width)
    title_suffix = f"{country}  ·  " if country else ""
    period_label = "Monthly climate normals" if end_year == STANDARD_END_YEAR else "Monthly climate averages"
    fig.text(0.076, 0.811, f"{title_suffix}{period_label}, {START.year}–{end_year}",
             size=13, color=MUTED, va="center")

    fig.add_artist(plt.Rectangle((0.128, 0.174), 0.744, 0.036, color="#e8e3d9",
                                 linewidth=0, transform=fig.transFigure))
    fig.text(0.141, 0.192, "Average annual precipitation", weight="bold", size=10, va="center")
    fig.text(0.859, 0.192, f"{math.fsum(precipitation):,.0f} mm",
             weight="bold", size=11, ha="right", va="center")
    fig.add_artist(plt.Rectangle((0.075, 0.116), 0.018, 0.014, color=GOLD, linewidth=0,
                                 transform=fig.transFigure))
    fig.add_artist(plt.Line2D([0.075, 0.093], [0.13, 0.13], color=INK, linewidth=1.1,
                             transform=fig.transFigure))
    fig.text(0.10, 0.123, "Monthly mean temperature", size=9.8, va="center")
    fig.add_artist(plt.Rectangle((0.438, 0.116), 0.007, 0.017, color=INK, linewidth=0,
                                 transform=fig.transFigure))
    fig.text(0.452, 0.123, "Average monthly precipitation total", size=9.8, va="center")
    fig.text(0.075, 0.083, f"Source  {SOURCE_LABELS[dataset]} · {latitude:.4f}°, {longitude:.4f}°",
             size=8.8, color=MUTED, va="center")
    note = ("Temperature is the midpoint of mean daily highs and lows."
            if dataset == "terraclimate" else
            "Precipitation includes the water equivalent of snow where applicable.")
    fig.text(0.075, 0.057, note, size=8.8, color=MUTED, va="center")

    fig.savefig(output.with_suffix(".png"), dpi=300)
    fig.savefig(output.with_suffix(".pdf"), metadata={"Title": f"{name} Climograph ({START.year}–{end_year})"})
    plt.close(fig)


def main():
    print("\nCITY CLIMOGRAPH MAKER")
    print("Enter a city (e.g. Arusha, TZ or Paris, France), coords for a point, or Q to quit.")
    output_folder = Path(__file__).resolve().parent / "Climographs"

    while True:
        query = input("\nCity or coords [Q to quit]: ").strip()
        if query.casefold() == "q":
            return
        if not query:
            continue

        try:
            name, country, latitude, longitude = choose_location(query)
            dataset, get_normals = choose_dataset()
            end_year = choose_end_year()
            print(f"Retrieving {SOURCE_LABELS[dataset]} for {name}, {START.year}–{end_year}...", flush=True)
            temperatures, precipitation = get_normals(latitude, longitude, end_year)
            output_folder.mkdir(parents=True, exist_ok=True)
            ascii_name = unicodedata.normalize("NFKD", f"{name} {country}").encode("ascii", "ignore").decode()
            label = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_name).strip("_")[:55] or "Location"
            point = f"{latitude:+.3f}_{longitude:+.3f}".replace(".", "p")
            suffix = "" if end_year == STANDARD_END_YEAR else f"_{START.year}-{end_year}"
            output = output_folder / f"Climograph_{label}_{point}_{dataset}{suffix}"
            draw_chart(name, country, latitude, longitude, temperatures, precipitation, output, dataset, end_year)
            print(f"Saved PDF and PNG in {output_folder}\n{output.name}")
        except (OSError, KeyError, RuntimeError, ValueError) as error:
            print(f"Could not make this chart: {error}")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nClosed.")
