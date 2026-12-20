import math

from PySide6.QtCore import Qt, Signal, Property, QRectF, QPoint, QPointF, QTimer, QPropertyAnimation

from PySide6.QtGui import QPainter, QColor, QPen, QPainterPath
from PySide6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame,
                               QGraphicsOpacityEffect, QAbstractItemView, QSizePolicy)

from .glass import GlassPanel



class Card(GlassPanel):
    def __init__(self, theme, title=None, parent=None):
        super().__init__(theme, parent=parent)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(20, 16, 20, 18)
        self.outer.setSpacing(12)
        self._title_label = None
        if title:
            self._add_title(title)

    def _add_title(self, title):
        self._title_label = QLabel(title)
        self._title_label.setObjectName("CardTitle")
        self.outer.insertWidget(0, self._title_label)

    def set_title(self, title):
        if self._title_label is None:
            self._add_title(title)
        else:
            self._title_label.setText(title)

    def body(self):
        return self.outer


class Badge(QLabel):
    def __init__(self, text, theme=None, parent=None):
        super().__init__(text, parent)
        self.theme = theme
        if theme is not None:
            theme.changed.connect(self._restyle)
        self._restyle()

    def _restyle(self):
        c = QColor(self.theme.accent if self.theme else "#6EA8FF")
        self.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},0.2); color: {c.name()};"
            "border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 600;")


class PageHeader(QWidget):
    """页面标题：左侧强调色竖线 + 标题 + 说明。"""

    def __init__(self, theme, title, subtitle="", badge=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(10)
        box = QVBoxLayout()
        box.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("PageTitle")
        box.addWidget(self.title_label)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("PageSubtitle")
            sub.setWordWrap(True)
            box.addWidget(sub)
        row.addLayout(box, 1)
        if badge:
            row.addWidget(Badge(badge, theme), 0, Qt.AlignTop)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class ElidedLabel(QLabel):
    """标签内容过长时中间省略，完整内容放进 tooltip。"""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text):
        self._full = str(text or "")
        self.setToolTip(self._full)
        self._elide()

    def fullText(self):
        return self._full

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def _elide(self):
        if not self._full:
            super().setText("")
            return
        width = max(1, self.width() - 2)
        super().setText(self.fontMetrics().elidedText(self._full, Qt.ElideMiddle, width))


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Divider")
        self.setFixedHeight(1)


def polish_table(table, row_height=34):
    """统一表格观感：行高、无网格、行选择、平滑滚动、交替行。"""
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setSortingEnabled(False)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setAlternatingRowColors(True)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    return table


