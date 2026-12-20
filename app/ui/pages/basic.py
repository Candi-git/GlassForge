import math

from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QComboBox, QLineEdit, QGridLayout, QTableWidget,
                               QTableWidgetItem, QAbstractItemView, QHeaderView,
                               QFrame, QScrollArea, QButtonGroup)

from ..widgets import Card, PageHeader, ElidedLabel, toast, polish_table
from ...core.saves import SaveManager, COINS, get_money, get_scalar, set_scalar
from ...core.difficulty import (DIFFICULTIES, DIFFICULTY_KEY, BY_VALUE,
                                difficulty_name, get_difficulty, set_difficulty)


def _fmt(value):
    try:
        f = float(value)
    except Exception:
        return str(value)
    if f == float("inf"):
        return "inf"
    if f == float("-inf"):
        return "-inf"
    if f != f:
        return "nan"
    if f.is_integer() and abs(f) < 2**53:
        return str(int(f))
    return f"{f:.10g}"


def _num(text):
    t = text.strip().lower().replace(",", "")
    if t in ("inf", "infinity", "∞", "+inf"):
        return float("inf")
    if t in ("-inf", "-infinity", "-∞"):
        return float("-inf")
    if t == "nan":
        return float("nan")
    return float(t)


def _same_number(a, b):
    try:
        b = float(b)
    except (TypeError, ValueError):
        return False
    return (math.isnan(a) and math.isnan(b)) or a == b


