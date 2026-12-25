"""
Ticky Drop notch stage: zero-app LAN file/text transfer UI inside the Dynamic Island.
- Shows a sharp scannable QR code (plus optional Hotspot Wi-Fi QR toggle).
- Accepts any dragged file/folder/link/text or file-picker selection with zero compression.
- Displays live chunked upload & download progress.
"""

from __future__ import annotations

import os
import tempfile
import uuid

from PySide6.QtCore import QByteArray, QMimeData, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from styles import theme
from utils import bucket_service, config
from utils.ticky_drop_service import (
    DROP_RECEIVED_DIR,
    TickyDropService,
    format_bytes,
    render_qr_pixmap,
)

DROP_NOTCH_WIDTH = 548
DROP_NOTCH_HEIGHT = 178
DROP_PADDING_X = 18
DROP_PADDING_Y = 12
DROP_PANEL_W = DROP_NOTCH_WIDTH - DROP_PADDING_X * 2

CLOSE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" fill="none" '
    'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" '
    'viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"></line>'
    '<line x1="6" y1="6" x2="18" y2="18"></line></svg>'
)

FOLDER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'viewBox="0 0 24 24"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path></svg>'
)


def _svg_icon(svg: str, color: str = "#FFFFFF", size: int = 12) -> QIcon:
    renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", color).encode("utf-8")))
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    renderer.render(p)
    p.end()
    return QIcon(pm)


