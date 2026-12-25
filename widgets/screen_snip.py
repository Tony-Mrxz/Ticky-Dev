"""
Lightweight fullscreen region capture overlay for Ticky.

Freezes the active screen onto a darkened canvas so the user can drag-select
any region; copies the cropped QImage to the system clipboard and hands it back
via `captured(QImage)` for Drop Bucket storage.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget


class ScreenCaptureOverlay(QWidget):
    """Frameless top-most snipping overlay for quick desktop captures."""

    captured = Signal(QImage)
    cancelled = Signal()

    def __init__(self, screen=None, parent=None):
        super().__init__(parent)
        self._screen = screen or QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        self._screen_geo = self._screen.geometry() if self._screen else QRect(0, 0, 1920, 1080)
        self._dpr = float(self._screen.devicePixelRatio()) if self._screen else 1.0
        self._backdrop = self._grab_screen()

        self._dragging = False
        self._origin = QPoint()
        self._current = QPoint()

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowFlags(flags)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setGeometry(self._screen_geo)

    def _grab_screen(self) -> QPixmap:
        if not self._screen:
            return QPixmap()
        pm = self._screen.grabWindow(0)
        if not pm.isNull():
            pm.setDevicePixelRatio(self._dpr)
        return pm

    def _selection_rect(self) -> QRect:
        if not self._dragging and self._origin == self._current:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def _crop_selection(self, logical_rect: QRect) -> QImage:
        if self._backdrop.isNull() or logical_rect.width() < 8 or logical_rect.height() < 8:
            return QImage()
        src = self._backdrop.toImage()
        phys_rect = QRect(
            int(round(logical_rect.x() * self._dpr)),
            int(round(logical_rect.y() * self._dpr)),
            int(round(logical_rect.width() * self._dpr)),
            int(round(logical_rect.height() * self._dpr)),
        ).intersected(src.rect())
        if phys_rect.width() < 8 or phys_rect.height() < 8:
            return QImage()
        return src.copy(phys_rect)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()
        elif event.button() == Qt.MouseButton.RightButton:
            self._cancel()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._current = event.position().toPoint()
            sel = self._selection_rect()
            cropped = self._crop_selection(sel)
            self.hide()
            if not cropped.isNull():
                cb = QGuiApplication.clipboard()
                if cb is not None:
                    cb.setImage(cropped)
                self.captured.emit(cropped)
            else:
                self.cancelled.emit()
            self.deleteLater()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._cancel()
            return
        super().keyPressEvent(event)

    def _cancel(self):
        self._dragging = False
        self.hide()
        self.cancelled.emit()
        self.deleteLater()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self._backdrop.isNull():
            painter.drawPixmap(0, 0, self._backdrop)

        # Dimmed mask across screen
        painter.fillRect(self.rect(), QColor(6, 6, 10, 125))

        sel = self._selection_rect()
        if not sel.isNull() and sel.width() > 2 and sel.height() > 2:
            # Punch clear window showing full-brightness captured desktop inside selection
            if not self._backdrop.isNull():
                painter.save()
                painter.setClipRect(sel)
                painter.drawPixmap(0, 0, self._backdrop)
                painter.restore()

            painter.setPen(QPen(QColor("#38BDF8"), 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(sel).adjusted(0.5, 0.5, -0.5, -0.5))

            # Subtle dimension readout pill above/below selection
            dim_text = f"{sel.width()} × {sel.height()}"
            font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            pill_w = fm.horizontalAdvance(dim_text) + 14
            pill_h = 20
            pill_x = max(8, min(self.width() - pill_w - 8, sel.left()))
            pill_y = sel.top() - pill_h - 6 if sel.top() >= pill_h + 10 else min(self.height() - pill_h - 8, sel.bottom() + 6)
            pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(10, 14, 22, 225)))
            painter.drawRoundedRect(pill_rect, 6.0, 6.0)
            painter.setPen(QColor("#F8FAFC"))
            painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, dim_text)
        else:
            # Subtle centered instruction pill before first drag
            hint = "Drag to capture area  ·  Esc to cancel"
            font = QFont("Segoe UI", 10, QFont.Weight.Medium)
            painter.setFont(font)
            fm = painter.fontMetrics()
            pw = fm.horizontalAdvance(hint) + 26
            ph = 30
            rect = QRectF((self.width() - pw) / 2.0, 28.0, pw, ph)
            painter.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
            painter.setBrush(QBrush(QColor(8, 10, 16, 215)))
            painter.drawRoundedRect(rect, 15.0, 15.0)
            painter.setPen(QColor("#F8FAFC"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, hint)
