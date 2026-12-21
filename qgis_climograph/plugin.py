"""QGIS menu action and interactive layout editor."""

import calendar
import json
from pathlib import Path

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor

try:
    from qgis.PyQt.QtGui import QAction
except ImportError:  # Qt 5
    from qgis.PyQt.QtWidgets import QAction

from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFontComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qgis.core import QgsApplication, QgsPrintLayout, QgsProject, QgsTask
from qgis.gui import QgsColorButton

from .climate import (
    era5_normals,
    location_label,
    search_locations,
    terraclimate_normals,
)
from .layout_chart import add_climograph

COLORS = {
    "fill": ("Temperature fill", "#e9b658"),
    "line": ("Temperature line", "#242420"),
    "bars": ("Precipitation bars", "#242420"),
    "grid": ("Grid lines", "#969184"),
    "background": ("Background", "#f8f4eb"),
    "text": ("Text and axes", "#242420"),
}
SOURCES = {
    "TerraClimate v1.1": (terraclimate_normals, "TerraClimate v1.1 · Climatology Lab"),
    "ERA5 via Open-Meteo": (era5_normals, "ERA5 reanalysis · Open-Meteo"),
}
ALIGN = getattr(Qt, "AlignmentFlag", Qt)


class ClimographPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None

    def initGui(self):
        self.action = QAction("Climograph Layout", self.iface.mainWindow())
        self.action.triggered.connect(self.open_dialog)
        self.iface.addPluginToMenu("&Climograph Layout", self.action)

    def unload(self):
        if self.dialog is not None:
            self.dialog.close()
        if self.action is not None:
            self.iface.removePluginMenu("&Climograph Layout", self.action)
            self.action.deleteLater()

    def open_dialog(self):
        if self.dialog is None:
            self.dialog = ClimographDialog(self.iface)
        self.dialog.refresh_layouts()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()


