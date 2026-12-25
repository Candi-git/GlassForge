import os
from pathlib import Path
import sys

APP_NAME = "GlassForge"
APP_VERSION = "1.0.1"
APP_CODENAME = "Liquid"
APP_ID = "glassforge"

# ============================================================
#  GitHub 仓库预留位：填入 "owner/repo" 后自动启用在线更新
#  例如：GITHUB_REPO = "yourname/glassforge"
# ============================================================
GITHUB_REPO = "Candi-git/GlassForge"
RELEASE_API = "https://api.github.com/repos/{repo}/releases/latest"
LANZOU_LATEST_URL = "https://wwaul.lanzout.com/b01jtnadeb"
LANZOU_HISTORY_URL = "https://wwaul.lanzout.com/b01jtppxyd"
LANZOU_PASSWORD = "1234"

DEFAULT_SAVE_DIR = str(
    Path(os.environ.get("USERPROFILE") or str(Path.home()))
    / "AppData" / "LocalLow" / "Jiao Games" / "Scam Center Simulator_ UnderKingdom" / "slots"
)


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    p = Path(base) / "GlassForge"
    p.mkdir(parents=True, exist_ok=True)
    return p


def cache_dir() -> Path:
    p = app_data_dir() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


def backup_dir() -> Path:
    p = app_data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def log_dir() -> Path:
    p = app_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p



def resource_path(rel: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel
