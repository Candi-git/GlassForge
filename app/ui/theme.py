from pathlib import Path

from PySide6.QtCore import QObject, Signal, QSettings
from PySide6.QtGui import QColor

_UI_DIR = Path(__file__).resolve().parent

ACCENTS = ["#6EA8FF", "#8B7CFF", "#4FD1C5", "#63E6BE", "#FFB454", "#FF7A9E"]


def _to_bool(v, default=True):
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


class Theme(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        s = QSettings("GlassForge", "GlassForge")
        self.mode = s.value("ui/mode", "dark")
        self.accent = QColor(s.value("ui/accent", ACCENTS[0]))
        self.bg_anim = _to_bool(s.value("ui/bg_anim", True))
        self.animations = _to_bool(s.value("ui/animations", True))
        self.radius = int(s.value("ui/radius", 22))
        self.alpha = int(s.value("ui/alpha", 62))
        self.save_dir = s.value("paths/save_dir", "")
        self.check_on_start = _to_bool(s.value("update/check_on_start", True))

    def save(self):
        s = QSettings("GlassForge", "GlassForge")
        s.setValue("ui/mode", self.mode)
        s.setValue("ui/accent", self.accent.name())
        s.setValue("ui/bg_anim", self.bg_anim)
        s.setValue("ui/animations", self.animations)
        s.setValue("ui/radius", self.radius)
        s.setValue("ui/alpha", self.alpha)
        s.setValue("paths/save_dir", self.save_dir)
        s.setValue("update/check_on_start", self.check_on_start)

    def colors(self):
        if self.mode == "dark":
            return {"bg": QColor("#070a10"), "bg2": QColor("#0d1320"),
                    "text": QColor("#eef2f8"), "muted": QColor("#93a0b8")}
        return {"bg": QColor("#e8edf6"), "bg2": QColor("#f7f9fd"),
                "text": QColor("#17202f"), "muted": QColor("#5c6880")}

    def panel_alpha(self):
        return max(20, min(150, self.alpha))

    @staticmethod
    def _rgba(color, alpha):
        return f"rgba({color.red()},{color.green()},{color.blue()},{alpha})"

    def qss(self):
        c = self.colors()
        dark = self.mode == "dark"
        acc = self.accent.name()
        acc_light = self.accent.lighter(112).name()
        text = c["text"].name()
        muted = c["muted"].name()
        view = "#161c27" if dark else "#ffffff"

        def ov(a):
            return f"rgba(255,255,255,{a})" if dark else f"rgba(255,255,255,{min(1.0, a * 2.4)})"

        def ln(a=0.10):
            return f"rgba(255,255,255,{a})" if dark else f"rgba(20,30,50,{a})"

        def alt(a=0.035):
            return f"rgba(255,255,255,{a})" if dark else f"rgba(20,30,50,{a * 0.9})"

        def sel(a=0.22):
            return self._rgba(self.accent, a)

        chevron = (_UI_DIR / ("chevron_dark.png" if dark else "chevron_light.png")).as_posix()
        ring = "rgba(255,255,255,0.9)" if dark else "rgba(255,255,255,0.98)"

        return f"""
        * {{ outline: none; }}
        QWidget {{ color: {text}; font-family: "Microsoft YaHei UI","Segoe UI"; font-size: 13px; background: transparent; }}
        QLabel {{ background: transparent; }}
        QLabel#BrandTitle {{ font-size: 30px; font-weight: 800; letter-spacing: 2px;
                            border-left: 3px solid {acc}; padding-left: 12px; }}
        QLabel#BrandSubtitle {{ color: {muted}; font-size: 12px; padding-left: 15px; }}
        QLabel#PageTitle {{ font-size: 22px; font-weight: 700; letter-spacing: 0.6px;
                            border-left: 3px solid {acc}; padding: 1px 0 1px 10px; }}
        QLabel#PageSubtitle {{ color: {muted}; font-size: 12px; padding-left: 13px; }}
        QLabel#CardTitle {{ color: {muted}; font-size: 12px; font-weight: 600; letter-spacing: 1px; }}
        QLabel#Muted {{ color: {muted}; }}
        QLabel#RowTitle {{ font-size: 13px; font-weight: 600; }}
        QLabel#RowDesc {{ color: {muted}; font-size: 11px; }}
        QLabel#MetricValue {{ color: {acc}; font-size: 25px; font-weight: 700; }}
        QPushButton {{ background: {ov(0.06)}; border: 1px solid {ln(0.10)}; border-radius: 10px;
                       padding: 8px 14px; color: {text}; }}
        QPushButton:hover {{ background: {ov(0.12)}; }}
        QPushButton:pressed {{ background: {ov(0.03)}; }}
        QPushButton:disabled {{ color: {muted}; background: {ov(0.03)}; border-color: {ln(0.06)}; }}
        QPushButton#Primary {{ background: {acc}; border: none; color: #ffffff; font-weight: 600; }}
        QPushButton#Primary:hover {{ background: {acc_light}; }}
        QPushButton#Apply {{ background: {sel(0.16)}; border: 1px solid {sel(0.55)}; color: {text}; font-weight: 600; }}
        QPushButton#Apply:hover {{ background: {sel(0.26)}; }}
        QPushButton#Apply:disabled {{ background: {ov(0.03)}; border: 1px solid {ln(0.06)}; color: {muted}; font-weight: 400; }}
        QPushButton#Ghost {{ background: transparent; border: none; color: {muted}; padding: 6px 10px; }}
        QPushButton#Ghost:hover {{ color: {text}; background: {ov(0.06)}; }}
        QPushButton#Quick {{ background: {ov(0.05)}; padding: 6px 10px; border-radius: 9px; font-size: 12px; }}
        QPushButton#Danger {{ background: rgba(255,92,92,0.12); border: 1px solid rgba(255,92,92,0.30); color: #ff9a9a; }}
        QPushButton#Danger:hover {{ background: rgba(255,92,92,0.20); }}
        QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {ov(0.07)}; border: 1px solid {ln(0.10)}; border-radius: 10px;
                                padding: 7px 10px; selection-background-color: {acc}; selection-color: #ffffff; }}
        QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{ border-color: {ln(0.20)}; }}
        QLineEdit:focus, QComboBox:focus, QComboBox:on, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {acc}; background: {ov(0.10)}; }}
        QLineEdit {{ placeholder-text-color: {muted}; }}
        QComboBox {{ combobox-popup: 0; padding-right: 30px; }}
        QComboBox::drop-down {{ border: none; width: 28px; }}
        QComboBox::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}
        QComboBox QAbstractItemView {{ background: {view}; border: 1px solid {ln(0.14)}; border-radius: 10px;
                                      padding: 4px; color: {text}; selection-background-color: {acc};
                                      selection-color: #ffffff; outline: none; }}
        QComboBox QAbstractItemView::item {{ padding: 6px 10px; min-height: 22px; }}
        QTableWidget, QTableView {{ background: transparent; border: none; gridline-color: transparent;
                                   alternate-background-color: {alt()}; selection-background-color: {sel()};
                                   selection-color: {text}; }}
        QTableWidget::item {{ padding: 0 8px; border-bottom: 1px solid {ln(0.06)}; }}
        QTableWidget::item:hover {{ background: {ov(0.035)}; }}
        QTableWidget::item:selected {{ background: {sel()}; color: {text}; }}
        QTableCornerButton::section {{ background: transparent; border: none; }}
        QHeaderView {{ background: transparent; }}
        QHeaderView::section {{ background: transparent; border: none; border-bottom: 1px solid {ln(0.10)};
                               padding: 8px; color: {muted}; font-weight: 600; font-size: 12px; }}
        QHeaderView::section:hover {{ color: {text}; }}
        QTreeWidget {{ background: transparent; border: none; }}
        QTreeWidget::item {{ padding: 3px 2px; border-radius: 6px; }}
        QTreeWidget::item:hover {{ background: {ov(0.04)}; }}
        QTreeWidget::item:selected {{ background: {sel(0.20)}; color: {text}; }}
        QScrollBar:vertical {{ background: transparent; width: 7px; margin: 3px 1px; }}
        QScrollBar::handle:vertical {{ background: {ov(0.16)}; border-radius: 3px; min-height: 28px; }}
        QScrollBar::handle:vertical:hover {{ background: {ov(0.28)}; }}
        QScrollBar:horizontal {{ background: transparent; height: 7px; margin: 1px 3px; }}
        QScrollBar::handle:horizontal {{ background: {ov(0.16)}; border-radius: 3px; min-width: 28px; }}
        QScrollBar::handle:horizontal:hover {{ background: {ov(0.28)}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
        QProgressBar {{ background: {ov(0.08)}; border: none; border-radius: 4px;
                        max-height: 6px; min-height: 6px; text-align: center; color: transparent; }}
        QProgressBar::chunk {{ background: {acc}; border-radius: 4px; }}
        QSlider::groove:horizontal {{ height: 4px; background: {ov(0.14)}; border-radius: 2px; }}
        QSlider::sub-page:horizontal {{ background: {acc}; border-radius: 2px; }}
        QSlider::add-page:horizontal {{ background: {ov(0.14)}; border-radius: 2px; }}
        QSlider::handle:horizontal {{ background: {acc}; border: 2px solid {ring}; width: 12px; height: 12px;
                                      margin: -6px 0; border-radius: 8px; }}
        QSlider::handle:horizontal:hover {{ background: {acc_light}; }}
        QToolTip {{ background: {view}; color: {text}; border: 1px solid {ln(0.16)}; padding: 6px 8px; border-radius: 8px; }}
        QPushButton#SubNav {{ text-align: left; padding: 9px 12px; border-radius: 10px; background: transparent;
                              border: none; border-left: 2px solid transparent; color: {muted}; }}
        QPushButton#SubNav:hover {{ background: {ov(0.06)}; }}
        QPushButton#SubNav:checked {{ background: {ov(0.12)}; color: {text}; font-weight: 600; border-left: 2px solid {acc}; }}
        QPushButton#Seg {{ background: transparent; border: 1px solid {ln(0.14)}; padding: 7px 18px; font-weight: 600; }}
        QPushButton#Seg:checked {{ background: {sel(0.18)}; border: 1px solid {acc}; color: {text}; }}
        QFrame#Divider {{ background: {ln(0.10)}; border: none; max-height: 1px; }}
        QMessageBox {{ background: {view}; }}
        """
