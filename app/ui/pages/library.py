import math
import re
import shutil
import time
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QLineEdit, QTableWidget, QTableWidgetItem, QFileDialog,
                               QMessageBox, QHeaderView, QAbstractItemView, QGridLayout)

from ..widgets import Card, PageHeader, Divider, ElidedLabel, toast, polish_table
from ...config import backup_dir
from ...core.saves import SaveManager, get_scalar, get_money
from ...core.difficulty import describe_difficulty


def _fmt(value):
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


class LibraryPage(QWidget):
    def __init__(self, theme, saves):
        super().__init__()
        self.theme = theme
        self.saves = saves
        self.items = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(14)

        outer.addWidget(PageHeader(theme, "存档库", "管理存档文件、备份、恢复与导出"))

        path_card = Card(theme)
        prow = QHBoxLayout()
        prow.addWidget(QLabel("存档目录"))
        self.path_edit = QLineEdit(str(saves.folder))
        self.path_edit.returnPressed.connect(self._apply_path)
        browse = QPushButton("浏览")
        browse.clicked.connect(self._browse)
        apply_btn = QPushButton("应用")
        apply_btn.clicked.connect(self._apply_path)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        prow.addWidget(self.path_edit, 1)
        prow.addWidget(browse)
        prow.addWidget(apply_btn)
        prow.addWidget(refresh)
        path_card.body().addLayout(prow)
        outer.addWidget(path_card)

        content = QHBoxLayout()
        content.setSpacing(14)
        self.list_card = Card(theme, "存档列表")
        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索存档名称…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        search_row.addWidget(self.search, 1)
        open_btn = QPushButton("打开目录")
        open_btn.clicked.connect(self._open_dir)
        search_row.addWidget(open_btn)
        self.list_card.body().addLayout(search_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["名称", "大小", "修改时间"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        polish_table(self.table, 34)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        for c, align in ((1, Qt.AlignRight), (2, Qt.AlignLeft)):
            hi = self.table.horizontalHeaderItem(c)
            if hi is not None:
                hi.setTextAlignment(align | Qt.AlignVCenter)
        self.table.itemSelectionChanged.connect(self._detail)
        self.list_card.body().addWidget(self.table, 1)
        content.addWidget(self.list_card, 1)

        self.detail_card = Card(theme, "存档摘要")
        self.detail_card.setFixedWidth(300)
        self.detail = QLabel("选择一个存档查看摘要")
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.detail.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.detail_card.body().addWidget(self.detail)
        self.detail_meta = QLabel("")
        self.detail_meta.setObjectName("Muted")
        self.detail_meta.setWordWrap(True)
        self.detail_card.body().addWidget(self.detail_meta)
        self.detail_rows = QGridLayout()
        self.detail_rows.setHorizontalSpacing(14)
        self.detail_rows.setVerticalSpacing(7)
        self.detail_rows.setColumnMinimumWidth(0, 42)
        self.detail_rows.setColumnStretch(1, 1)
        self.detail_card.body().addLayout(self.detail_rows)
        self.detail_card.body().addStretch(1)
        self.detail_card.body().addWidget(Divider())
        actions = QGridLayout()
        actions.setHorizontalSpacing(8)
        actions.setVerticalSpacing(8)
        self.backup_btn = QPushButton("备份所选")
        self.backup_btn.clicked.connect(self._backup)
        self.restore_btn = QPushButton("从备份恢复")
        self.restore_btn.clicked.connect(self._restore)
        self.export_btn = QPushButton("导出副本")
        self.export_btn.clicked.connect(self._export)
        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("Danger")
        self.delete_btn.clicked.connect(self._delete)
        actions.addWidget(self.backup_btn, 0, 0)
        actions.addWidget(self.export_btn, 0, 1)
        actions.addWidget(self.restore_btn, 1, 0, 1, 2)
        actions.addWidget(self.delete_btn, 2, 0, 1, 2)
        self.detail_card.body().addLayout(actions)
        content.addWidget(self.detail_card)
        outer.addLayout(content, 1)

        self.refresh()
        self.saves.changed.connect(self._on_folder_changed)
        self.theme.changed.connect(self._detail)

    def _on_folder_changed(self):
        self.path_edit.setText(str(self.saves.folder))
        self.refresh()

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "选择存档目录", str(self.saves.folder))
        if d:
            self.path_edit.setText(d)

    def _apply_path(self):
        value = self.path_edit.text().strip()
        if not value or not Path(value).is_dir():
            toast(self, "目录不存在，请重新选择")
            return
        self.theme.save_dir = value
        self.theme.save()
        self.saves.set_folder(value)
        self.path_edit.setText(str(self.saves.folder))
        self.refresh()
        toast(self, "存档目录已更新")

    def refresh(self):
        self.items = self.saves.list_saves()
        self._filter()

    def _filter(self):
        key = self.search.text().strip().lower()
        keep = self._selected_path()
        rows = [i for i in self.items if not key or key in i["name"].lower()]
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        target = None
        for item in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            name_item = QTableWidgetItem(item["name"])
            name_item.setData(Qt.UserRole, item["path"])
            name_item.setToolTip(item["path"])
            self.table.setItem(r, 0, name_item)
            size_item = QTableWidgetItem(self._human(item["size"]))
            size_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(r, 1, size_item)
            self.table.setItem(r, 2, QTableWidgetItem(item["mtime"]))
            if keep and item["path"] == keep:
                target = r
        if target is not None:
            self.table.selectRow(target)
        self.table.blockSignals(False)
        self.list_card.set_title(f"存档列表 · {len(rows)}")
        self._detail()

    @staticmethod
    def _human(n):
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024:
                return f"{n:.1f} {unit}"
            n /= 1024
        return f"{n:.1f} TB"

    def _selected_path(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if not rows:
            return None
        item = self.table.item(rows[0], 0)
        if item is None:
            return None
        return item.data(Qt.UserRole) or str(self.saves.folder / item.text())

    def _detail(self):
        path = self._selected_path()
        has_selection = bool(path)
        for btn in (self.backup_btn, self.export_btn, self.delete_btn):
            btn.setEnabled(has_selection)
        if not path:
            self.detail.setText("选择一个存档查看摘要")
            self.detail_meta.setText("")
            self._set_detail_rows([])
            return
        try:
            data = SaveManager.load(path)
        except Exception as e:
            self.detail.setText(f"无法解析：{e}")
            self.detail_meta.setText("")
            self._set_detail_rows([])
            return
        def value_list(key):
            node = data.get(key)
            return node.get("value", []) if isinstance(node, dict) else []
        coins = value_list("CryptoData")
        workers = value_list("Workers")
        facilities = value_list("PlaceItems")
        missions = value_list("MissionProgress")
        done = sum(1 for m in missions if isinstance(m, dict) and m.get("isCompleted"))
        shop = data.get("ShopName", {}).get("value", "—") if isinstance(data.get("ShopName"), dict) else "—"
        st = Path(path).stat()
        rows = [
            ("金钱", _fmt(get_money(data))),
            ("等级", _fmt(get_scalar(data, "Level"))),
            ("天数", _fmt(get_scalar(data, "Day"))),
            ("难度", describe_difficulty(data)),
            ("员工", f"{len(workers)} 人"),
            ("设施", f"{len(facilities)} 个"),
            ("币种", f"{len(coins)} 种"),
            ("任务", f"{done}/{len(missions)}"),
            ("店名", str(shop)),
        ]
        self.detail.setText(Path(path).name)
        self.detail.setToolTip(path)
        self.detail_meta.setText(
            f"{self._human(st.st_size)} · {time.strftime('%Y-%m-%d %H:%M', time.localtime(st.st_mtime))}")
        self._set_detail_rows(rows)

    def _set_detail_rows(self, rows):
        while self.detail_rows.count():
            item = self.detail_rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for r, (key, value) in enumerate(rows):
            k = QLabel(str(key))
            k.setObjectName("Muted")
            k.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            text = str(value)
            if len(text) > 28:
                # 超长店名（示例存档里甚至有上百位字符串）单行省略，完整值放 tooltip。
                v = ElidedLabel(text)
            else:
                v = QLabel(text)
                v.setTextFormat(Qt.PlainText)
                v.setWordWrap(True)
                v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.setStyleSheet("font-weight: 600;")
            v.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.detail_rows.addWidget(k, r, 0, Qt.AlignTop)
            self.detail_rows.addWidget(v, r, 1, Qt.AlignTop)

    def _open_dir(self):
        if self.saves.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.saves.folder)))
        else:
            toast(self, "目录不存在")

    def _backup(self):
        path = self._selected_path()
        if not path:
            toast(self, "请先选择存档")
            return
        try:
            dst = SaveManager.backup_file(path)
            toast(self, f"已备份：{dst.name}")
        except Exception as e:
            toast(self, f"备份失败：{e}")

    @staticmethod
    def _backup_target_name(backup_name):
        """foo-20240101-120000.es3.bak -> foo.es3"""
        name = backup_name
        if name.lower().endswith(".bak"):
            name = name[:-4]
        if name.lower().endswith(".es3"):
            name = name[:-4]
        # 去掉时间戳后缀（-YYYYMMDD-HHMMSS[-N]）
        name = re.sub(r"-\d{8}-\d{6}(-\d+)?$", "", name)
        if not name.lower().endswith(".es3"):
            name += ".es3"
        return name

    def _restore(self):
        src, _ = QFileDialog.getOpenFileName(self, "选择备份文件", str(backup_dir()), "Backup (*.bak)")
        if not src:
            return
        # 优先覆盖当前选中的存档，未选中时按备份名推断原名
        selected = self._selected_path()
        dst = Path(selected) if selected else self.saves.folder / self._backup_target_name(Path(src).name)
        if QMessageBox.question(self, "恢复备份",
                                f"将用备份覆盖：{dst.name}\n覆盖前会自动备份当前文件，继续？") != QMessageBox.Yes:
            return
        try:
            if dst.exists():
                SaveManager.backup_file(dst)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            self.saves.saved.emit(str(dst))
            self.refresh()
            toast(self, f"已恢复为 {dst.name}")
        except Exception as e:
            toast(self, f"恢复失败：{e}")

    def _export(self):
        path = self._selected_path()
        if not path:
            return
        dst, _ = QFileDialog.getSaveFileName(self, "导出副本", str(Path(path).name), "Save (*.es3)")
        if dst:
            if not Path(dst).suffix:
                dst += ".es3"
            try:
                shutil.copy2(path, dst)
                toast(self, "已导出")
            except Exception as e:
                toast(self, f"导出失败：{e}")

    def _delete(self):
        path = self._selected_path()
        if not path:
            return
        if QMessageBox.question(self, "删除存档", "确定删除该存档？此操作不可恢复。") == QMessageBox.Yes:
            try:
                Path(path).unlink()
                self.saves.changed.emit()
                toast(self, "已删除")
            except Exception as e:
                toast(self, f"删除失败：{e}")
