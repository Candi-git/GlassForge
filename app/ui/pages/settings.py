from pathlib import Path

from PySide6.QtCore import Qt, QObject, Signal, QRunnable, QThreadPool, QUrl, QTimer
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QLineEdit, QStackedWidget, QGridLayout, QSlider,
                               QFileDialog)

from ..widgets import Card, PageHeader, Toggle, toast
from ..sidebar import SubSidebar
from ..transitions import switch_page
from ...config import (APP_NAME, APP_VERSION, GITHUB_REPO, DEFAULT_SAVE_DIR,
                       LANZOU_LATEST_URL, LANZOU_HISTORY_URL, LANZOU_PASSWORD)
from ...core.updater import check_update
from ...core.saves import SaveManager
from ..theme import ACCENTS


class _Signals(QObject):
    done = Signal(object)


class _Worker(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self):
        try:
            result = self.fn()
        except Exception:
            result = None
        try:
            self.signals.done.emit(result)
        except RuntimeError:
            pass


class SettingsPage(QWidget):
    def __init__(self, theme, saves):
        super().__init__()
        self.theme = theme
        self.saves = saves

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(14)
        outer.addWidget(PageHeader(theme, "设置", "个性化界面外观与通用选项"))

        content = QHBoxLayout()
        content.setSpacing(14)
        self.sub = SubSidebar(theme, ["个性化", "通用", "关于"])
        self.stack = QStackedWidget()
        self.stack.addWidget(PersonalizePane(theme))
        self.general = GeneralPane(theme, saves)
        self.stack.addWidget(self.general)
        self.stack.addWidget(AboutPane(theme))
        content.addWidget(self.sub)
        content.addWidget(self.stack, 1)
        outer.addLayout(content, 1)
        self.sub.currentChanged.connect(lambda i: switch_page(self.stack, i, theme.animations))
        saves.changed.connect(self.general.sync_path)


