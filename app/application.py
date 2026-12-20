import sys

from PySide6.QtCore import (Qt, QEvent, QTimer, QRect, QPropertyAnimation,
                            QEasingCurve, QPoint)
from PySide6.QtGui import QGuiApplication, QPainter, QCursor
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                               QStackedWidget)

from .config import APP_NAME
from .core.stats import Stats
from .core.saves import SaveManager
from .ui.theme import Theme
from .ui.glass import LiquidBackground
from .ui.titlebar import TitleBar
from .ui.sidebar import Sidebar
from .ui.transitions import switch_page
from .ui.pages.home import HomePage
from .ui.pages.basic import BasicPage
from .ui.pages.advanced import AdvancedPage
from .ui.pages.recognize import RecognizePage
from .ui.pages.mission import MissionPage
from .ui.pages.memory import MemoryPage
from .ui.pages.library import LibraryPage
from .ui.pages.toolbox import ToolboxPage
from .ui.pages.settings import SettingsPage


class _ZoomOverlay(QWidget):
    """最大化动画用的快照浮层：只缩放一张位图，不触发整窗重排。"""

    def __init__(self, pixmap):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self._pix = pixmap

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(self.rect(), self._pix)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.theme = Theme()
        self.stats = Stats()
        self.saves = SaveManager(self.theme.save_dir or None)

        self._zoomed = False
        self._normal_geometry = None
        self._max_anim = None

        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(1180, 760)
        self.setMinimumSize(980, 700)

        self.bg = LiquidBackground(self.theme, self)

        self.root = QWidget(self)
        self.root.setObjectName("Root")
        v = QVBoxLayout(self.root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.titlebar = TitleBar(self.theme, self.root)
        v.addWidget(self.titlebar)

        body = QWidget(self.root)
        h = QHBoxLayout(body)
        h.setContentsMargins(12, 0, 12, 12)
        h.setSpacing(12)
        self.sidebar = Sidebar(self.theme, body)
        self.stack = QStackedWidget(body)
        h.addWidget(self.sidebar)
        h.addWidget(self.stack, 1)
        v.addWidget(body, 1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.root)
        self.bg.lower()

        # 顺序必须与侧边栏一致
        self.home = HomePage(self.theme, self.stats)
        self.basic = BasicPage(self.theme, self.saves, self.stats)
        self.advanced = AdvancedPage(self.theme, self.saves, self.stats)
        self.recognize = RecognizePage(self.theme, self.saves, self.stats)
        self.mission = MissionPage(self.theme, self.saves, self.stats)
        self.memory = MemoryPage(self.theme)
        self.library = LibraryPage(self.theme, self.saves)
        self.toolbox = ToolboxPage(self.theme, self.saves)
        self.settings = SettingsPage(self.theme, self.saves)
        for page in (self.home, self.basic, self.advanced, self.recognize,
                     self.mission, self.memory, self.library, self.toolbox, self.settings):
            self.stack.addWidget(page)

        self._move_timer = QTimer(self)
        self._move_timer.setSingleShot(True)
        self._move_timer.setInterval(160)
        self._move_timer.timeout.connect(self.bg.unfreeze)

        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(200)
        self._resize_timer.timeout.connect(lambda: self.bg.set_simple(False))

        self.sidebar.currentChanged.connect(self._on_nav)
        for page in (self.basic, self.advanced, self.recognize, self.mission):
            page.statsChanged.connect(self.home.refresh_stats)
        self.theme.changed.connect(self.apply_theme)
        self.apply_theme()

    def apply_theme(self):
        self.setStyleSheet(self.theme.qss())
        self.update()

    def _on_nav(self, index):
        switch_page(self.stack, index, self.theme.animations)
        page = self.stack.widget(index)
        enter = getattr(page, "enter", None)
        if callable(enter):
            enter()

    # ---------------- 窗口状态 ----------------
    def is_zoomed(self):
        return self._zoomed

    def is_animating(self):
        a = self._max_anim
        if a is None:
            return False
        try:
            return a.state() == QPropertyAnimation.Running
        except RuntimeError:
            # 动画随快照浮层销毁后，Python 引用可能短暂滞后。
            self._max_anim = None
            return False

    def begin_drag(self):
        self.bg.freeze()

    def end_drag(self):
        self.bg.unfreeze()

    def toggle_max(self):
        if self.is_animating():
            return
        screen = self.screen() or QGuiApplication.primaryScreen()
        zoomed = not self._zoomed
        if zoomed:
            self._normal_geometry = self.geometry()
            target = screen.availableGeometry()
        else:
            target = self._normal_geometry or QRect(120, 120, 1180, 760)

        start = self.geometry()
        shot = self.grab()
        self._zoomed = zoomed

        if zoomed:
            # 最大化：真实窗口先不动，快照从旧尺寸放大到全屏
            ov = _ZoomOverlay(shot)
            ov.setGeometry(start)
            ov.show()
            ov.raise_()
            anim = QPropertyAnimation(ov, b"geometry", ov)
            anim.setDuration(220)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.setStartValue(start)
            anim.setEndValue(target)
            anim.finished.connect(lambda: self._finish_zoom(ov, anim, target))
            anim.start()
        else:
            # 还原：真实窗口先回到小尺寸，快照从全屏缩回去
            self.setGeometry(target)
            ov = _ZoomOverlay(shot)
            ov.setGeometry(start)
            ov.show()
            ov.raise_()
            anim = QPropertyAnimation(ov, b"geometry", ov)
            anim.setDuration(220)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.setStartValue(start)
            anim.setEndValue(target)
            anim.finished.connect(lambda: self._finish_zoom(ov, anim))
            anim.start()
        self._max_anim = anim

    def _finish_zoom(self, overlay, anim, target=None):
        """动画结束后清理引用，确保最大化按钮、双击与拖拽始终可再次响应。"""
        if target is not None:
            self.setGeometry(target)
        if self._max_anim is anim:
            self._max_anim = None
        overlay.deleteLater()
        self._on_zoom_done()

    def _on_zoom_done(self):
        self.bg.on_resized()
        self.bg.update()

    def restore_for_drag(self, ratio, cursor_pos=None):
        """拖动最大化窗口时还原，并保持鼠标在标题栏的相对位置。"""
        if not self._zoomed or self.is_animating():
            return
        self._zoomed = False
        target = self._normal_geometry or QRect(120, 120, 1180, 760)
        cursor = cursor_pos if cursor_pos is not None else QCursor.pos()
        x = cursor.x() - int(target.width() * max(0.05, min(0.95, ratio)))
        y = cursor.y() - 24
        self.setGeometry(QRect(x, y, target.width(), target.height()))
        self.bg.on_resized()

    # ---------------- 事件 ----------------
    def moveEvent(self, event):
        super().moveEvent(event)
        if self.is_animating():
            return
        self.bg.freeze()
        self._move_timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.bg.setGeometry(0, 0, self.width(), self.height())
        self.bg.on_resized()
        self.bg.set_simple(True)
        self._resize_timer.start()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange:
            self.bg.update()
        super().changeEvent(event)

    def closeEvent(self, event):
        try:
            self.memory.shutdown()
        except Exception:
            pass
        super().closeEvent(event)

    def _edges(self, pos):
        margin = 8
        edges = Qt.Edge(0)
        if pos.x() <= margin:
            edges |= Qt.Edge.LeftEdge
        if pos.x() >= self.width() - margin:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= margin:
            edges |= Qt.Edge.TopEdge
        if pos.y() >= self.height() - margin:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self._zoomed:
            return
        edges = self._edges(event.position().toPoint())
        if edges and self.windowHandle():
            self.windowHandle().startSystemResize(edges)
        # 不要在这里对任意左键使用 startSystemMove：侧栏、开关等子控件
        # 按下时可能把事件冒泡到窗口，系统拖动循环会吞掉随后的松手事件，
        # 导致普通窗口下这些控件像“点不动”一样（最大化时反而正常）。
        # 窗口移动只由自绘标题栏负责，边缘仍保留系统缩放。


def run():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    window.show()
    return app.exec()
