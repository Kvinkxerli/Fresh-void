# -*- coding: utf-8 -*-
"""
Fresh Void — Главное окно + Интеграция с AudioPlayer + Система плейлистов из БД + Shuffle
"""

import json
import os
import sys
import random  # <-- для shuffle

import psycopg2
from psycopg2 import Error, connect
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

from PySide6.QtMultimedia import QMediaPlayer
from player import AudioPlayer  # Твой класс плеера

from PySide6.QtCore import (
    QCoreApplication, QEvent, QMetaObject, QPointF, QRectF, QSize, Qt, QTimer, Signal,
    QPropertyAnimation, QParallelAnimationGroup, QEasingCurve,
)
from PySide6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
    QPixmap, QRadialGradient, QPen, QFontMetrics,
)
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QSizePolicy, QSlider, QSpacerItem,
    QStackedWidget, QVBoxLayout, QWidget, QListWidget, QListWidgetItem,
    QListView, QAbstractItemView, QScrollArea, QGraphicsOpacityEffect,
    QMenu, QDialog, QDialogButtonBox, QMessageBox, QInputDialog,
)

try:
    import res_rc  # noqa: F401
except ImportError:
    res_rc = None

QWIDGETSIZE_MAX = 16777215
MUSIC_DIR = "music"
COVERS_DIR = "covers"


# ===========================================================================
#  ГЕНЕРАЦИЯ ОБЛОЖЕК
# ===========================================================================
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
    """Скругляет углы у любой обложки (для большого окна трека)."""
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


# Цвета для генерации обложек по умолчанию
COVER_COLORS = [
    ("#ff5500", "#ff2e88"), ("#2e6bff", "#00c2a8"), ("#7a3cff", "#2e6bff"),
    ("#00c2a8", "#1db954"), ("#ff3b30", "#7a3cff"), ("#ffb300", "#ff5500"),
    ("#2e6bff", "#7a3cff"), ("#ff2e88", "#ffb300"), ("#1db954", "#00c2a8"),
]


# ===========================================================================
#  ЧАСТЬ 1. UI — Вёрстка и стили
# ===========================================================================
MAIN_STYLE = """
QMainWindow, QWidget#centralwidget { background-color: #0b0b0e; color: #ffffff; }
QFrame#sidebar { background-color: #121216; border-right: 1px solid #23232a; }
QLabel#label_brand { font-size: 19px; font-weight: bold; color: #ffffff; padding: 2px 4px; }
QPushButton#btn_toggle_sidebar {
    border: 1px solid #2b2b34; border-radius: 8px;
    background-color: #1a1a20; color: #c8c8d0; font-size: 14px; font-weight: bold;
}
QPushButton#btn_toggle_sidebar:hover { background-color: #25252e; color: #ffffff; border-color: #ff5500; }
QPushButton[nav="true"] {
    text-align: left; padding: 10px 14px; border: none; border-left: 3px solid transparent;
    border-radius: 8px; background-color: transparent; color: #a8a8b3; font-size: 14px;
}
QPushButton[nav="true"]:hover { background-color: #1c1c22; color: #ffffff; }
QPushButton[nav="true"]:checked {
    background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(255, 85, 0, 45), stop:1 rgba(29, 185, 84, 18));
    border-left: 3px solid #ff5500; color: #ffffff; font-weight: bold;
}
QPushButton[nav="true"][collapsed="true"] { text-align: center; padding: 10px 0px; }
QFrame#content_area { background-color: #141419; border: 1px solid #202027; border-radius: 14px; }
QFrame#player_bar { background-color: #16161b; border-top: 1px solid #26262e; }
QLineEdit#lineEdit:focus { border-color: rgba(255,85,0,150); }
QLabel#label_home_header { font-size: 16px; font-weight: bold; color: #ffffff; background: transparent; }
QPushButton#btn_filter_likes {
    background-color: rgba(255,255,255,10); border: 1px solid rgba(255,255,255,22);
    border-radius: 15px; padding: 6px 14px; color: #c8c8d0; font-size: 12px;
}
QPushButton#btn_filter_likes:hover { border-color: #ff5500; color: #ffffff; }
QPushButton#btn_filter_likes:checked { background-color: rgba(255,85,0,40); border-color: #ff5500; color: #ffffff; font-weight: bold; }
QScrollBar:vertical { background: #101014; width: 10px; border-radius: 5px; margin: 2px; }
QScrollBar::handle:vertical { background: #2e2e38; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #ff5500; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background-color: #1c1c22; color: #ffffff; border: 1px solid #ff5500; padding: 4px 6px; }
"""

LIST_STYLE = """
QListWidget#listWidget { background-color: rgba(0,0,0,0); border: none; outline: none; }
QListWidget#listWidget::item {
    background-color: rgba(255,255,255,6); border: 1px solid rgba(255,255,255,12);
    border-radius: 12px; color: #c9c9d2; padding: 6px;
}
QListWidget#listWidget::item:hover {
    background-color: rgba(255,255,255,13); border-color: rgba(255,85,0,140); color: #ffffff;
}
QListWidget#listWidget::item:selected {
    background-color: rgba(255,85,0,30); border: 1px solid #ff5500; color: #ffffff;
}
"""

PLAYER_BAR_STYLE = """
QFrame#player_bar QPushButton { border: none; border-radius: 20px; }
QFrame#player_bar QPushButton:hover { background-color: rgba(255,255,255,26); }
QFrame#player_bar QPushButton:pressed { background-color: rgba(255,255,255,45); }
QFrame#player_bar QPushButton[active="true"] { background-color: rgba(255,85,0,70); }
"""