class PersonalizePane(QWidget):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        card = Card(theme, "界面")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(14)

        grid.addWidget(QLabel("主题模式"), 0, 0)
        mode_row = QHBoxLayout()
        self.dark_btn = QPushButton("深色")
        self.light_btn = QPushButton("浅色")
        for b in (self.dark_btn, self.light_btn):
            b.setObjectName("Seg")
            b.setCheckable(True)
        self.dark_btn.clicked.connect(lambda: self._set_mode("dark"))
        self.light_btn.clicked.connect(lambda: self._set_mode("light"))
        mode_row.addWidget(self.dark_btn)
        mode_row.addWidget(self.light_btn)
        mode_row.addStretch(1)
        grid.addLayout(mode_row, 0, 1)

        grid.addWidget(QLabel("强调色"), 1, 0)
        colors = QHBoxLayout()
        self.color_buttons = []
        for hex_color in ACCENTS:
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(hex_color)
            b.clicked.connect(lambda _, c=hex_color: self._accent(c))
            colors.addWidget(b)
            self.color_buttons.append((b, hex_color))
        colors.addStretch(1)
        grid.addLayout(colors, 1, 1)

        grid.addWidget(QLabel("背景动画"), 2, 0)
        self.bg_toggle = Toggle(theme.bg_anim, theme)
        self.bg_toggle.changed.connect(self._bg_anim)
        grid.addWidget(self.bg_toggle, 2, 1)

        grid.addWidget(QLabel("界面动画"), 3, 0)
        self.anim_toggle = Toggle(theme.animations, theme)
        self.anim_toggle.changed.connect(self._animations)
        grid.addWidget(self.anim_toggle, 3, 1)

        grid.addWidget(QLabel("面板透明度"), 4, 0)
        alpha_row = QHBoxLayout()
        self.alpha = QSlider(Qt.Horizontal)
        self.alpha.setRange(20, 140)
        self.alpha.setValue(theme.alpha)
        self.alpha.setCursor(Qt.PointingHandCursor)
        self.alpha.valueChanged.connect(self._alpha)
        self.alpha_value = QLabel(str(theme.alpha))
        self.alpha_value.setObjectName("Muted")
        self.alpha_value.setFixedWidth(36)
        self.alpha_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        alpha_row.addWidget(self.alpha, 1)
        alpha_row.addWidget(self.alpha_value)
        grid.addLayout(alpha_row, 4, 1)

        grid.addWidget(QLabel("圆角大小"), 5, 0)
        radius_row = QHBoxLayout()
        self.radius = QSlider(Qt.Horizontal)
        self.radius.setRange(10, 30)
        self.radius.setValue(theme.radius)
        self.radius.setCursor(Qt.PointingHandCursor)
        self.radius.valueChanged.connect(self._radius)
        self.radius_value = QLabel(str(theme.radius))
        self.radius_value.setObjectName("Muted")
        self.radius_value.setFixedWidth(36)
        self.radius_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        radius_row.addWidget(self.radius, 1)
        radius_row.addWidget(self.radius_value)
        grid.addLayout(radius_row, 5, 1)

        self._slider_timer = QTimer(self)
        self._slider_timer.setSingleShot(True)
        self._slider_timer.setInterval(100)
        self._slider_timer.timeout.connect(self._commit_sliders)

        self.reset_btn = QPushButton("恢复默认外观")
        self.reset_btn.clicked.connect(self._reset)
        card.body().addLayout(grid)
        foot = QHBoxLayout()
        foot.addStretch(1)
        foot.addWidget(self.reset_btn)
        card.body().addLayout(foot)
        outer.addWidget(card)
        outer.addStretch(1)
        self._sync()
        theme.changed.connect(self._sync)

    def _sync(self):
        self.dark_btn.setChecked(self.theme.mode == "dark")
        self.light_btn.setChecked(self.theme.mode == "light")
        self.bg_toggle.setChecked(self.theme.bg_anim)
        self.anim_toggle.setChecked(self.theme.animations)
        for b, hex_color in self.color_buttons:
            checked = self.theme.accent.name().lower() == hex_color.lower()
            b.setStyleSheet(f"background: {hex_color}; border-radius: 13px;"
                            f"border: 2px solid {'#ffffff' if checked else 'transparent'};")
        for slider, value in ((self.alpha, self.theme.alpha), (self.radius, self.theme.radius)):
            slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(False)
        self.alpha_value.setText(str(self.theme.alpha))
        self.radius_value.setText(str(self.theme.radius))

    def _emit(self):
        self.theme.save()
        self.theme.changed.emit()

    def _set_mode(self, mode):
        self.theme.mode = mode
        self._emit()

    def _accent(self, hex_color):
        self.theme.accent = QColor(hex_color)
        self._emit()

    def _bg_anim(self, value):
        self.theme.bg_anim = value
        self._emit()

    def _animations(self, value):
        self.theme.animations = value
        self._emit()

    def _alpha(self, value=None):
        value = self.alpha.value() if value is None else int(value)
        self.theme.alpha = value
        self.alpha_value.setText(str(value))
        self._slider_timer.start()

    def _radius(self, value=None):
        value = self.radius.value() if value is None else int(value)
        self.theme.radius = value
        self.radius_value.setText(str(value))
        self._slider_timer.start()

    def _commit_sliders(self):
        self.theme.save()
        self.theme.changed.emit()

    def _reset(self):
        self._slider_timer.stop()
        self.theme.mode = "dark"
        self.theme.accent = QColor(ACCENTS[0])
        self.theme.bg_anim = True
        self.theme.animations = True
        self.theme.alpha = 62
        self.theme.radius = 22
        self._emit()


