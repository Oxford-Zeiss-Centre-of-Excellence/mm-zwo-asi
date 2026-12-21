# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""A minimal camera viewer built only from pymmcore-widgets.

    pixi run -e gui viewer                                   # Micro-Manager folder from `mmcore find`
    pixi run -e gui viewer "C:\\Program Files\\Micro-Manager-2.0"
    pixi run -e gui viewer build/win-mock/adapter            # mock SDK, no camera

Live view, snap, exposure, gain/offset presets, cooler, binning / Hardware
Bin / pixel type, ROI and every camera property. Closing runs the adapter's
cooler warm-up (up to "Cooler warm-up on close (s)") in a worker thread
while a dialog says so.
"""

from __future__ import annotations

import sys

from pymmcore_plus import CMMCorePlus, find_micromanager
from pymmcore_widgets import (
    CameraRoiWidget,
    ExposureWidget,
    ImagePreview,
    LiveButton,
    PropertiesWidget,
    PropertyWidget,
    SnapButton,
)
from qtpy.QtCore import QThread, QTimer, Signal
from qtpy.QtWidgets import (
    QApplication,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

CAM = "Camera"
MODULE, DEVICE = "ZWOASI", "ZWOASI-Camera"

# (label, gain, offset, tooltip) - measured on the ASI6200MM Pro, see docs/user/presets.md
PRESETS = [
    ("Highest DR (0 / 20)", 0, 20, "Gain 0, offset 20: full well, no clipped dark pixels"),
    ("HCG (100 / 50)", 100, 50, "Gain 100 (high conversion gain), offset 50: low read noise"),
    ("ZWO LowestRN (300 / 50)", 300, 50, "ZWO's suggestion; clips ~22 000 dark pixels per frame - not recommended"),
]


def load_camera(mm_dir: str | None = None) -> CMMCorePlus:
    """Load ZWOASI-Camera from a Micro-Manager (or adapter build) folder."""
    mm_dir = mm_dir or find_micromanager()
    core = CMMCorePlus(mm_path=mm_dir)
    core.loadDevice(CAM, MODULE, DEVICE)
    core.initializeDevice(CAM)
    core.setCameraDevice(CAM)
    core.setCircularBufferMemoryFootprint(4096)  # a full ASI6200 frame is 122 MB
    return core


def properties_tab(core: CMMCorePlus, name_pattern: str | None = None) -> QScrollArea:
    """Every camera property, scrollable (the ASI6200 has about 40)."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(PropertiesWidget(property_name_pattern=name_pattern, device_label=CAM, mmcore=core))
    return area


class _Closer(QThread):
    """unloadAllDevices() off the GUI thread: Shutdown() may warm the sensor up for minutes."""

    done = Signal()

    def __init__(self, core: CMMCorePlus, properties_pattern: str | None = None) -> None:
        """`properties_pattern`: regex of the property names in the "All properties" tab (default: all)."""
        super().__init__()
        self._core = core

    def run(self) -> None:
        try:
            if self._core.isSequenceRunning():
                self._core.stopSequenceAcquisition()
            self._core.unloadAllDevices()
        finally:
            self.done.emit()


