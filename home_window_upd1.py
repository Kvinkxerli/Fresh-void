import json
import os
import random
import shutil
import sys

import psycopg2
from PySide6.QtMultimedia import QMediaPlayer
from player import AudioPlayer

from PySide6.QtCore import (
    QCoreApplication, QEvent, QMetaObject, QPointF, QRectF, QSize, Qt, QTimer, Signal,
    QPropertyAnimation, QParallelAnimationGroup, QEasingCurve,
)
from PySide6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
    QPixmap, QRadialGradient, QPen, QFontMetrics, QAction,
)
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QSizePolicy, QSlider,
    QStackedWidget, QVBoxLayout, QWidget, QListWidget, QListWidgetItem,
    QListView, QAbstractItemView, QScrollArea, QGraphicsOpacityEffect,
    QMenu, QInputDialog, QMessageBox, QFileDialog, QTextEdit, QSystemTrayIcon,
)

try:
    import res_rc  # noqa: F401
except ImportError:
    res_rc = None

QWIDGETSIZE_MAX = 16777215
MUSIC_DIR = "music"
COVERS_DIR = "covers"
LIKES_PLAYLIST = "likes"
os.makedirs(MUSIC_DIR, exist_ok=True)
os.makedirs(COVERS_DIR, exist_ok=True)


