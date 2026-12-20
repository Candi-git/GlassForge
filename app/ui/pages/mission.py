import json
import math
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QComboBox, QLineEdit, QTableWidget, QTableWidgetItem,
                               QAbstractItemView, QHeaderView, QMessageBox)

from ..widgets import Card, PageHeader, toast, polish_table
from ...core import mission_names


def _bool(text):
    low = text.strip().lower()
    if low in ("true", "1", "yes", "是", "真", "已", "y", "on"):
        return True
    if low in ("false", "0", "no", "否", "假", "未", "n", "off"):
        return False
    raise ValueError(text)


def _int(text):
    value = float(text.strip().replace(",", ""))
    if not math.isfinite(value) or not value.is_integer():
        raise ValueError(text)
    value = int(value)
    if value < 0:
        raise ValueError(text)
    return value


def _safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class MissionPage(QWidget):
    statsChanged = Signal()

    COL_CURRENT = 2
    COL_UNLOCK_PROGRESS = 4
    COL_COMPLETED = 6
    COL_UNLOCKED = 7
    EDIT_FIELDS = (
        (COL_CURRENT, "currentProgress", "int"),
        (COL_UNLOCK_PROGRESS, "unlockProgress", "int"),
        (COL_COMPLETED, "isCompleted", "bool"),
        (COL_UNLOCKED, "unlocked", "bool"),
    )

    def __init__(self, theme, saves, stats=None):
        super().__init__()
        self.theme = theme
        self.saves = saves
        self.stats = stats
        self._data = None
        self._entries = []
        self._loaded_path = None
        self._dirty = False
        self._updating = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(14)
        outer.addWidget(PageHeader(theme, "任务修改",
                                   "编辑主线任务进度、完成与解锁状态，支持一键解锁/完成"))

        bar_card = Card(theme)
        bar = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(260)
        self.combo.currentIndexChanged.connect(self._on_save_changed)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self._refresh_clicked)
        self.apply_btn = QPushButton("应用修改")
        self.apply_btn.setObjectName("Apply")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.apply)
        bar.addWidget(QLabel("存档"))
        bar.addWidget(self.combo, 1)
        bar.addWidget(refresh)
        bar.addWidget(self.apply_btn)
        bar_card.body().addLayout(bar)
        outer.addWidget(bar_card)

        self.table_card = Card(self.theme, "任务列表")
        tools = QHBoxLayout()
        tools.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索任务名称 / ID / 英文名…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_filter)
        tools.addWidget(self.search, 1)
        self.unlock_btn = QPushButton("全部解锁")
        self.unlock_btn.setToolTip("把所有任务的解锁进度补足解锁需求，并标记为已解锁")
        self.unlock_btn.clicked.connect(self._unlock_all)
        self.complete_btn = QPushButton("全部完成")
        self.complete_btn.setToolTip("把所有任务的目标进度补足并标记为已完成")
        self.complete_btn.clicked.connect(self._complete_all)
        tools.addWidget(self.unlock_btn)
        tools.addWidget(self.complete_btn)
        self.count_label = QLabel("")
        self.count_label.setObjectName("Muted")
        tools.addWidget(self.count_label)
        self.table_card.body().addLayout(tools)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["ID", "任务名称", "当前进度", "目标进度", "解锁进度", "解锁需求", "已完成", "已解锁"])
        polish_table(self.table, 34)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        for col, width in ((0, 52), (2, 86), (3, 78), (4, 86), (5, 78), (6, 68), (7, 68)):
            header.setSectionResizeMode(col, QHeaderView.Fixed)
            self.table.setColumnWidth(col, width)
        for col, align in ((0, Qt.AlignCenter), (2, Qt.AlignRight), (3, Qt.AlignRight),
                           (4, Qt.AlignRight), (5, Qt.AlignRight),
                           (6, Qt.AlignCenter), (7, Qt.AlignCenter)):
            item = self.table.horizontalHeaderItem(col)
            if item is not None:
                item.setTextAlignment(align | Qt.AlignVCenter)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table_card.body().addWidget(self.table, 1)
        outer.addWidget(self.table_card, 1)

        hint = QLabel("目标进度与解锁需求来自游戏任务定义；一键操作只改表格，仍需点“应用修改”写入存档。")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        outer.addWidget(hint)

        self.refresh()
        self.saves.changed.connect(self.refresh)
        self.saves.saved.connect(self._on_saved)
        if self.combo.currentData():
            self.load()

    # ---------------- 存档与列表 ----------------
    def _on_saved(self, path):
        if path == self.combo.currentData() and not self._dirty:
            self.load()

    def _confirm_discard(self, title="切换存档"):
        if not self._dirty or self._data is None:
            return True
        return QMessageBox.question(
            self, title, "当前有未应用的修改，继续将丢失这些修改。继续？",
            QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes

    def _on_save_changed(self, _index=None):
        if not self._confirm_discard():
            target = self._loaded_path
            if target:
                idx = self.combo.findData(target)
                if idx >= 0:
                    self.combo.blockSignals(True)
                    self.combo.setCurrentIndex(idx)
                    self.combo.blockSignals(False)
            return
        self.load()

    def _refresh_clicked(self):
        if not self._confirm_discard("刷新存档列表"):
            return
        self.refresh()
        if self.combo.currentData():
            self.load()

    def refresh(self):
        current = self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        for item in self.saves.list_saves():
            self.combo.addItem(f"{item['name']}  ·  {item['mtime']}", item["path"])
        if current:
            idx = self.combo.findData(current)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)
        if self._loaded_path and self.combo.currentData() != self._loaded_path:
            self._clear()

    def _clear(self):
        self._data = None
        self._entries = []
        self._loaded_path = None
        self._dirty = False
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self.table.blockSignals(False)
        self._apply_filter()
        self._update_buttons()

    def load(self):
        path = self.combo.currentData()
        self._data = None
        self._entries = []
        self._loaded_path = None
        self._dirty = False
        if not path:
            self._fill()
            return
        try:
            self._data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            self._fill()
            toast(self, f"读取失败：{e}")
            return
        self._loaded_path = path
        node = self._data.get("MissionProgress") if isinstance(self._data, dict) else None
        entries = node.get("value") if isinstance(node, dict) else None
        if isinstance(entries, list):
            self._entries = sorted(
                [x for x in entries if isinstance(x, dict)],
                key=lambda x: _safe_int(x.get("id"), 0))
        else:
            self._entries = []
        self._fill()
        if not self._entries:
            toast(self, "存档里没有找到 MissionProgress 任务数据")

    # ---------------- 表格 ----------------
    def _fill(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._entries))
        for r, entry in enumerate(self._entries):
            mid = _safe_int(entry.get("id"), r)
            info = mission_names.mission_info(mid)
            name, en, target, req = info if info else (f"任务{mid}", "", None, None)
            current = _safe_int(entry.get("currentProgress"), 0)
            unlock_progress = _safe_int(entry.get("unlockProgress"), 0)
            completed = bool(entry.get("isCompleted"))
            unlocked = bool(entry.get("unlocked"))
            values = [
                str(mid), name, str(current),
                str(target) if target is not None else "—",
                str(unlock_progress),
                str(req) if req is not None else "—",
                "是" if completed else "否",
                "是" if unlocked else "否",
            ]
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                if c in (0, 1, 3, 5):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if c == 1:
                    tip = f"英文原名：{en}" if en else ""
                    if tip:
                        item.setToolTip(tip)
                elif c in (2, 3, 4, 5):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                elif c in (0, 6, 7):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, item)
        self.table.blockSignals(False)
        self._apply_filter()
        self._update_buttons()

    def _apply_filter(self):
        q = self.search.text().strip().lower()
        shown = 0
        for r, entry in enumerate(self._entries):
            mid = _safe_int(entry.get("id"), r)
            info = mission_names.mission_info(mid)
            name = (info[0] if info else f"任务{mid}").lower()
            en = (info[1] if info else "").lower()
            visible = not q or q in name or q in en or q in str(mid)
            self.table.setRowHidden(r, not visible)
            shown += int(visible)
        total = len(self._entries)
        self.count_label.setText(f"显示 {shown}/{total}" if q else f"{total} 个任务")

    def _update_buttons(self):
        has = bool(self._entries)
        self.unlock_btn.setEnabled(has)
        self.complete_btn.setEnabled(has)
        self.apply_btn.setEnabled(has and self._dirty)
        self.apply_btn.setText("应用修改 *" if self._dirty else "应用修改")

    def _on_item_changed(self, _item):
        if self._updating:
            return
        if not self._dirty:
            self._dirty = True
            self._update_buttons()

    # ---------------- 一键操作（只改表格，需再点应用） ----------------
    def _set_cell(self, row, col, text):
        item = self.table.item(row, col)
        if item is not None:
            item.setText(str(text))

    def _unlock_all(self):
        if not self._entries:
            return
        self._updating = True
        for r, entry in enumerate(self._entries):
            info = mission_names.mission_info(_safe_int(entry.get("id"), r))
            req = info[3] if info else 1
            up = _safe_int(entry.get("unlockProgress"), 0)
            if up < req:
                self._set_cell(r, self.COL_UNLOCK_PROGRESS, str(req))
            self._set_cell(r, self.COL_UNLOCKED, "是")
        self._updating = False
        self._dirty = True
        self._update_buttons()
        toast(self, "已标记全部任务为已解锁，点击“应用修改”写入存档")

    def _complete_all(self):
        if not self._entries:
            return
        self._updating = True
        for r, entry in enumerate(self._entries):
            info = mission_names.mission_info(_safe_int(entry.get("id"), r))
            target = info[2] if info else None
            req = info[3] if info else 1
            cur = _safe_int(entry.get("currentProgress"), 0)
            up = _safe_int(entry.get("unlockProgress"), 0)
            if target is not None and cur < target:
                self._set_cell(r, self.COL_CURRENT, str(target))
            if up < req:
                self._set_cell(r, self.COL_UNLOCK_PROGRESS, str(req))
            self._set_cell(r, self.COL_COMPLETED, "是")
            self._set_cell(r, self.COL_UNLOCKED, "是")
        self._updating = False
        self._dirty = True
        self._update_buttons()
        toast(self, "已标记全部任务为已完成，点击“应用修改”写入存档")

    # ---------------- 写入 ----------------
    def apply(self):
        if not self._data or not self._entries or not self.combo.currentData():
            return
        changed = 0
        bad = 0
        for r, entry in enumerate(self._entries):
            for col, field, kind in self.EDIT_FIELDS:
                item = self.table.item(r, col)
                if item is None:
                    continue
                try:
                    new = _bool(item.text()) if kind == "bool" else _int(item.text())
                except Exception:
                    bad += 1
                    continue
                old = bool(entry.get(field, False)) if kind == "bool" else _safe_int(entry.get(field), 0)
                if new != old:
                    entry[field] = new
                    changed += 1
        if not changed:
            if not bad:
                self._dirty = False
                self._update_buttons()
            toast(self, f"没有需要写入的修改（{bad} 项格式无效）" if bad
                  else "没有需要写入的修改")
            return
        try:
            self.saves.save(self.combo.currentData(), self._data, backup=True)
        except Exception as e:
            toast(self, f"写入失败：{e}")
            return
        self._dirty = False
        if self.stats is not None:
            self.stats.increment()
            self.statsChanged.emit()
        self.load()
        msg = f"已写入 {changed} 项，原存档已备份"
        if bad:
            msg += f"（{bad} 项格式无效已跳过）"
        toast(self, msg)

    def enter(self):
        if self._data is not None and not self._dirty and self.combo.currentData():
            self.load()
