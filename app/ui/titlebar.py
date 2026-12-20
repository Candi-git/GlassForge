from PySide6.QtCore import Qt, QPoint, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel

from ..config import APP_NAME, APP_VERSION


class CaptionButton(QWidget):
    def __init__(self, kind, theme, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.theme = theme
        self.setFixedSize(46, 32)
        self._hover = False
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip({"min": "最小化", "max": "最大化 / 还原", "close": "关闭"}.get(kind, ""))

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mousePressEvent(self, event):
        # 标题栏按钮必须独占按下事件，否则父级 TitleBar 会把这次点击当成拖动，
        # 最大化时甚至先还原窗口，松手又被按钮重新最大化。
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            event.ignore()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or not self.rect().contains(event.position().toPoint()):
            return
        event.accept()
        w = self.window()
        if self.kind == "min":
            w.minimize_anim() if hasattr(w, "minimize_anim") else w.showMinimized()
        elif self.kind == "max":
            w.toggle_max() if hasattr(w, "toggle_max") else None
        elif self.kind == "close":
            w.close()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._hover:
            a = 26 if self.theme.mode == "dark" else 18
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, a) if self.theme.mode == "dark"
                       else QColor(20, 30, 50, a))
            p.drawRoundedRect(QRectF(self.rect()), 8, 8)

        dark = self.theme.mode == "dark"
        pen = QPen(QColor(255, 255, 255, 200) if dark else QColor(23, 32, 47, 220), 1.4)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        cx, cy = self.width() / 2, self.height() / 2

        if self.kind == "min":
            p.drawLine(QPoint(int(cx - 5), int(cy + 3)), QPoint(int(cx + 5), int(cy + 3)))
        elif self.kind == "max":
            fn = getattr(self.window(), "is_zoomed", None)
            zoomed = bool(fn()) if callable(fn) else False
            if zoomed:
                p.drawRect(QRectF(cx - 6, cy - 3, 8, 8))
                p.drawRect(QRectF(cx - 3, cy - 6, 8, 8))
            else:
                p.drawRoundedRect(QRectF(cx - 5, cy - 5, 10, 10), 2.5, 2.5)
        else:
            p.drawLine(QPoint(int(cx - 5), int(cy - 5)), QPoint(int(cx + 5), int(cy + 5)))
            p.drawLine(QPoint(int(cx + 5), int(cy - 5)), QPoint(int(cx - 5), int(cy + 5)))


class TitleBar(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedHeight(56)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 0, 10, 0)
        lay.setSpacing(8)

        self.icon = QLabel()
        self.icon.setFixedSize(22, 22)
        self.name = QLabel(APP_NAME)
        self.name.setStyleSheet("font-size: 15px; font-weight: 700; letter-spacing: 1.2px;")
        self.ver = QLabel("v" + APP_VERSION)
        self.ver.setStyleSheet("font-size: 11px; color: rgba(140,150,170,0.85);")
        lay.addWidget(self.icon)
        lay.addWidget(self.name)
        lay.addWidget(self.ver)
        lay.addStretch(1)
        for kind in ("min", "max", "close"):
            lay.addWidget(CaptionButton(kind, theme, self))
        self._drag = None
        self._restored_for_drag = False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(18, 17, 22, 22)
        g = QRadialGradient(rect.center(), 14)
        g.setColorAt(0, self.theme.accent.lighter(135))
        g.setColorAt(1, self.theme.accent.darker(165))
        p.setBrush(g)
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        p.drawEllipse(rect)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 150))
        p.drawEllipse(QPointF(rect.left() + 7, rect.top() + 7), 2.4, 2.4)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self._restored_for_drag = False
        win = self.window()
        if getattr(win, "is_animating", lambda: False)():
            return
        if getattr(win, "is_zoomed", lambda: False)():
            # 拖动最大化窗口时先还原，鼠标保持在标题栏相同相对位置
            if hasattr(win, "restore_for_drag"):
                ratio = (event.globalPosition().x() - win.x()) / max(1, win.width())
                win.restore_for_drag(ratio, event.globalPosition().toPoint())
                self._restored_for_drag = True
        self._drag = event.globalPosition().toPoint() - win.frameGeometry().topLeft()
        event.accept()
        if hasattr(win, "begin_drag"):
            win.begin_drag()

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            self._restored_for_drag = False
            self.window().move(event.globalPosition().toPoint() - self._drag)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self._drag is not None:
            self._drag = None
            win = self.window()
            event.accept()
            if hasattr(win, "end_drag"):
                win.end_drag()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        event.accept()
        # 最大化窗口的双击，第一次按下已按“拖动还原”恢复窗口；系统随后补发的
        # DoubleClick 不应再最大化回去。
        win = self.window()
        if self._restored_for_drag:
            self._restored_for_drag = False
            normal = getattr(win, "_normal_geometry", None)
            if normal is not None and not win.is_animating():
                win.setGeometry(normal)
                if hasattr(win, "_on_zoom_done"):
                    win._on_zoom_done()
            return
        if hasattr(win, "toggle_max"):
            win.toggle_max()
