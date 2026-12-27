"""
Notch Agent Alert Widget: renders completion summaries with a Switch button,
blocking Allow / Deny permission prompts, and quick input replies from background AI agents.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QByteArray, QFileInfo, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFileIconProvider,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
import psutil

from styles import theme
from utils import config

AGENT_ALERT_WIDTH = 468
AGENT_ALERT_HEIGHT = 92
AGENT_ALERT_INPUT_HEIGHT = 124
AGENT_ALERT_PADDING_X = 16
AGENT_ALERT_PADDING_Y = 12

# Clean monochrome 24x24 vector emblems tinted dynamically per agent accent color
_AGENT_SVGS = {
    # Antigravity: sleek lifted delta apex + orbital gravity sweep
    "antigravity": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<path d="M12 3.2L4.4 19.6h3.2l1.6-3.7h5.6l1.6 3.7h3.2L12 3.2zm0 5.3l1.9 4.7h-3.8L12 8.5z" fill="COLOR_PLACEHOLDER"/>
<path d="M3.2 14.5c2.6-2.4 5.7-3.6 8.8-3.6s6.2 1.2 8.8 3.6" stroke="#FFFFFF" stroke-width="1.7" stroke-linecap="round" opacity="0.88"/>
</svg>""",
    # Claude / Claude Code: signature radial starburst mark
    "claude": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<path d="M12 2.5v19M3.8 7.25l16.4 9.5M20.2 7.25l-16.4 9.5M7.25 3.8l9.5 16.4M16.75 3.8l-9.5 16.4M2.5 12h19" stroke="COLOR_PLACEHOLDER" stroke-width="2.1" stroke-linecap="round"/>
<circle cx="12" cy="12" r="2.2" fill="COLOR_PLACEHOLDER"/>
</svg>""",
    # OpenCode: minimalist framed prompt emblem
    "opencode": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<rect x="3" y="4" width="18" height="16" rx="4" stroke="COLOR_PLACEHOLDER" stroke-width="2"/>
<path d="M7.5 9.2L10.8 12l-3.3 2.8M12.5 15h4" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>""",
    # Qoder: crisp faceted geometric Q with diagonal tail
    "qoder": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<circle cx="11.5" cy="11.5" r="7.2" stroke="COLOR_PLACEHOLDER" stroke-width="2.5"/>
<path d="M14.2 14.2l5.6 5.6" stroke="#FFFFFF" stroke-width="2.5" stroke-linecap="round"/>
<circle cx="11.5" cy="11.5" r="2.4" fill="COLOR_PLACEHOLDER"/>
</svg>""",
    # Cursor: sleek pointed prism chevron
    "cursor": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<path d="M5 4l14 6.5-6.3 2.2L10.5 19 5 4z" fill="COLOR_PLACEHOLDER" stroke="#FFFFFF" stroke-width="1.4" stroke-linejoin="round"/>
</svg>""",
    # Codex / OpenAI: geometric hex aperture knot
    "codex": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<polygon points="12,3 19.8,7.5 19.8,16.5 12,21 4.2,16.5 4.2,7.5" stroke="COLOR_PLACEHOLDER" stroke-width="2.1" stroke-linejoin="round"/>
<circle cx="12" cy="12" r="3" fill="#FFFFFF"/>
</svg>""",
    # Generic AI agent fallback: crisp four-point spark
    "generic": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
<path d="M12 3l2.1 6.2L20.3 11.3l-6.2 2.1L12 19.6l-2.1-6.2-6.2-2.1 6.2-2.1L12 3z" fill="COLOR_PLACEHOLDER"/>
<circle cx="18.2" cy="5.8" r="1.4" fill="#FFFFFF"/>
</svg>""",
}

_SHELL_EXES = {"cmd.exe", "powershell.exe", "pwsh.exe", "windowsterminal.exe", "conhost.exe", "python.exe", "pythonw.exe"}


