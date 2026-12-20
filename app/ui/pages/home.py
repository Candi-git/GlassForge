import calendar
from datetime import date

from PySide6.QtCore import (Qt, QRectF, QRect, QPointF, Signal, QObject,
                            QRunnable, QThreadPool, QUrl)
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy)

from ..widgets import Card, Badge, toast
from ...config import APP_NAME, APP_VERSION, APP_CODENAME
from ...core.weather import fetch_weather
from ...core.updater import check_update


WEATHER_ZH = {
    "Sunny": "晴", "Clear": "晴朗", "Partly cloudy": "局部多云", "Cloudy": "多云",
    "Overcast": "阴", "Mist": "薄雾", "Fog": "雾", "Smoky haze": "烟霾",
    "Patchy rain nearby": "周边有雨", "Light rain": "小雨", "Moderate rain": "中雨",
    "Heavy rain": "大雨", "Light rain shower": "阵雨", "Partly cloudy with rain": "多云有雨",
    "Light drizzle": "毛毛雨", "Patchy light rain": "局部小雨",
    "Moderate or heavy rain shower": "强阵雨", "Thundery outbreaks in nearby": "周边雷暴",
    "Light snow": "小雪", "Moderate snow": "中雪", "Heavy snow": "大雪",
    "Blizzard": "暴风雪", "Freezing fog": "冻雾",
}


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
            # 窗口已关闭、信号对象已被销毁
            pass