#  ГЕНЕРАЦИЯ ОБЛОЖЕК
def render_cover(h1, h2, initials, size=320):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, size, size), size * 0.07, size * 0.07)
    p.setClipPath(clip)

    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor(h1))
    g.setColorAt(1, QColor(h2))
    p.fillRect(0, 0, size, size, g)

    glow = QRadialGradient(size * 0.25, size * 0.2, size * 0.9)
    glow.setColorAt(0, QColor(255, 255, 255, 70))
    glow.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(0, 0, size, size, glow)

    p.setPen(QPen(QColor(255, 255, 255, 26), max(2, size // 110)))
    for r in (0.30, 0.42, 0.54):
        d = size * r
        p.drawEllipse(QPointF(size / 2, size / 2), d, d)

    scrim = QLinearGradient(0, size * 0.55, 0, size)
    scrim.setColorAt(0, QColor(0, 0, 0, 0))
    scrim.setColorAt(1, QColor(0, 0, 0, 110))
    p.fillRect(0, 0, size, size, scrim)

    f = QFont("Arial")
    f.setPixelSize(int(size * 0.30))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(0, 0, 0, 90))
    p.drawText(QRectF(0, size * 0.02, size, size).toRect(), Qt.AlignmentFlag.AlignCenter, initials)
    p.setPen(QColor(255, 255, 255, 235))
    p.drawText(QRectF(0, 0, size, size).toRect(), Qt.AlignmentFlag.AlignCenter, initials)

    p.end()
    return pm


_DEFAULT_COVER = None


def default_cover():
    global _DEFAULT_COVER
    if _DEFAULT_COVER is None:
        _DEFAULT_COVER = render_cover("#23232c", "#101014", "FV")
    return _DEFAULT_COVER


def rounded_pixmap(pm, radius):
    if pm.isNull():
        return pm
    out = QPixmap(pm.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, pm.width(), pm.height()), radius, radius)
    p.setClipPath(clip)
    p.drawPixmap(0, 0, pm)
    p.end()
    return out


COVER_COLORS = [
    ("#ff5500", "#ff2e88"), ("#2e6bff", "#00c2a8"), ("#7a3cff", "#2e6bff"),
    ("#00c2a8", "#1db954"), ("#ff3b30", "#7a3cff"), ("#ffb300", "#ff5500"),
    ("#2e6bff", "#7a3cff"), ("#ff2e88", "#ffb300"), ("#1db954", "#00c2a8"),
]


# ===========================================================================
#  СТИЛИ
# ===========================================================================
MAIN_STYLE = """
QMainWindow, QWidget#centralwidget { background-color: #0b0b0e; color: #ffffff; }
QFrame#sidebar { background-color: #121216; border-right: 1px solid #23232a; }
QLabel#label_brand { font-size: 19px; font-weight: bold; color: #ffffff; padding: 2px 4px; }
QPushButton#btn_toggle_sidebar {
    border: 1px solid #2b2b34; border-radius: 8px;
    background-color: #1a1a20; color: #c8c8d0; font-size: 14px; font-weight: bold;
}
QPushButton#btn_toggle_sidebar:hover { background-color: #25252e; color: #ffffff; border-color: rgb(67, 203, 203); }
QPushButton[nav="true"] {
    text-align: left; padding: 10px 14px; border: none; border-left: 4px solid transparent;
    border-radius: 8px; background-color: transparent; color: #a8a8b3; font-size: 14px;
}
QPushButton[nav="true"]:hover { background-color: #1c1c22; color: #ffffff; }
QPushButton[nav="true"]:checked {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
    border-left: 4px solid rgb(67, 203, 203); color: #ffffff; font-weight: bold;
}
QPushButton[nav="true"][collapsed="true"] { text-align: center; padding: 10px 0px; }
QFrame#content_area { background-color: #141419; border: 1px solid #202027; border-radius: 14px; }
QFrame#player_bar { background-color: #16161b; border-top: 1px solid #26262e; }
QLineEdit#lineEdit:focus { border-color: rgba(67, 203, 203, 150); }
QLabel#label_home_header { font-size: 16px; font-weight: bold; color: #ffffff; background: transparent; }
QPushButton#btn_filter_likes {
    background-color: rgba(255,255,255,10); border: 1px solid rgba(255,255,255,22);
    border-radius: 15px; padding: 6px 14px; color: #c8c8d0; font-size: 12px;
}
QPushButton#btn_filter_likes:hover { border-color: rgb(67, 203, 203); color: #ffffff; }
QPushButton#btn_filter_likes:pressed {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
    border-color: rgb(67, 203, 203); color: #ffffff;
}
QScrollBar:vertical { background: #101014; width: 10px; border-radius: 5px; margin: 2px; }
QScrollBar::handle:vertical { background: #2e2e38; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgb(67, 203, 203); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background-color: #1c1c22; color: #ffffff; border: 1px solid rgb(67, 203, 203); padding: 4px 6px; }
QMenu { background-color: #1c1c22; color: #e3e3e3; border: 1px solid #2b2b34; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 6px; }
QMenu::item:selected {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
    color: #ffffff;
}
QMenu::item:disabled { color: #6a6a75; }
QMenu::separator { height: 1px; background: #2b2b34; margin: 4px 8px; }
"""

LIST_STYLE = """
QListWidget#listWidget { background-color: rgba(0,0,0,0); border: none; outline: none; }
QListWidget#listWidget::item {
    background-color: rgba(255,255,255,6); border: 1px solid rgba(255,255,255,12);
    border-radius: 12px; color: #c9c9d2; padding: 6px;
}
QListWidget#listWidget::item:hover {
    background-color: rgba(255,255,255,13); border-color: rgba(67, 203, 203, 140); color: #ffffff;
}
QListWidget#listWidget::item:selected {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
    border: 1px solid rgb(67, 203, 203); color: #ffffff;
}
"""

PLAYER_BAR_STYLE = """
QFrame#player_bar QPushButton { border: none; border-radius: 20px; }
QFrame#player_bar QPushButton:hover { background-color: rgba(255,255,255,26); }
QFrame#player_bar QPushButton:pressed { background-color: rgba(255,255,255,45); }
QFrame#player_bar QPushButton[active="true"] {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
}
"""

GHOST_BTN_STYLE = """
QPushButton { background-color: rgba(0,0,0,0); border: none; border-radius: 20px; }
QPushButton:hover { background-color: rgba(255,255,255,26); }
QPushButton:pressed { background-color: rgba(255,255,255,45); }
QPushButton[active="true"] {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
}
"""

ROUND_BTN_STYLE = """
QPushButton { background-color: #313131; border-radius: 20px; border: 1px solid rgba(255,255,255,30); }
QPushButton:hover { border-color: #dcdcdc; }
QPushButton:pressed { background-color: #1f1f1f; }
"""

PLAY_BTN_STYLE = """
QPushButton { background-color: #313131; border-radius: 24px; border: 1px solid rgba(255,255,255,30); }
QPushButton:hover { background-color: #454545; border: 2px solid #ffffff; }
QPushButton:pressed { background-color: #1f1f1f; }
"""

VOLUME_STYLE = """
QSlider#slider_volume::groove:vertical { width: 6px; background: #3a3a3a; border-radius: 3px; }
QSlider#slider_volume::add-page:vertical { background: #ffffff; border-radius: 3px; }
QSlider#slider_volume::handle:vertical {
    background: #ffffff; width: 14px; height: 14px; margin: 0 -4px; border-radius: 7px;
}
QSlider#slider_volume::handle:vertical:hover { background: #cccccc; }
"""

PROGRESS_STYLE = """
QSlider#horizontalSliderProgress::groove:horizontal {
    height: 2px; background: rgba(255,255,255,35); border-radius: 1px;
}
QSlider#horizontalSliderProgress::groove:horizontal:hover { height: 4px; border-radius: 2px; }
QSlider#horizontalSliderProgress::sub-page:horizontal { background: #ffffff; border-radius: 1px; }
QSlider#horizontalSliderProgress::handle:horizontal {
    background: #ffffff; width: 6px; height: 6px; margin: -2px 0; border-radius: 3px;
}
QSlider#horizontalSliderProgress::handle:horizontal:hover {
    background: #ffffff; width: 10px; height: 10px; margin: -3px 0; border-radius: 5px;
}
"""

SEARCH_FRAME_STYLE = "background-color: rgba(41,41,41,100); border-radius: 19px;"
SEARCH_EDIT_STYLE = """
background-color: rgba(255,255,255,20); border: 1px solid rgba(255,255,255,10);
border-radius: 19px; color: #ffffff; border-bottom-right-radius: 0px; border-top-right-radius: 0px;
"""
SEARCH_BTN_STYLE = """
QPushButton {
    background-color: rgba(255,255,255,20); border-radius: 20px;
    border-bottom-left-radius: 0px; border-top-left-radius: 0px; border-color: rgba(255,255,255,0);
}
QPushButton:hover { background-color: rgba(255,255,255,45); border-color: rgba(255,255,255,70); }
QPushButton:pressed { background-color: #313131; }
"""

PAGE_STYLE = "color: #9e9e9e; font-size: 16px; background: transparent; border: none;"
TIME_STYLE = "color: #9e9e9e; font-size: 11px; background: transparent; border: none;"

ADMIN_FORM_STYLE = """
QLabel#admin_label { color: #c8c8d0; font-size: 13px; }
QLineEdit#admin_input {
    background-color: rgba(255,255,255,8); border: 1px solid rgba(255,255,255,22);
    border-radius: 8px; padding: 8px 12px; color: #ffffff; font-size: 13px;
}
QLineEdit#admin_input:focus { border-color: rgb(67, 203, 203); }
QTextEdit#admin_text {
    background-color: rgba(255,255,255,8); border: 1px solid rgba(255,255,255,22);
    border-radius: 8px; padding: 8px; color: #ffffff; font-size: 13px;
}
QTextEdit#admin_text:focus { border-color: rgb(67, 203, 203); }
QPushButton#admin_file_btn {
    background-color: rgba(255,255,255,10); border: 1px solid rgba(255,255,255,22);
    border-radius: 8px; padding: 8px 14px; color: #c8c8d0; font-size: 13px;
}
QPushButton#admin_file_btn:hover { border-color: rgb(67, 203, 203); color: #ffffff; }
QLabel#admin_file_name { color: #7a7a85; font-size: 12px; padding: 4px 8px; }
QPushButton#admin_submit {
    background-color: qlineargradient(spread:pad, x1:0, y1:0.494273, x2:1, y2:0.505818,
        stop:0 rgba(0, 108, 138, 159), stop:0.497076 rgba(4, 58, 161, 176), stop:1 rgba(35, 35, 43, 191));
    border: 1px solid rgb(67, 203, 203); border-radius: 10px;
    padding: 10px 24px; color: #ffffff; font-size: 14px; font-weight: bold;
}
QPushButton#admin_submit:hover { background-color: rgba(67, 203, 203, 40); }
QPushButton#admin_submit:pressed { background-color: rgba(67, 203, 203, 80); }
QPushButton#admin_submit:disabled { color: #6a6a75; border-color: #2b2b34; }
"""

NP_STYLE = """
QFrame#np_overlay {
    background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:0, y2:1,
        stop:0 #1b1b22, stop:0.55 #121216, stop:1 #0b0b0e);
}
QLabel#label_np_header { color: #8a8a95; font-size: 13px; font-weight: bold; background: transparent; }
QLabel#np_label_title { color: #ffffff; font-size: 24px; font-weight: bold; background: transparent; }
QLabel#np_label_artist { color: #9e9e9e; font-size: 15px; background: transparent; }
QLabel#np_genre {
    color: #c8c8d0; background-color: rgba(255,255,255,10);
    border-radius: 12px; padding: 4px 12px; font-size: 12px;
}
QFrame#np_lyrics_panel {
    background-color: rgba(255,255,255,8); border: 1px solid rgba(255,255,255,14); border-radius: 14px;
}
QLabel#np_lyrics_header { color: #ffffff; font-size: 15px; font-weight: bold; background: transparent; }
QScrollArea#np_lyrics_scroll { background: transparent; border: none; }
"""

NP_PROGRESS_STYLE = """
QSlider#np_slider_progress::groove:horizontal {
    height: 2px; background: rgba(255,255,255,35); border-radius: 1px;
}
QSlider#np_slider_progress::groove:horizontal:hover { height: 4px; border-radius: 2px; }
QSlider#np_slider_progress::sub-page:horizontal { background: #ffffff; border-radius: 1px; }
QSlider#np_slider_progress::handle:horizontal {
    background: #ffffff; width: 6px; height: 6px; margin: -2px 0; border-radius: 3px;
}
QSlider#np_slider_progress::handle:horizontal:hover {
    background: #ffffff; width: 10px; height: 10px; margin: -3px 0; border-radius: 5px;
}
"""

NP_VOLUME_STYLE = """
QSlider#np_slider_volume::groove:horizontal { height: 4px; background: #3a3a3a; border-radius: 2px; }
QSlider#np_slider_volume::sub-page:horizontal { background: #ffffff; border-radius: 2px; }
QSlider#np_slider_volume::handle:horizontal {
    background: #ffffff; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px;
}
QSlider#np_slider_volume::handle:horizontal:hover { background: #cccccc; }
"""


def _fmt_ms(ms):
    total = max(0, int(ms) // 1000)
    return f"{total // 60}:{total % 60:02d}"


class Ui_MainWindow(object):
    SIDEBAR_EXPANDED = 230
    SIDEBAR_COLLAPSED = 72
    PLAYER_HEIGHT = 84
    NP_COVER_SIZE = 340
    LYRICS_MIN_WIDTH = 360
    LYRICS_MAX_WIDTH = 640

    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName("MainWindow")
        MainWindow.resize(1307, 787)
        MainWindow.setMinimumSize(QSize(800, 480))
        MainWindow.setStyleSheet(MAIN_STYLE)

        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")
        self.layout_main = QVBoxLayout(self.centralwidget)
        self.layout_main.setSpacing(0)
        self.layout_main.setContentsMargins(0, 0, 0, 0)

        self.body_container = QWidget(self.centralwidget)
        self.body_container.setMinimumSize(QSize(0, 84))
        self.body_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.layout_body = QHBoxLayout(self.body_container)
        self.layout_body.setSpacing(10)
        self.layout_body.setContentsMargins(0, 8, 10, 10)

        # --- sidebar ---
        self.sidebar = QFrame(self.body_container)
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.sidebar.setMinimumSize(QSize(230, 0))
        self.sidebar.setMaximumSize(QSize(300, QWIDGETSIZE_MAX))
        self.sidebar.setStyleSheet("border-radius:15px;")
        self.sidebar.setFrameShape(QFrame.Shape.NoFrame)
        self.layout_sidebar = QVBoxLayout(self.sidebar)
        self.layout_sidebar.setSpacing(6)
        self.layout_sidebar.setContentsMargins(12, 10, 12, 10)

        self.sidebar_header = QWidget(self.sidebar)
        lsh = QHBoxLayout(self.sidebar_header)
        lsh.setSpacing(8); lsh.setContentsMargins(0, 0, 0, 8)
        self.label_brand = QLabel(self.sidebar_header)
        self.label_brand.setObjectName("label_brand")
        lsh.addWidget(self.label_brand)
        lsh.addStretch()
        self.btn_toggle_sidebar = QPushButton(self.sidebar_header)
        self.btn_toggle_sidebar.setObjectName("btn_toggle_sidebar")
        self.btn_toggle_sidebar.setFixedSize(32, 32)
        self.btn_toggle_sidebar.setCursor(Qt.CursorShape.PointingHandCursor)
        lsh.addWidget(self.btn_toggle_sidebar)
        self.layout_sidebar.addWidget(self.sidebar_header)

        self.frameSearch = QFrame(self.sidebar)
        self.frameSearch.setObjectName("frameSearch")
        self.frameSearch.setFixedHeight(50)
        self.frameSearch.setStyleSheet(SEARCH_FRAME_STYLE)
        hl = QHBoxLayout(self.frameSearch)
        hl.setSpacing(0); hl.setContentsMargins(0, 0, 0, 0)
        self.lineEdit = QLineEdit(self.frameSearch)
        self.lineEdit.setObjectName("lineEdit")
        self.lineEdit.setFixedHeight(40)
        self.lineEdit.setStyleSheet(SEARCH_EDIT_STYLE)
        self.lineEdit.setClearButtonEnabled(True)
        hl.addWidget(self.lineEdit, 1)
        self.pushButton = QPushButton(self.frameSearch)
        self.pushButton.setObjectName("pushButton")
        self.pushButton.setFixedSize(40, 40)
        self.pushButton.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pushButton.setStyleSheet(SEARCH_BTN_STYLE)
        self.pushButton.setIcon(QIcon(":/icons/icons/search_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.pushButton.setIconSize(QSize(20, 20))
        hl.addWidget(self.pushButton, 0)
        self.layout_sidebar.addWidget(self.frameSearch)

        self.btn_nav_home = QPushButton(self.sidebar)
        self.btn_nav_home.setObjectName("btn_nav_home")
        self.btn_nav_home.setCheckable(True); self.btn_nav_home.setChecked(True)
        self.btn_nav_home.setAutoExclusive(True); self.btn_nav_home.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_nav_home)

        self.btn_nav_playlists = QPushButton(self.sidebar)
        self.btn_nav_playlists.setObjectName("btn_nav_playlists")
        self.btn_nav_playlists.setCheckable(True); self.btn_nav_playlists.setAutoExclusive(True)
        self.btn_nav_playlists.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_nav_playlists)

        self.layout_sidebar.addStretch()

        self.btn_account = QPushButton(self.sidebar)
        self.btn_account.setObjectName("btn_account")
        self.btn_account.setCheckable(True); self.btn_account.setAutoExclusive(True)
        self.btn_account.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_account)
        self.layout_body.addWidget(self.sidebar, 0)

        self.btn_nav_admin = QPushButton(self.sidebar)
        self.btn_nav_admin.setObjectName("btn_nav_admin")
        self.btn_nav_admin.setCheckable(True); self.btn_nav_admin.setAutoExclusive(True)
        self.btn_nav_admin.setProperty("nav", True)
        self.btn_nav_admin.setVisible(False)
        self.layout_sidebar.addWidget(self.btn_nav_admin)

        self.btn_about = QPushButton(self.sidebar)
        self.btn_about.setObjectName("btn_about")
        self.btn_about.setCheckable(True)
        self.btn_about.setAutoExclusive(True)
        self.btn_about.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_about)

        # --- content ---
        self.content_area = QFrame(self.body_container)
        self.content_area.setObjectName("content_area")
        self.content_area.setMinimumSize(QSize(400, 0))
        self.content_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.content_area.setStyleSheet("border-radius:10px")
        self.content_area.setFrameShape(QFrame.Shape.StyledPanel)
        self.layout_content = QVBoxLayout(self.content_area)
        self.layout_content.setContentsMargins(0, 0, 0, 0)

        self.stacked_pages = QStackedWidget(self.content_area)
        self.stacked_pages.setStyleSheet("background-color: #121216;")

        # Home
        self.page_home = QWidget()
        self.layout_home = QVBoxLayout(self.page_home)
        self.layout_home.setContentsMargins(16, 14, 16, 10); self.layout_home.setSpacing(10)
        hdr = QHBoxLayout()
        self.label_home_header = QLabel(); self.label_home_header.setObjectName("label_home_header")
        hdr.addWidget(self.label_home_header); hdr.addStretch()
        self.layout_home.addLayout(hdr)

        self.listWidget = QListWidget(self.page_home)
        self.listWidget.setObjectName("listWidget")
        self.listWidget.setStyleSheet(LIST_STYLE)
        self.listWidget.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.listWidget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.listWidget.setSpacing(16)
        self.listWidget.setViewMode(QListView.ViewMode.IconMode)
        self.listWidget.setUniformItemSizes(True)
        self.listWidget.setWordWrap(True)
        self.listWidget.setWrapping(True)
        self.listWidget.setResizeMode(QListView.ResizeMode.Adjust)
        self.listWidget.setFlow(QListView.Flow.LeftToRight)
        self.listWidget.setMovement(QListView.Movement.Static)
        self.listWidget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.listWidget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.listWidget.setIconSize(QSize(148, 148))
        self.listWidget.setGridSize(QSize(184, 236))
        self.layout_home.addWidget(self.listWidget)
        self.stacked_pages.addWidget(self.page_home)

        # Playlists
        self.page_playlists = QWidget()
        self.layout_playlists = QVBoxLayout(self.page_playlists)
        self.layout_playlists.setContentsMargins(16, 14, 16, 10); self.layout_playlists.setSpacing(10)
        hdr_pl = QHBoxLayout()
        self.label_playlists_header = QLabel("Мои плейлисты")
        self.label_playlists_header.setObjectName("label_home_header")
        hdr_pl.addWidget(self.label_playlists_header); hdr_pl.addStretch()
        self.btn_create_playlist = QPushButton("＋ Новый плейлист")
        self.btn_create_playlist.setObjectName("btn_filter_likes")
        self.btn_create_playlist.setCursor(Qt.CursorShape.PointingHandCursor)
        hdr_pl.addWidget(self.btn_create_playlist)
        self.layout_playlists.addLayout(hdr_pl)

        self.listPlaylists = QListWidget(self.page_playlists)
        self.listPlaylists.setObjectName("listWidget")
        self.listPlaylists.setStyleSheet(LIST_STYLE)
        self.listPlaylists.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.listPlaylists.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.listPlaylists.setSpacing(8)
        self.layout_playlists.addWidget(self.listPlaylists)
        self.stacked_pages.addWidget(self.page_playlists)

        # Playlist detail
        self.page_playlist_detail = QWidget()
        self.layout_pl_detail = QVBoxLayout(self.page_playlist_detail)
        self.layout_pl_detail.setContentsMargins(16, 14, 16, 10); self.layout_pl_detail.setSpacing(10)
        hdr_pd = QHBoxLayout()
        self.btn_back_to_playlists = QPushButton("← Назад")
        self.btn_back_to_playlists.setObjectName("btn_filter_likes")
        self.btn_back_to_playlists.setCursor(Qt.CursorShape.PointingHandCursor)
        hdr_pd.addWidget(self.btn_back_to_playlists)
        self.label_pl_detail_title = QLabel("Плейлист")
        self.label_pl_detail_title.setObjectName("label_home_header")
        hdr_pd.addWidget(self.label_pl_detail_title); hdr_pd.addStretch()
        self.layout_pl_detail.addLayout(hdr_pd)

        self.listPlaylistTracks = QListWidget(self.page_playlist_detail)
        self.listPlaylistTracks.setObjectName("listWidget")
        self.listPlaylistTracks.setStyleSheet(LIST_STYLE)
        self.listPlaylistTracks.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.listPlaylistTracks.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.listPlaylistTracks.setSpacing(16)
        self.listPlaylistTracks.setViewMode(QListView.ViewMode.IconMode)
        self.listPlaylistTracks.setUniformItemSizes(True)
        self.listPlaylistTracks.setWordWrap(True)
        self.listPlaylistTracks.setWrapping(True)
        self.listPlaylistTracks.setResizeMode(QListView.ResizeMode.Adjust)
        self.listPlaylistTracks.setFlow(QListView.Flow.LeftToRight)
        self.listPlaylistTracks.setMovement(QListView.Movement.Static)
        self.listPlaylistTracks.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.listPlaylistTracks.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.listPlaylistTracks.setIconSize(QSize(148, 148))
        self.listPlaylistTracks.setGridSize(QSize(184, 236))
        self.layout_pl_detail.addWidget(self.listPlaylistTracks)
        self.stacked_pages.addWidget(self.page_playlist_detail)

        # Админ-панель
        self.page_admin = QWidget()
        la = QVBoxLayout(self.page_admin)
        la.setContentsMargins(24, 20, 24, 20); la.setSpacing(16)
        la.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        admin_title = QLabel("Админ-панель")
        admin_title.setStyleSheet("font-size:18px; font-weight:bold; color:#ffffff;")
        admin_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        la.addWidget(admin_title)

        form_widget = QWidget()
        form_widget.setMaximumWidth(640)
        form_widget.setStyleSheet(ADMIN_FORM_STYLE)
        form = QVBoxLayout(form_widget)
        form.setSpacing(12)

        self.admin_title = QLineEdit(); self.admin_title.setObjectName("admin_input")
        self.admin_title.setPlaceholderText("Название трека")
        self.admin_artist = QLineEdit(); self.admin_artist.setObjectName("admin_input")
        self.admin_artist.setPlaceholderText("Исполнитель (username из БД)")
        self.admin_genre = QLineEdit(); self.admin_genre.setObjectName("admin_input")
        self.admin_genre.setPlaceholderText("Жанр (необязательно)")

        audio_row = QHBoxLayout(); audio_row.setSpacing(8)
        self.btn_admin_audio = QPushButton("Выбрать аудио файл")
        self.btn_admin_audio.setObjectName("admin_file_btn")
        self.btn_admin_audio.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_admin_audio = QLabel("файл не выбран")
        self.lbl_admin_audio.setObjectName("admin_file_name")
        self.lbl_admin_audio.setMinimumWidth(120)
        audio_row.addWidget(self.btn_admin_audio)
        audio_row.addWidget(self.lbl_admin_audio, 1)

        cover_row = QHBoxLayout(); cover_row.setSpacing(8)
        self.btn_admin_cover = QPushButton("Выбрать обложку")
        self.btn_admin_cover.setObjectName("admin_file_btn")
        self.btn_admin_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_admin_cover = QLabel("файл не выбран (необязательно)")
        self.lbl_admin_cover.setObjectName("admin_file_name")
        self.lbl_admin_cover.setMinimumWidth(120)
        cover_row.addWidget(self.btn_admin_cover)
        cover_row.addWidget(self.lbl_admin_cover, 1)

        self.admin_lyrics = QTextEdit(); self.admin_lyrics.setObjectName("admin_text")
        self.admin_lyrics.setPlaceholderText("Текст песни (необязательно)")
        self.admin_lyrics.setFixedHeight(140)

        self.btn_admin_submit = QPushButton("Загрузить трек в библиотеку")
        self.btn_admin_submit.setObjectName("admin_submit")
        self.btn_admin_submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_admin_submit.setMinimumHeight(44)

        form.addWidget(QLabel("Название трека"))
        form.addWidget(self.admin_title)
        form.addWidget(QLabel("Исполнитель (username)"))
        form.addWidget(self.admin_artist)
        form.addWidget(QLabel("Жанр"))
        form.addWidget(self.admin_genre)
        form.addWidget(QLabel("Аудио файл"))
        form.addLayout(audio_row)
        form.addWidget(QLabel("Обложка"))
        form.addLayout(cover_row)
        form.addWidget(QLabel("Текст песни"))
        form.addWidget(self.admin_lyrics)
        form.addSpacing(8)
        form.addWidget(self.btn_admin_submit)

        la.addWidget(form_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        la.addStretch(1)
        self.stacked_pages.addWidget(self.page_admin)

        # About
        self.page_about = QWidget()
        lao = QVBoxLayout(self.page_about)
        lao.setContentsMargins(24, 24, 24, 24); lao.setSpacing(10); lao.addStretch(1)
        self.label_about = QLabel("Fresh Void — fresh sound from the Void\nКастомный музыкальный плеер на Python и PySide6.\nСоздатели: Kvinkxerli и Kniewew")
        self.label_about.setStyleSheet(PAGE_STYLE)
        self.label_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lao.addWidget(self.label_about)
        self.repo_link = QLabel(
            '<a href="https://github.com/Kvinkxerli/Fresh-void" '
            'style="color: #6cb4ff; text-decoration: none;">'
            "https://github.com/Kvinkxerli/Fresh-void</a>"
        )
        self.repo_link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lao.addWidget(self.repo_link)
        lao.addStretch(2)
        self.repo_link.setOpenExternalLinks(True)
        self.label_about_hint = QLabel("F11 — полный экран · Ctrl+F — поиск")
        self.label_about_hint.setStyleSheet("color:#7a7a85; font-size:13px; background:transparent;")
        self.label_about_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lao.addWidget(self.label_about_hint)
        lao.addStretch(2)
        self.stacked_pages.addWidget(self.page_about)

        # Account
        self.page_account = QWidget()
        lac = QVBoxLayout(self.page_account)
        lac.setContentsMargins(24, 24, 24, 24); lac.setSpacing(10); lac.addStretch(1)
        self.label_account = QLabel(); self.label_account.setStyleSheet(PAGE_STYLE)
        self.label_account.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lac.addWidget(self.label_account)
        self.label_account_stats = QLabel("Треков: 0 · В избранном: 0")
        self.label_account_stats.setStyleSheet("color:#9e9e9e; font-size:13px; background:transparent;")
        self.label_account_stats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lac.addWidget(self.label_account_stats)
        self.btn_logout = QPushButton("Выйти из аккаунта")
        self.btn_logout.setObjectName("btn_logout")
        self.btn_logout.setMinimumSize(QSize(220, 44))
        self.btn_logout.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)
        lac.addWidget(self.btn_logout, 0, Qt.AlignmentFlag.AlignHCenter)
        lac.addStretch(2)
        self.stacked_pages.addWidget(self.page_account)

        self.layout_content.addWidget(self.stacked_pages)
        self.layout_body.addWidget(self.content_area, 1)
        self.layout_body.setStretch(0, 0); self.layout_body.setStretch(1, 1)
        self.layout_main.addWidget(self.body_container, 1)

        # --- player bar ---
        self.player_bar = QFrame(self.centralwidget)
        self.player_bar.setObjectName("player_bar")
        self.player_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.player_bar.setFixedHeight(self.PLAYER_HEIGHT)
        self.player_bar.setStyleSheet(PLAYER_BAR_STYLE)
        self.player_bar.setFrameShape(QFrame.Shape.StyledPanel)
        self.gridLayout = QGridLayout(self.player_bar)
        self.gridLayout.setContentsMargins(10, 6, 10, 6)
        self.gridLayout.setHorizontalSpacing(8); self.gridLayout.setVerticalSpacing(4)
        self.gridLayout.setColumnStretch(1, 1); self.gridLayout.setColumnStretch(3, 1)
        self.gridLayout.setColumnMinimumWidth(1, 170); self.gridLayout.setColumnMinimumWidth(3, 110)

        lp = QWidget(); lp.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lpl = QHBoxLayout(lp); lpl.setSpacing(12); lpl.setContentsMargins(0, 0, 0, 0)
        self.label_cover = QLabel(); self.label_cover.setFixedSize(56, 56)
        self.label_cover.setStyleSheet("background-color: #2b2b2b; border-radius: 6px;")
        self.label_cover.setScaledContents(True); self.label_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lpl.addWidget(self.label_cover)
        ttp = QWidget(); ttp.setMaximumWidth(240)
        ttl = QVBoxLayout(ttp); ttl.setSpacing(2); ttl.setContentsMargins(0, 0, 0, 0); ttl.addStretch()
        self.label_title = QLabel("Название трека")
        self.label_title.setStyleSheet("font-size:14px; font-weight:bold; color:#ffffff;")
        ttl.addWidget(self.label_title)
        self.label_artist = QLabel("Исполнитель")
        self.label_artist.setStyleSheet("font-size:12px; color:#9e9e9e;")
        ttl.addWidget(self.label_artist)
        ttl.addStretch()
        lpl.addWidget(ttp); lpl.addStretch()
        self.gridLayout.addWidget(lp, 1, 1, 3, 1)

        cp = QWidget(); cp.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        cpl = QHBoxLayout(cp); cpl.setSpacing(12); cpl.setContentsMargins(0, 0, 0, 0)
        cl = QWidget(); cl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        cll = QHBoxLayout(cl); cll.setSpacing(8); cll.setContentsMargins(0, 0, 0, 0)
        self.btn_like = QPushButton(); self.btn_like.setFixedSize(40, 40)
        self.btn_like.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_like.setStyleSheet(GHOST_BTN_STYLE)
        self.btn_like.setIcon(QIcon(":/icons/icons/favorite_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_like.setIconSize(QSize(24, 24)); self.btn_like.setCheckable(True)
        cll.addWidget(self.btn_like)
        self.btn_shuffle = QPushButton(); self.btn_shuffle.setFixedSize(40, 40)
        self.btn_shuffle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_shuffle.setStyleSheet(GHOST_BTN_STYLE)
        self.btn_shuffle.setIcon(QIcon(":/icons/icons/shuffle_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_shuffle.setIconSize(QSize(24, 24)); self.btn_shuffle.setCheckable(True)
        cll.addWidget(self.btn_shuffle)
        cpl.addWidget(cl)

        pb = QWidget(); pb.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        pbl = QHBoxLayout(pb); pbl.setSpacing(12); pbl.setContentsMargins(0, 0, 0, 0)
        self.btn_prev = QPushButton(); self.btn_prev.setFixedSize(40, 40)
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_prev.setIcon(QIcon(":/icons/icons/arrow_back_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_prev.setIconSize(QSize(24, 24))
        pbl.addWidget(self.btn_prev)
        self.btn_play = QPushButton(); self.btn_play.setFixedSize(48, 48)
        self.btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play.setStyleSheet(PLAY_BTN_STYLE)
        self.btn_play.setIcon(QIcon(":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_play.setIconSize(QSize(28, 28))
        pbl.addWidget(self.btn_play)
        self.btn_next = QPushButton(); self.btn_next.setFixedSize(40, 40)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_next.setIcon(QIcon(":/icons/icons/arrow_forward_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_next.setIconSize(QSize(24, 24))
        pbl.addWidget(self.btn_next)
        cpl.addWidget(pb)

        cr = QWidget(); cr.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        crl = QHBoxLayout(cr); crl.setSpacing(8); crl.setContentsMargins(0, 0, 0, 0)
        self.btn_repeat = QPushButton(); self.btn_repeat.setFixedSize(40, 40)
        self.btn_repeat.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_repeat.setIcon(QIcon(":/icons/icons/repeat_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_repeat.setIconSize(QSize(24, 24)); self.btn_repeat.setCheckable(True)
        crl.addWidget(self.btn_repeat)
        self.btn_dislike = QPushButton(); self.btn_dislike.setFixedSize(40, 40)
        self.btn_dislike.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dislike.setIcon(QIcon(":/icons/icons/heart_minus_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_dislike.setIconSize(QSize(24, 24)); self.btn_dislike.setCheckable(True)
        crl.addWidget(self.btn_dislike)
        cpl.addWidget(cr)
        self.gridLayout.addWidget(cp, 1, 2, 3, 1)

        rp = QWidget(); rp.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        rpl = QHBoxLayout(rp); rpl.setSpacing(0); rpl.setContentsMargins(0, 0, 0, 0)
        vqp = QWidget()
        vql = QHBoxLayout(vqp); vql.setSpacing(8); vql.setContentsMargins(0, 0, 0, 0); vql.addStretch()
        self.btn_add_to_playlist = QPushButton(); self.btn_add_to_playlist.setFixedSize(40, 40)
        self.btn_add_to_playlist.setObjectName("btn_add_to_playlist")
        self.btn_add_to_playlist.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add_to_playlist.setToolTip("Добавить в плейлист")
        _icon_add = QIcon(":/icons/icons/playlist_add_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg")
        if _icon_add.isNull():
            self.btn_add_to_playlist.setText("＋")
        else:
            self.btn_add_to_playlist.setIcon(_icon_add)
        self.btn_add_to_playlist.setIconSize(QSize(24, 24))
        vql.addWidget(self.btn_add_to_playlist)
        self.btn_lyrics = QPushButton(); self.btn_lyrics.setFixedSize(40, 40)
        self.btn_lyrics.setObjectName("btn_lyrics")
        self.btn_lyrics.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lyrics.setIcon(QIcon(":/icons/icons/queue_music_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_lyrics.setIconSize(QSize(24, 24))
        self.btn_lyrics.setToolTip("Текст песни")
        vql.addWidget(self.btn_lyrics)
        self.slider_volume = QSlider(Qt.Orientation.Vertical)
        self.slider_volume.setObjectName("slider_volume")
        self.slider_volume.setMaximumSize(QSize(24, 64))
        self.slider_volume.setStyleSheet(VOLUME_STYLE)
        self.slider_volume.setRange(0, 100)
        vql.addWidget(self.slider_volume)
        rpl.addWidget(vqp)
        self.gridLayout.addWidget(rp, 1, 3, 3, 1)

        pr = QHBoxLayout(); pr.setSpacing(8); pr.setContentsMargins(0, 0, 0, 0)
        self.label_time_current = QLabel("0:00")
        self.label_time_current.setStyleSheet(TIME_STYLE)
        self.label_time_current.setMinimumWidth(34)
        self.label_time_current.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        pr.addWidget(self.label_time_current)
        self.horizontalSliderProgress = QSlider(Qt.Orientation.Horizontal)
        self.horizontalSliderProgress.setObjectName("horizontalSliderProgress")
        self.horizontalSliderProgress.setFixedHeight(6)
        self.horizontalSliderProgress.setStyleSheet(PROGRESS_STYLE)
        self.horizontalSliderProgress.setRange(0, 0)
        pr.addWidget(self.horizontalSliderProgress, 1)
        self.label_time_total = QLabel("0:00")
        self.label_time_total.setStyleSheet(TIME_STYLE)
        self.label_time_total.setMinimumWidth(34)
        self.label_time_total.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        pr.addWidget(self.label_time_total)
        self.gridLayout.addLayout(pr, 0, 1, 1, 3)

        self.layout_main.addWidget(self.player_bar, 0)

        # --- Now Playing ---
        self.np_overlay = QFrame(self.centralwidget)
        self.np_overlay.setObjectName("np_overlay")
        self.np_overlay.setStyleSheet(NP_STYLE)
        self.np_overlay.hide()
        np_root = QVBoxLayout(self.np_overlay)
        np_root.setContentsMargins(24, 14, 24, 22); np_root.setSpacing(12)

        np_hdr = QHBoxLayout(); np_hdr.setSpacing(8)
        self.btn_np_close = QPushButton("▼")
        self.btn_np_close.setObjectName("btn_np_close")
        self.btn_np_close.setFixedSize(40, 40)
        self.btn_np_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_np_close.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_np_close.setToolTip("Свернуть плеер (Esc)")
        np_hdr.addWidget(self.btn_np_close)
        np_hdr.addStretch()
        self.label_np_header = QLabel("Сейчас играет")
        self.label_np_header.setObjectName("label_np_header")
        np_hdr.addWidget(self.label_np_header)
        np_hdr.addStretch()
        self.btn_np_lyrics = QPushButton()
        self.btn_np_lyrics.setObjectName("btn_np_lyrics")
        self.btn_np_lyrics.setCheckable(True)
        self.btn_np_lyrics.setFixedSize(40, 40)
        self.btn_np_lyrics.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_np_lyrics.setStyleSheet(GHOST_BTN_STYLE)
        self.btn_np_lyrics.setIcon(QIcon(":/icons/icons/queue_music_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_np_lyrics.setIconSize(QSize(24, 24))
        self.btn_np_lyrics.setToolTip("Показать / скрыть текст песни")
        np_hdr.addWidget(self.btn_np_lyrics)
        np_root.addLayout(np_hdr)

        np_body = QHBoxLayout(); np_body.setSpacing(28)
        np_body.addStretch(1)

        np_center = QWidget(); np_center.setMaximumWidth(480)
        npc = QVBoxLayout(np_center); npc.setSpacing(10); npc.setContentsMargins(0, 0, 0, 0)
        npc.addStretch(1)
        self.np_label_cover = QLabel()
        self.np_label_cover.setFixedSize(self.NP_COVER_SIZE, self.NP_COVER_SIZE)
        self.np_label_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.np_label_cover.setStyleSheet("background: transparent;")
        npc.addWidget(self.np_label_cover, 0, Qt.AlignmentFlag.AlignHCenter)
        npc.addSpacing(8)
        self.np_label_title = QLabel("Название трека")
        self.np_label_title.setObjectName("np_label_title")
        self.np_label_title.setWordWrap(True)
        self.np_label_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        npc.addWidget(self.np_label_title)
        self.np_label_artist = QLabel("Исполнитель")
        self.np_label_artist.setObjectName("np_label_artist")
        self.np_label_artist.setAlignment(Qt.AlignmentFlag.AlignCenter)
        npc.addWidget(self.np_label_artist)
        self.np_genre = QLabel("")
        self.np_genre.setObjectName("np_genre")
        self.np_genre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.np_genre.hide()
        npc.addWidget(self.np_genre, 0, Qt.AlignmentFlag.AlignHCenter)
        npc.addSpacing(6)

        np_pr = QHBoxLayout(); np_pr.setSpacing(8)
        self.np_label_time_current = QLabel("0:00")
        self.np_label_time_current.setStyleSheet(TIME_STYLE)
        self.np_label_time_current.setMinimumWidth(34)
        self.np_label_time_current.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        np_pr.addWidget(self.np_label_time_current)
        self.np_slider_progress = QSlider(Qt.Orientation.Horizontal)
        self.np_slider_progress.setObjectName("np_slider_progress")
        self.np_slider_progress.setFixedHeight(14)
        self.np_slider_progress.setStyleSheet(NP_PROGRESS_STYLE)
        self.np_slider_progress.setRange(0, 0)
        np_pr.addWidget(self.np_slider_progress, 1)
        self.np_label_time_total = QLabel("0:00")
        self.np_label_time_total.setStyleSheet(TIME_STYLE)
        self.np_label_time_total.setMinimumWidth(34)
        self.np_label_time_total.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        np_pr.addWidget(self.np_label_time_total)
        npc.addLayout(np_pr)
        npc.addSpacing(4)

        np_ctrl = QHBoxLayout(); np_ctrl.setSpacing(12)
        self.np_btn_like = QPushButton(); self.np_btn_like.setFixedSize(40, 40)
        self.np_btn_like.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_like.setStyleSheet(GHOST_BTN_STYLE)
        self.np_btn_like.setIcon(QIcon(":/icons/icons/favorite_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_like.setIconSize(QSize(24, 24)); self.np_btn_like.setCheckable(True)
        np_ctrl.addWidget(self.np_btn_like)
        self.np_btn_shuffle = QPushButton(); self.np_btn_shuffle.setFixedSize(40, 40)
        self.np_btn_shuffle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_shuffle.setStyleSheet(GHOST_BTN_STYLE)
        self.np_btn_shuffle.setIcon(QIcon(":/icons/icons/shuffle_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_shuffle.setIconSize(QSize(24, 24)); self.np_btn_shuffle.setCheckable(True)
        np_ctrl.addWidget(self.np_btn_shuffle)
        self.np_btn_prev = QPushButton(); self.np_btn_prev.setFixedSize(40, 40)
        self.np_btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_prev.setStyleSheet(ROUND_BTN_STYLE)
        self.np_btn_prev.setIcon(QIcon(":/icons/icons/arrow_back_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_prev.setIconSize(QSize(24, 24))
        np_ctrl.addWidget(self.np_btn_prev)
        self.np_btn_play = QPushButton(); self.np_btn_play.setFixedSize(48, 48)
        self.np_btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_play.setStyleSheet(PLAY_BTN_STYLE)
        self.np_btn_play.setIcon(QIcon(":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_play.setIconSize(QSize(28, 28))
        np_ctrl.addWidget(self.np_btn_play)
        self.np_btn_next = QPushButton(); self.np_btn_next.setFixedSize(40, 40)
        self.np_btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_next.setStyleSheet(ROUND_BTN_STYLE)
        self.np_btn_next.setIcon(QIcon(":/icons/icons/arrow_forward_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_next.setIconSize(QSize(24, 24))
        np_ctrl.addWidget(self.np_btn_next)
        self.np_btn_repeat = QPushButton(); self.np_btn_repeat.setFixedSize(40, 40)
        self.np_btn_repeat.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_repeat.setStyleSheet(GHOST_BTN_STYLE)
        self.np_btn_repeat.setIcon(QIcon(":/icons/icons/repeat_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_repeat.setIconSize(QSize(24, 24)); self.np_btn_repeat.setCheckable(True)
        np_ctrl.addWidget(self.np_btn_repeat)
        self.np_btn_dislike = QPushButton(); self.np_btn_dislike.setFixedSize(40, 40)
        self.np_btn_dislike.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_dislike.setStyleSheet(GHOST_BTN_STYLE)
        self.np_btn_dislike.setIcon(QIcon(":/icons/icons/heart_minus_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.np_btn_dislike.setIconSize(QSize(24, 24)); self.np_btn_dislike.setCheckable(True)
        np_ctrl.addWidget(self.np_btn_dislike)
        npc.addLayout(np_ctrl)
        npc.addSpacing(6)

        np_vol = QHBoxLayout(); np_vol.setSpacing(8)
        np_vol.addStretch()
        self.np_label_volume = QLabel("Громкость")
        self.np_label_volume.setStyleSheet(TIME_STYLE)
        np_vol.addWidget(self.np_label_volume)
        self.np_slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.np_slider_volume.setObjectName("np_slider_volume")
        self.np_slider_volume.setFixedSize(160, 14)
        self.np_slider_volume.setStyleSheet(NP_VOLUME_STYLE)
        self.np_slider_volume.setRange(0, 100)
        np_vol.addWidget(self.np_slider_volume)
        np_vol.addStretch()
        npc.addLayout(np_vol)

        np_add = QHBoxLayout(); np_add.setSpacing(8)
        np_add.addStretch()
        self.np_btn_add = QPushButton(); self.np_btn_add.setFixedSize(40, 40)
        self.np_btn_add.setObjectName("np_btn_add")
        self.np_btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.np_btn_add.setStyleSheet(GHOST_BTN_STYLE)
        self.np_btn_add.setToolTip("Добавить в плейлист")
        if _icon_add.isNull():
            self.np_btn_add.setText("＋")
        else:
            self.np_btn_add.setIcon(_icon_add)
        self.np_btn_add.setIconSize(QSize(24, 24))
        np_add.addWidget(self.np_btn_add)
        np_add.addStretch()
        npc.addLayout(np_add)
        npc.addStretch(2)
        np_body.addWidget(np_center, 0)

        self.np_lyrics_panel = QFrame()
        self.np_lyrics_panel.setObjectName("np_lyrics_panel")
        self.np_lyrics_panel.setMinimumWidth(0)
        self.np_lyrics_panel.setMaximumWidth(0)
        npl = QVBoxLayout(self.np_lyrics_panel)
        npl.setContentsMargins(18, 16, 18, 16); npl.setSpacing(12)
        self.np_lyrics_header = QLabel("Текст песни")
        self.np_lyrics_header.setObjectName("np_lyrics_header")
        npl.addWidget(self.np_lyrics_header)
        self.np_lyrics_scroll = QScrollArea()
        self.np_lyrics_scroll.setObjectName("np_lyrics_scroll")
        self.np_lyrics_scroll.setWidgetResizable(True)
        self.np_lyrics_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.np_lyrics_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.np_lyrics_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.np_lyrics_scroll.viewport().setAutoFillBackground(False)
        self.np_lyrics_text = QLabel()
        self.np_lyrics_text.setWordWrap(True)
        self.np_lyrics_text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.np_lyrics_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.np_lyrics_text.setContentsMargins(2, 2, 10, 2)
        self.np_lyrics_scroll.setWidget(self.np_lyrics_text)
        npl.addWidget(self.np_lyrics_scroll, 1)
        self.np_lyrics_panel.hide()
        np_body.addWidget(self.np_lyrics_panel, 0)

        np_body.addStretch(1)
        np_root.addLayout(np_body, 1)

        for b in (self.btn_np_close, self.btn_np_lyrics, self.np_btn_like, self.np_btn_shuffle,
                  self.np_btn_prev, self.np_btn_play, self.np_btn_next, self.np_btn_repeat,
                  self.np_btn_dislike, self.np_btn_add):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        MainWindow.setCentralWidget(self.centralwidget)
        self.retranslateUi(MainWindow)
        self.stacked_pages.setCurrentIndex(0)
        QMetaObject.connectSlotsByName(MainWindow)

    def retranslateUi(self, MainWindow):
        _tr = QCoreApplication.translate
        MainWindow.setWindowTitle(_tr("MainWindow", "Fresh Void", None))
        self.label_brand.setText(_tr("MainWindow", "Fresh Void", None))
        self.btn_toggle_sidebar.setToolTip(_tr("MainWindow", "Свернуть / развернуть меню", None))
        self.btn_toggle_sidebar.setText("<")
        self.btn_nav_home.setText(_tr("MainWindow", "Главная", None))
        self.btn_nav_playlists.setText(_tr("MainWindow", "Плейлисты", None))
        self.btn_nav_admin.setText(_tr("MainWindow", "Админ-панель", None))
        self.lineEdit.setPlaceholderText(_tr("MainWindow", "   Поиск", None))
        self.btn_about.setText(_tr("MainWindow", "О программе", None))
        self.btn_account.setText(_tr("MainWindow", "Аккаунт", None))
        self.label_home_header.setText(_tr("MainWindow", "Свежая волна", None))


# ===========================================================================
#  Настройки
# ===========================================================================
SETTINGS_FILE = "settings.json"

settings_var = {
    "resolution": {"w": 0, "h": 0},
    "Login_info": {"username": "none", "password": "none", "mail": "none"},
    "player": {"volume": 70, "shuffle": False, "repeat": False},
    "sidebar": {"collapsed": False},
}


def upload_userinfo():
    if not os.path.exists(SETTINGS_FILE):
        return
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        for section in settings_var:
            if isinstance(loaded.get(section), dict):
                settings_var[section].update(loaded[section])
    except Exception:
        pass


def save_userinfo():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings_var, f, ensure_ascii=False, indent=4)
    except Exception:
        pass


upload_userinfo()

#  БД
def zapros_to_bd(zapros, params=None, fetch=True):
    conn = None
    cur = None
    try:
        conn = psycopg2.connect(
            user="postgres", password="1111", host="127.0.0.1", port="5432", database="fresh_void"
        )
        cur = conn.cursor()
        if params is not None:
            cur.execute(zapros, params)
        else:
            cur.execute(zapros)
        if fetch:
            rows = cur.fetchall()
            conn.commit()
            return rows
        conn.commit()
        return True
    except Exception as error:
        if conn:
            conn.rollback()
        print(f"Ошибка при работе с PostgreSQL: {error}")
        return None
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


def get_current_user_id(username):
    res = zapros_to_bd("SELECT id FROM users WHERE username = %s", (username,), True)
    return res[0][0] if res else None


def get_user_role(user_id):
    if not user_id:
        return None
    res = zapros_to_bd("SELECT status FROM users WHERE id = %s", (user_id,), True)
    return res[0][0] if res else None


def get_user_playlists(user_id):
    return zapros_to_bd("SELECT id, title FROM playlists WHERE user_id = %s ORDER BY id", (user_id,), True) or []


def get_user_likes(user_id):
    if not user_id:
        return set()
    rows = zapros_to_bd("SELECT track_id FROM likes WHERE user_id = %s", (user_id,), True) or []
    return {r[0] for r in rows}


def get_user_dislikes(user_id):
    if not user_id:
        return set()
    rows = zapros_to_bd("SELECT track_id FROM dislikes WHERE user_id = %s", (user_id,), True) or []
    return {r[0] for r in rows}


# ===========================================================================
#  HomeWindow
# ===========================================================================
class HomeWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, username=None):
        super().__init__()
        upload_userinfo()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowIcon(QIcon('icons/fresh_void.ico'))
        self.init_tray()
        self.player = AudioPlayer(self)

        self._track_files = []
        self._track_meta = []
        self._current_track_idx = -1
        self._is_seeking = False
        self._current_playlist_id = None
        self._current_playlist_title = ""
        self._shuffle_order = None
        self._shuffle_pos = -1
        self._auto_nexting = False
        self._sidebar_collapsed = False
        self._sidebar_anim = None
        self._np_anim = None
        self._lyrics_anim = None
        self._admin_audio_path = None
        self._admin_cover_path = None

        self.username = username or settings_var["Login_info"]["username"]
        self.user_id = get_current_user_id(self.username) if self.username not in ("", "none", None) else None
        self.user_role = get_user_role(self.user_id)
        self.is_admin = (self.user_role == "admin")

        self.liked_ids = get_user_likes(self.user_id)
        self.disliked_ids = get_user_dislikes(self.user_id)

        self._np_effect = QGraphicsOpacityEffect(self.ui.np_overlay)
        self._np_effect.setOpacity(0.0)
        self.ui.np_overlay.setGraphicsEffect(self._np_effect)

        self._icon_play = QIcon(":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg")
        self._icon_pause = QIcon(":/icons/icons/pause_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg")

        self._nav_items = [
            (self.ui.btn_nav_home, "Главная", "Г", self.ui.page_home),
            (self.ui.btn_nav_playlists, "Плейлисты", "П", self.ui.page_playlists),
        ]
        if self.is_admin:
            self.ui.btn_nav_admin.setVisible(True)
            self._nav_items.append((self.ui.btn_nav_admin, "Админ-панель", "АД", self.ui.page_admin))
        self._nav_items += [
            (self.ui.btn_about, "О программе", "О", self.ui.page_about),
            (self.ui.btn_account, "Аккаунт", "А", self.ui.page_account),
        ]

        self._load_tracks()
        self._connect_signals()
        self._restore_state()
        self._load_resolution()
        self.ui.label_cover.setPixmap(default_cover())

    def _current_list(self):
        return self.ui.listWidget if self._current_playlist_id is None else self.ui.listPlaylistTracks

    def _load_tracks(self, playlist_id=None):
        self._current_playlist_id = playlist_id
        lw = self._current_list()

        if playlist_id is None:
            db_tracks = zapros_to_bd(
                "SELECT t.id, t.title, t.audio_file, t.covers_file, u.username, t.genre, t.lyrics "
                "FROM tracks t JOIN users u ON t.artist_id = u.id", (), True
            ) or []
        elif playlist_id == LIKES_PLAYLIST:
            db_tracks = zapros_to_bd(
                "SELECT t.id, t.title, t.audio_file, t.covers_file, u.username, t.genre, t.lyrics "
                "FROM likes l JOIN tracks t ON l.track_id = t.id JOIN users u ON t.artist_id = u.id "
                "WHERE l.user_id = %s ORDER BY l.id", (self.user_id,), True
            ) or []
        else:
            db_tracks = zapros_to_bd(
                "SELECT t.id, t.title, t.audio_file, t.covers_file, u.username, t.genre, t.lyrics "
                "FROM playlist_tracks pt JOIN tracks t ON pt.track_id = t.id JOIN users u ON t.artist_id = u.id "
                "WHERE pt.playlist_id = %s ORDER BY pt.id", (playlist_id,), True
            ) or []

        db_tracks.sort(key=lambda x: (x[1] or "").lower())
        lw.clear()
        self._track_files = []
        self._track_meta = []

        for row in db_tracks:
            track_id, title, audio_file, cover_file, artist, genre, lyrics = row
            if track_id in self.disliked_ids and playlist_id is None:
                continue
            if not os.path.isfile(os.path.join(MUSIC_DIR, audio_file)):
                continue

            idx = len(self._track_files)
            self._track_files.append(audio_file)
            name = title or os.path.splitext(audio_file)[0]

            cover_pm = None
            if cover_file and os.path.isfile(os.path.join(COVERS_DIR, cover_file)):
                pm = QPixmap(os.path.join(COVERS_DIR, cover_file))
                if not pm.isNull():
                    cover_pm = pm
            if cover_pm is None:
                c1, c2 = COVER_COLORS[idx % len(COVER_COLORS)]
                initials = "".join(w[0] for w in name.split()[:2]).upper() or "?"
                cover_pm = render_cover(c1, c2, initials)

            self._track_meta.append({
                "id": track_id, "file": audio_file, "title": name,
                "artist": artist or "Неизвестен", "genre": genre or "",
                "lyrics": lyrics or "", "cover": cover_pm,
                "liked": track_id in self.liked_ids, "disliked": track_id in self.disliked_ids,
            })

            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, idx)
            item.setIcon(QIcon(cover_pm.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
            lw.addItem(item)

        self._update_likes_count()
        self._sync_like_buttons()

        if settings_var["player"].get("shuffle"):
            self._build_shuffle_order()

        if playlist_id is None:
            self.apply_filter()

    def init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(QIcon('icons/fresh_void.ico'))
        self.tray_icon.setToolTip("Fresh Void")
        menu = QMenu()
        show_action = QAction("Показать окно", self)
        show_action.triggered.connect(self.show_window)
        menu.addAction(show_action)

        quit_action = QAction("Выход", self)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(quit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.show()


    def show_window(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        self.tray_icon.hide()
        QApplication.quit()

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window()

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def _connect_signals(self):
        ui = self.ui
        ui.btn_toggle_sidebar.clicked.connect(self.toggle_sidebar)
        for btn, _, _, page in self._nav_items:
            btn.clicked.connect(lambda _, p=page: self.show_page(p))

        ui.pushButton.clicked.connect(self._on_search)
        ui.lineEdit.returnPressed.connect(self._on_search)
        ui.lineEdit.textChanged.connect(lambda _: self.apply_filter())

        ui.listWidget.itemClicked.connect(self._on_item_clicked)
        ui.listPlaylistTracks.itemClicked.connect(self._on_item_clicked)
        ui.label_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        ui.label_cover.installEventFilter(self)
        ui.btn_lyrics.clicked.connect(lambda: self.open_now_playing(with_lyrics=True))

        ui.btn_play.clicked.connect(self.player.toggle_play_pause)
        ui.btn_prev.clicked.connect(self._on_prev)
        ui.btn_next.clicked.connect(self._on_next)
        ui.slider_volume.valueChanged.connect(self._on_volume_changed)
        ui.horizontalSliderProgress.sliderPressed.connect(lambda: setattr(self, "_is_seeking", True))
        ui.horizontalSliderProgress.sliderReleased.connect(self._on_seek_released)

        ui.btn_shuffle.toggled.connect(self._on_shuffle)
        ui.btn_repeat.toggled.connect(self._on_repeat)
        ui.btn_like.toggled.connect(self._on_like)
        ui.btn_dislike.toggled.connect(self._on_dislike)
        ui.btn_add_to_playlist.clicked.connect(self._on_add_button)
        ui.btn_logout.clicked.connect(self._on_logout)

        ui.btn_np_close.clicked.connect(self.close_now_playing)
        ui.btn_np_lyrics.toggled.connect(self._apply_lyrics_panel)
        ui.np_btn_play.clicked.connect(self.player.toggle_play_pause)
        ui.np_btn_prev.clicked.connect(self._on_prev)
        ui.np_btn_next.clicked.connect(self._on_next)
        ui.np_btn_shuffle.toggled.connect(self._on_shuffle)
        ui.np_btn_repeat.toggled.connect(self._on_repeat)
        ui.np_btn_like.toggled.connect(self._on_like)
        ui.np_btn_dislike.toggled.connect(self._on_dislike)
        ui.np_btn_add.clicked.connect(self._on_add_button)
        ui.np_slider_volume.valueChanged.connect(self._on_volume_changed)
        ui.np_slider_progress.sliderPressed.connect(lambda: setattr(self, "_is_seeking", True))
        ui.np_slider_progress.sliderReleased.connect(self._on_seek_released)

        ui.btn_nav_playlists.clicked.connect(self._load_playlists_list)
        ui.btn_create_playlist.clicked.connect(self._on_create_playlist)
        ui.listPlaylists.itemClicked.connect(self._on_playlist_clicked)
        ui.btn_back_to_playlists.clicked.connect(lambda: self.show_page(ui.page_playlists))

        ui.listWidget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        ui.listWidget.customContextMenuRequested.connect(self._on_track_menu)
        ui.listPlaylistTracks.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        ui.listPlaylistTracks.customContextMenuRequested.connect(self._on_playlist_track_menu)
        ui.listPlaylists.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        ui.listPlaylists.customContextMenuRequested.connect(self._on_playlists_menu)

        ui.btn_admin_audio.clicked.connect(self._on_admin_select_audio)
        ui.btn_admin_cover.clicked.connect(self._on_admin_select_cover)
        ui.btn_admin_submit.clicked.connect(self._on_admin_submit)

        self.player.position_changed.connect(self._on_position_from_player)
        self.player.duration_changed.connect(self._on_duration_from_player)
        self.player.state_changed.connect(self._on_state_from_player)

    def _restore_state(self):
        cfg = settings_var["player"]
        self._on_volume_changed(int(cfg.get("volume", 70)))
        self._sync_toggle_pair(bool(cfg.get("shuffle")), self.ui.btn_shuffle, self.ui.np_btn_shuffle)
        self._sync_toggle_pair(bool(cfg.get("repeat")), self.ui.btn_repeat, self.ui.np_btn_repeat)
        if cfg.get("shuffle") and self._track_files:
            self._build_shuffle_order()
        self._apply_sidebar(bool(settings_var["sidebar"].get("collapsed")), animate=False)
        self._refresh_account()
        self.show_page(self.ui.page_home)

    # --- Сайдбар ---
    def toggle_sidebar(self):
        self._apply_sidebar(not self._sidebar_collapsed)
        settings_var["sidebar"]["collapsed"] = self._sidebar_collapsed
        save_userinfo()

    def _apply_sidebar(self, collapsed, animate=True):
        self._sidebar_collapsed = collapsed
        ui = self.ui
        width = ui.SIDEBAR_COLLAPSED if collapsed else ui.SIDEBAR_EXPANDED

        if self._sidebar_anim:
            self._sidebar_anim.stop()
        if animate and self.isVisible():
            group = QParallelAnimationGroup(self)
            for prop in (b"minimumWidth", b"maximumWidth"):
                a = QPropertyAnimation(ui.sidebar, prop)
                a.setDuration(180)
                a.setStartValue(ui.sidebar.width())
                a.setEndValue(width)
                a.setEasingCurve(QEasingCurve.Type.OutCubic)
                group.addAnimation(a)
            self._sidebar_anim = group
            group.start()
        else:
            ui.sidebar.setMinimumWidth(width)
            ui.sidebar.setMaximumWidth(width)

        ui.btn_toggle_sidebar.setText(">" if collapsed else "<")
        ui.label_brand.setText("FV" if collapsed else "Fresh Void")
        ui.frameSearch.setVisible(not collapsed)
        for btn, full, short, _ in self._nav_items:
            btn.setText(short if collapsed else full)
            btn.setToolTip(full)
            btn.setProperty("collapsed", collapsed)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def show_page(self, page):
        if page is self.ui.page_home and self._current_playlist_id is not None:
            self._load_tracks()
        self.ui.stacked_pages.setCurrentWidget(page)

    # --- Поиск ---
    def _on_search(self):
        self.show_page(self.ui.page_home)
        self.apply_filter()

    def apply_filter(self):
        q = self.ui.lineEdit.text().strip().lower()
        visible = 0
        for row in range(self.ui.listWidget.count()):
            item = self.ui.listWidget.item(row)
            ok = (not q) or (q in item.text().lower())
            item.setHidden(not ok)
            if ok:
                visible += 1
        base = f"Поиск: «{q}»" if q else "Свежая волна"
        self.ui.label_home_header.setText(f"{base} · {visible}")

    # --- Треки ---
    def _on_item_clicked(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if idx is not None:
            self._play_track_by_index(int(idx))

    def _play_track_by_index(self, idx):
        if not (0 <= idx < len(self._track_files)):
            return
        self._current_track_idx = idx
        meta = self._track_meta[idx]
        self.player.load_file(os.path.join(MUSIC_DIR, meta["file"]), auto_play=True)

        fm = QFontMetrics(self.ui.label_title.font())
        self.ui.label_title.setText(fm.elidedText(meta["title"], Qt.TextElideMode.ElideRight, 210))
        self.ui.label_artist.setText(fm.elidedText(meta["artist"], Qt.TextElideMode.ElideRight, 210))
        self.ui.label_cover.setPixmap(meta["cover"].scaled(56, 56, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self._current_list().setCurrentRow(idx)

        self._sync_like_buttons()
        self._sync_now_playing_track()

        if self._shuffle_order and idx in self._shuffle_order:
            self._shuffle_pos = self._shuffle_order.index(idx)

    def _on_prev(self):
        if not self._track_files:
            return
        if self._shuffle_order:
            self._shuffle_pos = (self._shuffle_pos - 1) % len(self._shuffle_order)
            self._play_track_by_index(self._shuffle_order[self._shuffle_pos])
        else:
            if self._current_track_idx > 0:
                self._play_track_by_index(self._current_track_idx - 1)
            elif settings_var["player"]["repeat"]:
                self._play_track_by_index(len(self._track_files) - 1)

    def _on_next(self):
        if not self._track_files:
            return
        if self._shuffle_order:
            self._shuffle_pos = (self._shuffle_pos + 1) % len(self._shuffle_order)
            self._play_track_by_index(self._shuffle_order[self._shuffle_pos])
        else:
            if self._current_track_idx < len(self._track_files) - 1:
                self._play_track_by_index(self._current_track_idx + 1)
            elif settings_var["player"]["repeat"]:
                self._play_track_by_index(0)

    def _build_shuffle_order(self):
        if not self._track_files:
            self._shuffle_order = []
            self._shuffle_pos = -1
            return
        order = list(range(len(self._track_files)))
        random.shuffle(order)
        if self._current_track_idx in order:
            order.remove(self._current_track_idx)
            order.insert(0, self._current_track_idx)
        self._shuffle_order = order
        self._shuffle_pos = 0

    # --- Плейлисты ---
    def _load_playlists_list(self):
        lw = self.ui.listPlaylists
        lw.clear()
        fav = QListWidgetItem(f"♥  Избранное · {len(self.liked_ids)}")
        fav.setData(Qt.ItemDataRole.UserRole, LIKES_PLAYLIST)
        fav.setData(Qt.ItemDataRole.UserRole + 1, "♥ Избранное")
        lw.addItem(fav)

        if not self.user_id:
            return
        playlists = get_user_playlists(self.user_id)
        for pl_id, pl_title in playlists:
            item = QListWidgetItem(f"♪  {pl_title}")
            item.setData(Qt.ItemDataRole.UserRole, pl_id)
            item.setData(Qt.ItemDataRole.UserRole + 1, pl_title)
            lw.addItem(item)
        self.ui.label_playlists_header.setText(f"Мои плейлисты · {len(playlists) + 1}")

    def _on_playlist_clicked(self, item):
        pl_id = item.data(Qt.ItemDataRole.UserRole)
        pl_title = item.data(Qt.ItemDataRole.UserRole + 1)
        if pl_id is None:
            return
        self._current_playlist_title = pl_title
        self._load_tracks(playlist_id=pl_id)
        self.ui.label_pl_detail_title.setText(f"{pl_title} · {len(self._track_files)}")
        self.ui.stacked_pages.setCurrentWidget(self.ui.page_playlist_detail)

    def _on_create_playlist(self):
        if not self.user_id:
            QMessageBox.warning(self, "Fresh Void", "Войдите в аккаунт.")
            return None
        title, ok = QInputDialog.getText(self, "Новый плейлист", "Название плейлиста:")
        if ok and title.strip():
            res = zapros_to_bd("INSERT INTO playlists (user_id, title) VALUES (%s, %s) RETURNING id", (self.user_id, title.strip()[:50]), True)
            self._load_playlists_list()
            return res[0][0] if res else None
        return None

    def _fill_playlist_menu(self, menu):
        if not self.user_id:
            menu.addAction("Войдите в аккаунт").setEnabled(False)
            return
        for pl_id, pl_title in get_user_playlists(self.user_id):
            menu.addAction(pl_title).setData(pl_id)
        menu.addSeparator()
        menu.addAction("＋ Новый плейлист…").setData("new")

    def _handle_add_action(self, action, track_id):
        if not action:
            return
        data = action.data()
        pl_id = self._on_create_playlist() if data == "new" else data
        if isinstance(pl_id, int):
            zapros_to_bd(
                "INSERT INTO playlist_tracks (playlist_id, track_id) "
                "SELECT %s, %s WHERE NOT EXISTS (SELECT 1 FROM playlist_tracks WHERE playlist_id = %s AND track_id = %s)",
                (pl_id, track_id, pl_id, track_id), False
            )

    def _on_add_button(self):
        if not (0 <= self._current_track_idx < len(self._track_meta)):
            return
        btn = self.sender() or self.ui.btn_add_to_playlist
        menu = QMenu(self)
        self._fill_playlist_menu(menu)
        act = menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
        self._handle_add_action(act, self._track_meta[self._current_track_idx]["id"])

    def _on_track_menu(self, pos):
        item = self.ui.listWidget.itemAt(pos)
        if not item:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        self._fill_playlist_menu(menu.addMenu("Добавить в плейлист"))
        act = menu.exec(self.ui.listWidget.viewport().mapToGlobal(pos))
        self._handle_add_action(act, self._track_meta[idx]["id"])

    def _on_playlist_track_menu(self, pos):
        item = self.ui.listPlaylistTracks.itemAt(pos)
        if not item or self._current_playlist_id is None:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        tid = self._track_meta[idx]["id"]
        menu = QMenu(self)
        act = menu.addAction("Убрать")
        if menu.exec(self.ui.listPlaylistTracks.viewport().mapToGlobal(pos)) is act:
            if self._current_playlist_id == LIKES_PLAYLIST:
                zapros_to_bd("DELETE FROM likes WHERE user_id = %s AND track_id = %s", (self.user_id, tid), False)
                self.liked_ids.discard(tid)
            else:
                zapros_to_bd("DELETE FROM playlist_tracks WHERE playlist_id = %s AND track_id = %s", (self._current_playlist_id, tid), False)
            self._load_tracks(self._current_playlist_id)

    def _on_playlists_menu(self, pos):
        item = self.ui.listPlaylists.itemAt(pos)
        if not item:
            return
        pl_id = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(pl_id, int):
            return
        menu = QMenu(self)
        act = menu.addAction("Удалить плейлист")
        if menu.exec(self.ui.listPlaylists.viewport().mapToGlobal(pos)) is act:
            zapros_to_bd("DELETE FROM playlist_tracks WHERE playlist_id = %s", (pl_id,), False)
            zapros_to_bd("DELETE FROM playlists WHERE id = %s", (pl_id,), False)
            self._load_playlists_list()

    # --- Now Playing ---
    def open_now_playing(self, with_lyrics=False):
        self._sync_now_playing_track()
        if with_lyrics:
            self.ui.btn_np_lyrics.setChecked(True)
        ov = self.ui.np_overlay
        ov.setGeometry(self.ui.centralwidget.rect())
        ov.show()
        ov.raise_()
        self._fade_overlay(True)

    def close_now_playing(self):
        if self.ui.np_overlay.isVisible():
            self._fade_overlay(False)

    def _fade_overlay(self, show):
        if self._np_anim:
            self._np_anim.stop()
        anim = QPropertyAnimation(self._np_effect, b"opacity", self)
        anim.setDuration(160)
        anim.setStartValue(self._np_effect.opacity())
        anim.setEndValue(1.0 if show else 0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        if not show:
            anim.finished.connect(self.ui.np_overlay.hide)
        self._np_anim = anim
        anim.start()

    def _sync_now_playing_track(self):
        ui = self.ui
        if 0 <= self._current_track_idx < len(self._track_meta):
            m = self._track_meta[self._current_track_idx]
            cover = m["cover"].scaled(ui.NP_COVER_SIZE, ui.NP_COVER_SIZE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            ui.np_label_cover.setPixmap(rounded_pixmap(cover, 18))
            ui.np_label_title.setText(m["title"])
            ui.np_label_artist.setText(m["artist"])
            ui.np_genre.setText(m["genre"])
            ui.np_genre.setVisible(bool(m["genre"]))
            ui.np_lyrics_text.setText(m["lyrics"] or "Текст песни не найден")

    def _apply_lyrics_panel(self, show):
        self._set_active(self.ui.btn_np_lyrics, show)
        panel = self.ui.np_lyrics_panel
        width = max(self.ui.LYRICS_MIN_WIDTH, min(self.ui.LYRICS_MAX_WIDTH, int(self.width() * 0.42))) if show else 0
        if self._lyrics_anim:
            self._lyrics_anim.stop()
        if show:
            panel.show()
        group = QParallelAnimationGroup(self)
        for prop in (b"minimumWidth", b"maximumWidth"):
            a = QPropertyAnimation(panel, prop)
            a.setDuration(180)
            a.setStartValue(panel.width())
            a.setEndValue(width)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            group.addAnimation(a)
        if not show:
            group.finished.connect(panel.hide)
        self._lyrics_anim = group
        group.start()

    # --- Плеер ---
    def _on_position_from_player(self, pos_ms):
        if not self._is_seeking:
            self.ui.horizontalSliderProgress.setValue(pos_ms)
            self.ui.np_slider_progress.setValue(pos_ms)
            self.ui.label_time_current.setText(_fmt_ms(pos_ms))
            self.ui.np_label_time_current.setText(_fmt_ms(pos_ms))

        dur = self.ui.horizontalSliderProgress.maximum()
        if dur > 0 and pos_ms >= dur - 80 and self.player.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            if not self._auto_nexting:
                self._auto_nexting = True
                if settings_var["player"]["repeat"]:
                    QTimer.singleShot(100, lambda: self._play_track_by_index(self._current_track_idx))
                else:
                    QTimer.singleShot(100, self._on_next)
                QTimer.singleShot(600, self._reset_auto_next)

    def _reset_auto_next(self):
        self._auto_nexting = False

    def _on_duration_from_player(self, dur_ms):
        self.ui.horizontalSliderProgress.setMaximum(dur_ms)
        self.ui.np_slider_progress.setMaximum(dur_ms)
        self.ui.label_time_total.setText(_fmt_ms(dur_ms))
        self.ui.np_label_time_total.setText(_fmt_ms(dur_ms))

    def _on_state_from_player(self, is_playing):
        icon = self._icon_pause if is_playing else self._icon_play
        self.ui.btn_play.setIcon(icon)
        self.ui.np_btn_play.setIcon(icon)

    def _on_seek_released(self):
        slider = self.sender() or self.ui.horizontalSliderProgress
        self.player.set_position_ms(slider.value())
        self._is_seeking = False

    def _on_volume_changed(self, value):
        value = int(value)
        self.player.set_volume(value)
        for s in (self.ui.slider_volume, self.ui.np_slider_volume):
            s.blockSignals(True)
            s.setValue(value)
            s.blockSignals(False)
        settings_var["player"]["volume"] = value
        save_userinfo()

    def _sync_toggle_pair(self, checked, b1, b2):
        for b in (b1, b2):
            b.blockSignals(True)
            b.setChecked(checked)
            self._set_active(b, checked)
            b.blockSignals(False)

    def _on_shuffle(self, checked):
        settings_var["player"]["shuffle"] = bool(checked)
        save_userinfo()
        self._sync_toggle_pair(checked, self.ui.btn_shuffle, self.ui.np_btn_shuffle)
        if checked:
            self._build_shuffle_order()
        else:
            self._shuffle_order = None
            self._shuffle_pos = -1

    def _on_repeat(self, checked):
        settings_var["player"]["repeat"] = bool(checked)
        save_userinfo()
        self._sync_toggle_pair(checked, self.ui.btn_repeat, self.ui.np_btn_repeat)

    def _on_like(self, checked):
        if not (0 <= self._current_track_idx < len(self._track_meta)) or not self.user_id:
            self._sync_like_buttons()
            return
        tid = self._track_meta[self._current_track_idx]["id"]
        zapros_to_bd("DELETE FROM likes WHERE user_id = %s AND track_id = %s", (self.user_id, tid), False)
        zapros_to_bd("DELETE FROM dislikes WHERE user_id = %s AND track_id = %s", (self.user_id, tid), False)
        if checked:
            zapros_to_bd("INSERT INTO likes (user_id, track_id) VALUES (%s, %s)", (self.user_id, tid), False)
            self.liked_ids.add(tid)
            self.disliked_ids.discard(tid)
        else:
            self.liked_ids.discard(tid)
        self._track_meta[self._current_track_idx]["liked"] = checked
        self._track_meta[self._current_track_idx]["disliked"] = False
        self._sync_like_buttons()
        self._update_likes_count()

    def _on_dislike(self, checked):
        if not (0 <= self._current_track_idx < len(self._track_meta)) or not self.user_id:
            self._sync_like_buttons()
            return
        tid = self._track_meta[self._current_track_idx]["id"]
        zapros_to_bd("DELETE FROM likes WHERE user_id = %s AND track_id = %s", (self.user_id, tid), False)
        zapros_to_bd("DELETE FROM dislikes WHERE user_id = %s AND track_id = %s", (self.user_id, tid), False)
        if checked:
            zapros_to_bd("INSERT INTO dislikes (user_id, track_id) VALUES (%s, %s)", (self.user_id, tid), False)
            self.disliked_ids.add(tid)
            self.liked_ids.discard(tid)
        else:
            self.disliked_ids.discard(tid)
        self._track_meta[self._current_track_idx]["liked"] = False
        self._track_meta[self._current_track_idx]["disliked"] = checked
        self._sync_like_buttons()
        if self._current_playlist_id is None and checked:
            self._load_tracks()

    def _sync_like_buttons(self):
        liked = disliked = False
        if 0 <= self._current_track_idx < len(self._track_meta):
            liked = self._track_meta[self._current_track_idx]["liked"]
            disliked = self._track_meta[self._current_track_idx]["disliked"]
        self._sync_toggle_pair(liked, self.ui.btn_like, self.ui.np_btn_like)
        self._sync_toggle_pair(disliked, self.ui.btn_dislike, self.ui.np_btn_dislike)

    def _update_likes_count(self):
        self.ui.label_account_stats.setText(f"Треков: {len(self._track_meta)} · В избранном: {len(self.liked_ids)}")

    def _refresh_account(self):
        name = self.username if self.username not in ("", "none", None) else "Гость"
        role_text = f" · роль: {self.user_role}" if self.user_role else ""
        self.ui.label_account.setText(f"Пользователь: {name}{role_text}")

    def _on_logout(self):
        settings_var["Login_info"] = {"username": "none", "password": "none", "mail": "none"}
        save_userinfo()
        self.username = "none"
        self.user_id = None
        self.is_admin = False
        self.liked_ids.clear()
        self.disliked_ids.clear()
        self._refresh_account()
        self._load_tracks()
        self.logout_requested.emit()

    # --- Админ-панель ---
    def _on_admin_select_audio(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать аудио", "", "Аудио (*.mp3 *.wav *.flac *.ogg *.m4a)")
        if path:
            self._admin_audio_path = path
            self.ui.lbl_admin_audio.setText(os.path.basename(path))

    def _on_admin_select_cover(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать обложку", "", "Изображения (*.jpg *.jpeg *.png *.webp)")
        if path:
            self._admin_cover_path = path
            self.ui.lbl_admin_cover.setText(os.path.basename(path))

    def _on_admin_submit(self):
        if not self.is_admin:
            return
        title = self.ui.admin_title.text().strip()
        artist = self.ui.admin_artist.text().strip()
        if not title or not artist or not self._admin_audio_path:
            QMessageBox.warning(self, "Ошибка", "Заполните название, исполнителя и выберите аудио.")
            return
        artist_id = get_current_user_id(artist)
        if not artist_id:
            QMessageBox.warning(self, "Ошибка", f"Пользователь «{artist}» не найден.")
            return

        audio_name = os.path.basename(self._admin_audio_path)
        shutil.copy2(self._admin_audio_path, os.path.join(MUSIC_DIR, audio_name))

        cover_name = None
        if self._admin_cover_path:
            cover_name = os.path.basename(self._admin_cover_path)
            shutil.copy2(self._admin_cover_path, os.path.join(COVERS_DIR, cover_name))

        res = zapros_to_bd(
            "INSERT INTO tracks (artist_id, title, audio_file, covers_file, genre, lyrics) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (artist_id, title, audio_name, cover_name, self.ui.admin_genre.text().strip() or None, self.ui.admin_lyrics.toPlainText().strip() or None),
            True
        )
        if res:
            QMessageBox.information(self, "Успех", f"Трек «{title}» загружен.")
            self.ui.admin_title.clear()
            self.ui.admin_artist.clear()
            self.ui.admin_genre.clear()
            self.ui.admin_lyrics.clear()
            self._load_tracks()
            self.show_page(self.ui.page_home)

    def _load_resolution(self):
        w = int(settings_var["resolution"].get("w") or 0)
        h = int(settings_var["resolution"].get("h") or 0)
        if w >= 800 and h >= 480:
            self.resize(w, h)

    def eventFilter(self, obj, event):
        if obj is self.ui.label_cover and event.type() == QEvent.Type.MouseButtonPress:
            self.open_now_playing()
            return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.ui.np_overlay.setGeometry(self.ui.centralwidget.rect())
        if not (self.isMaximized() or self.isFullScreen()):
            settings_var["resolution"]["w"] = event.size().width()
            settings_var["resolution"]["h"] = event.size().height()

    def closeEvent(self, event):
        save_userinfo()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.ui.np_overlay.isVisible():
            self.close_now_playing()
        elif event.key() == Qt.Key.Key_Space and not isinstance(QApplication.focusWidget(), (QLineEdit, QTextEdit)):
            self.player.toggle_play_pause()
        elif event.key() == Qt.Key.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        elif event.key() == Qt.Key.Key_F and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if self._sidebar_collapsed:
                self.toggle_sidebar()
            self.ui.lineEdit.setFocus()
        else:
            super().keyPressEvent(event)

    @staticmethod
    def _set_active(button, active):
        button.setProperty("active", bool(active))
        button.style().unpolish(button)
        button.style().polish(button)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    try:
        from theme import apply_dark_theme
        apply_dark_theme(app)
    except ImportError:
        from PySide6.QtGui import QPalette
        app.setStyle("Fusion")
        pal = QPalette()
        for role, color in (
            (QPalette.ColorRole.Window, "#0b0b0e"),
            (QPalette.ColorRole.WindowText, "#ffffff"),
            (QPalette.ColorRole.Base, "#141419"),
            (QPalette.ColorRole.Text, "#ffffff"),
            (QPalette.ColorRole.Button, "#1a1a20"),
            (QPalette.ColorRole.ButtonText, "#e3e3e3"),
            (QPalette.ColorRole.Highlight, "#43cbcb"),
            (QPalette.ColorRole.HighlightedText, "#0b0b0e"),
        ):
            pal.setColor(role, QColor(color))
        app.setPalette(pal)

    window = HomeWindow()
    window.show()
    sys.exit(app.exec())