def _render_agent_logo_pixmap(agent: str, color_hex: str, window_hwnd: int = 0, size: int = 26) -> QPixmap:
    key = (agent or "").strip().lower()
    svg_tpl = None
    for brand, tpl in _AGENT_SVGS.items():
        if brand != "generic" and brand in key:
            svg_tpl = tpl
            break

    # For custom desktop apps with a non-shell GUI HWND, try extracting its real app icon first
    if svg_tpl is None and window_hwnd:
        try:
            import ctypes
            from ctypes import wintypes

            pid = wintypes.DWORD(0)
            ctypes.windll.user32.GetWindowThreadProcessId(int(window_hwnd), ctypes.byref(pid))
            if pid.value:
                exe = psutil.Process(int(pid.value)).exe()
                if exe and os.path.basename(exe).lower() not in _SHELL_EXES:
                    icon = QFileIconProvider().icon(QFileInfo(exe))
                    pm = icon.pixmap(size, size)
                    if not pm.isNull():
                        return pm
        except Exception:
            pass

    svg = (svg_tpl or _AGENT_SVGS["generic"]).replace("COLOR_PLACEHOLDER", color_hex)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    pm.setDevicePixelRatio(2.0)
    return pm


def preferred_alert_dimensions(event: dict | None) -> tuple[int, int]:
    if not isinstance(event, dict):
        return AGENT_ALERT_WIDTH, AGENT_ALERT_HEIGHT
    if event.get("kind") == "input" and (event.get("requires_decision") or event.get("choices")):
        return AGENT_ALERT_WIDTH, AGENT_ALERT_INPUT_HEIGHT
    return AGENT_ALERT_WIDTH, AGENT_ALERT_HEIGHT