class Toggle(QWidget):
    changed = Signal(bool)

    def __init__(self, checked=False, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(44, 24)
        self._checked = checked
        self._pos = 1.0 if checked else 0.0
        # 属性名不能用 pos：会与 QWidget.pos 冲突，动画会去移动控件本身
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self.setCursor(Qt.PointingHandCursor)

    def _get_pos(self):
        return self._pos

    def _set_pos(self, value):
        self._pos = float(value)
        self.update()

    knob = Property(float, _get_pos, _set_pos)

    def isChecked(self):
        return self._checked

    def setChecked(self, value):
        value = bool(value)
        if self._checked == value:
            return
        self._checked = value
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if value else 0.0)
        if self.theme is None or self.theme.animations:
            self._anim.start()
        else:
            self._anim.setStartValue(1.0 if value else 0.0)
            self._pos = 1.0 if value else 0.0
            self.update()

    def mousePressEvent(self, event):
        # 与 Sidebar.NavItem 一样独占左键按下，避免非最大化窗口把点击误当成拖动。
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or not self.rect().contains(event.position().toPoint()):
            return
        self.setChecked(not self._checked)
        self.changed.emit(self._checked)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, self.width() - 1, self.height() - 1)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        dark = self.theme is None or getattr(self.theme, "mode", "dark") == "dark"
        if not self.isEnabled():
            p.setOpacity(0.42)
        if self._checked:
            p.fillPath(path, self.theme.accent if self.theme else QColor("#6EA8FF"))
        else:
            p.fillPath(path, QColor(255, 255, 255, 40) if dark else QColor(20, 30, 50, 48))
        x = 2 + self._pos * (self.width() - 22)
        p.setBrush(QColor("#ffffff"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPoint(int(x) + 9, self.height() // 2), 9, 9)


def toast(parent, text, ms=2400):
    theme = getattr(parent, "theme", None)
    dark = theme is None or getattr(theme, "mode", "dark") == "dark"
    w = QLabel(text, parent)
    bg = "rgba(18,24,36,0.94)" if dark else "rgba(255,255,255,0.97)"
    fg = "#eef2f8" if dark else "#17202f"
    bd = "rgba(255,255,255,0.12)" if dark else "rgba(20,30,50,0.10)"
    w.setStyleSheet(f"background: {bg}; color: {fg}; border: 1px solid {bd}; border-radius: 12px;"
                    "padding: 10px 18px; font-size: 13px;")
    w.setWordWrap(True)
    w.setMaximumWidth(560)
    w.adjustSize()
    eff = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(eff)
    w.show()
    w.move(max(10, parent.width() // 2 - w.width() // 2),
           max(10, parent.height() - w.height() - 28))
    a = QPropertyAnimation(eff, b"opacity", w)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setDuration(180)
    a.start()
    QTimer.singleShot(ms, lambda: _fade_out(w, eff))


def _fade_out(w, eff):
    a = QPropertyAnimation(eff, b"opacity", w)
    a.setStartValue(1.0)
    a.setEndValue(0.0)
    a.setDuration(200)
    a.finished.connect(w.deleteLater)
    a.start()


def draw_icon(p, kind, rect, color):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(color, 1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()

    if kind == "home":
        path = QPainterPath(QPointF(x + w * 0.12, y + h * 0.48))
        path.lineTo(x + w * 0.5, y + h * 0.16)
        path.lineTo(x + w * 0.88, y + h * 0.48)
        p.drawPath(path)
        p.drawLine(QPointF(x + w * 0.24, y + h * 0.44), QPointF(x + w * 0.24, y + h * 0.84))
        p.drawLine(QPointF(x + w * 0.76, y + h * 0.44), QPointF(x + w * 0.76, y + h * 0.84))
        p.drawLine(QPointF(x + w * 0.24, y + h * 0.84), QPointF(x + w * 0.76, y + h * 0.84))
    elif kind == "edit":
        p.drawLine(QPointF(x + w * 0.22, y + h * 0.78), QPointF(x + w * 0.74, y + h * 0.26))
        p.drawLine(QPointF(x + w * 0.74, y + h * 0.26), QPointF(x + w * 0.84, y + h * 0.36))
        p.drawLine(QPointF(x + w * 0.84, y + h * 0.36), QPointF(x + w * 0.32, y + h * 0.88))
        p.drawLine(QPointF(x + w * 0.22, y + h * 0.78), QPointF(x + w * 0.32, y + h * 0.88))
    elif kind == "chip":
        p.drawRoundedRect(QRectF(x + w * 0.22, y + h * 0.26, w * 0.56, h * 0.48), 4, 4)
        for i in range(3):
            yy = y + h * (0.34 + i * 0.16)
            p.drawLine(QPointF(x + w * 0.10, yy), QPointF(x + w * 0.22, yy))
            p.drawLine(QPointF(x + w * 0.78, yy), QPointF(x + w * 0.90, yy))
    elif kind == "folder":
        path = QPainterPath(QPointF(x + w * 0.12, y + h * 0.30))
        path.lineTo(x + w * 0.38, y + h * 0.30)
        path.lineTo(x + w * 0.46, y + h * 0.40)
        path.lineTo(x + w * 0.88, y + h * 0.40)
        path.lineTo(x + w * 0.88, y + h * 0.80)
        path.lineTo(x + w * 0.12, y + h * 0.80)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "grid":
        for i in (0, 1):
            for j in (0, 1):
                p.drawRoundedRect(QRectF(x + w * (0.16 + i * 0.44), y + h * (0.16 + j * 0.44),
                                         w * 0.24, h * 0.24), 3, 3)
    elif kind == "gear":
        p.drawEllipse(QRectF(x + w * 0.36, y + h * 0.36, w * 0.28, h * 0.28))
        cx, cy = x + w / 2, y + h / 2
        for i in range(8):
            ang = math.pi * 2 * i / 8
            p.drawLine(QPointF(cx + math.cos(ang) * w * 0.28, cy + math.sin(ang) * h * 0.28),
                       QPointF(cx + math.cos(ang) * w * 0.40, cy + math.sin(ang) * h * 0.40))
    elif kind == "spark":
        p.drawLine(QPointF(x + w * 0.5, y + h * 0.12), QPointF(x + w * 0.5, y + h * 0.88))
        p.drawLine(QPointF(x + w * 0.12, y + h * 0.5), QPointF(x + w * 0.88, y + h * 0.5))
    p.restore()
