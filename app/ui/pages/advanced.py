import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QComboBox, QLineEdit, QTreeWidget, QTreeWidgetItem,
                               QProgressBar, QGridLayout)

from ..widgets import Card, PageHeader, toast
from ...core.saves import SaveManager, get_scalar, set_scalar, get_money, num
from ...core.difficulty import describe_difficulty


def _fmt_num(value):
    try:
        f = float(value)
    except Exception:
        return str(value)
    if math.isnan(f):
        return "nan"
    if math.isinf(f):
        return "∞" if f > 0 else "-∞"
    if f.is_integer() and abs(f) < 2**53:
        return f"{int(f):,}"
    return f"{f:,.2f}"


class AdvancedPage(QWidget):
    statsChanged = Signal()

    def __init__(self, theme, saves, stats):
        super().__init__()
        self.theme = theme
        self.saves = saves
        self.stats = stats
        self.data = None
        self._nodes = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(14)

        outer.addWidget(PageHeader(theme, "高级修改", "浏览完整存档树，修改文本字段"))

        top = Card(theme)
        row = QHBoxLayout()
        row.addWidget(QLabel("存档"))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(250)
        self.combo.currentIndexChanged.connect(self._load)
        row.addWidget(self.combo)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        row.addStretch(1)
        top.body().addLayout(row)
        outer.addWidget(top)

        content = QHBoxLayout()
        content.setSpacing(14)

        preview_card = Card(theme, "存档预览")
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        preview_card.body().addWidget(self.tree)
        content.addWidget(preview_card, 5)

        right = QVBoxLayout()
        right.setSpacing(14)

        text_card = Card(theme, "文字修改")
        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.addWidget(QLabel("字段"), 0, 0)
        self.field = QComboBox()
        form.addWidget(self.field, 0, 1)
        form.addWidget(QLabel("内容"), 1, 0)
        self.text_value = QLineEdit()
        form.addWidget(self.text_value, 1, 1)
        apply_text = QPushButton("应用文本修改")
        apply_text.setObjectName("Primary")
        apply_text.clicked.connect(self._apply_text)
        form.addWidget(apply_text, 2, 1)
        text_card.body().addLayout(form)
        right.addWidget(text_card)

        report_card = Card(theme, "财富快报")
        self.report = QLabel("选择存档后生成报告")
        self.report.setWordWrap(True)
        self.report.setTextFormat(Qt.RichText)
        self.mission_label = QLabel("任务进度")
        self.mission_label.setObjectName("Muted")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        report_card.body().addWidget(self.report)
        report_card.body().addWidget(self.mission_label)
        report_card.body().addWidget(self.progress)
        right.addWidget(report_card)

        content.addLayout(right, 4)
        outer.addLayout(content)
        outer.addStretch(1)
        self.refresh()
        self.saves.changed.connect(self.refresh)
        self.saves.saved.connect(self._on_saved)
        self.theme.changed.connect(self._report)

    def _on_saved(self, path):
        if path == self.combo.currentData():
            self._load()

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
        self._load()

    def _load(self):
        path = self.combo.currentData()
        self.tree.clear()
        self.field.clear()
        if not path:
            self.data = None
            self._report()
            return
        try:
            self.data = SaveManager.load(path)
        except Exception as e:
            self.data = None
            self._report()
            toast(self, f"读取失败：{e}")
            return
        self._nodes = 0
        self._add(None, "root", self.data, 0)
        self.tree.expandToDepth(1)

        for key, value in self.data.items():
            if isinstance(value, dict) and isinstance(value.get("value"), str):
                self.field.addItem(key, key)
        if self.field.count():
            self.text_value.setText(str(self.data[self.field.currentData()]["value"]))
        self._report()

    def _add(self, parent, key, value, depth):
        self._nodes += 1
        if self._nodes > 1200:
            return
        node = QTreeWidgetItem([str(key), self._repr(value)])
        if parent is None:
            self.tree.addTopLevelItem(node)
        else:
            parent.addChild(node)
        if depth >= 3:
            return
        if isinstance(value, dict):
            for k, v in list(value.items())[:60]:
                self._add(node, k, v, depth + 1)
        elif isinstance(value, list):
            for i, v in enumerate(value[:40]):
                self._add(node, f"[{i}]", v, depth + 1)

    @staticmethod
    def _repr(value):
        if isinstance(value, dict):
            return f"{{{len(value)}}}"
        if isinstance(value, list):
            return f"[{len(value)}]"
        text = str(value)
        return text if len(text) <= 46 else text[:43] + "…"

    def _apply_text(self):
        path = self.combo.currentData()
        key = self.field.currentData()
        if not path or not key or self.data is None:
            toast(self, "请先选择存档与字段")
            return
        try:
            set_scalar(self.data, key, self.text_value.text())
            self.saves.save(path, self.data)
            self.stats.increment()
            self.statsChanged.emit()
            toast(self, f"已修改 {key}")
            idx = self.field.findData(key)
            self._load()
            if idx >= 0:
                self.field.setCurrentIndex(idx)
                self.text_value.setText(str(self.data[key].get("value", "")))
        except Exception as e:
            toast(self, f"写入失败：{e}")

    def _report(self):
        d = self.data
        if not isinstance(d, dict):
            self.report.setText("选择存档后生成报告")
            self.mission_label.setText("任务进度")
            self.progress.setValue(0)
            return
        money = num(get_money(d))
        assets = 0.0
        anomaly = not math.isfinite(money)
        node = d.get("CryptoData", {})
        for c in (node.get("value", []) if isinstance(node, dict) else []):
            if not isinstance(c, dict):
                continue
            try:
                v = float(c.get("currentPrice", 0)) * float(c.get("coinAmount", 0))
            except Exception:
                anomaly = True
                continue
            if math.isfinite(v):
                assets += v
            else:
                anomaly = True
        debt = 0.0
        dnode = d.get("Debt", {})
        for x in (dnode.get("value", []) if isinstance(dnode, dict) else []):
            if not isinstance(x, dict):
                continue
            try:
                v = float(x.get("curAmount", 0))
            except Exception:
                anomaly = True
                continue
            if math.isfinite(v):
                debt += v
            else:
                anomaly = True
        total = (money if math.isfinite(money) else 0.0) + assets
        total_txt = _fmt_num(total) + (" *" if anomaly else "")
        workers = len(d.get("Workers", {}).get("value", []) if isinstance(d.get("Workers"), dict) else [])
        missions = d.get("MissionProgress", {}).get("value", []) if isinstance(d.get("MissionProgress"), dict) else []
        done = sum(1 for m in missions if isinstance(m, dict) and m.get("isCompleted"))
        ratio = int(done * 100 / max(1, len(missions)))
        self.progress.setValue(ratio)
        self.mission_label.setText(f"任务进度 · 完成 {done}/{len(missions)}（{ratio}%）")
        if anomaly:
            verdict = "数据含异常值"
        elif debt > total:
            verdict = "债务压力偏高"
        else:
            verdict = "稳健经营"
        muted = self.theme.colors()["muted"].name()
        accent = self.theme.accent.name()
        rows = [("难度", describe_difficulty(d)), ("现金", _fmt_num(money)), ("总资产", total_txt),
                ("债务", _fmt_num(debt)), ("工人", f"{workers} 名")]
        cells = "".join(
            f"<tr><td style='color:{muted};'>{k}</td>"
            f"<td align='right'><b>{v}</b></td></tr>" for k, v in rows)
        note = (f"<div style='color:{muted};font-size:12px;margin-top:4px;'>"
                "* 含无穷或 NaN 的币种，未计入总资产</div>") if anomaly else ""
        self.report.setText(
            f"<table cellspacing='4' cellpadding='1' width='100%'>{cells}</table>"
            + note
            + f"<div style='margin-top:6px;'>综合评价："
            f"<span style='color:{accent};'><b>{verdict}</b></span></div>")