class NotchAgentAlertWidget(QWidget):
    """Rich interactive card inside the Notch for AI Agent bridge events."""

    decision_made = Signal(str, str, str)   # event_id, decision ('allow'|'deny'|'reply'), text
    switch_requested = Signal(dict)         # event dict -> focus window + dismiss
    dismissed = Signal(str)                 # event_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._font = config.load_font_family("DM Sans")
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self._event: dict = {}
        self._choice_buttons: list[QPushButton] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        main_row = QHBoxLayout()
        main_row.setContentsMargins(0, 0, 0, 0)
        main_row.setSpacing(12)

        # Left brand logo badge
        self.lbl_badge = QLabel(self)
        self.lbl_badge.setFixedSize(44, 44)
        self.lbl_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_row.addWidget(self.lbl_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        # Center text stack
        center = QVBoxLayout()
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(3)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(6)

        self.lbl_agent = QLabel("ANTIGRAVITY", self)
        meta_row.addWidget(self.lbl_agent)

        self.lbl_kind = QLabel("DONE", self)
        meta_row.addWidget(self.lbl_kind)

        self.lbl_queue = QLabel("", self)
        self.lbl_queue.hide()
        meta_row.addWidget(self.lbl_queue)
        meta_row.addStretch(1)
        center.addLayout(meta_row)

        self.lbl_summary = QLabel("", self)
        self.lbl_summary.setWordWrap(True)
        self.lbl_summary.setMaximumHeight(42)
        center.addWidget(self.lbl_summary)

        main_row.addLayout(center, 1)

        # Right stacked buttons
        btn_col = QVBoxLayout()
        btn_col.setContentsMargins(0, 0, 0, 0)
        btn_col.setSpacing(6)
        btn_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.btn_primary = QPushButton("Switch", self)
        self.btn_primary.setFixedSize(88, 28)
        self.btn_primary.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_primary.clicked.connect(self._on_primary_clicked)
        btn_col.addWidget(self.btn_primary)

        sub_row = QHBoxLayout()
        sub_row.setContentsMargins(0, 0, 0, 0)
        sub_row.setSpacing(4)

        self.btn_secondary = QPushButton("Dismiss", self)
        self.btn_secondary.setFixedHeight(24)
        self.btn_secondary.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_secondary.clicked.connect(self._on_secondary_clicked)
        sub_row.addWidget(self.btn_secondary, 1)

        self.btn_mini_switch = QPushButton("↗", self)
        self.btn_mini_switch.setFixedSize(26, 24)
        self.btn_mini_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mini_switch.setToolTip("Switch to agent window")
        self.btn_mini_switch.clicked.connect(self._on_switch_only)
        sub_row.addWidget(self.btn_mini_switch)

        btn_col.addLayout(sub_row)
        main_row.addLayout(btn_col)
        root.addLayout(main_row)

        # Bottom input / quick-choices bar (only for input events)
        self.input_bar = QWidget(self)
        self.input_bar_lay = QHBoxLayout(self.input_bar)
        self.input_bar_lay.setContentsMargins(0, 0, 0, 0)
        self.input_bar_lay.setSpacing(6)

        self.choices_wrap = QWidget(self.input_bar)
        self.choices_lay = QHBoxLayout(self.choices_wrap)
        self.choices_lay.setContentsMargins(0, 0, 0, 0)
        self.choices_lay.setSpacing(5)
        self.input_bar_lay.addWidget(self.choices_wrap, 0)

        self.input_edit = QLineEdit(self.input_bar)
        self.input_edit.setPlaceholderText("Reply briefly or click Switch…")
        self.input_edit.setFixedHeight(26)
        self.input_edit.returnPressed.connect(self._on_send_input)
        self.input_bar_lay.addWidget(self.input_edit, 1)

        self.btn_send_input = QPushButton("Send", self.input_bar)
        self.btn_send_input.setFixedSize(56, 26)
        self.btn_send_input.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_send_input.clicked.connect(self._on_send_input)
        self.input_bar_lay.addWidget(self.btn_send_input)

        self.input_bar.hide()
        root.addWidget(self.input_bar)

    def set_event(self, event: dict, queued_count: int = 0) -> None:
        self._event = dict(event or {})
        self._font = config.load_font_family("DM Sans")
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)

        agent = str(self._event.get("agent") or "Agent").strip()
        color_hex = str(self._event.get("color") or self._accent)
        kind = str(self._event.get("kind") or "completed")
        summary = str(self._event.get("summary") or self._event.get("title") or "Update from agent").strip()
        choices = list(self._event.get("choices") or [])
        requires_decision = bool(self._event.get("requires_decision", False))

        c = QColor(color_hex)
        if not c.isValid():
            c = QColor(self._accent)
        rgb = f"{c.red()}, {c.green()}, {c.blue()}"

        self.lbl_badge.clear()
        self.lbl_badge.setPixmap(
            _render_agent_logo_pixmap(
                agent,
                c.name(),
                window_hwnd=int(self._event.get("window_hwnd") or 0),
                size=26,
            )
        )
        self.lbl_badge.setStyleSheet(
            f"background: rgba({rgb}, 38); border: 1px solid rgba({rgb}, 135); "
            f"border-radius: 12px;"
        )

        self.lbl_agent.setText(agent.upper())
        self.lbl_agent.setStyleSheet(
            f"color: {c.name()}; font-family: '{self._font}'; font-size: 9.5px; "
            f"font-weight: 800; letter-spacing: 0.7px; background: transparent;"
        )

        kind_meta = {
            "completed": ("DONE", "#34D399", "rgba(16, 185, 129, 36)"),
            "permission": ("PERMISSION", "#FBBF24", "rgba(245, 158, 11, 38)"),
            "input": ("INPUT NEEDED", "#C084FC", "rgba(168, 85, 247, 38)"),
        }.get(kind, ("UPDATE", "#38BDF8", "rgba(56, 189, 248, 36)"))

        self.lbl_kind.setText(kind_meta[0])
        self.lbl_kind.setStyleSheet(
            f"color: {kind_meta[1]}; background: {kind_meta[2]}; border-radius: 5px; "
            f"padding: 1px 6px; font-family: '{self._font}'; font-size: 8.5px; font-weight: 800;"
        )

        if queued_count > 0:
            self.lbl_queue.setText(f"+{queued_count} queued")
            self.lbl_queue.setStyleSheet(
                f"color: rgba(255,255,255,140); font-family: '{self._font}'; font-size: 9px; background: transparent;"
            )
            self.lbl_queue.show()
        else:
            self.lbl_queue.hide()

        self.lbl_summary.setText(summary)
        self.lbl_summary.setStyleSheet(
            f"color: #F8FAFC; font-family: '{self._font}', 'Segoe UI', sans-serif; "
            f"font-size: 12px; font-weight: 600; background: transparent;"
        )

        self.btn_mini_switch.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,18); border: 1px solid rgba(255,255,255,26); "
            "border-radius: 7px; color: #E2E8F0; font-size: 11px; font-weight: 700; }"
            "QPushButton:hover { background: rgba(255,255,255,34); color: #FFFFFF; }"
        )

        if kind == "permission":
            self.btn_primary.setText("Allow")
            self.btn_primary.setStyleSheet(
                f"QPushButton {{ background: #10B981; border: none; border-radius: 8px; color: #FFFFFF; "
                f"font-family: '{self._font}'; font-size: 11px; font-weight: 700; }}"
                "QPushButton:hover { background: #34D399; }"
            )
            self.btn_secondary.setText("Deny")
            self.btn_secondary.setStyleSheet(
                f"QPushButton {{ background: rgba(239, 68, 68, 42); border: 1px solid rgba(239, 68, 68, 130); "
                f"border-radius: 7px; color: #FCA5A5; font-family: '{self._font}'; font-size: 10px; font-weight: 700; }}"
                "QPushButton:hover { background: #EF4444; color: #FFFFFF; }"
            )
            self.btn_mini_switch.show()
        else:
            self.btn_primary.setText("Switch")
            self.btn_primary.setStyleSheet(
                f"QPushButton {{ background: {c.name()}; border: none; border-radius: 8px; color: #06060A; "
                f"font-family: '{self._font}'; font-size: 11px; font-weight: 800; }}"
                "QPushButton:hover { background: #FFFFFF; }"
            )
            self.btn_secondary.setText("Dismiss")
            self.btn_secondary.setStyleSheet(
                f"QPushButton {{ background: rgba(255,255,255,16); border: 1px solid rgba(255,255,255,24); "
                f"border-radius: 7px; color: #CBD5E1; font-family: '{self._font}'; font-size: 10px; font-weight: 600; }}"
                "QPushButton:hover { background: rgba(255,255,255,30); color: #FFFFFF; }"
            )
            self.btn_mini_switch.hide()

        # Input/Choices bar
        while self._choice_buttons:
            b = self._choice_buttons.pop()
            self.choices_lay.removeWidget(b)
            b.deleteLater()

        show_input = kind == "input" and (requires_decision or bool(choices))
        self.input_bar.setVisible(show_input)
        if show_input:
            self.input_edit.clear()
            self.input_edit.setStyleSheet(
                f"QLineEdit {{ background: rgba(255,255,255,14); border: 1px solid rgba(255,255,255,28); "
                f"border-radius: 7px; color: #FFFFFF; font-family: '{self._font}'; font-size: 11px; padding: 0 8px; }}"
            )
            self.btn_send_input.setStyleSheet(
                f"QPushButton {{ background: {c.name()}; border: none; border-radius: 7px; color: #06060A; "
                f"font-family: '{self._font}'; font-size: 10.5px; font-weight: 800; }}"
            )
            self.choices_wrap.setVisible(bool(choices))
            for ch in choices[:3]:
                btn = QPushButton(ch[:18], self.choices_wrap)
                btn.setFixedHeight(26)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setStyleSheet(
                    f"QPushButton {{ background: rgba(255,255,255,16); border: 1px solid rgba({rgb}, 110); "
                    f"border-radius: 7px; color: #F8FAFC; font-family: '{self._font}'; font-size: 10px; "
                    f"font-weight: 600; padding: 0 8px; }}"
                    f"QPushButton:hover {{ background: {c.name()}; color: #06060A; }}"
                )
                btn.clicked.connect(lambda _c=False, val=ch: self._on_choice_clicked(val))
                self.choices_lay.addWidget(btn)
                self._choice_buttons.append(btn)
            self.input_edit.setVisible(requires_decision)
            self.btn_send_input.setVisible(requires_decision)

    def _on_primary_clicked(self):
        if not self._event:
            return
        if self._event.get("kind") == "permission":
            self.decision_made.emit(str(self._event.get("id") or ""), "allow", "")
        else:
            self.switch_requested.emit(dict(self._event))

    def _on_secondary_clicked(self):
        if not self._event:
            return
        eid = str(self._event.get("id") or "")
        if self._event.get("kind") == "permission":
            self.decision_made.emit(eid, "deny", "")
        else:
            self.dismissed.emit(eid)

    def _on_switch_only(self):
        if self._event:
            eid = str(self._event.get("id") or "")
            if self._event.get("requires_decision"):
                self.decision_made.emit(eid, "ask", "")
            self.switch_requested.emit(dict(self._event))

    def _on_choice_clicked(self, choice_text: str):
        if not self._event:
            return
        eid = str(self._event.get("id") or "")
        if self._event.get("requires_decision"):
            self.decision_made.emit(eid, "reply", choice_text)
        else:
            self.switch_requested.emit(dict(self._event))

    def _on_send_input(self):
        if not self._event:
            return
        txt = self.input_edit.text().strip()
        if not txt:
            return
        eid = str(self._event.get("id") or "")
        self.decision_made.emit(eid, "reply", txt)
