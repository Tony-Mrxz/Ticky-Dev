"""
Settings Page 8: Agent Bridge connectors, custom agent linking, and live Notch preview tests.
"""

from __future__ import annotations

import json
import uuid

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from styles import theme
from utils import config
from utils.agent_bridge_service import (
    build_hook_command_string,
    build_mcp_server_config,
    build_webhook_snippet,
    is_antigravity_linked,
    is_claude_code_linked,
    link_antigravity_hooks,
    link_claude_code_hooks,
    unlink_antigravity_hooks,
    unlink_claude_code_hooks,
)


class AgentBridgeSettingsPage(QWidget):
    """Configures background AI agent notifications, permission gates, and custom hooks."""

    def __init__(self, settings_window, parent=None):
        super().__init__(parent)
        self._settings = settings_window
        self._preset_checks: dict = {}
        self._build_ui()
        self.refresh_status()

    def _notch(self):
        return self._settings._get_notch() if self._settings and hasattr(self._settings, "_get_notch") else None

    def _btn_style(self):
        if self._settings and hasattr(self._settings, "get_action_button_style"):
            return self._settings.get_action_button_style()
        return ""

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        scroll = QScrollArea(self)
        scroll.setObjectName("GeneralSettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("GeneralScrollContent")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(2, 2, 10, 2)
        lay.setSpacing(10)

        # -------------------------------------------------------------
        # 1. Master Bridge Card
        # -------------------------------------------------------------
        sec_master = QFrame(content)
        sec_master.setObjectName("SettingSection")
        m_lay = QVBoxLayout(sec_master)
        m_lay.setContentsMargins(12, 10, 12, 10)
        m_lay.setSpacing(8)

        title = QLabel("Agent Bridge Server", sec_master)
        title.setObjectName("SettingSectionTitle")
        m_lay.addWidget(title)

        top_row = QHBoxLayout()
        lbl_desc = QLabel(
            "Receive completion summaries, Allow/Deny permissions, and quick input prompts in the Notch.",
            sec_master,
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setObjectName("SettingDescription")
        top_row.addWidget(lbl_desc, 1)

        from ui.settings_window import ToggleSwitch
        self.switch_bridge = ToggleSwitch(sec_master)
        self.switch_bridge.setChecked(config.load_agent_bridge_enabled(True))
        self.switch_bridge.toggled.connect(self._on_master_toggled)
        top_row.addWidget(self.switch_bridge, 0, Qt.AlignmentFlag.AlignRight)
        m_lay.addLayout(top_row)

        status_row = QHBoxLayout()
        self.lbl_bridge_status = QLabel("Status: checking…", sec_master)
        self.lbl_bridge_status.setStyleSheet(f"color: {theme.ACCENT_COLOR}; font-size: 11px; font-weight: 600;")
        status_row.addWidget(self.lbl_bridge_status, 1)

        self.btn_copy_mcp = QPushButton("Copy MCP Config", sec_master)
        self.btn_copy_mcp.setStyleSheet(self._btn_style())
        self.btn_copy_mcp.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_mcp.setToolTip("Copy universal stdio MCP server JSON for OpenCode / Qoder / Antigravity / Claude")
        self.btn_copy_mcp.clicked.connect(self._copy_mcp_config)
        status_row.addWidget(self.btn_copy_mcp)
        m_lay.addLayout(status_row)
        lay.addWidget(sec_master)

        # -------------------------------------------------------------
        # 2. Auto-Link Built-in Agents
        # -------------------------------------------------------------
        sec_agents = QFrame(content)
        sec_agents.setObjectName("SettingSection")
        a_lay = QVBoxLayout(sec_agents)
        a_lay.setContentsMargins(12, 10, 12, 10)
        a_lay.setSpacing(8)

        lbl_conn = QLabel("Built-In Agent Connectors", sec_agents)
        lbl_conn.setObjectName("SettingSectionTitle")
        a_lay.addWidget(lbl_conn)

        presets = config.load_agent_bridge_presets()

        # Antigravity row
        self.btn_link_agy = QPushButton("Link Hooks", sec_agents)
        self.btn_link_agy.clicked.connect(self._toggle_antigravity_link)
        a_lay.addLayout(
            self._build_preset_row(
                sec_agents,
                "antigravity",
                "Antigravity",
                "Uses ~/.gemini/config/hooks.json (Stop & PreToolUse)",
                presets.get("antigravity", {}),
                self.btn_link_agy,
            )
        )

        # Claude Code row
        self.btn_link_claude = QPushButton("Link Hooks", sec_agents)
        self.btn_link_claude.clicked.connect(self._toggle_claude_link)
        a_lay.addLayout(
            self._build_preset_row(
                sec_agents,
                "claude_code",
                "Claude Code",
                "Uses ~/.claude/settings.json (Stop, PermissionRequest & Notification)",
                presets.get("claude_code", {}),
                self.btn_link_claude,
            )
        )

        # OpenCode & Qoder rows (copy hook / MCP)
        btn_copy_oc = QPushButton("Copy Hook Cmd", sec_agents)
        btn_copy_oc.clicked.connect(lambda: self._copy_hook_cmd("OpenCode", btn_copy_oc))
        a_lay.addLayout(
            self._build_preset_row(
                sec_agents,
                "opencode",
                "OpenCode",
                "Link via copied MCP config or --ticky-hook CLI command",
                presets.get("opencode", {}),
                btn_copy_oc,
            )
        )

        btn_copy_qd = QPushButton("Copy Hook Cmd", sec_agents)
        btn_copy_qd.clicked.connect(lambda: self._copy_hook_cmd("Qoder", btn_copy_qd))
        a_lay.addLayout(
            self._build_preset_row(
                sec_agents,
                "qoder",
                "Qoder",
                "Link via copied MCP config or --ticky-hook CLI command",
                presets.get("qoder", {}),
                btn_copy_qd,
            )
        )

        lay.addWidget(sec_agents)

        # -------------------------------------------------------------
        # 3. Link Your Own Custom Agent
        # -------------------------------------------------------------
        sec_custom = QFrame(content)
        sec_custom.setObjectName("SettingSection")
        c_lay = QVBoxLayout(sec_custom)
        c_lay.setContentsMargins(12, 10, 12, 10)
        c_lay.setSpacing(8)

        lbl_cust = QLabel("Custom & Third-Party Agents", sec_custom)
        lbl_cust.setObjectName("SettingSectionTitle")
        c_lay.addWidget(lbl_cust)

        add_row = QHBoxLayout()
        add_row.setSpacing(6)

        self.in_custom_name = QLineEdit(sec_custom)
        self.in_custom_name.setPlaceholderText("Agent name (e.g. Cursor, Codex)")
        add_row.addWidget(self.in_custom_name, 1)

        self.combo_custom_color = QComboBox(sec_custom)
        for cname, chex in (("Cyan", "#38BDF8"), ("Amber", "#F59E0B"), ("Emerald", "#10B981"), ("Purple", "#A855F7"), ("Rose", "#F43F5E")):
            self.combo_custom_color.addItem(cname, chex)
        self.combo_custom_color.setFixedWidth(92)
        add_row.addWidget(self.combo_custom_color)

        self.in_custom_hint = QLineEdit(sec_custom)
        self.in_custom_hint.setPlaceholderText("Window title / exe hint (optional)")
        add_row.addWidget(self.in_custom_hint, 1)

        btn_add_custom = QPushButton("+ Link Agent", sec_custom)
        btn_add_custom.setStyleSheet(self._btn_style())
        btn_add_custom.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_custom.clicked.connect(self._add_custom_agent)
        add_row.addWidget(btn_add_custom)
        c_lay.addLayout(add_row)

        self.custom_list_lay = QVBoxLayout()
        self.custom_list_lay.setSpacing(6)
        c_lay.addLayout(self.custom_list_lay)
        self._rebuild_custom_list()

        lay.addWidget(sec_custom)

        # -------------------------------------------------------------
        # 4. Live Preview Tests
        # -------------------------------------------------------------
        sec_test = QFrame(content)
        sec_test.setObjectName("SettingSection")
        t_lay = QHBoxLayout(sec_test)
        t_lay.setContentsMargins(12, 10, 12, 10)
        t_lay.setSpacing(8)

        lbl_test = QLabel("Preview Notch Cards:", sec_test)
        lbl_test.setObjectName("SettingLabel")
        t_lay.addWidget(lbl_test)
        t_lay.addStretch(1)

        for label, kind in (("Test Done", "completed"), ("Test Permission", "permission"), ("Test Input", "input")):
            b = QPushButton(label, sec_test)
            b.setStyleSheet(self._btn_style())
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, k=kind: self._trigger_test(k))
            t_lay.addWidget(b)

        lay.addWidget(sec_test)
        lay.addStretch(1)

        scroll.setWidget(content)
        root.addWidget(scroll)

    def _build_preset_row(self, parent, key: str, name: str, hint: str, cfg: dict, action_btn: QPushButton):
        wrap = QVBoxLayout()
        wrap.setSpacing(4)

        top = QHBoxLayout()
        lbl = QLabel(name, parent)
        lbl.setObjectName("SettingLabel")
        lbl.setStyleSheet("font-weight: 700;")
        top.addWidget(lbl)

        lbl_hint = QLabel(hint, parent)
        lbl_hint.setObjectName("SettingDescription")
        top.addWidget(lbl_hint, 1)

        action_btn.setStyleSheet(self._btn_style())
        action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        action_btn.setFixedWidth(116)
        top.addWidget(action_btn)
        wrap.addLayout(top)

        opts = QHBoxLayout()
        opts.setSpacing(14)
        checks = {}
        for fkey, flabel in (("notify_done", "Done summary"), ("gate_permissions", "Permission prompts"), ("alert_input", "Input alerts")):
            cb = QCheckBox(flabel, parent)
            cb.setChecked(bool(cfg.get(fkey, True)))
            cb.toggled.connect(self._save_presets)
            opts.addWidget(cb)
            checks[fkey] = cb
        opts.addStretch(1)
        wrap.addLayout(opts)
        self._preset_checks[key] = checks
        return wrap

    def _save_presets(self):
        out = {}
        for key, checks in self._preset_checks.items():
            out[key] = {
                "enabled": True,
                "notify_done": checks["notify_done"].isChecked(),
                "gate_permissions": checks["gate_permissions"].isChecked(),
                "alert_input": checks["alert_input"].isChecked(),
            }
        config.save_agent_bridge_presets(out)

    def _on_master_toggled(self, checked: bool):
        config.save_agent_bridge_enabled(bool(checked))
        notch = self._notch()
        if notch and hasattr(notch, "agent_bridge_service") and notch.agent_bridge_service:
            notch.agent_bridge_service.refresh_from_config()
        self.refresh_status()

    def refresh_status(self):
        notch = self._notch()
        svc = getattr(notch, "agent_bridge_service", None) if notch else None
        if svc and svc.is_running():
            self.lbl_bridge_status.setText(f"Active on http://127.0.0.1:{svc.port}")
        elif config.load_agent_bridge_enabled(True):
            self.lbl_bridge_status.setText("Enabled (starts with Ticky Notch)")
        else:
            self.lbl_bridge_status.setText("Disabled")

        self.btn_link_agy.setText("Unlink" if is_antigravity_linked() else "Link Hooks")
        self.btn_link_claude.setText("Unlink" if is_claude_code_linked() else "Link Hooks")

    def _toggle_antigravity_link(self):
        if is_antigravity_linked():
            unlink_antigravity_hooks()
        else:
            link_antigravity_hooks()
        self.refresh_status()

    def _toggle_claude_link(self):
        if is_claude_code_linked():
            unlink_claude_code_hooks()
        else:
            link_claude_code_hooks()
        self.refresh_status()

    def _copy_mcp_config(self):
        snippet = json.dumps({"ticky-agent-bridge": build_mcp_server_config()}, indent=2)
        QApplication.clipboard().setText(snippet)
        self.btn_copy_mcp.setText("Copied!")
        QTimer.singleShot(1400, lambda: self.btn_copy_mcp.setText("Copy MCP Config"))

    def _copy_hook_cmd(self, agent_name: str, btn: QPushButton):
        QApplication.clipboard().setText(build_hook_command_string(agent_name))
        btn.setText("Copied!")
        QTimer.singleShot(1400, lambda b=btn: b.setText("Copy Hook Cmd"))

    def _add_custom_agent(self):
        name = self.in_custom_name.text().strip()
        if not name:
            return
        agents = config.load_agent_bridge_custom_agents()
        agents.append({
            "id": uuid.uuid4().hex[:8],
            "name": name,
            "color": str(self.combo_custom_color.currentData() or "#38BDF8"),
            "window_hint": self.in_custom_hint.text().strip() or name,
            "enabled": True,
            "notify_done": True,
            "gate_permissions": True,
            "alert_input": True,
        })
        config.save_agent_bridge_custom_agents(agents)
        self.in_custom_name.clear()
        self.in_custom_hint.clear()
        self._rebuild_custom_list()

    def _remove_custom_agent(self, agent_id: str):
        agents = [a for a in config.load_agent_bridge_custom_agents() if a.get("id") != agent_id]
        config.save_agent_bridge_custom_agents(agents)
        self._rebuild_custom_list()

    def _copy_custom_webhook(self, agent_name: str, btn: QPushButton):
        notch = self._notch()
        svc = getattr(notch, "agent_bridge_service", None) if notch else None
        port = svc.port if svc else 0
        token = svc.token if svc else "<TOKEN>"
        QApplication.clipboard().setText(build_webhook_snippet(agent_name, port=port, token=token))
        btn.setText("Copied!")
        QTimer.singleShot(1400, lambda b=btn: b.setText("Copy Webhook"))

    def _rebuild_custom_list(self):
        while self.custom_list_lay.count():
            item = self.custom_list_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        agents = config.load_agent_bridge_custom_agents()
        if not agents:
            empty = QLabel("No custom agents linked yet.", self)
            empty.setObjectName("SettingDescription")
            self.custom_list_lay.addWidget(empty)
            return

        for ag in agents:
            row_w = QFrame(self)
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(6, 4, 6, 4)
            row_l.setSpacing(8)

            dot = QLabel("●", row_w)
            dot.setStyleSheet(f"color: {ag.get('color', '#38BDF8')}; font-size: 12px;")
            row_l.addWidget(dot)

            lbl = QLabel(f"{ag.get('name', 'Agent')}  ({ag.get('window_hint', '')})", row_w)
            lbl.setObjectName("SettingLabel")
            row_l.addWidget(lbl, 1)

            b_hook = QPushButton("Copy Webhook", row_w)
            b_hook.setStyleSheet(self._btn_style())
            b_hook.setCursor(Qt.CursorShape.PointingHandCursor)
            b_hook.clicked.connect(lambda _c=False, nm=ag.get("name", "Agent"), b=b_hook: self._copy_custom_webhook(nm, b))
            row_l.addWidget(b_hook)

            b_del = QPushButton("Remove", row_w)
            b_del.setStyleSheet(self._btn_style())
            b_del.setCursor(Qt.CursorShape.PointingHandCursor)
            b_del.clicked.connect(lambda _c=False, aid=ag.get("id", ""): self._remove_custom_agent(aid))
            row_l.addWidget(b_del)

            self.custom_list_lay.addWidget(row_w)

    def _trigger_test(self, kind: str):
        notch = self._notch()
        svc = getattr(notch, "agent_bridge_service", None) if notch else None
        if not svc:
            return
        if kind == "completed":
            svc.submit_event({
                "agent": "Antigravity",
                "kind": "completed",
                "summary": "Finished implementing Agent Bridge endpoints and UI cards.",
                "blocking": False,
            })
        elif kind == "permission":
            svc.submit_event({
                "agent": "Claude Code",
                "kind": "permission",
                "summary": "Allow read access to C:\\Projects\\SharedAssets?",
                "blocking": True,
            })
        else:
            svc.submit_event({
                "agent": "Qoder",
                "kind": "input",
                "summary": "Run full regression suite or smoke tests first?",
                "choices": ["Smoke Tests", "Full Suite"],
                "blocking": True,
            })