class BasicPage(QWidget):
    statsChanged = Signal()

    def __init__(self, theme, saves, stats):
        super().__init__()
        self.theme = theme
        self.saves = saves
        self.stats = stats
        self.data = None
        self._difficulty_saved = None
        self._difficulty_selected = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        scroll = QScrollArea()
        scroll.setObjectName("BasicScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea#BasicScroll { background: transparent; border: none; }"
            "QScrollArea#BasicScroll > QWidget > QWidget { background: transparent; }"
        )
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setObjectName("BasicContent")
        content.setStyleSheet("QWidget#BasicContent { background: transparent; }")
        scroll.setWidget(content)
        root.addWidget(scroll)

        outer = QVBoxLayout(content)
        outer.setContentsMargins(6, 4, 6, 4)
        outer.setSpacing(12)

        outer.addWidget(PageHeader(theme, "基础修改", "编辑游戏难度、现金、等级、天数、经验与虚拟货币"))

        top = Card(theme)
        row = QHBoxLayout()
        row.addWidget(QLabel("存档"))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(250)
        self.combo.currentIndexChanged.connect(self._load_selected)
        row.addWidget(self.combo)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        open_btn = QPushButton("打开目录")
        open_btn.clicked.connect(self._open_dir)
        row.addWidget(open_btn)
        self.path_label = ElidedLabel("")
        self.path_label.setObjectName("Muted")
        row.addWidget(self.path_label, 1)
        top.body().addLayout(row)
        outer.addWidget(top)

        row = QHBoxLayout()
        row.setSpacing(14)

        basic_card = Card(theme, "基础数值")
        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        self.money = QLineEdit()
        self.level = QLineEdit()
        self.day = QLineEdit()
        self.exp = QLineEdit()
        for i, (label, widget) in enumerate([("金钱", self.money), ("等级", self.level),
                                             ("天数", self.day), ("经验", self.exp)]):
            form.addWidget(QLabel(label), i, 0)
            form.addWidget(widget, i, 1)
        basic_card.body().addLayout(form)
        row.addWidget(basic_card, 4)

        coin_card = Card(theme, "虚拟货币")
        self.table = QTableWidget(6, 3)
        self.table.setHorizontalHeaderLabels(["币种", "当前价格", "持有数量"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked |
                                   QAbstractItemView.EditKeyPressed |
                                   QAbstractItemView.SelectedClicked)
        polish_table(self.table, 30)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setFixedHeight(6 * 30 + 40)
        for c in (1, 2):
            hi = self.table.horizontalHeaderItem(c)
            if hi is not None:
                hi.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        for r in range(6):
            for c in range(3):
                item = QTableWidgetItem("")
                if c == 0:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                else:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, item)
        coin_card.body().addWidget(self.table)
        row.addWidget(coin_card, 6)
        outer.addLayout(row)

        # ---------- 游戏难度（写入存档 Difficulty 枚举） ----------
        diff_card = Card(theme, "游戏难度")
        diff_card.outer.setContentsMargins(20, 12, 20, 12)
        diff_card.outer.setSpacing(8)
        diff_row = QHBoxLayout()
        diff_row.setSpacing(8)
        self.diff_group = QButtonGroup(self)
        self.diff_group.setExclusive(True)
        self.diff_btns = {}
        for mode in DIFFICULTIES:
            btn = QPushButton(f"{mode['name']}  {mode['english']}")
            btn.setObjectName("Seg")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(f"{mode['tagline']}：{mode['description']}\n{mode['params']}")
            btn.clicked.connect(lambda checked=False, value=mode["value"]: self._choose_difficulty(value))
            self.diff_group.addButton(btn, mode["value"])
            self.diff_btns[mode["value"]] = btn
            diff_row.addWidget(btn)
        diff_row.addStretch(1)
        self.diff_state = QLabel("选择存档后可修改")
        self.diff_state.setObjectName("Muted")
        diff_row.addWidget(self.diff_state)
        diff_card.body().addLayout(diff_row)
        self.diff_detail = QLabel("存档里的 Difficulty 字段决定载入游戏后采用的内置难度。")
        self.diff_detail.setObjectName("RowDesc")
        self.diff_detail.setWordWrap(True)
        diff_card.body().addWidget(self.diff_detail)
        outer.addWidget(diff_card)
        self._sync_difficulty()

        actions = QHBoxLayout()
        note = QLabel("写入前自动备份")
        note.setObjectName("Muted")
        actions.addWidget(note)
        actions.addStretch(1)
        reload_btn = QPushButton("重新读取")
        reload_btn.clicked.connect(self._load_selected)
        backup_btn = QPushButton("立即备份")
        backup_btn.clicked.connect(self._backup)
        apply_btn = QPushButton("应用修改")
        apply_btn.setObjectName("Primary")
        apply_btn.clicked.connect(self._apply)
        actions.addWidget(reload_btn)
        actions.addWidget(backup_btn)
        actions.addWidget(apply_btn)
        outer.addLayout(actions)
        outer.addStretch(1)

        self.refresh()
        self.saves.changed.connect(self.refresh)
        self.saves.saved.connect(self._on_saved)

    def _on_saved(self, path):
        # 其他页面写入了当前存档时，重新读取最新内容
        if path == self.combo.currentData():
            self._load_selected()

    def refresh(self):
        current = self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        for item in self.saves.list_saves():
            self.combo.addItem(item["name"], item["path"])
        if current:
            idx = self.combo.findData(current)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)
        self.path_label.setText(str(self.saves.folder))
        self._load_selected()

    def _open_dir(self):
        if self.saves.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.saves.folder)))
        else:
            toast(self, "目录不存在，请先在设置中指定")

    def _load_selected(self):
        path = self.combo.currentData()
        if not path:
            self.data = None
            self._sync_difficulty()
            return
        try:
            self.data = SaveManager.load(path)
        except Exception as e:
            self.data = None
            toast(self, f"读取失败：{e}")
            return
        # 新版本游戏额外保存双精度 CurrencyD；优先显示精确余额。
        money_value = get_money(self.data)
        self.money.setText(_fmt(money_value))
        self.level.setText(_fmt(get_scalar(self.data, "Level")))
        self.day.setText(_fmt(get_scalar(self.data, "Day")))
        self.exp.setText(_fmt(get_scalar(self.data, "Exp")))
        self._sync_difficulty()

        coins = []
        node = self.data.get("CryptoData")
        if isinstance(node, dict) and isinstance(node.get("value"), list):
            coins = node["value"]
        for r, name in enumerate(COINS):
            entry = next((c for c in coins if isinstance(c, dict) and c.get("cryptoName") == name), None)
            self.table.item(r, 0).setText(name)
            self.table.item(r, 1).setText(_fmt(entry.get("currentPrice", 0)) if entry else "0")
            self.table.item(r, 2).setText(_fmt(entry.get("coinAmount", 0)) if entry else "0")

    def _apply(self):
        path = self.combo.currentData()
        if not path or self.data is None:
            toast(self, "请先选择存档")
            return
        try:
            money = _num(self.money.text())
            level = int(float(self.level.text()))
            day = int(float(self.day.text()))
            exp = int(float(self.exp.text()))
            if not math.isfinite(money):
                raise ValueError("金钱不能为 inf / nan")
            node = self.data.get("CryptoData")
            old_coins = node.get("value", []) if isinstance(node, dict) and isinstance(node.get("value"), list) else []
            coin_values = []
            for r, name in enumerate(COINS):
                price = _num(self.table.item(r, 1).text())
                amount = _num(self.table.item(r, 2).text())
                entry = next((c for c in old_coins if isinstance(c, dict) and c.get("cryptoName") == name), None)
                old_price = entry.get("currentPrice", 0) if entry else 0
                old_amount = entry.get("coinAmount", 0) if entry else 0
                if not math.isfinite(price) and not _same_number(price, old_price):
                    raise ValueError(f"{name} 的价格不能为新输入的 inf / nan")
                if not math.isfinite(amount) and not _same_number(amount, old_amount):
                    raise ValueError(f"{name} 的数量不能为新输入的 inf / nan")
                coin_values.append((price, amount))

            set_scalar(self.data, "Currency", money)
            # 游戏加载时优先读取 CurrencyD。同步写入两者，避免新存档里旧的双精度值覆盖修改。
            exact = self.data.get("CurrencyD")
            if isinstance(exact, dict):
                exact["value"] = float(money)
            else:
                self.data["CurrencyD"] = {"__type": "double", "value": float(money)}
            set_scalar(self.data, "Level", level)
            set_scalar(self.data, "Day", day)
            set_scalar(self.data, "Exp", exp)
            if self._difficulty_selected is not None:
                set_difficulty(self.data, self._difficulty_selected)

            if not isinstance(node, dict):
                node = {"__type": "System.Collections.Generic.List`1[[CryptoData, Assembly-CSharp]]",
                        "value": []}
                self.data["CryptoData"] = node
            coins = node.setdefault("value", [])
            for r, name in enumerate(COINS):
                entry = next((c for c in coins if isinstance(c, dict) and c.get("cryptoName") == name), None)
                if entry:
                    entry["currentPrice"], entry["coinAmount"] = coin_values[r]

            self.saves.save(path, self.data)
            self.stats.increment()
            self.statsChanged.emit()
            toast(self, "已写入存档（已自动备份）")
        except Exception as e:
            toast(self, f"写入失败：{e}")

    def _backup(self):
        path = self.combo.currentData()
        if not path:
            return
        try:
            dst = SaveManager.backup_file(path)
            toast(self, f"已备份到 {dst.name}")
        except Exception as e:
            toast(self, f"备份失败：{e}")

    # ------------------------------------------------------------------
    # 游戏难度
    # ------------------------------------------------------------------
    def _sync_difficulty(self):
        data = self.data
        self._difficulty_saved = get_difficulty(data) if isinstance(data, dict) else None
        self._difficulty_selected = None
        self.diff_group.setExclusive(False)
        for value, btn in self.diff_btns.items():
            btn.setChecked(value == self._difficulty_saved)
        self.diff_group.setExclusive(True)
        if not isinstance(data, dict):
            self.diff_state.setText("选择存档后可修改")
            self.diff_detail.setText("存档里的 Difficulty 字段决定载入游戏后采用的内置难度。")
            return
        node = data.get(DIFFICULTY_KEY)
        if self._difficulty_saved is None:
            raw = node.get("value") if isinstance(node, dict) else None
            if raw is None:
                self.diff_state.setText("存档未设置难度")
            else:
                self.diff_state.setText(f"无法识别：{raw}")
            self.diff_detail.setText("请选择一个内置难度；应用后会把存档的 Difficulty 修正为 0–3。")
            return
        self._show_difficulty(self._difficulty_saved)

    def _choose_difficulty(self, value):
        if value not in BY_VALUE:
            return
        self._difficulty_selected = value
        saved = self._difficulty_saved
        self.diff_state.setText(
            f"待应用：{BY_VALUE[value]['name']}（原：{difficulty_name(saved)}）")
        self._show_difficulty(value, pending=True)

    def _show_difficulty(self, value, pending=False):
        mode = BY_VALUE[value]
        if not pending:
            self.diff_state.setText(f"当前存档：{mode['name']}（{mode['english']}）")
        self.diff_detail.setText(
            f"{mode['tagline']}：{mode['description']}\n{mode['params']}")
