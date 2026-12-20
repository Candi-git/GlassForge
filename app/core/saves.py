import json
import os
import shutil
import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..config import DEFAULT_SAVE_DIR, backup_dir

COINS = ["StableCoin", "ASS Coin", "BrainRot Coin", "SusCoin", "BitBucks", "DoggyCoin"]


def find_slots_dir():
    base = Path(os.environ.get("USERPROFILE", "")) / "AppData" / "LocalLow" / "Jiao Games"
    if base.is_dir():
        for child in sorted(base.iterdir()):
            slots = child / "slots"
            if slots.is_dir():
                return slots
    return None


class SaveManager(QObject):
    # 存档目录被修改（设置 / 存档库）
    changed = Signal()
    # 某个存档写入成功后发出，携带写入的路径
    saved = Signal(str)

    def __init__(self, folder=None, parent=None):
        super().__init__(parent)
        if folder and Path(folder).is_dir():
            self.folder = Path(folder)
        elif Path(DEFAULT_SAVE_DIR).is_dir():
            self.folder = Path(DEFAULT_SAVE_DIR)
        else:
            self.folder = find_slots_dir() or Path(DEFAULT_SAVE_DIR)

    def set_folder(self, folder):
        folder = Path(folder) if folder else Path(DEFAULT_SAVE_DIR)
        if folder == self.folder:
            return
        self.folder = folder
        self.changed.emit()

    def exists(self):
        return self.folder.is_dir()

    def list_saves(self):
        if not self.exists():
            return []
        items = []
        for p in sorted(self.folder.glob("*.es3")):
            if p.is_file():
                st = p.stat()
                items.append({
                    "name": p.name,
                    "path": str(p),
                    "size": st.st_size,
                    "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)),
                })
        return items

    @staticmethod
    def load(path):
        return json.loads(Path(path).read_text(encoding="utf-8"))

    @staticmethod
    def dump(data):
        # 旧备份里可能已有游戏/历史修改留下的 Infinity、NaN 币值。保留这些原始
        # 字面量，才能只改难度或其他字段而不破坏其余数据；各编辑页仍会阻止
        # 用户新输入非有限数值（未改动的旧异常值除外）。
        return json.dumps(data, ensure_ascii=False, indent=1, allow_nan=True)

    @staticmethod
    def _backup_name(path):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        candidate = backup_dir() / f"{path.stem}-{stamp}{path.suffix}.bak"
        n = 2
        while candidate.exists():
            candidate = backup_dir() / f"{path.stem}-{stamp}-{n}{path.suffix}.bak"
            n += 1
        return candidate

    def save(self, path, data, backup=True):
        path = Path(path)
        if backup and path.exists():
            shutil.copy2(path, self._backup_name(path))
        # 原子写入：先写临时文件再替换，避免中途崩溃损坏原存档
        text = self.dump(data)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        try:
            os.replace(tmp, path)
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            raise
        self.saved.emit(str(path))
        return path

    @classmethod
    def backup_file(cls, path):
        path = Path(path)
        dst = cls._backup_name(path)
        shutil.copy2(path, dst)
        return dst


def get_scalar(data, key, default=0):
    node = data.get(key)
    if isinstance(node, dict):
        return node.get("value", default)
    return default


def get_money(data):
    """优先读取新版的精确双精度余额 CurrencyD，旧存档回退到 Currency。"""
    exact = data.get("CurrencyD") if isinstance(data, dict) else None
    if isinstance(exact, dict) and "value" in exact:
        return exact["value"]
    return get_scalar(data, "Currency")


def set_scalar(data, key, value):
    node = data.get(key)
    if isinstance(node, dict):
        node["value"] = value
    else:
        data[key] = {"__type": "System.Single", "value": value}


def num(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default