class GeneralPane(QWidget):
    def __init__(self, theme, saves):
        super().__init__()
        self.theme = theme
        self.saves = saves
        self._pool = QThreadPool.globalInstance()
        self._workers = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        card = Card(theme, "存档目录")
        row = QHBoxLayout()
        self.path = QLineEdit(str(saves.folder))
        browse = QPushButton("浏览")
        browse.clicked.connect(self._browse)
        apply_btn = QPushButton("应用")
        apply_btn.clicked.connect(self._apply)
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        row.addWidget(apply_btn)
        card.body().addLayout(row)
        hint = QLabel("默认：" + DEFAULT_SAVE_DIR)
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        card.body().addWidget(hint)
        outer.addWidget(card)

        update_card = Card(theme, "更新")
        urow = QHBoxLayout()
        self.check_start = Toggle(theme.check_on_start, theme)
        self.check_start.changed.connect(self._on_toggle)
        urow.addWidget(QLabel("启动时检查更新"))
        urow.addWidget(self.check_start)
        urow.addSpacing(18)
        check_btn = QPushButton("检查更新")
        check_btn.clicked.connect(self._check)
        urow.addWidget(check_btn)
        urow.addStretch(1)
        update_card.body().addLayout(urow)
        self.status = QLabel("更新源：未配置 GitHub 仓库" if not GITHUB_REPO
                             else f"更新源：{GITHUB_REPO}")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        update_card.body().addWidget(self.status)
        outer.addWidget(update_card)

        download_card = Card(theme, "蓝奏云下载")
        downloads = (("最新版本", f"v{APP_VERSION}", LANZOU_LATEST_URL),
                     ("历史版本", "", LANZOU_HISTORY_URL))
        for title, version, url in downloads:
            drow = QHBoxLayout()
            drow.setSpacing(12)
            info = QVBoxLayout()
            info.setSpacing(2)
            name = QLabel(f"{title} {version}".strip())
            name.setObjectName("RowTitle")
            link = QLabel(url)
            link.setObjectName("RowDesc")
            link.setTextInteractionFlags(Qt.TextSelectableByMouse)
            link.setToolTip(url)
            info.addWidget(name)
            info.addWidget(link)
            drow.addLayout(info, 1)
            password = QLabel(f"密码：{LANZOU_PASSWORD}")
            password.setObjectName("Muted")
            password.setTextInteractionFlags(Qt.TextSelectableByMouse)
            drow.addWidget(password)
            open_btn = QPushButton("打开下载页")
            open_btn.setAccessibleName(f"打开{title}下载页")
            open_btn.setToolTip(f"在浏览器中打开{title}下载链接")
            open_btn.clicked.connect(lambda _=False, link=url: self._open_download(link))
            drow.addWidget(open_btn)
            download_card.body().addLayout(drow)
        note = QLabel("链接和密码均可在浏览器中使用；历史版本按需下载。")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        download_card.body().addWidget(note)
        outer.addWidget(download_card)
        outer.addStretch(1)

    def _open_download(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            toast(self, "无法打开浏览器，请手动复制下载链接")

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "选择存档目录", self.path.text())
        if d:
            self.path.setText(d)

    def _apply(self):
        value = self.path.text().strip() or DEFAULT_SAVE_DIR
        if not Path(value).is_dir():
            toast(self, "目录不存在，请重新选择")
            return
        self.theme.save_dir = value
        self.theme.save()
        self.saves.set_folder(value)
        self.path.setText(str(self.saves.folder))
        toast(self, "存档目录已更新")

    def sync_path(self):
        self.path.setText(str(self.saves.folder))

    def _on_toggle(self, value):
        self.theme.check_on_start = value
        self.theme.save()

    def _check(self):
        self.status.setText("正在检查…")
        worker = _Worker(check_update)
        worker.signals.done.connect(self._on_result)
        self._workers.append(worker)
        self._pool.start(worker)

    def _on_result(self, info):
        if not isinstance(info, dict):
            return
        status = info.get("status")
        if status == "unconfigured":
            self.status.setText("尚未配置更新源，等待 GitHub 仓库地址")
        elif status == "no_release":
            self.status.setText("仓库已连接，但还没有发布 Release")
        elif status == "ok":
            if info.get("newer"):
                self.status.setText(f"发现新版本 v{info.get('latest')}（当前 v{APP_VERSION}）")
            else:
                self.status.setText(f"已是最新版本 v{APP_VERSION}")
        else:
            self.status.setText(f"检查失败：{info.get('error', '未知错误')}")


class AboutPane(QWidget):
    def __init__(self, theme):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        card = Card(theme, "关于")
        name = QLabel(APP_NAME)
        name.setStyleSheet("font-size: 26px; font-weight: 800; letter-spacing: 2px;")
        ver = QLabel(f"版本 v{APP_VERSION} · 代号 Liquid")
        ver.setObjectName("Muted")
        desc = QLabel(
            "面向 Scam Center Simulator 的本地修改器。\n"
            "存档修改会自动备份；内存修改为 Beta 功能，请谨慎使用。\n"
            "本工具仅用于单机游戏，请勿用于任何联机或作弊场景。"
        )
        desc.setWordWrap(True)
        desc.setObjectName("Muted")
        card.body().addWidget(name)
        card.body().addWidget(ver)
        card.body().addWidget(desc)
        outer.addWidget(card)

        repo_card = Card(theme, "更新源")
        repo = QLabel(GITHUB_REPO if GITHUB_REPO else "待填入 GitHub 仓库（owner/repo）")
        repo.setWordWrap(True)
        repo_card.body().addWidget(repo)
        if GITHUB_REPO:
            open_btn = QPushButton("打开 GitHub 仓库")
            open_btn.clicked.connect(lambda: QDesktopServices.openUrl(
                QUrl(f"https://github.com/{GITHUB_REPO}")))
            repo_card.body().addWidget(open_btn)
        outer.addWidget(repo_card)
        outer.addStretch(1)