GHOST_BTN_STYLE = """
QPushButton { background-color: rgba(0,0,0,0); border: none; border-radius: 20px; }
QPushButton:hover { background-color: rgba(255,255,255,26); }
QPushButton:pressed { background-color: rgba(255,255,255,45); }
QPushButton[active="true"] { background-color: rgba(255,85,0,70); }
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

# --- Now Playing: полное окно трека (единый стиль с баром, без оранжевых акцентов) ---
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

        self.btn_nav_home = QPushButton(self.sidebar)
        self.btn_nav_home.setObjectName("btn_nav_home")
        self.btn_nav_home.setCheckable(True); self.btn_nav_home.setChecked(True)
        self.btn_nav_home.setAutoExclusive(True); self.btn_nav_home.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_nav_home)

        # === КНОПКА: ПЛЕЙЛИСТЫ ===
        self.btn_nav_playlists = QPushButton(self.sidebar)
        self.btn_nav_playlists.setObjectName("btn_nav_playlists")
        self.btn_nav_playlists.setCheckable(True)
        self.btn_nav_playlists.setAutoExclusive(True)
        self.btn_nav_playlists.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_nav_playlists)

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
        self.layout_sidebar.addStretch()

        self.btn_about = QPushButton(self.sidebar)
        self.btn_about.setObjectName("btn_about")
        self.btn_about.setCheckable(True); self.btn_about.setAutoExclusive(True)
        self.btn_about.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_about)

        self.btn_account = QPushButton(self.sidebar)
        self.btn_account.setObjectName("btn_account")
        self.btn_account.setCheckable(True); self.btn_account.setAutoExclusive(True)
        self.btn_account.setProperty("nav", True)
        self.layout_sidebar.addWidget(self.btn_account)
        self.layout_body.addWidget(self.sidebar, 0)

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
        self.btn_filter_likes = QPushButton("♥ Избранное · 0")
        self.btn_filter_likes.setObjectName("btn_filter_likes")
        self.btn_filter_likes.setCheckable(True)
        self.btn_filter_likes.setCursor(Qt.CursorShape.PointingHandCursor)
        hdr.addWidget(self.btn_filter_likes)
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

        # === СТРАНИЦА: СПИСОК ПЛЕЙЛИСТОВ ===
        self.page_playlists = QWidget()
        self.layout_playlists = QVBoxLayout(self.page_playlists)
        self.layout_playlists.setContentsMargins(16, 14, 16, 10)
        self.layout_playlists.setSpacing(10)

        pl_hdr = QHBoxLayout()
        self.label_playlists_header = QLabel("Мои плейлисты")
        self.label_playlists_header.setObjectName("label_home_header")
        pl_hdr.addWidget(self.label_playlists_header)
        pl_hdr.addStretch()
        self.btn_create_playlist = QPushButton("+ Создать")
        self.btn_create_playlist.setObjectName("btn_filter_likes")
        self.btn_create_playlist.setCursor(Qt.CursorShape.PointingHandCursor)
        pl_hdr.addWidget(self.btn_create_playlist)
        self.layout_playlists.addLayout(pl_hdr)

        self.listPlaylists = QListWidget(self.page_playlists)
        self.listPlaylists.setObjectName("listWidget")
        self.listPlaylists.setStyleSheet(LIST_STYLE)
        self.listPlaylists.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.listPlaylists.setSpacing(12)
        self.layout_playlists.addWidget(self.listPlaylists)
        self.stacked_pages.addWidget(self.page_playlists)

        # === СТРАНИЦА: ПРОСМОТР КОНКРЕТНОГО ПЛЕЙЛИСТА ===
        self.page_playlist_detail = QWidget()
        self.layout_pl_detail = QVBoxLayout(self.page_playlist_detail)
        self.layout_pl_detail.setContentsMargins(16, 14, 16, 10)
        self.layout_pl_detail.setSpacing(10)

        pl_det_hdr = QHBoxLayout()
        self.btn_back_to_playlists = QPushButton("← Назад")
        self.btn_back_to_playlists.setObjectName("btn_filter_likes")
        self.btn_back_to_playlists.setCursor(Qt.CursorShape.PointingHandCursor)
        pl_det_hdr.addWidget(self.btn_back_to_playlists)
        self.label_pl_detail_title = QLabel("Название плейлиста")
        self.label_pl_detail_title.setObjectName("label_home_header")
        pl_det_hdr.addWidget(self.label_pl_detail_title)
        pl_det_hdr.addStretch()
        self.layout_pl_detail.addLayout(pl_det_hdr)

        self.listPlaylistTracks = QListWidget(self.page_playlist_detail)
        self.listPlaylistTracks.setObjectName("listWidget")
        self.listPlaylistTracks.setStyleSheet(LIST_STYLE)
        self.listPlaylistTracks.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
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

        # About
        self.page_about = QWidget()
        la = QVBoxLayout(self.page_about)
        la.setContentsMargins(24, 24, 24, 24); la.setSpacing(10); la.addStretch(1)
        self.label_about = QLabel("Fresh Void — fresh sound from the Void\nКастомный музыкальный плеер на Python и PySide6.\nСоздатели: Kvinkxerli и Kniewew")
        self.label_about.setStyleSheet(PAGE_STYLE)
        self.label_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        la.addWidget(self.label_about)
        self.repo_link = QLabel(
            '<a href="https://github.com/Kvinkxerli/Fresh-void" '
            'style="color: #6cb4ff; text-decoration: none;">'
            "https://github.com/Kvinkxerli/Fresh-void</a>"
        )
        self.repo_link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        la.addWidget(self.repo_link)
        la.addStretch(2)
        self.repo_link.setOpenExternalLinks(True)
        self.label_about_hint = QLabel("Space — пауза · F11 — полный экран · Ctrl+F — поиск")
        self.label_about_hint.setStyleSheet("color:#7a7a85; font-size:13px; background:transparent;")
        self.label_about_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        la.addWidget(self.label_about_hint)
        la.addStretch(2)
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
        lpl = QHBoxLayout(lp); lpl.setSpacing(12); lpl.setContentsMargins(0,0,0,0)
        self.label_cover = QLabel(); self.label_cover.setFixedSize(56, 56)
        self.label_cover.setStyleSheet("background-color: #2b2b2b; border-radius: 6px;")
        self.label_cover.setScaledContents(True); self.label_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lpl.addWidget(self.label_cover)
        ttp = QWidget(); ttp.setMaximumWidth(240)
        ttl = QVBoxLayout(ttp); ttl.setSpacing(2); ttl.setContentsMargins(0,0,0,0); ttl.addStretch()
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
        cpl = QHBoxLayout(cp); cpl.setSpacing(12); cpl.setContentsMargins(0,0,0,0)
        cl = QWidget(); cl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        cll = QHBoxLayout(cl); cll.setSpacing(8); cll.setContentsMargins(0,0,0,0)
        self.btn_like = QPushButton(); self.btn_like.setFixedSize(40,40)
        self.btn_like.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_like.setStyleSheet(GHOST_BTN_STYLE)
        self.btn_like.setIcon(QIcon(":/icons/icons/favorite_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_like.setIconSize(QSize(24,24)); self.btn_like.setCheckable(True)
        cll.addWidget(self.btn_like)
        self.btn_shuffle = QPushButton(); self.btn_shuffle.setFixedSize(40,40)
        self.btn_shuffle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_shuffle.setStyleSheet(GHOST_BTN_STYLE)
        self.btn_shuffle.setIcon(QIcon(":/icons/icons/shuffle_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_shuffle.setIconSize(QSize(24,24)); self.btn_shuffle.setCheckable(True)
        cll.addWidget(self.btn_shuffle)
        cpl.addWidget(cl)

        pb = QWidget(); pb.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        pbl = QHBoxLayout(pb); pbl.setSpacing(12); pbl.setContentsMargins(0,0,0,0)
        self.btn_prev = QPushButton(); self.btn_prev.setFixedSize(40,40)
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_prev.setIcon(QIcon(":/icons/icons/arrow_back_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_prev.setIconSize(QSize(24,24))
        pbl.addWidget(self.btn_prev)
        self.btn_play = QPushButton(); self.btn_play.setFixedSize(48,48)
        self.btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play.setStyleSheet(PLAY_BTN_STYLE)
        self.btn_play.setIcon(QIcon(":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_play.setIconSize(QSize(28,28))
        pbl.addWidget(self.btn_play)
        self.btn_next = QPushButton(); self.btn_next.setFixedSize(40,40)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_next.setIcon(QIcon(":/icons/icons/arrow_forward_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_next.setIconSize(QSize(24,24))
        pbl.addWidget(self.btn_next)
        cpl.addWidget(pb)

        cr = QWidget(); cr.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        crl = QHBoxLayout(cr); crl.setSpacing(8); crl.setContentsMargins(0,0,0,0)
        self.btn_repeat = QPushButton(); self.btn_repeat.setFixedSize(40,40)
        self.btn_repeat.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_repeat.setIcon(QIcon(":/icons/icons/repeat_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_repeat.setIconSize(QSize(24,24)); self.btn_repeat.setCheckable(True)
        crl.addWidget(self.btn_repeat)
        self.btn_dislike = QPushButton(); self.btn_dislike.setFixedSize(40,40)
        self.btn_dislike.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dislike.setIcon(QIcon(":/icons/icons/heart_minus_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_dislike.setIconSize(QSize(24,24)); self.btn_dislike.setCheckable(True)
        crl.addWidget(self.btn_dislike)
        cpl.addWidget(cr)
        self.gridLayout.addWidget(cp, 1, 2, 3, 1)

        rp = QWidget(); rp.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        rpl = QHBoxLayout(rp); rpl.setSpacing(0); rpl.setContentsMargins(0,0,0,0)
        vqp = QWidget()
        vql = QHBoxLayout(vqp); vql.setSpacing(8); vql.setContentsMargins(0,0,0,0); vql.addStretch()
        self.btn_lyrics = QPushButton(); self.btn_lyrics.setFixedSize(40,40)
        self.btn_lyrics.setObjectName("btn_lyrics")
        self.btn_lyrics.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lyrics.setIcon(QIcon(":/icons/icons/queue_music_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"))
        self.btn_lyrics.setIconSize(QSize(24,24))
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

        pr = QHBoxLayout(); pr.setSpacing(8); pr.setContentsMargins(0,0,0,0)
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

        # --- Now Playing: полное окно трека поверх всего окна ---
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
                  self.np_btn_dislike):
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
        self.lineEdit.setPlaceholderText(_tr("MainWindow", "   Поиск", None))
        self.btn_about.setText(_tr("MainWindow", "О программе", None))
        self.btn_account.setText(_tr("MainWindow", "Аккаунт", None))
        self.label_home_header.setText(_tr("MainWindow", "Свежая волна", None))


# ===========================================================================
#  ЧАСТЬ 2. HomeWindow — логика + прямая интеграция с AudioPlayer
# ===========================================================================
SETTINGS_FILE = "settings.json"

settings_var = {
    "resolution": {"w": 0, "h": 0},
    "Login_info": {"username": "none", "password": "none", "mail": "none"},
    "player": {"volume": 70, "shuffle": False, "repeat": False, "likes": [], "dislikes": []},
    "sidebar": {"collapsed": False},
}


def upload_userinfo():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return
    for section, defaults in settings_var.items():
        data = loaded.get(section)
        if isinstance(data, dict):
            defaults.update(data)


def save_userinfo():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings_var, f, ensure_ascii=False, indent=4)
    except OSError:
        pass


upload_userinfo()


# ===========================================================================
#  ФУНКЦИИ ДЛЯ РАБОТЫ С ПЛЕЙЛИСТАМИ В БД
# ===========================================================================
def get_current_user_id(username):
    """Получает ID пользователя по имени."""
    res = zapros_to_bd("SELECT id FROM users WHERE username = %s", (username,), fetch=True)
    return res[0][0] if res else None

def create_playlist_in_db(user_id, playlist_name):
    """Создает новый плейлист."""
    return zapros_to_bd(
        "INSERT INTO playlists (user_id, name) VALUES (%s, %s) RETURNING id",
        (user_id, playlist_name), fetch=True
    )

def get_user_playlists(user_id):
    """Получает список плейлистов пользователя."""
    return zapros_to_bd(
        "SELECT id, name FROM playlists WHERE user_id = %s ORDER BY created_at DESC",
        (user_id,), fetch=True
    ) or []

def get_tracks_for_playlist(playlist_id):
    """Получает треки конкретного плейлиста с полной информацией."""
    return zapros_to_bd(
        """SELECT t.id, t.title, t.audio_file, t.covers_file, u.username, t.genre, t.lyrics 
           FROM tracks t 
           JOIN users u ON t.artist_id = u.id 
           JOIN playlist_tracks pt ON t.id = pt.track_id 
           WHERE pt.playlist_id = %s 
           ORDER BY pt.added_at DESC""",
        (playlist_id,), fetch=True
    ) or []

def add_track_to_playlist_db(playlist_id, track_id):
    """Добавляет трек в плейлист (игнорирует дубликаты)."""
    try:
        zapros_to_bd(
            "INSERT INTO playlist_tracks (playlist_id, track_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (playlist_id, track_id), fetch=False
        )
        return True
    except Exception as e:
        print(f"Ошибка добавления в плейлист: {e}")
        return False


class HomeWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, username=None):
        super().__init__()
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(400)
        self.save_timer.timeout.connect(save_userinfo)

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.player = AudioPlayer(self)

        self._track_files = []
        self._track_meta = []
        self._current_track_idx = -1
        self._is_seeking = False
        self._was_playing_before_seek = False

        self.username = username or settings_var["Login_info"]["username"]
        self.user_id = get_current_user_id(self.username) if self.username != "none" else None
        self._sidebar_collapsed = False
        self._sidebar_anim = None
        self._np_anim = None
        self._lyrics_anim = None
        self._np_effect = QGraphicsOpacityEffect(self.ui.np_overlay)
        self._np_effect.setOpacity(0.0)
        self.ui.np_overlay.setGraphicsEffect(self._np_effect)

        self._current_playlist_id = None
        self._shuffle_order = None     # <-- порядок индексов при shuffle
        self._shuffle_pos = -1         # <-- текущая позиция в shuffle-порядке
        self._is_auto_nexting = False  # <-- защита от двойного вызова _on_next

        self._icon_play = QIcon(":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg")
        self._icon_pause = QIcon(":/icons/icons/pause_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg")

        self._nav_items = [
            (self.ui.btn_nav_home, "Главная", "Г"),
            (self.ui.btn_nav_playlists, "Плейлисты", "П"),
            (self.ui.btn_about, "О программе", "О"),
            (self.ui.btn_account, "Аккаунт", "А"),
        ]

        self._load_tracks()
        self._connect_signals()
        self._restore_state()
        self._load_resolution()

        self.ui.label_cover.setPixmap(default_cover())

    def _load_tracks(self, playlist_id=None):
        """Загружает треки: либо все, либо из конкретного плейлиста."""
        self._current_playlist_id = playlist_id
        lw = self.ui.listWidget if playlist_id is None else self.ui.listPlaylistTracks

        if playlist_id is None:
            db_tracks = zapros_to_bd(
                'SELECT t.id, t.title, t.audio_file, t.covers_file, u.username, t.genre, t.lyrics '
                'FROM tracks t JOIN users u ON t.artist_id = u.id', (), True) or []
        else:
            db_tracks = get_tracks_for_playlist(playlist_id)

        db_tracks_sorted = sorted(db_tracks, key=lambda x: os.path.splitext(x[1] or "")[0].lower())

        lw.clear()
        self._track_files = []
        self._track_meta = []
        lw.setUpdatesEnabled(False)

        for row in db_tracks_sorted:
            track_id, title, audio_filename, cover_filename, artist, genre, lyrics = row
            audio_path = os.path.join(MUSIC_DIR, audio_filename)
            if not os.path.isfile(audio_path):
                continue

            track_index = len(self._track_files)
            self._track_files.append(audio_filename)
            track_name = title or os.path.splitext(audio_filename)[0]

            cover_pm = None
            if cover_filename:
                cover_path = os.path.join(COVERS_DIR, cover_filename)
                if os.path.isfile(cover_path):
                    pm = QPixmap(cover_path)
                    if not pm.isNull():
                        cover_pm = pm

            if cover_pm is None:
                colors = COVER_COLORS[track_index % len(COVER_COLORS)]
                initials = "".join(w[0] for w in track_name.split()[:2]).upper() or "?"
                cover_pm = render_cover(colors[0], colors[1], initials)

            self._track_meta.append({
                "id": track_id,
                "file": audio_filename,
                "title": track_name,
                "artist": artist or "Неизвестен",
                "genre": genre or "",
                "lyrics": lyrics or "",
                "cover": cover_pm,
            })

            item = QListWidgetItem(track_name)
            item.setData(Qt.ItemDataRole.UserRole, track_index)
            item.setIcon(QIcon(cover_pm.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))

            if playlist_id is None:
                item.setData(Qt.ItemDataRole.UserRole + 1, track_id)

            lw.addItem(item)

        lw.setUpdatesEnabled(True)

        if playlist_id is None:
            count = len(self._track_files)
            self.ui.label_home_header.setText(f"Свежая волна · {count}")
            self.ui.label_account_stats.setText(f"Треков: {count} · В избранном: 0")

        # Если shuffle включён — перестраиваем порядок под новый список треков
        if settings_var["player"].get("shuffle"):
            self._current_track_idx = -1
            self._build_shuffle_order()

    def _connect_signals(self):
        ui = self.ui

        ui.btn_toggle_sidebar.clicked.connect(self.toggle_sidebar)
        for i, (btn, _, _) in enumerate(self._nav_items):
            btn.clicked.connect(lambda _, idx=i: self.show_page(idx))

        ui.pushButton.clicked.connect(self._on_search)
        ui.lineEdit.returnPressed.connect(self._on_search)
        ui.lineEdit.textChanged.connect(lambda _: self.apply_filter())
        ui.btn_filter_likes.toggled.connect(lambda _: self.apply_filter())

        ui.listWidget.itemClicked.connect(self._on_item_clicked)
        ui.listPlaylistTracks.itemClicked.connect(self._on_item_clicked)

        ui.label_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        ui.label_cover.setToolTip("Открыть плеер")
        ui.label_cover.installEventFilter(self)

        ui.btn_lyrics.clicked.connect(lambda: self.open_now_playing(with_lyrics=True))

        ui.btn_play.clicked.connect(self.player.toggle_play_pause)
        ui.btn_prev.clicked.connect(self._on_prev)
        ui.btn_next.clicked.connect(self._on_next)
        ui.slider_volume.valueChanged.connect(self._on_volume_changed)

        ui.horizontalSliderProgress.sliderPressed.connect(self._on_seek_pressed)
        ui.horizontalSliderProgress.sliderReleased.connect(self._on_seek_released)
        ui.horizontalSliderProgress.sliderMoved.connect(
            lambda v: ui.label_time_current.setText(_fmt_ms(v)))

        ui.btn_shuffle.toggled.connect(self._on_shuffle)
        ui.btn_repeat.toggled.connect(self._on_repeat)
        ui.btn_like.toggled.connect(self._on_like)
        ui.btn_dislike.toggled.connect(self._on_dislike)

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
        ui.np_slider_volume.valueChanged.connect(self._on_volume_changed)
        ui.np_slider_progress.sliderPressed.connect(self._on_seek_pressed)
        ui.np_slider_progress.sliderReleased.connect(self._on_seek_released)
        ui.np_slider_progress.sliderMoved.connect(
            lambda v: ui.np_label_time_current.setText(_fmt_ms(v)))

        self.player.position_changed.connect(self._on_position_from_player)
        self.player.duration_changed.connect(self._on_duration_from_player)
        self.player.state_changed.connect(self._on_state_from_player)

        # === СИГНАЛЫ ДЛЯ ПЛЕЙЛИСТОВ ===
        self.ui.btn_nav_playlists.clicked.connect(self._load_playlists_list)
        self.ui.listPlaylists.itemClicked.connect(self._on_playlist_clicked)
        self.ui.btn_create_playlist.clicked.connect(self._on_create_playlist)
        self.ui.btn_back_to_playlists.clicked.connect(lambda: self.ui.stacked_pages.setCurrentWidget(self.ui.page_playlists))

        # Контекстное меню для добавления в плейлист (правый клик по треку на главной)
        self.ui.listWidget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.ui.listWidget.customContextMenuRequested.connect(self._on_add_to_playlist_context)

    def _restore_state(self):
        cfg = settings_var["player"]
        ui = self.ui

        vol = int(cfg.get("volume", 70))
        for s in (ui.slider_volume, ui.np_slider_volume):
            s.blockSignals(True)
            s.setValue(vol)
            s.blockSignals(False)
        ui.slider_volume.setToolTip(f"Громкость: {vol}%")
        self.player.set_volume(vol)

        for btn, np_btn, key in ((ui.btn_shuffle, ui.np_btn_shuffle, "shuffle"),
                                 (ui.btn_repeat, ui.np_btn_repeat, "repeat")):
            self._sync_toggle_pair(bool(cfg.get(key, False)), btn, np_btn)

        # Если shuffle был включён — строим порядок
        if settings_var["player"].get("shuffle"):
            self._build_shuffle_order()

        self._apply_sidebar(bool(settings_var["sidebar"].get("collapsed", False)), animate=False)
        self._refresh_account()
        self.show_page(0)

    def toggle_sidebar(self):
        self._apply_sidebar(not self._sidebar_collapsed)
        settings_var["sidebar"]["collapsed"] = self._sidebar_collapsed
        self.save_timer.start()

    def _apply_sidebar(self, collapsed, animate=True):
        self._sidebar_collapsed = collapsed
        ui = self.ui
        width = ui.SIDEBAR_COLLAPSED if collapsed else ui.SIDEBAR_EXPANDED

        if self._sidebar_anim:
            self._sidebar_anim.stop()
            self._sidebar_anim = None
        if animate and self.isVisible():
            group = QParallelAnimationGroup(self)
            for prop in (b"minimumWidth", b"maximumWidth"):
                a = QPropertyAnimation(ui.sidebar, prop)
                a.setDuration(180)
                a.setStartValue(ui.sidebar.width())
                a.setEndValue(width)
                a.setEasingCurve(QEasingCurve.Type.OutCubic)
                group.addAnimation(a)
            group.finished.connect(lambda: setattr(self, "_sidebar_anim", None))
            self._sidebar_anim = group
            group.start()
        else:
            ui.sidebar.setMinimumWidth(width)
            ui.sidebar.setMaximumWidth(width)

        ui.btn_toggle_sidebar.setText(">" if collapsed else "<")
        ui.label_brand.setText("FV" if collapsed else "Fresh Void")
        ui.frameSearch.setVisible(not collapsed)
        for btn, full, short in self._nav_items:
            btn.setText(short if collapsed else full)
            btn.setToolTip(full)
            btn.setProperty("collapsed", collapsed)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def show_page(self, index):
        self.ui.stacked_pages.setCurrentIndex(index)
        btn = self._nav_items[index][0]
        if not btn.isChecked():
            btn.setChecked(True)

    def _on_search(self):
        text = self.ui.lineEdit.text().strip()
        if text:
            self.show_page(0)
            self.apply_filter()

    def apply_filter(self):
        ui = self.ui
        q = ui.lineEdit.text().strip().lower()
        likes_only = ui.btn_filter_likes.isChecked()
        visible = 0
        for row in range(ui.listWidget.count()):
            item = ui.listWidget.item(row)
            match_q = (not q) or (q in item.text().lower())
            liked = bool(item.data(Qt.ItemDataRole.UserRole + 1))
            match_l = (not likes_only) or liked
            item.setHidden(not (match_q and match_l))
            if match_q and match_l:
                visible += 1
        base = f"Поиск: «{q}»" if q else ("Избранное" if likes_only else "Свежая волна")
        suffix = " — ничего не найдено" if visible == 0 and (q or likes_only) else f" · {visible}"
        ui.label_home_header.setText(f"{base}{suffix}")

    def _on_item_clicked(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if idx is not None:
            self._play_track_by_index(int(idx))

    def _play_track_by_index(self, idx):
        if 0 <= idx < len(self._track_files):
            self._current_track_idx = idx
            meta = self._track_meta[idx]
            filepath = os.path.join(MUSIC_DIR, meta["file"])
            self.player.load_file(filepath, auto_play=True)

            fm_t = QFontMetrics(self.ui.label_title.font())
            fm_a = QFontMetrics(self.ui.label_artist.font())
            self.ui.label_title.setText(fm_t.elidedText(meta["title"], Qt.TextElideMode.ElideRight, 210))
            self.ui.label_artist.setText(fm_a.elidedText(meta["artist"], Qt.TextElideMode.ElideRight, 210))
            self.ui.label_title.setToolTip(meta["title"])

            lw_item = (self.ui.listPlaylistTracks if self._current_playlist_id is not None else self.ui.listWidget).item(idx)
            if lw_item and not lw_item.icon().isNull():
                self.ui.label_cover.setPixmap(lw_item.icon().pixmap(56, 56))
            else:
                self.ui.label_cover.setPixmap(default_cover())

            if self._current_playlist_id is None:
                self.ui.listWidget.setCurrentRow(idx)
            else:
                self.ui.listPlaylistTracks.setCurrentRow(idx)

            # Если в shuffle-режиме — обновим позицию в shuffle-порядке
            if self._shuffle_order is not None and idx in self._shuffle_order:
                self._shuffle_pos = self._shuffle_order.index(idx)

            self._sync_now_playing_track()

    def _on_prev(self):
        if not self._track_files:
            return
        if self._shuffle_order is not None:
            # Shuffle-режим: идём назад по shuffle-порядку
            if self._shuffle_pos > 0:
                self._shuffle_pos -= 1
                self._play_track_by_index(self._shuffle_order[self._shuffle_pos])
            elif settings_var["player"]["repeat"]:
                # Repeat + начало shuffle → в самый конец (с новым перемешиванием)
                self._build_shuffle_order()
                self._shuffle_pos = len(self._shuffle_order) - 1
                self._play_track_by_index(self._shuffle_order[-1])
        else:
            # Обычный режим
            if self._current_track_idx > 0:
                self._play_track_by_index(self._current_track_idx - 1)
            elif settings_var["player"]["repeat"]:
                # Repeat + начало списка → в самый конец
                self._play_track_by_index(len(self._track_files) - 1)

    def _on_next(self):
        if not self._track_files:
            return
        if self._shuffle_order is not None:
            # Shuffle-режим
            if self._shuffle_pos + 1 < len(self._shuffle_order):
                self._shuffle_pos += 1
                self._play_track_by_index(self._shuffle_order[self._shuffle_pos])
            elif settings_var["player"]["repeat"]:
                # Конец shuffle + repeat → перемешиваем заново и начинаем сначала
                self._build_shuffle_order()
                self._shuffle_pos = 0
                self._play_track_by_index(self._shuffle_order[0])
            # Иначе (repeat выключен) — ничего не делаем, плеер остановится
        else:
            # Обычный режим
            if self._current_track_idx < len(self._track_files) - 1:
                self._play_track_by_index(self._current_track_idx + 1)
            elif settings_var["player"]["repeat"]:
                # Конец плейлиста + repeat → начинаем с самого первого трека
                self._play_track_by_index(0)

    def _build_shuffle_order(self):
        """Строит случайный порядок треков. Текущий трек ставится на первое место."""
        n = len(self._track_files)
        if n == 0:
            self._shuffle_order = []
            self._shuffle_pos = -1
            return
        self._shuffle_order = list(range(n))
        random.shuffle(self._shuffle_order)
        # Если сейчас что-то играет — поставим этот трек на первую позицию в shuffle
        if 0 <= self._current_track_idx < n:
            try:
                idx_in_shuffle = self._shuffle_order.index(self._current_track_idx)
                self._shuffle_order[0], self._shuffle_order[idx_in_shuffle] = (
                    self._shuffle_order[idx_in_shuffle], self._shuffle_order[0])
                self._shuffle_pos = 0
            except ValueError:
                self._shuffle_pos = 0
        else:
            self._shuffle_pos = 0

    def open_now_playing(self, with_lyrics=False):
        self._sync_now_playing()
        if with_lyrics and not self.ui.btn_np_lyrics.isChecked():
            self.ui.btn_np_lyrics.setChecked(True)
        ov = self.ui.np_overlay
        if not ov.isVisible():
            self._np_effect.setOpacity(0.0)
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
            self._np_anim = None
        anim = QPropertyAnimation(self._np_effect, b"opacity", self)
        anim.setDuration(160)
        anim.setStartValue(self._np_effect.opacity())
        anim.setEndValue(1.0 if show else 0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        if not show:
            anim.finished.connect(self.ui.np_overlay.hide)
        self._np_anim = anim
        anim.start()

    def _sync_now_playing(self):
        ui = self.ui
        self._sync_now_playing_track()
        ui.np_slider_progress.setMaximum(ui.horizontalSliderProgress.maximum())
        ui.np_slider_progress.setValue(ui.horizontalSliderProgress.value())
        ui.np_label_time_current.setText(ui.label_time_current.text())
        ui.np_label_time_total.setText(ui.label_time_total.text())
        ui.np_slider_volume.blockSignals(True)
        ui.np_slider_volume.setValue(ui.slider_volume.value())
        ui.np_slider_volume.blockSignals(False)
        for main_btn, np_btn in ((ui.btn_like, ui.np_btn_like),
                                 (ui.btn_shuffle, ui.np_btn_shuffle),
                                 (ui.btn_repeat, ui.np_btn_repeat),
                                 (ui.btn_dislike, ui.np_btn_dislike)):
            self._sync_toggle_pair(main_btn.isChecked(), main_btn, np_btn)
        self._set_play_icons(
            self.player.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState)

    def _sync_now_playing_track(self):
        ui = self.ui
        idx = self._current_track_idx
        if 0 <= idx < len(self._track_meta):
            meta = self._track_meta[idx]
            cover = meta["cover"].scaled(
                ui.NP_COVER_SIZE, ui.NP_COVER_SIZE,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            ui.np_label_cover.setPixmap(rounded_pixmap(cover, 18))
            ui.np_label_title.setText(meta["title"])
            ui.np_label_artist.setText(meta["artist"])
            genre = (meta["genre"] or "").strip()
            ui.np_genre.setText(genre)
            ui.np_genre.setVisible(bool(genre))
            lyrics = (meta["lyrics"] or "").strip()
        else:
            cover = default_cover().scaled(
                ui.NP_COVER_SIZE, ui.NP_COVER_SIZE,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            ui.np_label_cover.setPixmap(rounded_pixmap(cover, 18))
            ui.np_label_title.setText("Название трека")
            ui.np_label_artist.setText("Исполнитель")
            ui.np_genre.hide()
            lyrics = ""
        if lyrics:
            ui.np_lyrics_text.setText(lyrics)
            ui.np_lyrics_text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            ui.np_lyrics_text.setStyleSheet("color:#d6d6de; font-size:16px; background:transparent;")
        else:
            ui.np_lyrics_text.setText("Текст песни не найден")
            ui.np_lyrics_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ui.np_lyrics_text.setStyleSheet(
                "color:#7a7a85; font-size:14px; font-style:italic; background:transparent;")

    def _lyrics_panel_width(self):
        return max(self.ui.LYRICS_MIN_WIDTH,
                   min(self.ui.LYRICS_MAX_WIDTH, int(self.width() * 0.42)))

    def _apply_lyrics_panel(self, show, animate=True):
        self._set_active(self.ui.btn_np_lyrics, show)
        panel = self.ui.np_lyrics_panel
        width = self._lyrics_panel_width() if show else 0

        if self._lyrics_anim:
            self._lyrics_anim.stop()
            self._lyrics_anim = None
        if show:
            panel.show()
        if animate and self.isVisible():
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
            group.finished.connect(lambda: setattr(self, "_lyrics_anim", None))
            self._lyrics_anim = group
            group.start()
        else:
            panel.setMinimumWidth(width)
            panel.setMaximumWidth(width)
            panel.setVisible(show)

    def _on_position_from_player(self, pos_ms):
        if not self._is_seeking:
            self.ui.horizontalSliderProgress.setValue(pos_ms)
            self.ui.np_slider_progress.setValue(pos_ms)
            text = _fmt_ms(pos_ms)
            self.ui.label_time_current.setText(text)
            self.ui.np_label_time_current.setText(text)

        # Автопереход в конце трека
        duration = self.ui.horizontalSliderProgress.maximum()
        if duration > 0 and pos_ms >= duration - 50:
            if self.player.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                if not self._is_auto_nexting:
                    self._is_auto_nexting = True
                    self._set_play_icons(True)
                    QTimer.singleShot(100, self._on_next)
                    # Сбрасываем флаг через 600 мс, чтобы не было повторных срабатываний
                    QTimer.singleShot(600, lambda: setattr(self, "_is_auto_nexting", False))

    def _on_duration_from_player(self, dur_ms):
        self.ui.horizontalSliderProgress.setMaximum(dur_ms)
        self.ui.np_slider_progress.setMaximum(dur_ms)
        text = _fmt_ms(dur_ms)
        self.ui.label_time_total.setText(text)
        self.ui.np_label_time_total.setText(text)

    def _on_state_from_player(self, is_playing):
        self._set_play_icons(is_playing)

    def _set_play_icons(self, is_playing):
        icon = self._icon_pause if is_playing else self._icon_play
        tip = "Пауза" if is_playing else "Играть"
        for btn in (self.ui.btn_play, self.ui.np_btn_play):
            btn.setIcon(icon)
            btn.setToolTip(tip)

    def _on_seek_pressed(self):
        self._is_seeking = True
        self._was_playing_before_seek = (
            self.player.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )

    def _on_seek_released(self):
        slider = self.sender() or self.ui.horizontalSliderProgress
        value = slider.value()
        self.player.set_position_ms(value)
        other = (self.ui.np_slider_progress if slider is self.ui.horizontalSliderProgress
                 else self.ui.horizontalSliderProgress)
        other.setValue(value)
        self._is_seeking = False

    def _on_volume_changed(self, value):
        value = int(value)
        self.player.set_volume(value)
        for s in (self.ui.slider_volume, self.ui.np_slider_volume):
            s.blockSignals(True)
            s.setValue(value)
            s.blockSignals(False)
        self._on_volume_changed_for_settings(value)

    def _on_volume_changed_for_settings(self, value):
        settings_var["player"]["volume"] = int(value)
        self.save_timer.start()
        self.ui.slider_volume.setToolTip(f"Громкость: {int(value)}%")
        self.ui.np_slider_volume.setToolTip(f"Громкость: {int(value)}%")

    def _sync_toggle_pair(self, checked, *buttons):
        for b in buttons:
            b.blockSignals(True)
            b.setChecked(bool(checked))
            b.blockSignals(False)
            self._set_active(b, checked)

    def _on_shuffle(self, checked):
        """Включает/выключает режим перемешивания."""
        settings_var["player"]["shuffle"] = bool(checked)
        self.save_timer.start()
        self._sync_toggle_pair(checked, self.ui.btn_shuffle, self.ui.np_btn_shuffle)
        if checked:
            self._build_shuffle_order()
        else:
            self._shuffle_order = None
            self._shuffle_pos = -1

    def _on_repeat(self, checked):
        settings_var["player"]["repeat"] = bool(checked)
        self.save_timer.start()
        self._sync_toggle_pair(checked, self.ui.btn_repeat, self.ui.np_btn_repeat)

    def _on_like(self, checked):
        if checked and self.ui.btn_dislike.isChecked():
            self._sync_toggle_pair(False, self.ui.btn_dislike, self.ui.np_btn_dislike)
        self._sync_toggle_pair(checked, self.ui.btn_like, self.ui.np_btn_like)

    def _on_dislike(self, checked):
        if checked and self.ui.btn_like.isChecked():
            self._sync_toggle_pair(False, self.ui.btn_like, self.ui.np_btn_like)
        self._sync_toggle_pair(checked, self.ui.btn_dislike, self.ui.np_btn_dislike)

    def _refresh_account(self):
        name = self.username if self.username not in ("", "none", None) else "Гость"
        self.ui.label_account.setText(f"Пользователь: {name}")

    def _on_logout(self):
        settings_var["Login_info"] = {"username": "none", "password": "none", "mail": "none"}
        save_userinfo()
        self.username = "none"
        self.user_id = None
        self._refresh_account()
        self.logout_requested.emit()

    def _load_resolution(self):
        try:
            w = int(settings_var["resolution"].get("w") or 0)
            h = int(settings_var["resolution"].get("h") or 0)
        except (TypeError, ValueError):
            return
        m = self.minimumSize()
        if w >= m.width() and h >= m.height():
            self.resize(w, h)

    def eventFilter(self, obj, event):
        if obj is self.ui.label_cover and event.type() == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                self.open_now_playing()
                return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.ui.np_overlay.setGeometry(self.ui.centralwidget.rect())
        if self.ui.np_lyrics_panel.isVisible() and not self._lyrics_anim:
            w = self._lyrics_panel_width()
            self.ui.np_lyrics_panel.setMinimumWidth(w)
            self.ui.np_lyrics_panel.setMaximumWidth(w)
        if not (self.isMaximized() or self.isFullScreen()):
            settings_var["resolution"]["w"] = event.size().width()
            settings_var["resolution"]["h"] = event.size().height()
            self.save_timer.start()

    def closeEvent(self, event):
        self.save_timer.stop()
        save_userinfo()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.ui.np_overlay.isVisible():
            self.close_now_playing()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Space and not isinstance(QApplication.focusWidget(), QLineEdit):
            self.player.toggle_play_pause()
            event.accept()
            return
        if event.key() == Qt.Key.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
            event.accept()
            return
        if event.key() == Qt.Key.Key_F and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if self._sidebar_collapsed:
                self._apply_sidebar(False)
                settings_var["sidebar"]["collapsed"] = False
                self.save_timer.start()
            self.ui.lineEdit.setFocus()
            self.ui.lineEdit.selectAll()
            event.accept()
            return
        super().keyPressEvent(event)

    @staticmethod
    def _set_active(button, active):
        button.setProperty("active", bool(active))
        button.style().unpolish(button)
        button.style().polish(button)

    # ===========================================================================
    #  МЕТОДЫ ДЛЯ УПРАВЛЕНИЯ ПЛЕЙЛИСТАМИ
    # ===========================================================================
    def _load_playlists_list(self):
        """Загружает и отображает список плейлистов пользователя."""
        if not self.user_id:
            self.ui.listPlaylists.clear()
            item = QListWidgetItem("Войдите в аккаунт, чтобы видеть плейлисты")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.ui.listPlaylists.addItem(item)
            return

        playlists = get_user_playlists(self.user_id)
        self.ui.listPlaylists.clear()

        if not playlists:
            item = QListWidgetItem("У вас пока нет плейлистов. Создайте первый!")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.ui.listPlaylists.addItem(item)
            self.ui.label_playlists_header.setText("Мои плейлисты · 0")
            return

        for pl_id, pl_name in playlists:
            item = QListWidgetItem(f"🎵 {pl_name}")
            item.setData(Qt.ItemDataRole.UserRole, pl_id)
            item.setData(Qt.ItemDataRole.UserRole + 1, pl_name)
            self.ui.listPlaylists.addItem(item)

        self.ui.label_playlists_header.setText(f"Мои плейлисты · {len(playlists)}")

    def _on_playlist_clicked(self, item):
        """Открывает конкретный плейлист."""
        pl_id = item.data(Qt.ItemDataRole.UserRole)
        pl_name = item.data(Qt.ItemDataRole.UserRole + 1)
        if pl_id is not None:
            self.ui.label_pl_detail_title.setText(pl_name)
            self._load_tracks(playlist_id=pl_id)
            self.ui.stacked_pages.setCurrentWidget(self.ui.page_playlist_detail)

    def _on_create_playlist(self):
        """Создает новый плейлист через диалоговое окно."""
        if not self.user_id:
            QMessageBox.warning(self, "Ошибка", "Необходимо войти в аккаунт.")
            return

        name, ok = QInputDialog.getText(self, "Новый плейлист", "Введите название:")
        if ok and name.strip():
            res = create_playlist_in_db(self.user_id, name.strip())
            if res:
                self._load_playlists_list()

    def _on_add_to_playlist_context(self, position):
        """Контекстное меню: Добавить трек в плейлист."""
        lw = self.ui.listWidget
        item = lw.itemAt(position)
        if not item:
            return

        track_id = item.data(Qt.ItemDataRole.UserRole + 1)
        track_name = item.text()

        if not self.user_id:
            QMessageBox.warning(self, "Ошибка", "Войдите в аккаунт, чтобы добавлять треки в плейлисты.")
            return

        playlists = get_user_playlists(self.user_id)
        if not playlists:
            QMessageBox.information(self, "Плейлисты", "Сначала создайте плейлист в разделе 'Плейлисты'.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Добавить '{track_name}' в плейлист")
        dialog.setMinimumWidth(300)
        layout = QVBoxLayout(dialog)

        pl_list = QListWidget()
        for pl_id, pl_name in playlists:
            pl_item = QListWidgetItem(pl_name)
            pl_item.setData(Qt.ItemDataRole.UserRole, pl_id)
            pl_list.addItem(pl_item)
        layout.addWidget(pl_list)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(buttons)

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected_item = pl_list.currentItem()
            if selected_item:
                pl_id = selected_item.data(Qt.ItemDataRole.UserRole)
                if add_track_to_playlist_db(pl_id, track_id):
                    QMessageBox.information(self, "Успех", "Трек добавлен в плейлист!")
                else:
                    QMessageBox.warning(self, "Ошибка", "Не удалось добавить трек.")


def zapros_to_bd(zapros, params=None, fetch=True):
    connection = None
    cursor = None
    try:
        connection = psycopg2.connect(user="postgres",
                                      password="1111",
                                      host="127.0.0.1",
                                      port="5432",
                                      database="fresh_void")
        cursor = connection.cursor()
        if params is not None:
            cursor.execute(zapros, params)
        else:
            cursor.execute(zapros)
        if fetch:
            record = cursor.fetchall()
            connection.commit()
            return record
        else:
            connection.commit()
            return True
    except (Exception, psycopg2.Error) as error:
        if connection:
            connection.rollback()
        print(f"Ошибка при работе с PostgreSQL: {error}")
        return None
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ===========================================================================
#  Запуск
# ===========================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)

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
            (QPalette.ColorRole.Highlight, "#ff5500"),
            (QPalette.ColorRole.HighlightedText, "#ffffff"),
        ):
            pal.setColor(role, QColor(color))
        app.setPalette(pal)

    window = HomeWindow()
    window.show()
    sys.exit(app.exec())