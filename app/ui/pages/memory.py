"""全自动内存助手：自动连接游戏、实时识别关键数值，并一键应用修改。"""

import math
import time
from queue import Queue

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (QAbstractSpinBox, QDoubleSpinBox, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                               QSpinBox, QComboBox, QVBoxLayout, QWidget, QSizePolicy)

from ..widgets import Card, Divider, PageHeader, Toggle, toast
from ...core.trainer import GameBridge
from ...core.difficulty import DIFFICULTIES, BY_VALUE


class TrainerWorker(QThread):
    """所有管道读写都在这个线程完成，避免游戏加载时卡住界面。"""

    result = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue = Queue()
        self._bridge = None
        self._stop = False

    def submit(self, kind, **payload):
        if not self._stop:
            self._queue.put((kind, payload))

    def stop(self):
        self._stop = True
        bridge = self._bridge
        if bridge is not None:
            try:
                bridge.close()
            except Exception:
                pass
        self._queue.put(None)

    def run(self):
        bridge = GameBridge()
        self._bridge = bridge
        try:
            while not self._stop:
                item = self._queue.get()
                if item is None or self._stop:
                    break
                kind, payload = item
                if kind == "attach":
                    try:
                        data = bridge.attach()
                        self.result.emit("status", {"ok": True, "data": data.get("status", {})})
                    except Exception as exc:
                        try:
                            bridge.close()
                        except Exception:
                            pass
                        self.result.emit("attach_error", {"ok": False, "error": str(exc)})
                elif kind == "status":
                    try:
                        data = bridge.request("status", timeout=3.0)
                        self.result.emit("status", {"ok": bool(data.get("ok")), "data": data.get("status", {})})
                    except Exception as exc:
                        try:
                            bridge.close()
                        except Exception:
                            pass
                        self.result.emit("status_error", {"ok": False, "error": str(exc)})
                else:
                    try:
                        data = bridge.request(kind, timeout=6.0, **payload)
                        self.result.emit("action", {
                            "kind": kind, "ok": bool(data.get("ok")),
                            "error": data.get("error", ""), "data": data,
                            "connected": bridge.connected,
                        })
                    except Exception as exc:
                        try:
                            bridge.close()
                        except Exception:
                            pass
                        self.result.emit("action", {
                            "kind": kind, "ok": False, "error": str(exc),
                            "data": {}, "connected": False,
                        })
        finally:
            try:
                bridge.close()
            except Exception:
                pass