class ClimographDialog(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.iface = iface
        self.task = None
        self.attribution = "Manually entered data"
        self.period_label = "Monthly climate data"
        self.edited = False
        self.loaded_coordinates = None
        self.setWindowTitle("Climograph Layout")
        self.resize(560, 600)
        self.tabs = QTabWidget()
        self._data_tab()
        self._style_tab()
        self._layout_tab()

        self.status = QLabel(
            "Search for a city, use coordinates, or load the offline example."
        )
        self.status.setWordWrap(True)
        self.insert = QPushButton("Add to Print Layout")
        self.insert.clicked.connect(self.insert_chart)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(close)
        buttons.addWidget(self.insert)

        content = QVBoxLayout(self)
        content.addWidget(self.tabs)
        content.addWidget(self.status)
        content.addLayout(buttons)

    def _data_tab(self):
        tab = QWidget()
        form = QFormLayout(tab)
        self.search = QLineEdit()
        self.search.setPlaceholderText("e.g. Lilongwe or Dar es Salaam, TZ")
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.find_city)
        self.search.returnPressed.connect(self.find_city)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search)
        search_row.addWidget(self.search_button)
        form.addRow("City name", search_row)

        self.matches = QComboBox()
        self.matches.setEnabled(False)
        form.addRow("Matches", self.matches)
        self.title = QLineEdit()
        self.title.setMaxLength(75)
        form.addRow("Chart title", self.title)

        self.latitude = self._coordinate(-90, 90)
        self.longitude = self._coordinate(-180, 180)
        coordinates = QHBoxLayout()
        coordinates.addWidget(QLabel("Latitude"))
        coordinates.addWidget(self.latitude)
        coordinates.addWidget(QLabel("Longitude"))
        coordinates.addWidget(self.longitude)
        form.addRow("Coordinates", coordinates)
        self.matches.currentIndexChanged.connect(self.choose_match)
        self.latitude.valueChanged.connect(self.reset_location_data)
        self.longitude.valueChanged.connect(self.reset_location_data)

        self.source = QComboBox()
        self.source.addItems(SOURCES.keys())
        self.end_year = QComboBox()
        self.end_year.addItems(["2020", "2025"])
        self.end_year.setCurrentText("2025")
        form.addRow("Data source", self.source)
        form.addRow("End year (starts in 1991)", self.end_year)

        self.fetch_button = QPushButton("Fetch monthly data")
        self.fetch_button.clicked.connect(self.fetch_data)
        self.sample_button = QPushButton("Load Lilongwe example")
        self.sample_button.clicked.connect(self.load_sample)
        source_buttons = QHBoxLayout()
        source_buttons.addWidget(self.fetch_button)
        source_buttons.addWidget(self.sample_button)
        form.addRow(source_buttons)

        self.table = QTableWidget(12, 2)
        self.table.setVerticalHeaderLabels(list(calendar.month_abbr)[1:])
        self.table.setHorizontalHeaderLabels(
            ["Mean temperature (°C)", "Precipitation (mm)"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 175)
        self.table.itemChanged.connect(self.mark_edited)
        form.addRow(self.table)
        self.tabs.addTab(tab, "Data")

    @staticmethod
    def _coordinate(minimum, maximum):
        field = QDoubleSpinBox()
        field.setDecimals(5)
        field.setRange(minimum, maximum)
        field.setSingleStep(0.01)
        return field

    def _style_tab(self):
        tab = QWidget()
        form = QFormLayout(tab)
        self.colors = {}
        for key, (label, color) in COLORS.items():
            button = QgsColorButton()
            button.setColor(QColor(color))
            self.colors[key] = button
            form.addRow(label, button)
        self.font = QFontComboBox()
        form.addRow("Chart font", self.font)
        self.tabs.addTab(tab, "Style")

    def _layout_tab(self):
        tab = QWidget()
        form = QFormLayout(tab)
        self.layouts = QComboBox()
        self.layouts.currentIndexChanged.connect(self.refresh_pages)
        self.page = QSpinBox()
        self.page.setRange(1, 1)
        self.width = QDoubleSpinBox()
        self.width.setRange(65, 500)
        self.width.setValue(160)
        self.width.setSuffix(" mm")
        form.addRow("Print layout", self.layouts)
        form.addRow("Page", self.page)
        form.addRow("Chart width", self.width)
        note = QLabel(
            "The chart may be reduced to fit the page. Move it as a group, "
            "or ungroup it in Print Layout to edit individual items."
        )
        note.setWordWrap(True)
        form.addRow(note)
        self.tabs.addTab(tab, "Layout")

    def refresh_layouts(self):
        selected = self.layouts.currentData()
        self.layouts.blockSignals(True)
        self.layouts.clear()
        self.layouts.addItem("Create a new print layout", None)
        for layout in QgsProject.instance().layoutManager().layouts():
            if isinstance(layout, QgsPrintLayout):
                self.layouts.addItem(layout.name(), layout.name())
        index = (
            self.layouts.findData(selected)
            if selected
            else (1 if self.layouts.count() > 1 else 0)
        )
        self.layouts.setCurrentIndex(max(index, 0))
        self.layouts.blockSignals(False)
        self.refresh_pages()

    def refresh_pages(self):
        name = self.layouts.currentData()
        layout = (
            QgsProject.instance().layoutManager().layoutByName(name) if name else None
        )
        self.page.setMaximum(
            max(1, layout.pageCollection().pageCount()) if layout else 1
        )

    def _start_task(self, description, operation, apply):
        if self.task is not None:
            return
        self.status.setText(description + "…")
        self.tabs.widget(0).setEnabled(False)
        self.insert.setEnabled(False)

        def finished(error, result=None):
            task = self.task
            self.task = None
            self.tabs.widget(0).setEnabled(True)
            self.insert.setEnabled(True)
            if task is not None and task.isCanceled():
                self.status.setText("Request cancelled.")
            elif error is not None:
                self.status.setText(f"Request failed: {error}")
            else:
                apply(result)

        self.task = QgsTask.fromFunction(
            description, lambda task: operation(), on_finished=finished
        )
        QgsApplication.taskManager().addTask(self.task)

    def closeEvent(self, event):
        if self.task is not None:
            self.task.cancel()
        super().closeEvent(event)

    def find_city(self):
        query = self.search.text().strip()
        if not query:
            self.status.setText("Enter a city name first.")
            return
        self._start_task(
            "Searching for cities", lambda: search_locations(query), self.show_matches
        )

    def show_matches(self, matches):
        self.matches.blockSignals(True)
        self.matches.clear()
        for location in matches:
            self.matches.addItem(location_label(location), location)
        self.matches.blockSignals(False)
        self.matches.setEnabled(bool(matches))
        if matches:
            self.choose_match()
            self.status.setText(
                "Choose the matching location, then fetch monthly data."
            )
        else:
            self.status.setText(
                "No matches found. Try a different spelling or enter coordinates."
            )

    def choose_match(self):
        location = self.matches.currentData()
        if location:
            self.latitude.setValue(location["latitude"])
            self.longitude.setValue(location["longitude"])
            self.title.setText(location["name"])

    def reset_location_data(self):
        point = (self.latitude.value(), self.longitude.value())
        if self.loaded_coordinates is not None and point != self.loaded_coordinates:
            self.table.clearContents()
            self.loaded_coordinates = None
            self.attribution = "Manually entered data"
            self.period_label = "Monthly climate data"
            self.edited = False
            self.status.setText(
                "Location changed. Fetch data again or enter monthly values."
            )

    def fetch_data(self):
        source, attribution = SOURCES[self.source.currentText()]
        latitude, longitude = self.latitude.value(), self.longitude.value()
        end_year = int(self.end_year.currentText())
        period = (
            f"Monthly climate normals, 1991–{end_year}"
            if end_year == 2020
            else f"Monthly climate averages, 1991–{end_year}"
        )
        if not self.title.text().strip():
            self.title.setText(f"{latitude:.4f}°, {longitude:.4f}°")
        detail = f"{attribution} · {latitude:.4f}°, {longitude:.4f}°"
        self._start_task(
            "Downloading monthly climate data",
            lambda: source(latitude, longitude, end_year),
            lambda values: self.populate_table(*values, period, detail),
        )

    def load_sample(self):
        sample = json.loads(
            Path(__file__).with_name("sample.json").read_text(encoding="utf-8")
        )
        self.title.setText("Lilongwe, Malawi")
        self.latitude.setValue(sample["latitude"])
        self.longitude.setValue(sample["longitude"])
        self.source.setCurrentText("TerraClimate v1.1")
        self.end_year.setCurrentText("2025")
        self.populate_table(
            sample["temperature"],
            sample["precipitation"],
            "Monthly climate averages, 1991–2025",
            "TerraClimate v1.1 · Climatology Lab",
        )

    def populate_table(self, temperatures, precipitation, period, attribution):
        self.period_label = period
        self.attribution = attribution
        self.edited = False
        self.loaded_coordinates = (self.latitude.value(), self.longitude.value())
        self.table.blockSignals(True)
        for column, values in enumerate((temperatures, precipitation)):
            for row, value in enumerate(values):
                item = QTableWidgetItem(f"{value:.2f}")
                item.setTextAlignment(ALIGN.AlignRight | ALIGN.AlignVCenter)
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)
        self.status.setText(
            "Monthly values are ready. You can edit them before inserting the chart."
        )

    def mark_edited(self, item):
        self.edited = True

    def _monthly_values(self, column):
        values = []
        for row in range(12):
            try:
                item = self.table.item(row, column)
                values.append(
                    float(item.text().strip().replace(",", "."))
                    if item
                    else float("nan")
                )
            except ValueError as error:
                month = calendar.month_name[row + 1]
                raise ValueError(f"Enter a numeric value for {month}.") from error
        return values

    def insert_chart(self):
        manager = QgsProject.instance().layoutManager()
        selected = self.layouts.currentData()
        layout = manager.layoutByName(selected) if selected else None
        if selected and layout is None:
            self.refresh_layouts()
            self.status.setText(
                "The selected layout is no longer open. Choose a layout and try again."
            )
            return
        is_new = layout is None
        if is_new:
            layout = QgsPrintLayout(QgsProject.instance())
            layout.initializeDefaults()
            layout.setName(manager.generateUniqueTitle())
        attribution = self.attribution
        if self.edited and attribution != "Manually entered data":
            attribution = f"{attribution} · edited"
        try:
            group = add_climograph(
                layout,
                self.page.value() - 1,
                self.width.value(),
                self.title.text(),
                self.period_label,
                attribution,
                self._monthly_values(0),
                self._monthly_values(1),
                {name: button.color().name() for name, button in self.colors.items()},
                self.font.currentFont().family(),
            )
        except (RuntimeError, ValueError) as error:
            self.status.setText(str(error))
            return
        if is_new and not manager.addLayout(layout):
            self.status.setText("QGIS could not save the new print layout.")
            return
        self.refresh_layouts()
        self.layouts.setCurrentIndex(self.layouts.findData(layout.name()))
        self.hide()
        designer = self.iface.openLayoutDesigner(layout)
        if designer is not None:
            designer.selectItems([group])