class MonthCalendar(QWidget):
    selectionChanged = Signal(object)

    def __init__(self, theme, stats, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.stats = stats
        self.today = date.today()
        self.year = self.today.year
        self.month = self.today.month
        self.selected = self.today
        self.setFixedHeight(238)
        self.setMinimumWidth(340)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _shift(self, delta):
        m = self.month + delta
        y = self.year
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self.month, self.year = m, y
        self.update()

    def _date_at(self, pos):
        first = date(self.year, self.month, 1)
        offset = first.weekday()
        days = calendar.monthrange(self.year, self.month)[1]
        cw = (self.width() - 16) / 7
        ch = (self.height() - 62) / 6
        col = int((pos.x() - 8) // cw)
        row = int((pos.y() - 56) // ch)
        if 0 <= col < 7 and 0 <= row < 6:
            day = row * 7 + col - offset + 1
            if 1 <= day <= days:
                return date(self.year, self.month, day)
        return None

    def mousePressEvent(self, event):
        pos = event.position().toPoint()
        if pos.y() <= 32:
            if self.width() - 64 <= pos.x() < self.width() - 40:
                self._shift(-1)
                return
            if self.width() - 36 <= pos.x() < self.width() - 12:
                self._shift(1)
                return
        d = self._date_at(pos)
        if d:
            self.selected = d
            self.selectionChanged.emit(d)
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = self.theme.mode == "dark"
        text = QColor(255, 255, 255, 235) if dark else QColor(23, 32, 47, 230)
        muted = QColor(255, 255, 255, 128) if dark else QColor(23, 32, 47, 128)

        p.setFont(QFont("Microsoft YaHei UI", 11, QFont.Bold))
        p.setPen(text)
        p.drawText(QRect(8, 0, self.width() - 100, 30), Qt.AlignVCenter,
                   f"{self.year} 年 {self.month} 月")

        p.setFont(QFont("Microsoft YaHei UI", 14))
        p.setPen(muted)
        p.drawText(QRect(self.width() - 66, 0, 26, 30), Qt.AlignCenter, "‹")
        p.drawText(QRect(self.width() - 36, 0, 26, 30), Qt.AlignCenter, "›")

        p.setFont(QFont("Microsoft YaHei UI", 8))
        cw = (self.width() - 16) / 7
        for i, w in enumerate(["一", "二", "三", "四", "五", "六", "日"]):
            p.drawText(QRectF(8 + i * cw, 34, cw, 18), Qt.AlignCenter, w)

        first = date(self.year, self.month, 1)
        offset = first.weekday()
        days = calendar.monthrange(self.year, self.month)[1]
        ch = (self.height() - 62) / 6

        p.setFont(QFont("Microsoft YaHei UI", 9))
        for d in range(1, days + 1):
            idx = offset + d - 1
            row, col = divmod(idx, 7)
            cell = QRectF(8 + col * cw, 56 + row * ch, cw, ch)
            dt = date(self.year, self.month, d)
            is_today = dt == self.today
            is_sel = dt == self.selected
            radius = min(cw, ch) * 0.36
            if is_sel:
                p.setPen(Qt.NoPen)
                p.setBrush(self.theme.accent)
                p.drawEllipse(cell.center(), radius, radius)
                p.setPen(QColor("#ffffff"))
            elif is_today:
                p.setPen(QPen(self.theme.accent, 1.2))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(cell.center(), radius, radius)
                p.setPen(text)
            else:
                p.setPen(text)
            p.drawText(cell, Qt.AlignCenter, str(d))

            if self.stats.count(dt):
                p.setPen(Qt.NoPen)
                p.setBrush(self.theme.accent)
                p.drawEllipse(QPointF(cell.center().x(), cell.bottom() - 6), 2.0, 2.0)


class MiniBars(QWidget):
    def __init__(self, theme, stats, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.stats = stats
        self.setFixedHeight(88)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        data = self.stats.last_days(7)
        mx = max(1, max(n for _, n in data))
        w, h = self.width(), self.height()
        dark = self.theme.mode == "dark"
        if all(n == 0 for _, n in data):
            p.setPen(QColor(255, 255, 255, 105) if dark else QColor(23, 32, 47, 105))
            p.setFont(QFont("Microsoft YaHei UI", 9))
            p.drawText(self.rect(), Qt.AlignCenter, "还没有修改记录")
            return
        slot = (w - 40) / 7
        bw = min(32, slot - 12)

        for i, (d, n) in enumerate(data):
            x = 20 + i * slot + (slot - bw) / 2
            bh = (h - 34) * (n / mx)
            p.setPen(Qt.NoPen)
            p.setBrush(self.theme.accent if n else QColor(255, 255, 255, 28))
            p.drawRoundedRect(QRectF(x, h - 28 - bh, bw, max(3.0, bh)), 4, 4)

            p.setFont(QFont("Microsoft YaHei UI", 8))
            p.setPen(QColor(255, 255, 255, 120) if dark else QColor(23, 32, 47, 120))
            p.drawText(QRectF(x - 6, h - 24, bw + 12, 18), Qt.AlignCenter, "一二三四五六日"[d.weekday()])
            if n:
                p.setPen(QColor(255, 255, 255, 200) if dark else QColor(23, 32, 47, 200))
                p.drawText(QRectF(x - 8, h - 28 - bh - 17, bw + 16, 16), Qt.AlignCenter, str(n))


class HomePage(QWidget):
    def __init__(self, theme, stats):
        super().__init__()
        self.theme = theme
        self.stats = stats
        self._pool = QThreadPool.globalInstance()
        self._workers = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 0)
        outer.setSpacing(14)

        head = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        name = QLabel(APP_NAME)
        name.setObjectName("BrandTitle")
        sub = QLabel("Scam Center Simulator · Liquid Glass Toolset")
        sub.setObjectName("BrandSubtitle")
        title_box.addWidget(name)
        title_box.addWidget(sub)
        head.addLayout(title_box)
        head.addSpacing(10)
        badge = Badge(APP_CODENAME.upper(), theme)
        head.addWidget(badge, 0, Qt.AlignTop)
        head.addStretch(1)
        outer.addLayout(head)

        self.banner = Card(theme)
        bl = QHBoxLayout()
        bl.setContentsMargins(4, 0, 4, 0)
        self.banner_text = QLabel("")
        self.banner_text.setStyleSheet("font-weight: 600;")
        view_btn = QPushButton("查看")
        view_btn.setObjectName("Primary")
        view_btn.clicked.connect(self._open_release)
        bl.addWidget(self.banner_text)
        bl.addStretch(1)
        bl.addWidget(view_btn)
        self.banner.body().addLayout(bl)
        self.banner.hide()
        self._release_url = ""
        outer.addWidget(self.banner)

        row = QHBoxLayout()
        row.setSpacing(14)

        cal_card = Card(theme, "日历")
        cal_card.setMinimumWidth(400)
        cal_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.calendar = MonthCalendar(theme, stats)
        self.cal_info = QLabel("")
        self.cal_info.setObjectName("Muted")
        self.cal_info.setFixedHeight(20)
        self.cal_info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.calendar.selectionChanged.connect(self._on_date)
        cal_card.body().addWidget(self.calendar)
        cal_card.body().addWidget(self.cal_info)
        row.addWidget(cal_card, 5)

        right = QVBoxLayout()
        right.setSpacing(14)

        self.weather_card = Card(theme, "天气")
        self.weather_card.setMinimumWidth(300)
        self.weather_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.weather_temp = QLabel("--°")
        self.weather_temp.setStyleSheet("font-size: 34px; font-weight: 700;")
        self.weather_desc = QLabel("正在获取…")
        self.weather_meta = QLabel("")
        self.weather_meta.setObjectName("Muted")
        self.weather_meta.setWordWrap(False)
        self.weather_card.body().addWidget(self.weather_temp)
        self.weather_card.body().addWidget(self.weather_desc)
        self.weather_card.body().addWidget(self.weather_meta)

        self.stats_card = Card(theme, "今日")
        self.stats_card.setMinimumWidth(300)
        self.stats_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        top_line = QHBoxLayout()
        top_line.setSpacing(8)
        self.count_label = QLabel("0")
        self.count_label.setStyleSheet("font-size: 40px; font-weight: 800;")
        self.count_label.setMinimumWidth(56)
        suffix = QLabel("次")
        suffix.setObjectName("Muted")
        top_line.addWidget(self.count_label)
        top_line.addWidget(suffix, 0, Qt.AlignBottom)
        top_line.addStretch(1)
        self.count_desc = QLabel("你今天修改了 0 次")
        self.count_desc.setObjectName("Muted")
        srow = QVBoxLayout()
        srow.setSpacing(2)
        srow.addLayout(top_line)
        srow.addWidget(self.count_desc)
        self.stats_card.body().addLayout(srow)

        right.addWidget(self.weather_card)
        right.addWidget(self.stats_card)
        row.addLayout(right, 4)
        outer.addLayout(row)

        week_card = Card(theme, "最近 7 天")
        week_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.bars = MiniBars(theme, stats)
        week_card.body().addWidget(self.bars)
        outer.addWidget(week_card)
        outer.addStretch(1)

        self._on_date(self.calendar.selected)
        self.refresh_stats()
        self._load_weather()
        if theme.check_on_start:
            self._check_update()

    def refresh_stats(self):
        n = self.stats.count()
        self.count_label.setText(str(n))
        self.count_desc.setText(f"你今天修改了 {n} 次")
        self.bars.update()
        self.calendar.update()
        self._on_date(self.calendar.selected)

    def _on_date(self, d):
        self.cal_info.setText(f"选中 {d.isoformat()} · 当日修改 {self.stats.count(d)} 次")

    def _load_weather(self):
        worker = _Worker(fetch_weather)
        worker.signals.done.connect(self._on_weather)
        self._workers.append(worker)
        self._pool.start(worker)

    def _on_weather(self, data):
        if not isinstance(data, dict) or data.get("error"):
            self.weather_temp.setText("--°")
            self.weather_desc.setText("天气离线")
            self.weather_meta.setText("稍后再试")
            return
        place = f"{data.get('place', '')} · " if data.get("place") else ""
        self.weather_temp.setText(f"{data.get('temp', '--')}°C")
        desc = data.get("desc", "未知")
        self.weather_desc.setText(WEATHER_ZH.get(desc, desc))
        self.weather_meta.setText(f"{place}体感 {data.get('feels', '--')}° · 湿度 {data.get('humidity', '--')}%")

    def _check_update(self):
        worker = _Worker(check_update)
        worker.signals.done.connect(self._on_update)
        self._workers.append(worker)
        self._pool.start(worker)

    def _on_update(self, info):
        if not isinstance(info, dict) or info.get("status") != "ok":
            return
        if not info.get("newer") and not getattr(self, "_release_url", ""):
            # 已是最新版本时不显示横幅
            return
        if info.get("newer"):
            self._release_url = info.get("url", "")
            self.banner_text.setText(f"发现新版本 v{info.get('latest')} · 当前 v{APP_VERSION}")
            self.banner.show()

    def _open_release(self):
        if self._release_url:
            QDesktopServices.openUrl(QUrl(self._release_url))

    def enter(self):
        # 切换动画统一由 transitions.switch_page 的快照淡出处理；
        # 进入首页时刷新统计，保证跨页修改后的次数及时显示。
        self.refresh_stats()