class ToggleRow(QWidget):
    changed = Signal(bool)

    def __init__(self, theme, title, desc, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("RowTitle")
        self.desc_label = QLabel(desc)
        self.desc_label.setObjectName("RowDesc")
        self.desc_label.setWordWrap(True)
        text.addWidget(self.title_label)
        text.addWidget(self.desc_label)
        row.addLayout(text, 1)
        self.toggle = Toggle(False, theme)
        self.toggle.setToolTip(title)
        self.toggle.changed.connect(self.changed.emit)
        row.addWidget(self.toggle, 0, Qt.AlignVCenter)

    def isChecked(self):
        return self.toggle.isChecked()

    def setChecked(self, value):
        self.toggle.setChecked(value)

    def set_desc(self, text):
        if self.desc_label.text() != text:
            self.desc_label.setText(text)
        self.desc_label.setToolTip(text)


def _money_text(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(value):
        return "—"
    text = f"{value:,.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    return "$ " + text


def _parse_money(text):
    raw = str(text).strip().replace(",", "").replace("$", "").replace("￥", "").strip()
    if not raw:
        raise ValueError("请输入金币数量")
    value = float(raw)
    if not math.isfinite(value) or value < 0 or value > 1e15:
        raise ValueError("请输入 0 到 1,000,000,000,000,000 之间的数字")
    return value


class MemoryPage(QWidget):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self._status = {}
        self._connected = False
        self._in_game = False
        self._attach_busy = False
        self._poll_outstanding = False
        self._pending_actions = 0
        self._syncing = False
        self._closing = False
        self._invisible = False
        self._money_floor = 0.0
        self._lock_needs_capture = False
        self._next_attach = 0.0
        self._last_message = ""
        self._cards = []
        self._exp_table = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(12)
        outer.addWidget(PageHeader(
            theme, "内存修改",
            "全自动实时助手 · 自动识别游戏、角色与资源，无需输入内存地址",
            badge="全自动",
        ))

        # ---------- 连接状态 ----------
        status_card = Card(theme)
        self.status_card = status_card
        srow = QHBoxLayout()
        srow.setSpacing(10)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("font-size: 19px;")
        srow.addWidget(self.status_dot, 0, Qt.AlignTop)
        stext = QVBoxLayout()
        stext.setSpacing(2)
        self.conn_title = QLabel("正在寻找游戏…")
        self.conn_title.setObjectName("RowTitle")
        self.conn_desc = QLabel("启动游戏后会自动连接，参数变化会实时同步。")
        self.conn_desc.setObjectName("RowDesc")
        self.conn_desc.setWordWrap(True)
        stext.addWidget(self.conn_title)
        stext.addWidget(self.conn_desc)
        srow.addLayout(stext, 1)
        dbox = QVBoxLayout()
        dbox.setSpacing(2)
        diff_title = QLabel("游戏难度")
        diff_title.setObjectName("RowDesc")
        self.difficulty_combo = QComboBox()
        self.difficulty_combo.setFixedWidth(154)
        self.difficulty_combo.setToolTip("切换后当前游戏立即采用该难度；在游戏内正常保存后随存档保留")
        for mode in DIFFICULTIES:
            self.difficulty_combo.addItem(f"{mode['name']} · {mode['english']}", mode["value"])
        self.difficulty_combo.setEnabled(False)
        self.difficulty_combo.currentIndexChanged.connect(self._difficulty_changed)
        dbox.addWidget(diff_title)
        dbox.addWidget(self.difficulty_combo)
        srow.addLayout(dbox)
        status_card.body().addLayout(srow)
        outer.addWidget(status_card)

        # ---------- 可滚动内容 ----------
        scroll = QScrollArea()
        scroll.setObjectName("MemoryScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea#MemoryScroll { background: transparent; border: none; }"
            "QScrollArea#MemoryScroll > QWidget > QWidget { background: transparent; }"
        )
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setObjectName("MemoryContent")
        content.setStyleSheet("QWidget#MemoryContent { background: transparent; }")
        grid = QGridLayout(content)
        grid.setContentsMargins(0, 0, 8, 2)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        # ================= 资源与资产 =================
        res = Card(theme, "资源与资产")
        self._cards.append(res)
        self.money_label = QLabel("—")
        self.money_label.setObjectName("MetricValue")
        res.body().addWidget(self.money_label)
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        self.money_input = QLineEdit()
        self.money_input.setPlaceholderText("输入金币数量，例如 250000")
        self.money_input.returnPressed.connect(self._set_currency)
        self.set_money_btn = QPushButton("写入")
        self.set_money_btn.setObjectName("Primary")
        self.set_money_btn.clicked.connect(self._set_currency)
        mrow.addWidget(self.money_input, 1)
        mrow.addWidget(self.set_money_btn)
        res.body().addLayout(mrow)
        qrow = QHBoxLayout()
        qrow.setSpacing(8)
        for label, amount in (("＋1 万", 10000), ("＋10 万", 100000), ("＋100 万", 1000000)):
            btn = QPushButton(label)
            btn.setObjectName("Quick")
            btn.clicked.connect(lambda checked=False, a=amount: self._add_currency(a))
            qrow.addWidget(btn)
        qrow.addStretch(1)
        res.body().addLayout(qrow)
        res.body().addWidget(Divider())
        self.money_lock_row = ToggleRow(theme, "金币不减", "开启后锁定当前余额为保底，消费后自动补回")
        self.money_lock_row.changed.connect(lambda v: self._toggle_changed("money_lock", v))
        res.body().addWidget(self.money_lock_row)
        self.power_row = ToggleRow(theme, "无限电力", "电力始终保持上限，发电与用电无需再担心")
        self.power_row.changed.connect(lambda v: self._toggle_changed("power_lock", v))
        res.body().addWidget(self.power_row)
        grid.addWidget(res, 0, 0, Qt.AlignTop)

        # ================= 角色强化 =================
        char = Card(theme, "角色强化")
        self._cards.append(char)
        self.stamina_row = ToggleRow(theme, "无限体力", "奔跑、脑暴与互动不再受体力限制")
        self.stamina_row.changed.connect(lambda v: self._toggle_changed("infinite_stamina", v))
        char.body().addWidget(self.stamina_row)
        self.invisible_row = ToggleRow(theme, "隐身模式", "屏蔽警察侦测与 NPC 玩家视线，并持续清零通缉")
        self.invisible_row.changed.connect(lambda v: self._toggle_changed("invisible", v))
        char.body().addWidget(self.invisible_row)
        self.boss_row = ToggleRow(theme, "Boss 战不死", "Boss 战生命值受伤后自动回满")
        self.boss_row.changed.connect(lambda v: self._toggle_changed("boss_god", v))
        char.body().addWidget(self.boss_row)
        char.body().addWidget(Divider())
        speed_text = QVBoxLayout()
        speed_text.setSpacing(2)
        speed_title = QLabel("移动速度")
        speed_title.setObjectName("RowTitle")
        speed_desc = QLabel("行走、奔跑、潜行同步加速，跳跃高度不变")
        speed_desc.setObjectName("RowDesc")
        speed_desc.setWordWrap(True)
        speed_text.addWidget(speed_title)
        speed_text.addWidget(speed_desc)
        sctl = QHBoxLayout()
        sctl.setSpacing(8)
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.5, 8.0)
        self.speed_spin.setDecimals(1)
        self.speed_spin.setSingleStep(0.1)
        self.speed_spin.setSuffix("×")
        self.speed_spin.setValue(1.0)
        self.speed_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.speed_spin.setAlignment(Qt.AlignRight)
        self.speed_spin.setFixedSize(102, 34)
        self.speed_spin.setToolTip("1.0× 为原始速度，过高可能穿过狭窄区域")
        self.speed_spin.valueChanged.connect(self._speed_changed)
        reset_speed = QPushButton("默认")
        reset_speed.setObjectName("Quick")
        reset_speed.clicked.connect(lambda: self.speed_spin.setValue(1.0))
        sctl.addWidget(self.speed_spin)
        sctl.addWidget(reset_speed)
        sctl.addStretch(1)
        srow2 = QHBoxLayout()
        srow2.setSpacing(12)
        srow2.addLayout(speed_text, 1)
        srow2.addLayout(sctl)
        char.body().addLayout(srow2)
        grid.addWidget(char, 0, 1, Qt.AlignTop)

        # ================= 角色进度 =================
        prog = Card(theme, "角色进度")
        self._cards.append(prog)
        prow = QHBoxLayout()
        prow.setSpacing(8)
        lbl_level = QLabel("等级")
        lbl_level.setObjectName("Muted")
        self.level_spin = QSpinBox()
        self.level_spin.setRange(1, 100)
        self.level_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.level_spin.setFixedSize(82, 34)
        self.level_spin.valueChanged.connect(self._level_changed)
        lbl_exp = QLabel("经验")
        lbl_exp.setObjectName("Muted")
        self.exp_spin = QSpinBox()
        self.exp_spin.setRange(0, 2_000_000_000)
        self.exp_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.exp_spin.setFixedSize(128, 34)
        prow.addWidget(lbl_level)
        prow.addWidget(self.level_spin)
        prow.addSpacing(6)
        prow.addWidget(lbl_exp)
        prow.addWidget(self.exp_spin)
        prow.addStretch(1)
        prog.body().addLayout(prow)
        self.exp_hint = QLabel("进入存档后自动读取等级与经验")
        self.exp_hint.setObjectName("RowDesc")
        prog.body().addWidget(self.exp_hint)
        self.apply_progress_btn = QPushButton("写入等级与经验")
        self.apply_progress_btn.setObjectName("Apply")
        self.apply_progress_btn.clicked.connect(self._set_progress)
        prog.body().addWidget(self.apply_progress_btn)
        prog.body().addWidget(Divider())
        wrow = QHBoxLayout()
        wrow.setSpacing(8)
        wtext = QVBoxLayout()
        wtext.setSpacing(2)
        wt = QLabel("通缉等级")
        wt.setObjectName("RowTitle")
        self.wanted_desc = QLabel("设置 0–5 星；0 星会同时停止所有警察追捕")
        self.wanted_desc.setObjectName("RowDesc")
        self.wanted_desc.setWordWrap(True)
        wtext.addWidget(wt)
        wtext.addWidget(self.wanted_desc)
        wrow.addLayout(wtext, 1)
        self.wanted_spin = QSpinBox()
        self.wanted_spin.setRange(0, 5)
        self.wanted_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.wanted_spin.setFixedSize(70, 34)
        self.wanted_spin.setAlignment(Qt.AlignCenter)
        self.wanted_spin.setSuffix(" 星")
        wrow.addWidget(self.wanted_spin)
        self.wanted_btn = QPushButton("写入")
        self.wanted_btn.setObjectName("Quick")
        self.wanted_btn.clicked.connect(self._set_wanted)
        wrow.addWidget(self.wanted_btn)
        prog.body().addLayout(wrow)
        grid.addWidget(prog, 1, 0, Qt.AlignTop)

        # ================= 时间与昼夜 =================
        world = Card(theme, "时间与昼夜")
        self._cards.append(world)
        self.clock_label = QLabel("—")
        self.clock_label.setObjectName("MetricValue")
        world.body().addWidget(self.clock_label)
        self.freeze_row = ToggleRow(theme, "冻结昼夜", "停止游戏内时钟流逝，可安心经营园区")
        self.freeze_row.changed.connect(lambda v: self._toggle_changed("freeze_time", v))
        world.body().addWidget(self.freeze_row)
        world.body().addWidget(Divider())
        drow = QHBoxLayout()
        drow.setSpacing(10)
        dtext = QVBoxLayout()
        dtext.setSpacing(2)
        dt = QLabel("昼夜流速")
        dt.setObjectName("RowTitle")
        dd = QLabel("调整游戏时钟快慢，1.0× 为正常速度")
        dd.setObjectName("RowDesc")
        dd.setWordWrap(True)
        dtext.addWidget(dt)
        dtext.addWidget(dd)
        drow.addLayout(dtext, 1)
        dctl = QHBoxLayout()
        dctl.setSpacing(8)
        self.day_spin = QDoubleSpinBox()
        self.day_spin.setRange(0.25, 10.0)
        self.day_spin.setDecimals(2)
        self.day_spin.setSingleStep(0.25)
        self.day_spin.setSuffix("×")
        self.day_spin.setValue(1.0)
        self.day_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.day_spin.setAlignment(Qt.AlignRight)
        self.day_spin.setFixedSize(102, 34)
        self.day_spin.valueChanged.connect(self._day_changed)
        reset_day = QPushButton("默认")
        reset_day.setObjectName("Quick")
        reset_day.clicked.connect(lambda: self.day_spin.setValue(1.0))
        dctl.addWidget(self.day_spin)
        dctl.addWidget(reset_day)
        drow.addLayout(dctl)
        world.body().addLayout(drow)
        grid.addWidget(world, 1, 1, Qt.AlignTop)

        note = QLabel("开启的实时开关立即生效，关闭工具或与游戏断开连接后会自动还原为游戏原值；"
                      "写入的金币、等级与通缉保留在本次运行中。想让存档记住进度，请在游戏内正常保存（存档工具会先备份）。")
        note.setObjectName("RowDesc")
        note.setWordWrap(True)
        grid.addWidget(note, 2, 0, 1, 2)
        for card in self._cards:
            card.outer.setContentsMargins(18, 13, 18, 13)
            card.outer.setSpacing(9)

        self._speed_timer = QTimer(self)
        self._speed_timer.setSingleShot(True)
        self._speed_timer.setInterval(280)
        self._speed_timer.timeout.connect(self._push_state)
        self._day_timer = QTimer(self)
        self._day_timer.setSingleShot(True)
        self._day_timer.setInterval(280)
        self._day_timer.timeout.connect(self._push_state)

        self._toggle_rows = {
            "infinite_stamina": self.stamina_row,
            "invisible": self.invisible_row,
            "boss_god": self.boss_row,
            "power_lock": self.power_row,
            "money_lock": self.money_lock_row,
            "freeze_time": self.freeze_row,
        }

        self._worker = TrainerWorker(self)
        self._worker.result.connect(self._on_result)
        self._worker.start()
        self._timer = QTimer(self)
        self._timer.setInterval(600)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.theme.changed.connect(self._restyle)
        self._set_offline("")
        QTimer.singleShot(0, self._tick)

    # ------------------------------------------------------------------
    # 连接生命周期
    # ------------------------------------------------------------------
    def _tick(self):
        if self._closing:
            return
        if not self._connected:
            if not self._attach_busy and time.monotonic() >= self._next_attach:
                self._attach_busy = True
                self._worker.submit("attach")
        elif self.isVisible() and not self._poll_outstanding and self._pending_actions == 0:
            self._poll_outstanding = True
            self._worker.submit("status")

    def _on_result(self, kind, payload):
        if self._closing:
            return
        if kind == "status":
            self._attach_busy = False
            self._connected = True
            self._poll_outstanding = False
            self._sync_ui(payload.get("data", {}))
        elif kind == "attach_error":
            self._attach_busy = False
            self._poll_outstanding = False
            self._next_attach = time.monotonic() + 1.8
            self._set_offline(payload.get("error", ""))
        elif kind == "status_error":
            self._poll_outstanding = False
            self._next_attach = time.monotonic() + 0.8
            self._set_offline(payload.get("error", ""))
        elif kind == "action":
            self._pending_actions = max(0, self._pending_actions - 1)
            data = payload.get("data") or {}
            status = data.get("status") if isinstance(data, dict) else None
            if payload.get("ok"):
                if status:
                    self._connected = True
                    self._sync_ui(status)
                action = payload.get("kind")
                if action == "set_currency":
                    toast(self, "金币已写入", 1800)
                elif action == "add_currency":
                    toast(self, "金币已增加", 1800)
                elif action == "set_progress":
                    toast(self, "等级与经验已写入", 1800)
                elif action == "set_wanted":
                    toast(self, "通缉等级已写入", 1800)
                elif action == "set_difficulty":
                    name = BY_VALUE.get(data.get("difficulty", {}).get("current"), {}).get("name", "")
                    toast(self, f"游戏难度已切换为「{name}」" if name else "游戏难度已切换", 1800)
                if action in ("set_currency", "add_currency") and status:
                    cur = (status.get("game") or {}).get("money")
                    if cur is not None:
                        self._money_floor = float(cur)
                        if self.money_lock_row.isChecked():
                            self._push_state()
            else:
                if status:
                    self._sync_ui(status)
                if not payload.get("connected", True):
                    self._connected = False
                    self._next_attach = time.monotonic() + 1.0
                    self._set_offline(payload.get("error", ""))
                else:
                    toast(self, payload.get("error") or "操作失败", 3200)

    def shutdown(self):
        self._closing = True
        if hasattr(self, "_timer"):
            self._timer.stop()
        if hasattr(self, "_speed_timer"):
            self._speed_timer.stop()
            self._day_timer.stop()
        if hasattr(self, "_worker"):
            self._worker.stop()
            self._worker.wait(3500)

    # ------------------------------------------------------------------
    # 状态渲染
    # ------------------------------------------------------------------
    def _restyle(self):
        self._paint_dot()

    def _paint_dot(self):
        muted = self.theme.colors()["muted"].name()
        good = "#0E9F7A" if self.theme.mode == "light" else "#63E6BE"
        self.status_dot.setStyleSheet(f"font-size: 19px; color: {good if self._connected else muted};")

    def _set_offline(self, message):
        self._connected = False
        self._in_game = False
        self._status = {}
        self._exp_table = []
        self._last_message = message or ""
        self._syncing = True
        for row in self._toggle_rows.values():
            row.setChecked(False)
        self.speed_spin.setValue(1.0)
        self.day_spin.setValue(1.0)
        self._syncing = False
        self._invisible = False
        self.difficulty_combo.setCurrentIndex(-1)
        self.difficulty_combo.setEnabled(False)
        self.money_label.setText("—")
        self.clock_label.setText("—")
        self.exp_hint.setText("进入存档后自动读取等级与经验")
        self._set_cards_enabled(False)
        self._paint_dot()
        if message and "未检测到游戏进程" in message:
            self.conn_title.setText("等待游戏启动")
            self.conn_desc.setText("启动《诈骗园区模拟器》后将自动连接并载入助手，无需任何手动操作。")
        elif message:
            self.conn_title.setText("连接暂时不可用")
            self.conn_desc.setText(message)
        else:
            self.conn_title.setText("正在寻找游戏…")
            self.conn_desc.setText("自动注入进程内助手并识别实时数值，全程无需输入地址。")

    def _set_cards_enabled(self, enabled):
        for card in self._cards:
            card.setEnabled(enabled)

    def _sync_ui(self, status):
        self._status = status or {}
        self._connected = True
        self._attach_busy = False
        self._paint_dot()
        cheats = self._status.get("cheats") or {}
        g = self._status.get("game") or {}
        self._in_game = bool(self._status.get("in_game")) and bool(g)
        self._syncing = True
        for key, row in self._toggle_rows.items():
            row.setChecked(bool(cheats.get(key, False)))
        speed = float(cheats.get("speed", 1.0) or 1.0)
        day_rate = float(cheats.get("day_rate", 1.0) or 1.0)
        if not self.speed_spin.hasFocus() and not self._speed_timer.isActive():
            self.speed_spin.setValue(min(8.0, max(0.5, speed)))
        if not self.day_spin.hasFocus() and not self._day_timer.isActive():
            self.day_spin.setValue(min(10.0, max(0.25, day_rate)))
        self._invisible = bool(cheats.get("invisible", False))
        difficulty = self._status.get("difficulty") or {}
        current_difficulty = difficulty.get("current")
        if (isinstance(current_difficulty, int) and not isinstance(current_difficulty, bool)
                and current_difficulty in BY_VALUE):
            self.difficulty_combo.setCurrentIndex(self.difficulty_combo.findData(current_difficulty))
            self.difficulty_combo.setEnabled(self._in_game)
        else:
            self.difficulty_combo.setCurrentIndex(-1)
            self.difficulty_combo.setEnabled(False)
        self._syncing = False
        self._set_cards_enabled(True)

        self._paint_dot()
        scene = self._status.get("scene", "")
        pid = getattr(self._worker, "_bridge", None)
        pid = getattr(pid, "pid", None)
        if self._in_game:
            self.conn_title.setText("已连接 · 游戏运行中")
            detail = f"场景 {scene}" + (f" · PID {pid}" if pid else "") + " · 数值自动同步"
            self.conn_desc.setText(detail)
        else:
            self.conn_title.setText("已连接 · 主菜单")
            self.conn_desc.setText("自动模式已就绪：开启实时开关后，进入存档即自动生效。")
        err = self._status.get("last_error") or ""
        if err:
            self.conn_desc.setText(self.conn_desc.text() + " · 助手提示：" + err)

        money = g.get("money")
        self.money_label.setText(_money_text(money) if money is not None else "—")
        self.money_lock_row.set_desc("开启后锁定当前余额为保底，消费后自动补回" if not cheats.get("money_lock")
                                    else "已开启 · 消费后自动补回开启时的余额保底")
        if cheats.get("money_lock") and self._in_game and self._lock_needs_capture:
            cur = g.get("money")
            if cur is not None:
                self._money_floor = float(cur)
                self._lock_needs_capture = False
                QTimer.singleShot(0, self._push_state)
        elif not cheats.get("money_lock"):
            self._lock_needs_capture = False

        power = g.get("power")
        pmax = g.get("power_max")
        if power is not None and pmax is not None:
            self.power_row.set_desc(f"当前 {int(power):,} / {int(pmax):,} · 低于上限时自动补满")
        else:
            self.power_row.set_desc("进入存档后显示当前电力；开启后自动补满")

        stamina = g.get("stamina")
        smax = g.get("max_stamina")
        if stamina is not None and smax is not None:
            self.stamina_row.set_desc(f"体力 {float(stamina):.0f} / {float(smax):.0f} · 奔跑与互动不再受体力限制")
        else:
            self.stamina_row.set_desc("奔跑、脑暴与互动不再受体力限制")

        wanted = g.get("wanted")
        if self._invisible:
            self.invisible_row.set_desc("已生效 · 警察无法侦测并持续清零通缉，NPC 视线忽略你")
            self.wanted_desc.setText("隐身开启中；写入非 0 星会自动关闭隐身并生效")
        else:
            self.invisible_row.set_desc("屏蔽警察侦测与 NPC 玩家视线，并持续清零通缉")
            self.wanted_desc.setText("设置 0–5 星；0 星会同时停止所有警察追捕")

        hp = g.get("boss_hp")
        hpmax = g.get("boss_max_hp")
        if hp is not None and hpmax is not None:
            self.boss_row.set_desc(f"Boss 战生命 {float(hp):.0f} / {float(hpmax):.0f} · 受伤后自动回满")
        else:
            self.boss_row.set_desc("Boss 战生命值受伤后自动回满")

        level = int(g.get("level", 1) or 1)
        table = g.get("exp_table") or []
        self._exp_table = [int(v) for v in table] if isinstance(table, list) else []
        level_limit = len(self._exp_table) or int(g.get("level_limit", 100) or 100)
        # 可写等级由游戏的经验表长度决定（当前版本为 100），不能用债务阶段的
        # maxLevel 限制（前期阶段只有 10，但表里 11–100 级的经验数据完整存在）。
        self.level_spin.setRange(1, max(1, level_limit))
        if not self.level_spin.hasFocus():
            self.level_spin.setValue(max(1, min(level_limit, level)))
        self._apply_selected_level_limits()
        if not self.exp_spin.hasFocus():
            self.exp_spin.setValue(int(g.get("exp", 0) or 0))

        wanted_max = int(g.get("wanted_max", 5) or 5)
        self.wanted_spin.setRange(0, max(0, wanted_max))
        if not self.wanted_spin.hasFocus():
            self.wanted_spin.setValue(int(wanted or 0))

        day = g.get("day")
        clock = g.get("clock")
        if day is not None and clock is not None:
            clock = float(clock) % 24.0
            hh = int(clock)
            mm = int((clock - hh) * 60.0 + 0.5)
            if mm >= 60:
                mm = 0
                hh = (hh + 1) % 24
            self.clock_label.setText(f"第 {int(day)} 天  ·  {hh:02d}:{mm:02d}")
            if self._in_game and not g.get("day_running"):
                self.freeze_row.set_desc("当前游戏时钟尚未开始（等待新的一天）；开启后保持冻结")
            elif cheats.get("freeze_time"):
                self.freeze_row.set_desc("已冻结 · 游戏内时钟不会继续流逝")
            else:
                self.freeze_row.set_desc("停止游戏内时钟流逝，可安心经营园区")
        else:
            self.clock_label.setText("—")
            self.freeze_row.set_desc("停止游戏内时钟流逝，可安心经营园区")

    # ------------------------------------------------------------------
    # 用户操作
    # ------------------------------------------------------------------
    def _level_changed(self, value):
        self._apply_selected_level_limits()

    def _apply_selected_level_limits(self):
        """按所选等级校验经验；等级表来自游戏运行时，不按当前阶段上限截断。"""
        level = int(self.level_spin.value())
        table = self._exp_table
        limit = len(table) or 100
        req = int(table[level - 1]) if 1 <= level <= len(table) else 0
        if req > 0:
            self.exp_spin.setMaximum(max(0, req - 1))
            self.exp_hint.setText(
                f"等级可写 1–{limit}；所选 {level} 级经验上限 {req:,}，可写 0–{req - 1:,}")
        else:
            self.exp_hint.setText(f"等级可写 1–{limit}；进入存档后显示所选等级的经验上限")

    def _collect_state(self):
        return {
            "infinite_stamina": self.stamina_row.isChecked(),
            "invisible": self.invisible_row.isChecked(),
            "boss_god": self.boss_row.isChecked(),
            "power_lock": self.power_row.isChecked(),
            "money_lock": self.money_lock_row.isChecked(),
            "money_floor": float(self._money_floor or 0.0),
            "freeze_time": self.freeze_row.isChecked(),
            "speed": round(float(self.speed_spin.value()), 2),
            "day_rate": round(float(self.day_spin.value()), 3),
        }

    def _push_state(self):
        if self._syncing or not self._connected or self._closing:
            return
        self._pending_actions += 1
        self._worker.submit("apply", state=self._collect_state())

    def _toggle_changed(self, key, checked):
        if self._syncing or not self._connected:
            return
        if key == "money_lock" and checked:
            g = self._status.get("game") or {}
            cur = g.get("money")
            self._money_floor = float(cur) if cur is not None else 0.0
            self._lock_needs_capture = cur is None or not self._in_game
        elif key == "money_lock" and not checked:
            self._lock_needs_capture = False
        self._push_state()

    def _speed_changed(self, value):
        if self._syncing or not self._connected:
            return
        self._speed_timer.start()

    def _day_changed(self, value):
        if self._syncing or not self._connected:
            return
        self._day_timer.start()

    def _difficulty_changed(self, index):
        if self._syncing or not self._connected or not self._in_game or index < 0:
            return
        value = self.difficulty_combo.itemData(index)
        if value is None:
            return
        self._pending_actions += 1
        self._worker.submit("set_difficulty", value=int(value))

    def _require_game(self):
        if not self._connected:
            toast(self, "尚未连接游戏")
            return False
        if not self._in_game:
            toast(self, "请先进入一个存档")
            return False
        return True

    def _set_currency(self):
        if not self._require_game():
            return
        try:
            value = _parse_money(self.money_input.text())
        except (ValueError, OverflowError) as exc:
            toast(self, str(exc))
            return
        self._pending_actions += 1
        self._worker.submit("set_currency", value=value)
        self.money_input.clear()

    def _add_currency(self, amount):
        if not self._require_game():
            return
        self._pending_actions += 1
        self._worker.submit("add_currency", value=float(amount))

    def _set_progress(self):
        if not self._require_game():
            return
        self._pending_actions += 1
        self._worker.submit("set_progress", level=int(self.level_spin.value()), exp=int(self.exp_spin.value()))

    def _set_wanted(self):
        if not self._require_game():
            return
        stars = int(self.wanted_spin.value())
        if stars > 0 and self.invisible_row.isChecked():
            # 助手端会同步关闭隐身。先更新本地开关，避免随后防抖中的 apply
            # 仍带着旧的 invisible=true 把刚写入的星级再次清零。
            self._syncing = True
            self.invisible_row.setChecked(False)
            self._syncing = False
            self._invisible = False
            self.invisible_row.set_desc("屏蔽警察侦测与 NPC 玩家视线，并持续清零通缉")
            self.wanted_desc.setText("设置 0–5 星；0 星会同时停止所有警察追捕")
        self._pending_actions += 1
        self._worker.submit("set_wanted", stars=stars)
