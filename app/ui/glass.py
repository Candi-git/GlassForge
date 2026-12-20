import math
import random

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (QPainter, QColor, QLinearGradient, QRadialGradient,
                           QPainterPath, QPen, QBrush, QImage, QPixmap, QCursor)
from PySide6.QtWidgets import QWidget

_NOISE_TILE = None
_STARS = None


def _stars():
    """随机生成一次星点：归一化坐标、景深、大小、闪烁相位/速度、漂移速度。"""
    global _STARS
    if _STARS is None:
        rng = random.Random(2024)
        _STARS = [
            (rng.random(), rng.random(), rng.uniform(0.25, 1.0),
             rng.uniform(0.25, 0.75), rng.uniform(0, 6.28),
             rng.uniform(0.6, 2.2), rng.uniform(0.004, 0.014))
            for _ in range(520)
        ]
    return _STARS


def _noise_tile():
    """预生成一张极低透明度的噪点贴图，模拟磨砂玻璃颗粒（只生成一次）。"""
    global _NOISE_TILE
    if _NOISE_TILE is None:
        img = QImage(96, 96, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        rng = random.Random(11)
        p = QPainter(img)
        for _ in range(1500):
            p.setPen(QColor(255, 255, 255, rng.randint(5, 16)))
            p.drawPoint(rng.randint(0, 95), rng.randint(0, 95))
        p.end()
        _NOISE_TILE = img
    return _NOISE_TILE


class LiquidBackground(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._advance)

        self._base_cache = None
        self._overlay_cache = None
        self._blob_img = None
        self._frozen = False
        self._freeze_pix = None
        self._simple = False
        self._mouse = None

        theme.changed.connect(self._on_theme)
        self._on_theme()

    # ---------------- 对外接口 ----------------
    def on_resized(self):
        self._base_cache = None
        self._overlay_cache = None
        self._blob_img = None

    def freeze(self):
        """拖动窗口时调用：定格为一张位图，移动过程只做一次 blit。"""
        if self._frozen:
            return
        self._frozen = True
        self._timer.stop()
        self._freeze_pix = self.grab()

    def unfreeze(self):
        if not self._frozen:
            return
        self._frozen = False
        self._freeze_pix = None
        if self.theme.bg_anim:
            self._timer.start()
        self.update()

    def set_simple(self, on):
        """缩放/最大化动画期间只画底色和光斑，跳过缓存重建。"""
        if self._simple != on:
            self._simple = on
            self.update()

    # ---------------- 内部 ----------------
    def _on_theme(self):
        self.on_resized()
        if self.theme.bg_anim:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _advance(self):
        if not self.isVisible():
            return
        win = self.window()
        if win is not None and win.isMinimized():
            return
        self._t += 0.014
        pos = self.mapFromGlobal(QCursor.pos())
        self._mouse = (float(pos.x()), float(pos.y())) if self.rect().contains(pos) else None
        self.update()

    def _zoomed(self):
        fn = getattr(self.window(), "is_zoomed", None)
        return bool(fn()) if callable(fn) else False

    def _radius(self):
        return 0 if self._zoomed() else self.theme.radius + 6

    def _build_caches(self, radius):
        w, h = max(1, self.width()), max(1, self.height())
        c = self.theme.colors()
        dark = self.theme.mode == "dark"

        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), radius, radius)

        base = QPixmap(w, h)
        base.fill(Qt.transparent)
        bp = QPainter(base)
        bp.setRenderHint(QPainter.Antialiasing)
        bp.setClipPath(path)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, c["bg2"])
        g.setColorAt(1, c["bg"])
        bp.fillRect(QRectF(0, 0, w, h), g)
        bp.end()

        overlay = QPixmap(w, h)
        overlay.fill(Qt.transparent)
        op = QPainter(overlay)
        op.setRenderHint(QPainter.Antialiasing)
        op.setClipPath(path)

        vg = QRadialGradient(QPointF(w * 0.5, h * 0.42), max(w, h) * 0.75)
        vg.setColorAt(0.55, QColor(0, 0, 0, 0))
        vg.setColorAt(1.0, QColor(0, 0, 0, 70 if dark else 18))
        op.fillRect(QRectF(0, 0, w, h), vg)

        top = QLinearGradient(0, 0, 0, h * 0.5)
        top.setColorAt(0, QColor(255, 255, 255, 24 if dark else 80))
        top.setColorAt(1, QColor(255, 255, 255, 0))
        op.fillRect(QRectF(0, 0, w, h), top)

        op.setOpacity(0.5)
        op.fillPath(path, QBrush(_noise_tile()))
        op.setOpacity(1.0)
        op.setClipping(False)
        op.setPen(QPen(QColor(255, 255, 255, 28 if dark else 130), 1))
        op.drawPath(path)
        op.end()

        self._base_cache = base
        self._overlay_cache = overlay

    def _paint_blobs(self, p):
        """光斑按 1/4 分辨率渲染再平滑放大，视觉无损、开销降为 1/16。"""
        w, h = max(1, self.width()), max(1, self.height())
        qw, qh = max(1, w // 4), max(1, h // 4)
        if (self._blob_img is None or self._blob_img.width() != qw
                or self._blob_img.height() != qh):
            self._blob_img = QImage(qw, qh, QImage.Format_ARGB32_Premultiplied)

        img = self._blob_img
        img.fill(Qt.transparent)
        ip = QPainter(img)
        ip.setRenderHint(QPainter.Antialiasing)
        dark = self.theme.mode == "dark"
        t = self._t
        blobs = [
            (0.18 + 0.09 * math.sin(t * 0.9) + 0.02 * math.sin(t * 2.1),
             0.22 + 0.10 * math.cos(t * 0.7), 0.55, self.theme.accent, 80),
            (0.82 + 0.07 * math.cos(t * 0.6),
             0.30 + 0.09 * math.sin(t * 0.8 + 1.3), 0.48, QColor("#7A5CFF"), 58),
            (0.55 + 0.10 * math.sin(t * 0.5 + 2.0),
             0.85 + 0.05 * math.cos(t * 0.9), 0.60, QColor("#2DD4BF"), 46),
        ]
        for bx, by, br, col, alpha in blobs:
            rr = br * max(qw, qh)
            rg = QRadialGradient(QPointF(bx * qw, by * qh), rr)
            cc = QColor(col)
            cc.setAlpha(alpha if dark else alpha // 2)
            rg.setColorAt(0, cc)
            rg.setColorAt(1, QColor(cc.red(), cc.green(), cc.blue(), 0))
            ip.setBrush(rg)
            ip.setPen(Qt.NoPen)
            ip.drawEllipse(QPointF(bx * qw, by * qh), rr, rr)
        ip.end()

        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, w, h), img)

    def _paint_stars(self, p):
        """流动星空：星点缓慢漂移闪烁，鼠标靠近时被推开并提亮，周围带光晕。"""
        w, h = max(1, self.width()), max(1, self.height())
        dark = self.theme.mode == "dark"
        t = self._t
        p.save()
        p.setRenderHint(QPainter.Antialiasing)

        mouse = self._mouse
        if mouse:
            mx, my = mouse
            cc = QColor(self.theme.accent)
            cc.setAlpha(46 if dark else 58)
            halo = QRadialGradient(QPointF(mx, my), 150)
            halo.setColorAt(0, cc)
            halo.setColorAt(0.55, QColor(cc.red(), cc.green(), cc.blue(), cc.alpha() // 3))
            halo.setColorAt(1, QColor(cc.red(), cc.green(), cc.blue(), 0))
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(mx, my), 150, 150)

        p.setPen(Qt.NoPen)
        for (bx, by, depth, size, phase, twinkle, drift) in _stars():
            # 无论鼠标是否靠近，星点都会持续缓慢流动
            x = (bx + t * drift * depth * 0.6) % 1.0
            y = (by - t * drift * depth * 1.4) % 1.0
            sx, sy = x * w, y * h
            tw = 0.5 + 0.5 * math.sin(t * twinkle * 2.0 + phase)
            boost = 0.0
            if mouse:
                dx, dy = sx - mouse[0], sy - mouse[1]
                d2 = dx * dx + dy * dy
                radius = 150.0
                if d2 < radius * radius:
                    d = math.sqrt(d2) or 1.0
                    boost = 1.0 - d / radius
                    push = boost * 26 * depth
                    sx += dx / d * push
                    sy += dy / d * push
            r = size * (0.55 + 0.45 * depth)
            if dark:
                a = min(255, int(55 + 175 * tw + 70 * boost))
                col = QColor(220, 235, 255, a)
            else:
                a = min(255, int(40 + 120 * tw + 80 * boost))
                col = QColor(55, 90, 150, a)
            p.setBrush(col)
            p.drawEllipse(QPointF(sx, sy), r, r)
            if boost > 0.2:
                glow = QColor(col)
                glow.setAlpha(int(60 * boost))
                p.setBrush(glow)
                p.drawEllipse(QPointF(sx, sy), r * 2.4, r * 2.4)
        p.restore()

    def paintEvent(self, event):
        if self._frozen and self._freeze_pix is not None:
            p = QPainter(self)
            p.drawPixmap(0, 0, self._freeze_pix)
            return

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect()
        radius = self._radius()
        path = QPainterPath()
        path.addRoundedRect(QRectF(r), radius, radius)
        p.setClipPath(path)

        if self._simple:
            c = self.theme.colors()
            g = QLinearGradient(0, 0, 0, r.height())
            g.setColorAt(0, c["bg2"])
            g.setColorAt(1, c["bg"])
            p.fillRect(QRectF(r), g)
            self._paint_blobs(p)
            self._paint_stars(p)
            p.setClipping(False)
            dark = self.theme.mode == "dark"
            p.setPen(QPen(QColor(255, 255, 255, 28 if dark else 130), 1))
            p.drawPath(path)
            return

        if self._base_cache is None or self._base_cache.size() != self.size():
            self._build_caches(radius)
        p.drawPixmap(0, 0, self._base_cache)
        self._paint_blobs(p)
        self._paint_stars(p)
        p.drawPixmap(0, 0, self._overlay_cache)
        p.setClipping(False)


class GlassPanel(QWidget):
    def __init__(self, theme, radius=None, tint=1.0, parent=None, hover=True):
        super().__init__(parent)
        self.theme = theme
        self._radius_override = radius
        self.tint = tint
        self._hover = False
        self._hover_enabled = hover
        theme.changed.connect(self.update)

    def enterEvent(self, event):
        if self._hover_enabled:
            self._hover = True
            self.update()

    def leaveEvent(self, event):
        if self._hover_enabled:
            self._hover = False
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = self._radius_override if self._radius_override is not None else self.theme.radius
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        dark = self.theme.mode == "dark"

        base = int(self.theme.panel_alpha() * self.tint)
        if self._hover:
            base = min(170, base + 8)

        g = QLinearGradient(0, 0, 0, self.height())
        if dark:
            g.setColorAt(0, QColor(255, 255, 255, base))
            g.setColorAt(1, QColor(255, 255, 255, int(base * 0.55)))
        else:
            g.setColorAt(0, QColor(255, 255, 255, min(238, base + 150)))
            g.setColorAt(1, QColor(255, 255, 255, min(220, base + 120)))
        p.fillPath(path, g)

        p.save()
        p.setClipPath(path)

        sheen = QLinearGradient(0, 0, self.width(), self.height())
        sa = 26 if dark else 70
        sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
        sheen.setColorAt(0.35, QColor(255, 255, 255, sa))
        sheen.setColorAt(0.55, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(self.rect()), sheen)

        hl = QLinearGradient(0, 0, 0, min(self.height(), 56))
        hl.setColorAt(0, QColor(255, 255, 255, 44 if dark else 150))
        hl.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(self.rect()), hl)

        p.setOpacity(0.35)
        p.fillPath(path, QBrush(_noise_tile()))
        p.setOpacity(1.0)
        p.restore()

        border_alpha = (36 if dark else 120) + (14 if self._hover else 0)
        p.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        p.drawPath(path)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 58 if dark else 200))
        p.drawEllipse(QPointF(radius * 0.9, radius * 0.9), 2.2, 2.2)
