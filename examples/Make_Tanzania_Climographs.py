"""Generate the five Tanzania climographs as an A4 PDF and a 300 dpi PNG."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.patches import Rectangle
import numpy as np
from scipy.interpolate import PchipInterpolator

# 1991–2020 TerraClimate normals presented in the GINC city profiles.
# https://cities.ginc.org/city/dar-es-salaam/
# https://cities.ginc.org/city/morogoro/
# https://cities.ginc.org/city/arusha/
# https://cities.ginc.org/city/mwanza/
# https://cities.ginc.org/city/mbeya/
# Monthly lists run from January to December. Each city has mean daily highs,
# mean daily lows, and mean monthly rainfall totals, in that order.
cities = [
    ("Dar es Salaam", "Aw", "#e9b658", 1176,
     [30.3, 30.8, 30.1, 28.7, 27.9, 27.3, 26.9, 27.1, 27.9, 28.7, 29.2, 29.8],
     [25.7, 25.8, 25.4, 24.6, 24.1, 23.2, 22.6, 22.4, 22.8, 23.6, 24.5, 25.2],
     [63, 62, 170, 294, 183, 40, 20, 25, 20, 74, 115, 111]),
    ("Morogoro", "Aw", "#df936b", 870,
     [31.3, 31.5, 29.9, 27.8, 27.2, 27.0, 26.9, 27.7, 29.2, 30.3, 30.6, 30.9],
     [22.1, 22.2, 22.0, 21.2, 19.7, 17.9, 17.2, 17.7, 18.5, 19.8, 21.2, 21.8],
     [92, 85, 148, 200, 71, 19, 12, 10, 14, 48, 71, 99]),
    ("Arusha", "Cwa / Cwb*", "#91af82", 817,
     [27.4, 28.1, 27.0, 24.5, 22.7, 21.5, 21.2, 22.4, 24.4, 25.7, 25.9, 26.3],
     [15.7, 15.8, 16.3, 16.5, 14.9, 12.6, 11.4, 12.1, 13.2, 14.8, 15.8, 15.8],
     [56, 48, 133, 220, 111, 17, 10, 8, 7, 36, 93, 79]),
    ("Mwanza", "Aw", "#d99bad", 937,
     [24.7, 25.6, 25.5, 25.1, 25.4, 25.4, 25.3, 25.2, 25.4, 24.7, 24.0, 24.1],
     [20.1, 20.6, 20.6, 20.2, 20.2, 19.8, 19.2, 19.6, 20.2, 20.0, 19.8, 19.8],
     [100, 78, 119, 146, 67, 15, 7, 23, 35, 87, 133, 127]),
    ("Mbeya", "Cwb", "#7eb3b3", 1211,
     [22.8, 23.1, 23.0, 22.3, 22.3, 21.8, 21.7, 23.6, 25.4, 26.2, 25.6, 23.7],
     [14.7, 14.7, 14.6, 14.2, 13.0, 11.0, 10.3, 11.4, 13.1, 14.6, 15.2, 15.0],
     [254, 211, 216, 150, 34, 6, 4, 3, 4, 19, 80, 230]),
]
paper = "#f8f4eb"
ink = "#242420"
muted = "#55544b"
rain_ink = "#225668"
grid = "#afa899"
frame = "#5c574e"
caption = "#e8e3d9"
installed_fonts = {font.name for font in fontManager.ttflist}
display_font = "Playfair Display" if "Playfair Display" in installed_fonts else "DejaVu Serif"
chart_font = "Barlow Condensed" if "Barlow Condensed" in installed_fonts else "DejaVu Sans"
body_font = "DM Sans" if "DM Sans" in installed_fonts else "DejaVu Sans"
plt.rcParams.update({"font.family": body_font, "pdf.fonttype": 42, "text.color": ink})
fig = plt.figure(figsize=(297 / 25.4, 210 / 25.4), facecolor=paper)

def rule(y):
    fig.add_artist(plt.Line2D([0.061, 0.939], [y, y], transform=fig.transFigure,
                             color=grid, linewidth=0.75))

rule(0.956)
title = fig.text(0.059, 0.889, "Climographs", family=display_font, size=39,
                 weight="bold", va="baseline")
fig.canvas.draw()
title_end = title.get_window_extent().transformed(fig.transFigure.inverted()).x1
fig.text(title_end + 0.012, 0.889, "of Tanzania", family=display_font,
         style="italic", size=39, va="baseline")
fig.text(0.062, 0.852, "Monthly temperature and rainfall normals, 1991–2020",
         size=11.8, color=muted, va="center")

months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
month_positions = np.arange(12)
curve_positions = np.linspace(-0.5, 11.5, 361)
centers = [0.181, 0.5, 0.819, 0.3405, 0.6595]
width = 0.239
height = 0.247

for i, (city, climate, color, annual, highs, lows, rain) in enumerate(cities):
    assert len(highs) == len(lows) == len(rain) == 12
    assert abs(sum(rain) - annual) <= 6
    left = centers[i] - width / 2
    bottom = 0.544 if i < 3 else 0.209
    ax = fig.add_axes([left, bottom, width, height], facecolor=paper)
    rain_ax = ax.twinx()
    rain_ax.patch.set_visible(False)
    ax.set_xlim(-0.5, 11.5)
    ax.set_ylim(0, 35)
    rain_ax.set_ylim(0, 350)
    avg_temp = (np.array(highs) + lows) / 2
    curve = PchipInterpolator(np.arange(-1, 13), np.r_[avg_temp[-1], avg_temp, avg_temp[0]])
    ax.fill_between(curve_positions, 0, curve(curve_positions), color=color, linewidth=0)
    for tick in range(5, 35, 5):
        ax.axhline(tick, color=frame, alpha=0.48, linewidth=0.55, zorder=2)
    ax.plot(curve_positions, curve(curve_positions), color=ink, linewidth=1.15, zorder=3)
    rain_ax.bar(month_positions, rain, width=0.57, color=ink, zorder=4)
    ax.set_xticks(month_positions, months)
    ax.set_yticks(np.arange(0, 36, 5))
    rain_ax.set_yticks(np.arange(0, 351, 50))
    ax.tick_params(axis="x", labelsize=7.5, length=0, pad=4)
    ax.tick_params(axis="y", labelsize=8, length=0, pad=3, labelcolor=muted)
    rain_ax.tick_params(axis="y", labelsize=8, length=0, pad=3, labelcolor=rain_ink)
    for spine in ax.spines.values():
        spine.set_color(frame)
        spine.set_linewidth(0.72)
    for spine in rain_ax.spines.values():
        spine.set_visible(False)
    ax.set_ylabel("TEMPERATURE (°C)", family=chart_font, size=9.1, weight="bold", labelpad=6, color=muted)
    rain_ax.set_ylabel("RAINFALL (mm)", family=chart_font, size=9.1, weight="bold", rotation=270,
                       labelpad=11, color=rain_ink)
    rain_ax.text(0.034, 0.952, climate, transform=ax.transAxes, family=chart_font, size=13,
                 weight="bold", va="top", zorder=5)

    strip_y = bottom - 0.056
    fig.add_artist(Rectangle((left, strip_y), width, 0.0295, transform=fig.transFigure,
                             facecolor=caption, edgecolor="none"))
    fig.text(left + 0.008, strip_y + 0.015, city, family=display_font,
             size=12.2, weight="bold", va="center")
    fig.text(left + width - 0.008, strip_y + 0.01475, f"{annual:,} mm annually",
             size=9, color=muted, ha="right", va="center")

rule(0.126)
fig.add_artist(Rectangle((0.062, 0.098), 0.018, 0.012, transform=fig.transFigure,
                         facecolor="#e9b658", edgecolor="none"))
fig.add_artist(plt.Line2D([0.062, 0.080], [0.110, 0.110], transform=fig.transFigure,
                         color=ink, linewidth=0.85))
fig.text(0.086, 0.104, "Monthly mean temperature",
         size=8.4, va="center")
fig.add_artist(Rectangle((0.566, 0.098), 0.007, 0.015, transform=fig.transFigure,
                         facecolor=ink, edgecolor="none"))
fig.text(0.579, 0.104, "Average monthly rainfall total", size=8.4, va="center")
fig.text(0.062, 0.072, "Source  TerraClimate city-point estimates (~4 km), via GINC Cities. "
         "Temperature is the midpoint of mean daily highs and lows.",
         size=7.7, color=muted, va="center")
fig.text(0.062, 0.049, "Köppen–Geiger codes are based on the plotted normals. "
         "*Arusha is near the 22°C cutoff between Cwa and Cwb.",
         size=7.7, color=muted, va="center")

output = Path(__file__).resolve().parent
fig.savefig(output / "Tanzania_Climographs_Typography.png", dpi=300)
fig.savefig(output / "Tanzania_Climographs_Typography.pdf", metadata={
    "Title": "Climographs of Tanzania",
    "Subject": "1991–2020 monthly climate normals, TerraClimate via GINC Cities",
})
plt.close(fig)

print(f"Saved the PNG and PDF in {output}")
