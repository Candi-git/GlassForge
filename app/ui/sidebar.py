import math

from PySide6.QtCore import Qt, Signal, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QPainterPath, QFont
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton,
                               QButtonGroup)


def _draw_icon(p, key, x, y, s, color):
    pen = QPen(color, 1.5)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if key == "home":
        p.drawLine(QPointF(x, y + s * 0.48), QPointF(x + s * 0.5, y + s * 0.12))
        p.drawLine(QPointF(x + s * 0.5, y + s * 0.12), QPointF(x + s, y + s * 0.48))
        p.drawRect(QRectF(x + s * 0.22, y + s * 0.44, s * 0.56, s * 0.44))
    elif key == "basic":
        for i, yy in enumerate((0.22, 0.5, 0.78)):
            p.drawLine(QPointF(x, y + s * yy), QPointF(x + s, y + s * yy))
            p.setBrush(color)
            p.drawEllipse(QPointF(x + s * (0.28 + 0.2 * i), y + s * yy), 2.0, 2.0)
            p.setBrush(Qt.NoBrush)
    elif key == "advanced":
        p.drawLine(QPointF(x + s * 0.32, y + s * 0.28), QPointF(x + s * 0.08, y + s * 0.5))
        p.drawLine(QPointF(x + s * 0.08, y + s * 0.5), QPointF(x + s * 0.32, y + s * 0.72))
        p.drawLine(QPointF(x + s * 0.68, y + s * 0.28), QPointF(x + s * 0.92, y + s * 0.5))
        p.drawLine(QPointF(x + s * 0.92, y + s * 0.5), QPointF(x + s * 0.68, y + s * 0.72))
    elif key == "recognize":
        m = s * 0.12
        p.drawLine(QPointF(x + m, y + m), QPointF(x + s * 0.42, y + m))
        p.drawLine(QPointF(x + m, y + m), QPointF(x + m, y + s * 0.42))
        p.drawLine(QPointF(x + s - m, y + m), QPointF(x + s * 0.58, y + m))
        p.drawLine(QPointF(x + s - m, y + m), QPointF(x + s - m, y + s * 0.42))
        p.drawLine(QPointF(x + m, y + s - m), QPointF(x + s * 0.42, y + s - m))
        p.drawLine(QPointF(x + m, y + s - m), QPointF(x + m, y + s * 0.58))
        p.drawLine(QPointF(x + s - m, y + s - m), QPointF(x + s * 0.58, y + s - m))
        p.drawLine(QPointF(x + s - m, y + s - m), QPointF(x + s - m, y + s * 0.58))
        p.setBrush(color)
        p.drawEllipse(QPointF(x + s * 0.5, y + s * 0.5), s * 0.13, s * 0.13)
    elif key == "mission":
        for i, yy in enumerate((0.26, 0.5, 0.74)):
            cy = y + s * yy
            p.drawRoundedRect(QRectF(x + s * 0.08, cy - s * 0.07, s * 0.14, s * 0.14), 1.5, 1.5)
            p.drawLine(QPointF(x + s * 0.34, cy), QPointF(x + s * 0.92, cy))
            if i < 2:
                p.drawLine(QPointF(x + s * 0.11, cy + s * 0.02), QPointF(x + s * 0.17, cy + s * 0.05))
    elif key == "memory":
        p.drawRoundedRect(QRectF(x + s * 0.2, y + s * 0.2, s * 0.6, s * 0.6), 2, 2)
        for i in range(3):
            xx = x + s * (0.35 + 0.15 * i)
            p.drawLine(QPointF(xx, y + s * 0.2), QPointF(xx, y + s * 0.08))
            p.drawLine(QPointF(xx, y + s * 0.8), QPointF(xx, y + s * 0.92))
    elif key == "library":
        path = QPainterPath()
        path.moveTo(x, y + s * 0.25)
        path.lineTo(x + s * 0.4, y + s * 0.25)
        path.lineTo(x + s * 0.5, y + s * 0.35)
        path.lineTo(x + s, y + s * 0.35)
        path.lineTo(x + s, y + s * 0.78)
        path.lineTo(x, y + s * 0.78)
        path.closeSubpath()
        p.drawPath(path)
    elif key == "toolbox":
        p.drawRect(QRectF(x + s * 0.1, y + s * 0.1, s * 0.32, s * 0.32))
        p.drawRect(QRectF(x + s * 0.58, y + s * 0.1, s * 0.32, s * 0.32))
        p.drawRect(QRectF(x + s * 0.1, y + s * 0.58, s * 0.32, s * 0.32))
        p.drawRect(QRectF(x + s * 0.58, y + s * 0.58, s * 0.32, s * 0.32))
    elif key == "settings":
        p.drawEllipse(QRectF(x + s * 0.3, y + s * 0.3, s * 0.4, s * 0.4))
        p.drawEllipse(QRectF(x + s * 0.42, y + s * 0.42, s * 0.16, s * 0.16))
        cx, cy = x + s / 2, y + s / 2
        for i in range(8):
            ang = math.radians(i * 45)
            p.drawLine(QPointF(cx + math.cos(ang) * s * 0.36, cy + math.sin(ang) * s * 0.36),
                       QPointF(cx + math.cos(ang) * s * 0.48, cy + math.sin(ang) * s * 0.48))