class ViewerWindow(QMainWindow):
    def __init__(self, core: CMMCorePlus, properties_pattern: str | None = None) -> None:
        """`properties_pattern`: regex of the property names in the "All properties" tab (default: all)."""
        super().__init__()
        self.core = core
        self._closing = False
        self.setWindowTitle(f"{DEVICE} - {core.getProperty(CAM, 'CameraName')}")

        self.preview = ImagePreview(mmcore=core)
        side = QVBoxLayout()

        acq = QHBoxLayout()
        acq.addWidget(SnapButton(mmcore=core))
        acq.addWidget(LiveButton(mmcore=core))
        side.addLayout(acq)
        exp = QFormLayout()
        exp.addRow("Exposure", ExposureWidget(CAM, mmcore=core))
        side.addLayout(exp)

        presets = QGroupBox("Gain / offset preset")
        pl = QVBoxLayout(presets)
        for label, gain, offset, tip in PRESETS:
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, g=gain, o=offset: self.apply_preset(g, o))
            pl.addWidget(b)
        form = QFormLayout()
        for prop in ("Gain", "Offset"):
            form.addRow(prop, PropertyWidget(CAM, prop, mmcore=core))
        pl.addLayout(form)
        side.addWidget(presets)

        readout = QGroupBox("Readout")
        rf = QFormLayout(readout)
        for prop in ("Binning", "Hardware Bin", "PixelType", "High Speed Mode"):
            if core.hasProperty(CAM, prop):
                rf.addRow(prop, PropertyWidget(CAM, prop, mmcore=core))
        side.addWidget(readout)

        self.temp_label = QLabel("-")
        self.power_label = QLabel("-")
        if core.hasProperty(CAM, "Cooler Switch"):
            cooler = QGroupBox("Cooler")
            cf = QFormLayout(cooler)
            for prop in ("Cooler Switch", "Target Temperature", "Cooler warm-up on close (s)", "Fan"):
                if core.hasProperty(CAM, prop):
                    cf.addRow(prop, PropertyWidget(CAM, prop, mmcore=core))
            cf.addRow("Sensor (°C)", self.temp_label)
            cf.addRow("Cooler power (%)", self.power_label)
            side.addWidget(cooler)
            self._timer = QTimer(self)
            self._timer.timeout.connect(self.update_cooler)
            self._timer.start(2000)
            self.update_cooler()
        side.addStretch()

        controls = QWidget()
        controls.setLayout(side)
        tabs = QTabWidget()
        tabs.addTab(controls, "Camera")
        tabs.addTab(CameraRoiWidget(mmcore=core), "ROI")
        tabs.addTab(properties_tab(core, properties_pattern), "All properties")

        central = QWidget()
        lay = QHBoxLayout(central)
        lay.addWidget(self.preview, 3)
        lay.addWidget(tabs, 1)
        self.setCentralWidget(central)
        self.resize(1280, 800)

    def apply_preset(self, gain: int, offset: int) -> None:
        self.core.setProperty(CAM, "Gain", gain)
        self.core.setProperty(CAM, "Offset", offset)

    def update_cooler(self) -> None:
        if self._closing:
            return
        self.temp_label.setText(self.core.getProperty(CAM, "CCDTemperature"))
        if self.core.hasProperty(CAM, "Cooler Power Percentage"):
            self.power_label.setText(self.core.getProperty(CAM, "Cooler Power Percentage"))

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if self._closing or CAM not in self.core.getLoadedDevices():
            event.accept()  # already closed (or closing): nothing to warm up
            return
        event.ignore()
        self._closing = True
        if hasattr(self, "_timer"):
            self._timer.stop()
        cooling = self.core.hasProperty(CAM, "Cooler Switch") and self.core.getProperty(CAM, "Cooler Switch") == "on"
        text = "Warming up the sensor before closing…" if cooling else "Closing the camera…"
        self._dialog = QProgressDialog(text, None, 0, 0, self)
        self._dialog.setWindowTitle("Closing")
        self._dialog.setMinimumDuration(0)
        self._dialog.show()
        self._closer = _Closer(self.core)
        self._closer.done.connect(self._finish_close)
        self._closer.start()

    def _finish_close(self) -> None:
        self._closer.wait()
        self._dialog.close()
        self.close()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    app = QApplication.instance() or QApplication(sys.argv[:1])
    core = load_camera(argv[0] if argv else None)
    win = ViewerWindow(core)
    win.show()
    rc = app.exec()
    # Stop Micro-Manager's event thread before Python exits (Linux/macOS abort otherwise).
    import pymmcore

    pymmcore.CMMCore.registerCallback(core, None)
    return rc
