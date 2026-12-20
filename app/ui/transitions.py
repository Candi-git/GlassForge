from PySide6.QtCore import (QPropertyAnimation, QEasingCurve, QPoint,
                            QParallelAnimationGroup)
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel


def switch_page(stack, index, animate=True, duration=200):
    """页面切换：旧页快照覆盖在新页上方，淡出并轻微左移。

    只对一张 QLabel 做合成，避免对整个 QStackedWidget 使用
    QGraphicsOpacityEffect 导致的整页离屏渲染（掉帧的根源）。
    """
    if stack.currentIndex() == index:
        return
    if not animate:
        stack.setCurrentIndex(index)
        return

    snapshot = stack.currentWidget().grab()
    stack.setCurrentIndex(index)

    overlay = QLabel(stack)
    overlay.setPixmap(snapshot)
    overlay.setGeometry(0, 0, stack.width(), stack.height())
    overlay.show()
    overlay.raise_()

    effect = QGraphicsOpacityEffect(overlay)
    overlay.setGraphicsEffect(effect)

    fade = QPropertyAnimation(effect, b"opacity", overlay)
    fade.setDuration(duration)
    fade.setStartValue(1.0)
    fade.setEndValue(0.0)
    fade.setEasingCurve(QEasingCurve.OutCubic)

    slide = QPropertyAnimation(overlay, b"pos", overlay)
    slide.setDuration(duration)
    slide.setStartValue(QPoint(0, 0))
    slide.setEndValue(QPoint(-22, 0))
    slide.setEasingCurve(QEasingCurve.OutCubic)

    group = QParallelAnimationGroup(overlay)
    group.addAnimation(fade)
    group.addAnimation(slide)
    group.finished.connect(overlay.deleteLater)
    group.start()