class NotchDropWidget(QWidget):
    """Notch stage hosting Ticky Drop QR code, queue, Hotspot toggle, and progress."""

    close_requested = Signal()

    def __init__(self, notch_widget, service: TickyDropService, parent=None):
        super().__init__(parent)
        self.notch = notch_widget
        self.service = service
        self._font = config.load_font_family("DM Sans")
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self._qr_mode = "url"  # 'url' or 'wifi' when hotspot is active
        self._transfer_mode = "send"  # 'send' or 'receive'
        self._pending_offer = None
        self.setAcceptDrops(True)

        self._status_reset_timer = QTimer(self)
        self._status_reset_timer.setSingleShot(True)
        self._status_reset_timer.timeout.connect(self._reset_status_label)

        self._build_ui()
        self._wire_service()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # -------------------------------------------------------------
        # Left Column: Scannable QR Code + Mode Pill
        # -------------------------------------------------------------
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(6)
        left_col.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_qr = QToolButton(self)
        self.btn_qr.setFixedSize(124, 124)
        self.btn_qr.setIconSize(QSize(124, 124))
        self.btn_qr.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_qr.setToolTip("Scan with your phone camera, or click to copy URL")
        self.btn_qr.setStyleSheet("QToolButton { background: transparent; border: none; padding: 0; }")
        self.btn_qr.clicked.connect(self._copy_url)
        left_col.addWidget(self.btn_qr)

        self.btn_qr_switch = QPushButton("Same Wi-Fi", self)
        self.btn_qr_switch.setFixedHeight(20)
        self.btn_qr_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_qr_switch.setStyleSheet(f"""
            QPushButton {{
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                color: #CBD5E1;
                font-family: '{self._font}', 'Segoe UI', sans-serif;
                font-size: 9px;
                font-weight: 700;
                padding: 0 8px;
            }}
            QPushButton:hover {{
                border-color: {self._accent};
                color: #FFFFFF;
            }}
        """)
        self.btn_qr_switch.clicked.connect(self._toggle_qr_mode)
        left_col.addWidget(self.btn_qr_switch)

        root.addLayout(left_col)

        # -------------------------------------------------------------
        # Right Column: Header, Controls, Queue, Live Progress
        # -------------------------------------------------------------
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(6)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(6)

        lbl_title = QLabel("TICKY DROP", self)
        lbl_title.setStyleSheet(f"""
            color: #FFFFFF;
            font-family: '{self._font}', 'Segoe UI', sans-serif;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 1.0px;
            background: transparent;
        """)
        head.addWidget(lbl_title)

        # Segmented Send / Receive toggle box
        self.mode_box = QFrame(self)
        self.mode_box.setFixedHeight(22)
        self.mode_box.setStyleSheet(
            "QFrame { background: rgba(255, 255, 255, 0.05); "
            "border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 7px; }"
        )
        mode_lay = QHBoxLayout(self.mode_box)
        mode_lay.setContentsMargins(2, 2, 2, 2)
        mode_lay.setSpacing(2)

        self.btn_mode_send = QPushButton("Send", self.mode_box)
        self.btn_mode_receive = QPushButton("Receive", self.mode_box)
        for btn, m_name in ((self.btn_mode_send, "send"), (self.btn_mode_receive, "receive")):
            btn.setFixedHeight(16)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, m=m_name: self.set_transfer_mode(m))
            mode_lay.addWidget(btn)
        head.addWidget(self.mode_box)

        self.btn_hotspot = QPushButton("Hotspot: Off", self)
        self.btn_hotspot.setFixedHeight(20)
        self.btn_hotspot.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hotspot.setToolTip("Optional: toggle Windows Mobile Hotspot if phone isn't on same Wi-Fi")
        self.btn_hotspot.clicked.connect(self._on_hotspot_clicked)
        head.addWidget(self.btn_hotspot)

        head.addStretch(1)

        self.btn_received_dir = QToolButton(self)
        self.btn_received_dir.setFixedSize(22, 22)
        self.btn_received_dir.setIcon(_svg_icon(FOLDER_SVG, "#FFFFFF", 12))
        self.btn_received_dir.setIconSize(QSize(12, 12))
        self.btn_received_dir.setToolTip("Open Downloads\\Ticky Drop folder")
        self.btn_received_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        self._style_icon_btn(self.btn_received_dir)
        self.btn_received_dir.clicked.connect(self._open_received_folder)
        head.addWidget(self.btn_received_dir)

        self.btn_close = QToolButton(self)
        self.btn_close.setFixedSize(22, 22)
        self.btn_close.setIcon(_svg_icon(CLOSE_SVG, "#FFFFFF", 11))
        self.btn_close.setIconSize(QSize(11, 11))
        self.btn_close.setToolTip("Stop Ticky Drop")
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self._style_icon_btn(self.btn_close)
        self.btn_close.clicked.connect(self.close_requested.emit)
        head.addWidget(self.btn_close)
        right_col.addLayout(head)

        # Stacked body switching cleanly between Send and Receive views
        self.mode_stack = QStackedWidget(self)

        # --- View 0: SEND ---
        self.send_view = QWidget(self.mode_stack)
        send_lay = QVBoxLayout(self.send_view)
        send_lay.setContentsMargins(0, 0, 0, 0)
        send_lay.setSpacing(6)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.btn_add_files = self._action_btn("+ Add Files", accent=True)
        self.btn_add_files.clicked.connect(self._pick_files)
        self.btn_add_clip = self._action_btn("Clipboard")
        self.btn_add_clip.clicked.connect(self._add_clipboard)
        self.btn_add_bucket = self._action_btn("From Bucket")
        self.btn_add_bucket.clicked.connect(self._import_bucket)
        self.btn_clear = self._action_btn("Clear")
        self.btn_clear.clicked.connect(self.service.clear_items)
        for b in (self.btn_add_files, self.btn_add_clip, self.btn_add_bucket, self.btn_clear):
            actions.addWidget(b)
        actions.addStretch(1)
        send_lay.addLayout(actions)

        self.scroll = QScrollArea(self.send_view)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("""
            QScrollArea { background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.07); border-radius: 10px; }
            QScrollBar:vertical { width: 4px; background: transparent; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,0.2); border-radius: 2px; }
        """)
        self.list_host = QWidget()
        self.list_host.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(8, 6, 8, 6)
        self.list_layout.setSpacing(4)
        self.scroll.setWidget(self.list_host)
        send_lay.addWidget(self.scroll, 1)
        self.mode_stack.addWidget(self.send_view)

        # --- View 1: RECEIVE (Empty idle state + Incoming Accept/Decline card) ---
        self.receive_view = QWidget(self.mode_stack)
        rec_outer = QVBoxLayout(self.receive_view)
        rec_outer.setContentsMargins(0, 0, 0, 0)
        self.receive_stack = QStackedWidget(self.receive_view)

        # Subpage 0: Clean empty state
        self.receive_empty_card = QFrame(self.receive_stack)
        self.receive_empty_card.setStyleSheet(
            "QFrame { background: rgba(255, 255, 255, 0.025); "
            "border: 1px dashed rgba(255, 255, 255, 0.12); border-radius: 10px; }"
        )
        empty_rec_lay = QVBoxLayout(self.receive_empty_card)
        empty_rec_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_rec_lay.setSpacing(4)
        self.lbl_rec_empty_title = QLabel("Ready to receive from phone", self.receive_empty_card)
        self.lbl_rec_empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rec_empty_title.setStyleSheet(
            f"color: #E2E8F0; font-family: '{self._font}'; font-size: 11px; font-weight: 600; border: none; background: transparent;"
        )
        self.lbl_rec_empty_sub = QLabel("Select files in your phone browser — you'll approve them here first", self.receive_empty_card)
        self.lbl_rec_empty_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rec_empty_sub.setWordWrap(True)
        self.lbl_rec_empty_sub.setStyleSheet(
            f"color: rgba(255,255,255,0.45); font-family: '{self._font}'; font-size: 9.5px; border: none; background: transparent;"
        )
        empty_rec_lay.addWidget(self.lbl_rec_empty_title)
        empty_rec_lay.addWidget(self.lbl_rec_empty_sub)
        self.receive_stack.addWidget(self.receive_empty_card)

        # Subpage 1: Incoming transfer approval card (Count + Total Size + Accept / Decline)
        self.receive_prompt_card = QFrame(self.receive_stack)
        self.receive_prompt_card.setStyleSheet(
            f"QFrame {{ background: rgba(56, 189, 248, 0.08); "
            f"border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 10px; }}"
        )
        prompt_lay = QVBoxLayout(self.receive_prompt_card)
        prompt_lay.setContentsMargins(12, 10, 12, 10)
        prompt_lay.setSpacing(5)

        self.lbl_offer_summary = QLabel("Incoming Transfer", self.receive_prompt_card)
        self.lbl_offer_summary.setStyleSheet(
            f"color: #FFFFFF; font-family: '{self._font}'; font-size: 11.5px; font-weight: 700; border: none; background: transparent;"
        )
        prompt_lay.addWidget(self.lbl_offer_summary)

        self.lbl_offer_files = QLabel("", self.receive_prompt_card)
        self.lbl_offer_files.setStyleSheet(
            f"color: #94A3B8; font-family: '{self._font}'; font-size: 9.5px; border: none; background: transparent;"
        )
        prompt_lay.addWidget(self.lbl_offer_files)
        prompt_lay.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_accept_offer = QPushButton("Accept", self.receive_prompt_card)
        self.btn_accept_offer.setFixedHeight(26)
        self.btn_accept_offer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_accept_offer.setStyleSheet(f"""
            QPushButton {{
                background: #22C55E; border: none; border-radius: 7px;
                color: #06060A; font-family: '{self._font}'; font-size: 10px; font-weight: 700; padding: 0 14px;
            }}
            QPushButton:hover {{ background: #4ADE80; }}
        """)
        self.btn_accept_offer.clicked.connect(lambda: self._resolve_pending_offer(True))

        self.btn_decline_offer = QPushButton("Decline", self.receive_prompt_card)
        self.btn_decline_offer.setFixedHeight(26)
        self.btn_decline_offer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_decline_offer.setStyleSheet(f"""
            QPushButton {{
                background: rgba(239, 68, 68, 0.16); border: 1px solid rgba(239, 68, 68, 0.45); border-radius: 7px;
                color: #FCA5A5; font-family: '{self._font}'; font-size: 10px; font-weight: 700; padding: 0 14px;
            }}
            QPushButton:hover {{ background: #EF4444; color: #FFFFFF; }}
        """)
        self.btn_decline_offer.clicked.connect(lambda: self._resolve_pending_offer(False))
        btn_row.addWidget(self.btn_accept_offer)
        btn_row.addWidget(self.btn_decline_offer)
        btn_row.addStretch(1)
        prompt_lay.addLayout(btn_row)

        self.receive_stack.addWidget(self.receive_prompt_card)
        rec_outer.addWidget(self.receive_stack)
        self.mode_stack.addWidget(self.receive_view)
        right_col.addWidget(self.mode_stack, 1)

        # Live Progress + Status Footer
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{ background: rgba(255, 255, 255, 0.08); border: none; border-radius: 2px; }}
            QProgressBar::chunk {{ background: {self._accent}; border-radius: 2px; }}
        """)
        self.progress_bar.hide()
        right_col.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Drop any file or scan QR from phone", self)
        self.lbl_status.setStyleSheet(f"""
            color: {theme.TEXT_SECONDARY};
            font-family: '{self._font}', 'Segoe UI', sans-serif;
            font-size: 9.5px;
            font-weight: 500;
            background: transparent;
        """)
        right_col.addWidget(self.lbl_status)

        root.addLayout(right_col, 1)
        self._style_hotspot_btn(False)
        self.set_transfer_mode("send")

    def _style_icon_btn(self, btn: QToolButton):
        btn.setStyleSheet(f"""
            QToolButton {{
                background: rgba(255, 255, 255, 0.07);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 7px;
            }}
            QToolButton:hover {{
                background: rgba(56, 189, 248, 0.22);
                border-color: {self._accent};
            }}
        """)

    def _action_btn(self, label: str, accent: bool = False) -> QPushButton:
        btn = QPushButton(label, self)
        btn.setFixedHeight(24)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if accent:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(56, 189, 248, 0.2);
                    border: 1px solid rgba(56, 189, 248, 0.45);
                    border-radius: 7px;
                    color: #FFFFFF;
                    font-family: '{self._font}', 'Segoe UI', sans-serif;
                    font-size: 9.5px;
                    font-weight: 700;
                    padding: 0 9px;
                }}
                QPushButton:hover {{ background: {self._accent}; color: #06060A; }}
            """)
        else:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 7px;
                    color: #E2E8F0;
                    font-family: '{self._font}', 'Segoe UI', sans-serif;
                    font-size: 9.5px;
                    font-weight: 600;
                    padding: 0 8px;
                }}
                QPushButton:hover {{ border-color: {self._accent}; color: #FFFFFF; }}
            """)
        return btn

    def _style_hotspot_btn(self, active: bool):
        self.btn_hotspot.setText("Hotspot: ON" if active else "Hotspot: Off")
        if active:
            self.btn_hotspot.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(34, 197, 94, 0.2);
                    border: 1px solid rgba(34, 197, 94, 0.55);
                    border-radius: 6px;
                    color: #86EFAC;
                    font-family: '{self._font}', 'Segoe UI', sans-serif;
                    font-size: 9px;
                    font-weight: 700;
                    padding: 0 8px;
                }}
            """)
        else:
            self.btn_hotspot.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 6px;
                    color: #94A3B8;
                    font-family: '{self._font}', 'Segoe UI', sans-serif;
                    font-size: 9px;
                    font-weight: 600;
                    padding: 0 8px;
                }}
                QPushButton:hover {{ border-color: {self._accent}; color: #FFFFFF; }}
            """)

    def _wire_service(self):
        self.service.items_changed.connect(self.reload_list)
        self.service.incoming_offer.connect(self._on_incoming_offer)
        self.service.transfer_progress.connect(self._on_progress)
        self.service.transfer_finished.connect(self._on_finished)
        self.service.file_received.connect(self._on_file_received)
        self.service.text_received.connect(self._on_text_received)
        self.service.hotspot_changed.connect(self._on_hotspot_changed)

    def set_transfer_mode(self, mode: str):
        """Switch segmented Send / Receive box and stack cleanly."""
        self._transfer_mode = "receive" if mode == "receive" else "send"
        is_send = (self._transfer_mode == "send")
        self.service.set_mode(self._transfer_mode)
        self.mode_stack.setCurrentIndex(0 if is_send else 1)

        active_css = f"""
            QPushButton {{
                background: {self._accent}; border: none; border-radius: 5px;
                color: #06060A; font-family: '{self._font}'; font-size: 9px; font-weight: 700; padding: 0 9px;
            }}
        """
        idle_css = f"""
            QPushButton {{
                background: transparent; border: none; border-radius: 5px;
                color: #94A3B8; font-family: '{self._font}'; font-size: 9px; font-weight: 600; padding: 0 9px;
            }}
            QPushButton:hover {{ color: #FFFFFF; }}
        """
        self.btn_mode_send.setStyleSheet(active_css if is_send else idle_css)
        self.btn_mode_receive.setStyleSheet(idle_css if is_send else active_css)

        if not is_send:
            self.receive_stack.setCurrentIndex(1 if self._pending_offer else 0)

    def _on_incoming_offer(self, offer: dict):
        self._pending_offer = offer
        count = int(offer.get("total_count") or 0)
        total_b = int(offer.get("total_bytes") or 0)
        names = [str(f.get("name") or "") for f in (offer.get("files") or []) if f.get("name")]
        preview = ", ".join(names[:2])
        if len(names) > 2:
            preview += f" +{len(names) - 2} more"
        self.lbl_offer_summary.setText(f"Receive {count} file{'s' if count != 1 else ''} · {format_bytes(total_b)}?")
        self.lbl_offer_files.setText(preview or "Incoming files from phone")
        self.set_transfer_mode("receive")
        self.receive_stack.setCurrentIndex(1)
        self._flash_status(f"Approval needed: {count} file{'s' if count != 1 else ''} ({format_bytes(total_b)})", 10000)

    def _resolve_pending_offer(self, accepted: bool):
        offer = self._pending_offer
        self._pending_offer = None
        self.receive_stack.setCurrentIndex(0)
        if not offer:
            return
        oid = str(offer.get("offer_id") or "")
        self.service.resolve_offer(oid, accepted)
        if accepted:
            self._flash_status(
                f"Accepted {offer.get('total_count', 0)} file(s) · Receiving...", 4000
            )
        else:
            self._flash_status("Declined incoming transfer · blocked", 3200)

    def activate_session(self):
        self._font = config.load_font_family("DM Sans")
        self._accent = config.load_accent_color(theme.ACCENT_COLOR)
        self.service.start_server()
        self._qr_mode = "url"
        self.set_transfer_mode("send" if self.service.list_items() or self._transfer_mode == "send" else "receive")
        self.refresh_qr()
        self.reload_list()
        self.refresh_qr()
        self.reload_list()

    def refresh_qr(self):
        url = self.service.share_url()
        wifi_payload = self.service.wifi_qr_payload()
        if self._qr_mode == "wifi" and wifi_payload:
            payload = wifi_payload
            self.btn_qr_switch.setText("Wi-Fi QR (1/2) -> Link")
        else:
            self._qr_mode = "url"
            payload = url or "http://127.0.0.1"
            self.btn_qr_switch.setText("Link QR (2/2) -> Wi-Fi" if wifi_payload else "Same Wi-Fi")
        pm = render_qr_pixmap(payload, size=124)
        self.btn_qr.setIcon(QIcon(pm))
        if url:
            self.lbl_status.setText(f"Ready · {url}")

    def _toggle_qr_mode(self):
        if self.service.wifi_qr_payload():
            self._qr_mode = "wifi" if self._qr_mode == "url" else "url"
            self.refresh_qr()

    def _copy_url(self):
        url = self.service.share_url()
        if url:
            cb = QGuiApplication.clipboard()
            if cb:
                cb.setText(url)
            self._flash_status(f"Copied link: {url}")

    def _reset_status_label(self):
        url = self.service.share_url()
        self.progress_bar.hide()
        self.lbl_status.setText(f"Ready · {url}" if url else "Drop any file or scan QR from phone")

    def _flash_status(self, msg: str, ms: int = 2600):
        self.lbl_status.setText(msg)
        self._status_reset_timer.start(ms)

    def _on_hotspot_clicked(self):
        self.btn_hotspot.setEnabled(False)
        self.btn_hotspot.setText("Starting..." if not self.service.hotspot_active else "Stopping...")
        self.service.toggle_hotspot_async()

    def _on_hotspot_changed(self, info: dict):
        self.btn_hotspot.setEnabled(True)
        is_on = bool(info.get("ok") and str(info.get("state", "")).lower() == "on")
        self._style_hotspot_btn(is_on)
        if is_on:
            self._qr_mode = "wifi"
            self.refresh_qr()
            self._flash_status(f"Hotspot ON ({info.get('ssid', '')}) · Scan Wi-Fi QR then Link", 4500)
        elif not info.get("ok"):
            self._flash_status(info.get("error") or "Hotspot unavailable", 3500)
        else:
            self._qr_mode = "url"
            self.refresh_qr()
            self._flash_status("Hotspot Off · Using local Wi-Fi")

    def _pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select any files to share via Ticky Drop")
        if paths:
            n = self.service.add_paths(paths)
            self._flash_status(f"Queued {n} file{'s' if n != 1 else ''}")

    def _add_clipboard(self):
        cb = QGuiApplication.clipboard()
        if cb is None:
            return
        mime = cb.mimeData()
        if mime:
            self.handle_drop_mime(mime)

    def _import_bucket(self):
        n = self.service.import_from_bucket()
        self._flash_status(f"Imported {n} item{'s' if n != 1 else ''} from Bucket" if n else "Bucket is empty")

    def _open_received_folder(self):
        os.makedirs(DROP_RECEIVED_DIR, exist_ok=True)
        try:
            os.startfile(DROP_RECEIVED_DIR)
        except Exception:
            pass

    def handle_drop_mime(self, mime: QMimeData) -> int:
        """Accept ANY dropped file, folder, link, image, or text cleanly."""
        if mime is None:
            return 0
        added = 0
        if mime.hasUrls():
            local_paths = []
            for url in mime.urls():
                if url.isLocalFile():
                    local_paths.append(url.toLocalFile())
                elif url.scheme().lower() in ("http", "https"):
                    if self.service.add_text(url.toString(), title="Link"):
                        added += 1
            if local_paths:
                added += self.service.add_paths(local_paths)
        elif mime.hasImage():
            img = mime.imageData()
            if img is not None and not img.isNull():
                dest = os.path.join(tempfile.gettempdir(), f"ticky_drop_clip_{uuid.uuid4().hex[:8]}.png")
                if img.save(dest, "PNG"):
                    added += self.service.add_paths([dest])
        elif mime.hasText():
            txt = (mime.text() or "").strip()
            if txt and self.service.add_text(txt, title="Link" if txt.startswith(("http://", "https://")) else "Snippet"):
                added += 1

        if added:
            self.set_transfer_mode("send")
            self._flash_status(f"Ready to send ({added} added)")
        return added

    def reload_list(self):
        while self.list_layout.count():
            child = self.list_layout.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

        items = self.service.list_items()
        if not items:
            empty = QLabel("Drag any file, folder, photo or text here (0 compression)", self.list_host)
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"color: rgba(255,255,255,0.42); font-family: '{self._font}'; font-size: 10px; padding: 14px;")
            self.list_layout.addWidget(empty)
            self.list_layout.addStretch(1)
            return

        for it in items:
            row = QFrame(self.list_host)
            row.setStyleSheet("QFrame { background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.06); border-radius: 7px; }")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(8, 4, 6, 4)
            rl.setSpacing(6)

            name_lbl = QLabel(str(it.get("name") or "Item"), row)
            name_lbl.setStyleSheet(f"color: #F8FAFC; font-family: '{self._font}'; font-size: 10px; font-weight: 600; border: none; background: transparent;")
            name_lbl.setMinimumWidth(0)
            rl.addWidget(name_lbl, 1)

            meta_text = "Text" if it.get("kind") == "text" else format_bytes(int(it.get("size") or 0))
            sz_lbl = QLabel(meta_text, row)
            sz_lbl.setStyleSheet(f"color: #94A3B8; font-family: '{self._font}'; font-size: 9px; border: none; background: transparent;")
            rl.addWidget(sz_lbl)

            rm = QToolButton(row)
            rm.setFixedSize(16, 16)
            rm.setIcon(_svg_icon(CLOSE_SVG, "#94A3B8", 9))
            rm.setCursor(Qt.CursorShape.PointingHandCursor)
            rm.setStyleSheet("QToolButton { border: none; background: transparent; } QToolButton:hover { background: rgba(255,255,255,0.1); border-radius: 4px; }")
            item_id = it["id"]
            rm.clicked.connect(lambda _c=False, iid=item_id: self.service.remove_item(iid))
            rl.addWidget(rm)

            self.list_layout.addWidget(row)
        self.list_layout.addStretch(1)

    def _on_progress(self, direction: str, name: str, done: int, total: int):
        self.progress_bar.show()
        pct = int((done / max(1, total)) * 100) if total > 0 else 0
        self.progress_bar.setValue(min(100, pct))
        verb = "Sending" if direction == "send" else "Receiving"
        self.lbl_status.setText(f"{verb} {name[:24]} · {pct}% ({format_bytes(done)} / {format_bytes(total)})")

    def _on_finished(self, direction: str, name: str, path: str, total: int):
        self.progress_bar.setValue(100)
        if direction == "send":
            self._flash_status(f"Sent {name[:26]} ({format_bytes(total)})", 3000)
        else:
            self._flash_status(f"Saved to Downloads/Ticky Drop/{name[:22]}", 3800)

    def _on_file_received(self, path: str, name: str, total: int):
        # Cross-save small files/photos into Bucket for quick notch access; skip large videos to save SSD space
        if 0 < total <= bucket_service.MAX_FILE_BYTES:
            items = bucket_service.load_items()
            seen = bucket_service._existing_hashes(items)
            entry = bucket_service._capture_file(path, items, seen)
            if entry:
                bucket_service.save_items([entry] + [it for it in items if it.get("id") != entry.get("id")])

    def _on_text_received(self, text: str):
        cb = QGuiApplication.clipboard()
        if cb:
            cb.setText(text)
        self._flash_status("Copied phone text to PC clipboard", 3200)

    def dragEnterEvent(self, event):
        if event.mimeData() and (event.mimeData().hasUrls() or event.mimeData().hasImage() or event.mimeData().hasText()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.acceptProposedAction()

    def dropEvent(self, event):
        event.setDropAction(Qt.DropAction.CopyAction)
        event.acceptProposedAction()
        self.handle_drop_mime(event.mimeData())