class NavItem(QWidget):
    clicked = Signal()

    def __init__(self, icon, label, theme, parent=None):
        super().__init__(parent)
        self.icon_key = icon
        self.label = label
        self.theme = theme
        self._hover = False
        self._active = False
        self.setFixedHeight(44)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def set_active(self, on):
        if self._active != on:
            self._active = on
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mousePressEvent(self, event):
        # 普通（非最大化）窗口下也必须由导航项自己接收按下事件，
        # 否则事件冒泡可能被窗口当作拖动，随后收不到 mouseReleaseEvent。
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = self.theme.mode == "dark"
        r = QRectF(self.rect()).adjusted(0, 3, 0, -3)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)

        if self._active:
            p.fillPath(path, QColor(255, 255, 255, 26 if dark else 150))
        elif self._hover:
            p.fillPath(path, QColor(255, 255, 255, 12 if dark else 80))

        if self._active:
            p.setPen(Qt.NoPen)
            p.setBrush(self.theme.accent)
            p.drawRoundedRect(QRectF(0, r.top() + 8, 3, r.height() - 16), 1.5, 1.5)

        color = QColor(255, 255, 255, 235) if dark else QColor(23, 32, 47, 230)
        if self._active:
            color = self.theme.accent.lighter(125) if dark else self.theme.accent.darker(120)

        _draw_icon(p, self.icon_key, 14, (self.height() - 18) / 2, 18, color)
        p.setPen(color)
        p.setFont(QFont("Microsoft YaHei UI", 10,
                        QFont.DemiBold if self._active else QFont.Normal))
        p.drawText(QRectF(44, 0, self.width() - 44, self.height()), Qt.AlignVCenter, self.label)


class Sidebar(QWidget):
    currentChanged = Signal(int)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._items = []
        self._current = -1
        self.setFixedWidth(216)
        theme.changed.connect(self.update)

        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(10, 12, 10, 12)
        self._lay.setSpacing(4)

        self.add("home", "首页")
        self.add("basic", "基础修改")
        self.add("advanced", "高级修改")
        self.add("recognize", "设施员工")
        self.add("mission", "任务修改")
        self.add("memory", "内存修改")
        self.add("library", "存档库")
        self.add("toolbox", "百宝箱")
        self._lay.addStretch(1)
        self.add("settings", "设置")
        self.set_current(0)

    def add(self, icon, label):
        item = NavItem(icon, label, self.theme, self)
        item.clicked.connect(lambda: self._click(item))
        self._lay.addWidget(item)
        self._items.append(item)

    def _click(self, item):
        idx = self._items.index(item)
        if idx != self._current:
            self.set_current(idx)
            self.currentChanged.emit(idx)

    def set_current(self, idx):
        self._current = idx
        for i, it in enumerate(self._items):
            it.set_active(i == idx)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        dark = self.theme.mode == "dark"
        p.fillPath(path, QColor(255, 255, 255, 16 if dark else 100))
        p.setPen(QPen(QColor(255, 255, 255, 26 if dark else 28), 1))
        p.drawPath(path)


class SubSidebar(QWidget):
    currentChanged = Signal(int)

    def __init__(self, theme, labels, parent=None):
        super().__init__(parent)
        self.setFixedWidth(132)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for i, label in enumerate(labels):
            b = QPushButton(label)
            b.setObjectName("SubNav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self._group.addButton(b, i)
            lay.addWidget(b)
        lay.addStretch(1)
        self._group.idClicked.connect(self.currentChanged.emit)
        buttons = self._group.buttons()
        if buttons:
            buttons[0].setChecked(True)
