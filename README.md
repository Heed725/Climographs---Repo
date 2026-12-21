# City Climograph Maker

Make a textbook-style climograph for a city or a set of coordinates. The filled curve shows monthly mean temperature and the black bars show monthly precipitation. Both data sources offer **1991–2020** standard climate normals or **1991–2025** extended averages through December 2025.

![Five climographs for Dar es Salaam, Morogoro, Arusha, Mwanza, and Mbeya](examples/tanzania-five-cities.webp)

*The original Tanzania comparison uses TerraClimate city-point normals published by GINC Cities. The live TerraClimate v1.1 option can return different values.*

## QGIS Print Layout plugin

![Climograph Layout icon](qgis_climograph/icon.svg)

[Download qgis_climograph-0.1.3.zip](https://github.com/Heed725/Climographs---Repo/releases/download/v0.1.3/qgis_climograph-0.1.3.zip). In QGIS go to **Plugins → Manage and Install Plugins → Install from ZIP**, choose that file, and enable **Climograph Layout**. The plugin uses the Python already included with QGIS and does not require pip packages. Tested with QGIS 3.40.6.

1. Click the **Climograph Layout** toolbar icon or open **Plugins → Climograph Layout → Climograph Layout**.
2. On **Data**, search for a city or enter coordinates. Choose TerraClimate or ERA5 and set **Start year** and **End year**, then click **Fetch monthly data**. Set both to the same year (e.g. 2025) to plot that year’s twelve monthly values. For a range, the chart averages each calendar month across the selected years. You can also enter all 12 values yourself or click **Load Lilongwe example** to try it offline.
3. On **Style**, set the font and the colours for the temperature fill and line, precipitation bars, grid, background, and text.
4. On **Layout**, choose an existing layout and page or create a new layout. Set a chart width and click **Add to Print Layout**.
5. In Print Layout, move the selected chart as a group. To edit any element, select the group, choose **Items → Ungroup**, then select its named item in the Items panel. Under **Item Properties**, change a bar's fill, a curve's stroke, or a label's text and font. To change monthly values and update the plotted scales, edit the table in the plugin and insert a new chart.

![Lilongwe climograph exported directly from QGIS Print Layout](examples/qgis-layout-lilongwe.webp)

The chart is saved as native layout polygons, polylines, and labels in the QGIS project. It can be reopened, edited, and exported with the layout.

Plugin year ranges are **1950–2025** for TerraClimate and **1940–2025** for ERA5. The offline Lilongwe example uses 1991–2025.

**Plugin 0.1.3** redraws the gold climograph as a square vector icon for QGIS.

**Plugin 0.1.2** uses the supplied climograph image for the QGIS toolbar and Plugin Manager icon.

**Plugin 0.1.1** adds a selectable start and end year, single-year climographs, and a toolbar icon.

**Plugin 0.1.0** adds editable Print Layout climographs, TerraClimate and ERA5 downloads, and manual monthly values.

## Run on Windows

1. Install [Python 3.10 or newer](https://www.python.org/downloads/windows/). Enable the Python launcher or **Add Python to PATH** during installation.
2. On GitHub, choose **Code → Download ZIP** and extract the full archive.
3. Double-click [Make_Climograph.bat](Make_Climograph.bat). It uses existing plotting packages when available and sets up a local environment when packages are missing.
4. Enter a city, such as `Dar es Salaam, TZ` or `Nairobi, Kenya`, then select the correct location. Enter `coords` to use decimal latitude and longitude.
5. Choose **1 for TerraClimate** or **2 for ERA5**. Press Enter to use TerraClimate.
6. Enter **2025** to include data through December 2025, or press Enter for the standard 1991–2020 period.
7. Open **Climographs** for the A4 PDF and the 300 dpi PNG. Enter another city to generate the next chart or type `q` to quit.

The city search and climate data downloads require an internet connection. Each filename includes the location, coordinates, and data source, so the two sources can be exported for the same city in one folder. Exports for the extended period end in `_1991-2025` to keep the standard exports separate.

## How to read the chart

Read the filled curve against the left axis in **°C** and the black bars against the right axis in **mm**. The annual precipitation figure is the sum of the 12 average monthly totals. Each single-city chart chooses scales for its own data. Use the labelled values when comparing charts.

| Arusha · TerraClimate v1.1 (1991–2020) | Arusha · ERA5 (1991–2020) |
| --- | --- |
| ![Arusha climograph using TerraClimate v1.1](examples/arusha-terraclimate.webp) | ![Arusha climograph using ERA5](examples/arusha-era5.webp) |

## Run with Python

From the extracted folder:

```sh
python -m pip install -r requirements.txt
python make_climograph.py
```

On Windows, `py -3` also works in place of `python`. For the illustrated typography, install **Playfair Display**, **Barlow Condensed**, and **DM Sans**. Matplotlib uses fallback fonts if they are absent.

Run `python examples/Make_Tanzania_Climographs.py` to regenerate the five-city comparison from its included GINC Cities figures. This example uses common scales across panels and works offline after the plotting packages are installed.

## Climate data and methods

| Source | Temperature curve | Precipitation bars |
| --- | --- | --- |
| [TerraClimate v1.1](https://www.climatologylab.org/terraclimate.html) | For each calendar month, average the midpoint of monthly mean daily highs and lows across the selected period | Monthly precipitation totals averaged by calendar month across the selected period |
| [ERA5 via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) | Daily mean temperatures averaged within each year and month, then averaged by calendar month across the selected period | Daily precipitation summed within each year and month, then averaged by calendar month across the selected period |

Both sources provide gridded estimates. Differences can reflect grid resolution, elevation, and how the products calculate temperature. The TerraClimate option downloads point subsets from the [Northwest Knowledge Network THREDDS catalog](https://tds-proxy.nkn.uidaho.edu/thredds/terraclimate_aggregated.html) and calculates normals from the monthly archive. Use coordinates for an inland point if the selected TerraClimate cell has no data, or choose ERA5 for ocean coverage. Location search uses [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api), based on GeoNames.

TerraClimate reference: Abatzoglou, J. T., Dobrowski, S. Z., Parks, S. A., and Hegewisch, K. C. (2018). *TerraClimate, a high-resolution global dataset of monthly climate and climatic water balance from 1958–2015*. [Scientific Data](https://doi.org/10.1038/sdata.2017.191).
