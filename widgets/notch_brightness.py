"""
Notch Display Brightness subpage widget with a tactile horizontal bar slider.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from styles import theme
from utils import config
from utils.system_controls import BrightnessController, get_brightness

BRIGHTNESS_NOTCH_WIDTH = 396
BRIGHTNESS_NOTCH_HEIGHT = 86
BRIGHTNESS_PADDING_X = 18
BRIGHTNESS_PADDING_Y = 12
BRIGHTNESS_PANEL_W = BRIGHTNESS_NOTCH_WIDTH - BRIGHTNESS_PADDING_X * 2

SUN_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10zm0 8a3 3 0 1 1 0-6 3 3 0 0 1 0 6z"></path>
<path d="M11 2h2v3h-2zm0 17h2v3h-2zM2 11h3v2H2zm17 0h3v2h-3zM4.22 5.64l1.42-1.42 2.12 2.12-1.42 1.42zm12.02 12.02 1.42-1.42 2.12 2.12-1.42 1.42zm1.42-13.44 1.42 1.42-2.12 2.12-1.42-1.42zM7.76 16.24l1.42 1.42-2.12 2.12-1.42-1.42z"></path>
</svg>"""

BACK_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="COLOR_PLACEHOLDER" viewBox="0 0 24 24">
<path d="m14.71 16.29-4.3-4.29 4.3-4.29-1.42-1.42L7.59 12l5.7 5.71z"></path>
</svg>"""


def _svg_pixmap(svg: str, color: str, size: int) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg.replace("COLOR_PLACEHOLDER", color).encode("utf-8")))
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return pm


class BrightnessSliderBar(QWidget):
    """Smooth capsule horizontal slider with click, drag, and mouse-wheel scrubbing."""

    value_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 50
        self._dragging = False
        self._supported = True
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self.setFixedHeight(28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_value(self, pct: int) -> None:
        self._value = max(0, min(100, int(pct)))
        self.update()

    def set_supported(self, supported: bool) -> None:
        self._supported = bool(supported)
        self.setCursor(Qt.CursorShape.PointingHandCursor if supported else Qt.CursorShape.ForbiddenCursor)
        self.update()

    def reload_theme(self) -> None:
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self.update()

    def _update_from_x(self, x: float) -> None:
        if not self._supported:
            return
        pad = 2.0
        usable = max(1.0, float(self.width()) - pad * 2.0)
        ratio = max(0.0, min(1.0, (x - pad) / usable))
        pct = int(round(ratio * 100.0))
        if pct != self._value:
            self._value = pct
            self.update()
            self.value_changed.emit(pct)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._supported:
            self._dragging = True
            self._update_from_x(event.position().x())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._supported:
            self._update_from_x(event.position().x())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        if self._supported:
            step = 5 if event.angleDelta().y() > 0 else -5
            new_val = max(0, min(100, self._value + step))
            if new_val != self._value:
                self._value = new_val
                self.update()
                self.value_changed.emit(new_val)
            event.accept()
            return
        super().wheelEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1.0, 1.0, float(self.width() - 2), float(self.height() - 2))
        radius = rect.height() / 2.0

        # Capsule track background
        painter.setBrush(QBrush(QColor(255, 255, 255, 22)))
        painter.setPen(QPen(QColor(255, 255, 255, 34), 1.0))
        painter.drawRoundedRect(rect, radius, radius)

        if self._supported:
            pad = 2.0
            inner_rect = rect.adjusted(pad, pad, -pad, -pad)
            inner_r = inner_rect.height() / 2.0
            fill_w = max(inner_r * 2.0 if self._value > 0 else 0.0, inner_rect.width() * (self._value / 100.0))

            if fill_w > 0.5:
                painter.save()
                clip = QPainterPath()
                clip.addRoundedRect(inner_rect, inner_r, inner_r)
                painter.setClipPath(clip)

                fill_rect = QRectF(inner_rect.left(), inner_rect.top(), min(inner_rect.width(), fill_w), inner_rect.height())
                fill_col = QColor(self._accent)
                fill_col.setAlpha(230)
                painter.setBrush(QBrush(fill_col))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(fill_rect, inner_r, inner_r)
                painter.restore()

            # Subtle sun end glyphs inside the bar
            cy = rect.center().y()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 190)))
            painter.drawEllipse(QPointF(rect.left() + 14.0, cy), 2.5, 2.5)

            bright_svg = SUN_SVG.replace("COLOR_PLACEHOLDER", "#FFFFFF")
            r_sun = QSvgRenderer(QByteArray(bright_svg.encode("utf-8")))
            r_sun.render(painter, QRectF(rect.right() - 21.0, cy - 7.0, 14.0, 14.0))


class NotchBrightnessWidget(QWidget):
    """Notch subpage exposing live display brightness adjustment."""

    close_requested = Signal()
    _brightness_loaded = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._font = config.load_font_family("DM Sans")
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self._controller = BrightnessController(parent=self)
        self._controller.brightness_applied.connect(self._on_applied)
        self._brightness_loaded.connect(self._on_initial_loaded)

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setPixmap(_svg_pixmap(SUN_SVG, "#FBBF24", 16).scaled(16, 16, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.icon_lbl.setStyleSheet("background: transparent;")
        head.addWidget(self.icon_lbl)

        self.lbl_title = QLabel("BRIGHTNESS", self)
        self.lbl_title.setStyleSheet(
            f"color: #FFFFFF; font-family: '{self._font}', 'Segoe UI', sans-serif; "
            "font-size: 10px; font-weight: 700; letter-spacing: 1.0px; background: transparent;"
        )
        head.addWidget(self.lbl_title)
        head.addStretch(1)

        self.lbl_value = QLabel("--%", self)
        self.lbl_value.setStyleSheet(
            f"color: #E2E8F0; font-family: '{self._font}', 'Segoe UI', sans-serif; "
            "font-size: 11px; font-weight: 700; background: rgba(255, 255, 255, 0.08); "
            "border-radius: 6px; padding: 2px 8px;"
        )
        head.addWidget(self.lbl_value)

        self.btn_back = QToolButton(self)
        self.btn_back.setFixedSize(22, 22)
        self.btn_back.setIcon(QIcon(_svg_pixmap(BACK_SVG, "#CBD5E1", 15)))
        self.btn_back.setIconSize(QSize(15, 15))
        self.btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back.setToolTip("Back to Dashboard")
        self.btn_back.setStyleSheet("""
            QToolButton {
                background: rgba(255, 255, 255, 0.08);
                border: none;
                border-radius: 11px;
            }
            QToolButton:hover {
                background: rgba(255, 255, 255, 0.18);
            }
        """)
        self.btn_back.clicked.connect(self.close_requested.emit)
        head.addWidget(self.btn_back)

        root.addLayout(head)

        self.slider_bar = BrightnessSliderBar(self)
        self.slider_bar.value_changed.connect(self._on_slider_moved)
        root.addWidget(self.slider_bar)

    def refresh_brightness(self) -> None:
        self._font = config.load_font_family("DM Sans")
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self.slider_bar.reload_theme()
        threading.Thread(
            target=lambda: self._brightness_loaded.emit(get_brightness()),
            name="TickyBrightnessRead",
            daemon=True,
        ).start()

    def _on_initial_loaded(self, val) -> None:
        if val is None:
            self.slider_bar.set_supported(False)
            self.lbl_value.setText("Unavailable")
        else:
            pct = max(0, min(100, int(val)))
            self.slider_bar.set_supported(True)
            self.slider_bar.set_value(pct)
            self.lbl_value.setText(f"{pct}%")

    def _on_slider_moved(self, pct: int) -> None:
        self.lbl_value.setText(f"{pct}%")
        self._controller.set_brightness_async(pct)

    def _on_applied(self, pct: int, supported: bool) -> None:
        if not supported:
            self.slider_bar.set_supported(False)
            self.lbl_value.setText("Unavailable")

    def shutdown(self) -> None:
        self._controller.stop()
