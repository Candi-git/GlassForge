import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QComboBox, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView, QLineEdit, QStackedWidget, QButtonGroup,
                               QMessageBox)

from ..widgets import Card, PageHeader, toast, polish_table
from ...core import recognize


def _label(field):
    return recognize.label(field)


def _parse(old, text, field=""):
    text = text.strip()
    low = text.lower()
    if isinstance(old, bool):
        if low in ("true", "1", "yes", "是", "真", "已", "y", "on"):
            return True
        if low in ("false", "0", "no", "否", "假", "未", "n", "off"):
            return False
        raise ValueError(text)
    value = float(text.replace(",", ""))
    if not math.isfinite(value):
        raise ValueError(text)
    if isinstance(old, int):
        # 能力值允许小数；其他整数字段保持整数，避免写坏游戏字段类型
        if field.startswith("ability."):
            return value
        if not value.is_integer():
            raise ValueError(text)
        return int(value)
    return value


def _display(value):
    if value == "":
        return ""
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, int):
        return f"{value:,}" if abs(value) >= 10000 else str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        if value.is_integer() and abs(value) < 2**53:
            return f"{int(value):,}" if abs(value) >= 10000 else str(int(value))
        return f"{value:.6g}"
    return str(value)


class RecognizePage(QWidget):
    statsChanged = Signal()

    def __init__(self, theme, saves, stats=None):
        super().__init__()
        self.theme = theme
        self.saves = saves
        self.stats = stats
        self._data = None
        self._emp = None
        self._fac = None
        self._scanned_path = None
        self._group = 0
        self._dirty = set()
        self._updating = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(14)

        outer.addWidget(PageHeader(theme, "设施员工",
                                   "识别 Workers / PlaceItems，修改员工属性与设施位置、数量"))

        bar_card = Card(theme)
        bar = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(260)
        self.combo.currentIndexChanged.connect(self._on_save_changed)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        self.scan_btn = QPushButton("识别")
        self.scan_btn.setObjectName("Primary")
        self.scan_btn.clicked.connect(lambda: self.scan())
        self.apply_btn = QPushButton("应用修改")
        self.apply_btn.setObjectName("Apply")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.apply)
        bar.addWidget(QLabel("存档"))
        bar.addWidget(self.combo, 1)
        bar.addWidget(refresh)
        bar.addWidget(self.scan_btn)
        bar.addWidget(self.apply_btn)
        bar_card.body().addLayout(bar)
        outer.addWidget(bar_card)

        self.table_card = Card(self.theme, "识别结果")
        tabs = QHBoxLayout()
        tabs.setSpacing(8)
        self.emp_tab = QPushButton("员工 0")
        self.fac_tab = QPushButton("设施 0")
        for b in (self.emp_tab, self.fac_tab):
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self.emp_tab.setChecked(True)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_group.addButton(self.emp_tab, 0)
        self.tab_group.addButton(self.fac_tab, 1)
        self.tab_group.idClicked.connect(self._switch_group)
        tabs.addWidget(self.emp_tab)
        tabs.addWidget(self.fac_tab)
        tabs.addSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索名称 / 设施 ID…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_filter)
        tabs.addWidget(self.search, 1)
        self.count_label = QLabel("")
        self.count_label.setObjectName("Muted")
        tabs.addWidget(self.count_label)
        self.table_card.body().addLayout(tabs)

        self.table_stack = QStackedWidget()
        self.emp_table = self._make_table()
        self.fac_table = self._make_table()
        self.table_stack.addWidget(self.emp_table)
        self.table_stack.addWidget(self.fac_table)
        self.table_card.body().addWidget(self.table_stack, 1)
        outer.addWidget(self.table_card, 1)

        self.diag_card = Card(self.theme, "集合清单（未识别到时用于排查）")
        self.diag = QTableWidget(0, 3)
        self.diag.setHorizontalHeaderLabels(["键名", "条目数", "示例字段"])
        self.diag.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.diag.setEditTriggers(QAbstractItemView.NoEditTriggers)
        polish_table(self.diag, 30)
        self.diag_card.body().addWidget(self.diag)
        self.diag_card.hide()
        outer.addWidget(self.diag_card)

        hint = QLabel("双击单元格修改数值；改完点“应用修改”，原存档会自动备份。"
                      "布尔值填“是 / 否”。")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        outer.addWidget(hint)

        self.refresh()
        self.saves.changed.connect(self.refresh)
        self.saves.saved.connect(self._on_saved)

    # ---------------- 数据与状态 ----------------
    def _on_saved(self, path):
        if path == self.combo.currentData():
            self.scan(quiet=True)

    def _on_save_changed(self, _index=None):
        path = self.combo.currentData()
        if not path:
            return
        if self._dirty:
            if QMessageBox.question(
                    self, "切换存档",
                    "当前有未应用的修改，切换后这些修改会丢失。继续？",
                    QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                target = self._scanned_path
                if target:
                    idx = self.combo.findData(target)
                    if idx >= 0:
                        self.combo.blockSignals(True)
                        self.combo.setCurrentIndex(idx)
                        self.combo.blockSignals(False)
                return
        self.scan(quiet=True)

    def _clear_scan(self):
        self._data = None
        self._emp = None
        self._fac = None
        self._scanned_path = None
        self._dirty.clear()
        for table in (self.emp_table, self.fac_table):
            table.blockSignals(True)
            table.clear()
            table.setRowCount(0)
            table.setColumnCount(0)
            table.blockSignals(False)
        self.emp_tab.setText("员工 0")
        self.fac_tab.setText("设施 0")
        self.count_label.setText("")
        self.diag_card.hide()
        self._update_dirty_ui()

    def _update_dirty_ui(self):
        n = len(self._dirty)
        self.apply_btn.setEnabled(bool(n) and self._data is not None)
        self.apply_btn.setText(f"应用修改（{n}）" if n else "应用修改")

    def _make_table(self):
        t = QTableWidget(0, 1)
        t.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        polish_table(t, 34)
        t.horizontalHeader().setMinimumSectionSize(60)
        t.itemChanged.connect(self._on_item_changed)
        return t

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
        if self._scanned_path and self.combo.currentData() != self._scanned_path:
            self._clear_scan()
        # 首次进入或切换存档目录后自动识别当前存档，不再要求先手动点“识别”。
        if self.combo.currentData() and self._scanned_path is None:
            self.scan(quiet=True)

    # ---------------- 识别 ----------------
    def scan(self, quiet=False):
        path = self.combo.currentData()
        if not path:
            toast(self, "没有找到存档，请先在设置里确认目录")
            return
        try:
            import json
            from pathlib import Path
            self._data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            self._clear_scan()
            toast(self, f"读取失败：{e}")
            return

        result = recognize.analyze(self._data)
        self._emp = result.get("employees")
        self._fac = result.get("facilities")
        self._scanned_path = path
        self._dirty.clear()

        if self._emp:
            self._fill(self.emp_table, self._emp)
        else:
            self._fill_empty(self.emp_table)
        if self._fac:
            self._fill(self.fac_table, self._fac)
        else:
            self._fill_empty(self.fac_table)

        self.emp_tab.setText(f"员工 {len(self._emp['rows']) if self._emp else 0}")
        self.fac_tab.setText(f"设施 {len(self._fac['rows']) if self._fac else 0}")

        cols = result.get("collections") or []
        if self._emp is None and self._fac is None and cols:
            self.diag.setRowCount(len(cols))
            for r, (key, count) in enumerate(cols):
                items = [x for x in recognize._collections(self._data) if x[0] == key]
                sample = ", ".join(list(items[0][1][0].keys())[:8]) if items else ""
                self.diag.setItem(r, 0, QTableWidgetItem(key))
                self.diag.setItem(r, 1, QTableWidgetItem(str(count)))
                self.diag.setItem(r, 2, QTableWidgetItem(sample))
            self.diag_card.show()
        else:
            self.diag_card.hide()

        if self._group == 0 and not self._emp and self._fac:
            self._switch_group(1)
        elif self._group == 1 and not self._fac and self._emp:
            self._switch_group(0)
        self._apply_filter()
        self._update_dirty_ui()

        if quiet:
            return
        if self._emp or self._fac:
            n_emp = len(self._emp["rows"]) if self._emp else 0
            n_fac = len(self._fac["rows"]) if self._fac else 0
            toast(self, f"识别完成：员工 {n_emp} · 设施 {n_fac}")
        else:
            toast(self, "未识别到设施/员工，请查看集合清单")

    def _fill_empty(self, table):
        table.blockSignals(True)
        table.clear()
        table.setRowCount(0)
        table.setColumnCount(1)
        table.setHorizontalHeaderLabels(["名称"])
        table.blockSignals(False)

    def _fill(self, table, group):
        rows, fields = group["rows"], group["fields"]
        table.blockSignals(True)
        table.clear()
        table.setColumnCount(len(fields) + 1)
        labels = ["名称"] + [_label(f) for f in fields]
        table.setHorizontalHeaderLabels(labels)
        table.setRowCount(len(rows))
        for c, f in enumerate(fields, start=1):
            sample = next((r["flat"][f] for r in rows if f in r["flat"]), None)
            align = Qt.AlignCenter if isinstance(sample, bool) else Qt.AlignRight
            hi = table.horizontalHeaderItem(c)
            if hi is not None:
                hi.setTextAlignment(align | Qt.AlignVCenter)
        for r, row in enumerate(rows):
            name_item = QTableWidgetItem(str(row["name"]))
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            name_item.setToolTip(str(row["name"]))
            table.setItem(r, 0, name_item)
            for c, f in enumerate(fields, start=1):
                old = row["flat"].get(f, "")
                shown = _display(old)
                item = QTableWidgetItem(shown)
                item.setData(Qt.UserRole, shown)
                item.setData(Qt.UserRole + 1, old)
                item.setData(Qt.UserRole + 2, f)
                if isinstance(old, bool):
                    item.setTextAlignment(Qt.AlignCenter)
                elif isinstance(old, (int, float)):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                item.setToolTip(f"{_label(f)}：{old}")
                table.setItem(r, c, item)
        table.blockSignals(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        table.resizeColumnsToContents()
        for c in range(table.columnCount()):
            limit = 250 if c == 0 else 160
            if table.columnWidth(c) > limit:
                table.setColumnWidth(c, limit)
        table.resizeRowsToContents()

    def _switch_group(self, index):
        if index not in (0, 1):
            return
        self._group = index
        self.table_stack.setCurrentIndex(index)
        if index == 0:
            self.emp_tab.setChecked(True)
        else:
            self.fac_tab.setChecked(True)
        self._apply_filter()

    # ---------------- 过滤 ----------------
    def _apply_filter(self):
        q = self.search.text().strip().lower()
        shown = 0
        group = self._emp if self._group == 0 else self._fac
        table = self.emp_table if self._group == 0 else self.fac_table
        if group is not None:
            for r, row in enumerate(group["rows"]):
                hay = str(row["name"]).lower()
                if self._group == 1:
                    iid = row["flat"].get("itemDataId")
                    if iid is not None:
                        hay += f" {iid}"
                visible = not q or q in hay
                table.setRowHidden(r, not visible)
                shown += int(visible)
        total = len(group["rows"]) if group is not None else 0
        self.count_label.setText(f"显示 {shown}/{total}" if q else f"{total} 条")

    # ---------------- 编辑 ----------------
    def _on_item_changed(self, item):
        if self._updating:
            return
        table = item.tableWidget()
        if table is None or item.column() == 0:
            return
        old = item.data(Qt.UserRole + 1)
        try:
            changed = _parse(old, item.text(), str(item.data(Qt.UserRole + 2) or "")) != old
        except Exception:
            changed = True
        key = (table, item.row(), item.column())
        self._updating = True
        if changed:
            self._dirty.add(key)
            c = QColor(self.theme.accent)
            c.setAlpha(42)
            item.setBackground(QBrush(c))
        else:
            self._dirty.discard(key)
            item.setBackground(QBrush())
        self._updating = False
        self._update_dirty_ui()

    def apply(self):
        if not self._data or not self.combo.currentData():
            return
        changed = 0
        bad = 0
        updates = []
        for group, table in ((self._emp, self.emp_table), (self._fac, self.fac_table)):
            if not group:
                continue
            for r, row in enumerate(group["rows"]):
                for c, f in enumerate(group["fields"]):
                    item = table.item(r, c + 1)
                    if item is None:
                        continue
                    text = item.text().strip()
                    old = row["flat"].get(f)
                    if text == "" or old is None:
                        continue
                    if text == item.data(Qt.UserRole):
                        continue
                    try:
                        new = _parse(old, text, f)
                    except Exception:
                        bad += 1
                        continue
                    if new != old and recognize.set_value(row["raw"], f, new):
                        updates.append((row, f, new))
                        changed += 1
        if not changed:
            toast(self, f"没有需要写入的修改（{bad} 项格式无效）" if bad
                  else "没有需要写入的修改")
            return
        try:
            self.saves.save(self.combo.currentData(), self._data, backup=True)
        except Exception as e:
            toast(self, f"写入失败：{e}")
            return
        for row, f, new in updates:
            row["flat"][f] = new
        self._dirty.clear()
        self._update_dirty_ui()
        if self.stats is not None:
            self.stats.increment()
            self.statsChanged.emit()
        msg = f"已写入 {changed} 项，原存档已备份"
        if bad:
            msg += f"（{bad} 项格式无效已跳过）"
        toast(self, msg)

    def enter(self):
        pass
