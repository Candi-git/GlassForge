import ctypes
import gc
import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QComboBox, QStackedWidget, QFileDialog)

from ..widgets import Card, PageHeader, toast
from ..sidebar import SubSidebar
from ..transitions import switch_page
from ...config import cache_dir, log_dir
from ...core.saves import SaveManager, get_money, num
from ...core.difficulty import describe_difficulty


def _dir_size(path):
    try:
        return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())
    except Exception:
        return 0


def _human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


DEFAULT_KEYS = {
    "Currency": {"__type": "System.Single", "value": 0},
    "Day": {"__type": "System.Int32", "value": 1},
    "Level": {"__type": "System.Int32", "value": 1},
    "Exp": {"__type": "System.Int32", "value": 0},
    "CryptoData": {"__type": "System.Collections.Generic.List`1[[CryptoData, Assembly-CSharp]]",
                   "value": []},
    "Debt": {"__type": "System.Collections.Generic.List`1[[Debt, Assembly-CSharp]]",
             "value": []},
}


def _repair_data(data):
    """补全缺失的关键字段，返回被补全的键名列表。"""
    if not isinstance(data, dict):
        raise ValueError("存档根节点不是对象")
    fixed = []
    for key, default in DEFAULT_KEYS.items():
        if key not in data:
            data[key] = {"__type": default["__type"],
                         "value": list(default["value"]) if isinstance(default["value"], list)
                         else default["value"]}
            fixed.append(key)
    return fixed


class ToolboxPage(QWidget):
    def __init__(self, theme, saves=None):
        super().__init__()
        self.theme = theme
        self.saves = saves or SaveManager()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(14)
        outer.addWidget(PageHeader(theme, "百宝箱", "缓存与日志清理、存档体检、使用建议"))

        content = QHBoxLayout()
        content.setSpacing(14)
        self.sub = SubSidebar(theme, ["优化中心", "存档医生", "新手建议"])
        self.stack = QStackedWidget()
        self.stack.addWidget(OptimizePane(theme))
        self.doctor = DoctorPane(theme, self.saves)
        self.stack.addWidget(self.doctor)
        self.stack.addWidget(TipsPane(theme))
        self.sub.currentChanged.connect(
            lambda i: switch_page(self.stack, i, theme.animations))
        content.addWidget(self.sub)
        content.addWidget(self.stack, 1)
        outer.addLayout(content, 1)


class OptimizePane(QWidget):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        card = Card(theme, "优化中心")
        card.body().addWidget(self._row("删除修改器缓存",
                                        "清理缩略图、临时文件与过期缓存，不影响存档。",
                                        "清理", self._clear_cache))
        card.body().addWidget(self._row("内存优化",
                                        "触发垃圾回收并释放当前进程的空闲工作集。",
                                        "优化", self._optimize))
        card.body().addWidget(self._row("清理日志",
                                        "删除本地日志文件，保持目录整洁。",
                                        "清理", self._clear_logs))
        outer.addWidget(card)
        outer.addStretch(1)

    def _row(self, title, desc, btn_text, fn):
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 6, 0, 6)
        box = QVBoxLayout()
        box.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet("font-weight: 600;")
        d = QLabel(desc)
        d.setObjectName("Muted")
        d.setWordWrap(True)
        box.addWidget(t)
        box.addWidget(d)
        lay.addLayout(box, 1)
        b = QPushButton(btn_text)
        b.clicked.connect(fn)
        lay.addWidget(b)
        return w

    def _clear_cache(self):
        size = _dir_size(cache_dir())
        shutil.rmtree(cache_dir(), ignore_errors=True)
        cache_dir()
        toast(self, f"已清理缓存 {_human(size)}")

    def _optimize(self):
        gc.collect()
        try:
            ctypes.windll.kernel32.SetProcessWorkingSetSize(-1, -1, -1)
        except Exception:
            pass
        toast(self, "已释放空闲内存")

    def _clear_logs(self):
        size = 0
        for f in log_dir().glob("*.log"):
            size += f.stat().st_size
            f.unlink(missing_ok=True)
        toast(self, f"已清理日志 {_human(size)}")


class DoctorPane(QWidget):
    def __init__(self, theme, saves):
        super().__init__()
        self.theme = theme
        self.saves = saves

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        card = Card(theme, "存档医生")
        row = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(240)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        check = QPushButton("体检")
        check.setObjectName("Primary")
        check.clicked.connect(self._check)
        fix = QPushButton("修复并另存")
        fix.clicked.connect(self._repair)
        row.addWidget(self.combo)
        row.addWidget(refresh)
        row.addWidget(check)
        row.addWidget(fix)
        row.addStretch(1)
        card.body().addLayout(row)

        self.report = QLabel("选择存档后点击“体检”")
        self.report.setWordWrap(True)
        self.report.setObjectName("Muted")
        card.body().addWidget(self.report)
        outer.addWidget(card)
        outer.addStretch(1)
        self.refresh()
        self.saves.changed.connect(self.refresh)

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

    def _check(self):
        path = self.combo.currentData()
        if not path:
            toast(self, "请先选择存档")
            return
        try:
            data = SaveManager.load(path)
        except Exception as e:
            self.report.setText(f"解析失败：{e}")
            return
        required = ["Currency", "Day", "Level", "Exp", "CryptoData", "Debt"]
        missing = [k for k in required if k not in data]
        coins = data.get("CryptoData", {}).get("value", []) if isinstance(data.get("CryptoData"), dict) else []
        missions = data.get("MissionProgress", {}).get("value", []) if isinstance(data.get("MissionProgress"), dict) else []
        self.report.setText(
            f"JSON 解析：正常\n"
            f"关键键：{'完整' if not missing else '缺少 ' + ', '.join(missing)}\n"
            f"金钱：{num(get_money(data)):,.2f} · 难度：{describe_difficulty(data)}\n"
            f"币种：{len(coins)} · 任务：{len(missions)}\n"
            f"文件大小：{_human(Path(path).stat().st_size)}"
        )

    def _repair(self):
        path = self.combo.currentData()
        if not path:
            return
        try:
            data = SaveManager.load(path)
            fixed = _repair_data(data)
            target = Path(path).with_name(Path(path).stem + "-repaired.es3")
            target.write_text(SaveManager.dump(data), encoding="utf-8")
            if fixed:
                toast(self, f"已补全 {', '.join(fixed)} 并另存为 {target.name}")
            else:
                toast(self, f"结构正常，已另存为 {target.name}")
        except Exception as e:
            toast(self, f"修复失败：{e}")


class TipsPane(QWidget):
    TIPS = [
        ("修改前先备份", "所有写入都会自动备份到 %APPDATA%\\GlassForge\\backups，但重要存档仍建议手动留一份。"),
        ("存档路径", "默认目录是 LocalLow\\Jiao Games\\<游戏目录>\\slots，若找不到可在设置里手动指定。"),
        ("内存修改", "打开游戏后进入内存修改页会自动连接；开关立即生效，关闭工具会自动还原实时修改。"),
        ("写入时机", "避免在游戏自动保存的瞬间写入存档，先在游戏里暂停或回到主菜单更稳妥。"),
    ]

    def __init__(self, theme):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        for title, text in self.TIPS:
            card = Card(theme)
            box = QVBoxLayout()
            box.setSpacing(4)
            t = QLabel(title)
            t.setStyleSheet("font-size: 15px; font-weight: 700;")
            d = QLabel(text)
            d.setObjectName("Muted")
            d.setWordWrap(True)
            box.addWidget(t)
            box.addWidget(d)
            card.body().addLayout(box)
            outer.addWidget(card)
        outer.addStretch(1)
