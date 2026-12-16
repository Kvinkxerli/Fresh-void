# -*- coding: utf-8 -*-
"""
Fresh Void — главное окно.
ЧАСТЬ 1: Ui_MainWindow — только вёрстка и стили.
ЧАСТЬ 2: HomeWindow    — основа: настройки, сигналы, обработчики.

Компоновка резиновая: на весь экран сайдбар и плеер остаются своей ширины/высоты,
а всё свободное место забирает контент — пустых полей по краям нет.
"""

import json
import sys

from PySide6.QtCore import QCoreApplication, QMetaObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QSizePolicy, QSlider, QSpacerItem,
    QStackedWidget, QStyle, QVBoxLayout, QWidget,
)

import psycopg2
from psycopg2 import Error, connect
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import res_rc  # noqa: F401  (иконки :/icons/...)
import player


QWIDGETSIZE_MAX = 16777215


# ===========================================================================
#  ЧАСТЬ 1. UI — только вёрстка и стили
# ===========================================================================
MAIN_STYLE = """
QMainWindow, QWidget#centralwidget { background-color: #0b0b0e; color: #ffffff; }
QFrame#sidebar { background-color: #121216; border-right: 1px solid #23232a; }
QLabel#label_brand { font-size: 19px; font-weight: bold; color: #ffffff; padding: 2px 4px; }

QPushButton#btn_toggle_sidebar {
    border: 1px solid #2b2b34; border-radius: 8px;
    background-color: #1a1a20; color: #c8c8d0;
    font-size: 14px; font-weight: bold;
}
QPushButton#btn_toggle_sidebar:hover {
    background-color: #25252e; color: #ffffff; border-color: #ff5500;
}

QPushButton[nav="true"] {
    text-align: left; padding: 10px 14px;
    border: none; border-left: 3px solid transparent; border-radius: 8px;
    background-color: transparent; color: #a8a8b3; font-size: 14px;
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
"""

SEARCH_FRAME_STYLE = "background-color: rgba(41,41,41,100); border-radius: 19px;"

SEARCH_EDIT_STYLE = """
background-color: rgba(255,255,255,20);
border: 1px solid rgba(255,255,255,10);
border-radius: 19px;
color: #ffffff;
border-bottom-right-radius: 0px;
border-top-right-radius: 0px;
"""

SEARCH_BTN_STYLE = """
QPushButton {
    background-color: rgba(255,255,255,20);
    border-radius: 20px;
    border-bottom-left-radius: 0px;
    border-top-left-radius: 0px;
    border-color: rgba(255,255,255,0);
}
QPushButton:hover { background-color: rgba(255,255,255,90); border-color: rgba(255,255,255,70); }
QPushButton:pressed { background-color: #313131; }
"""

PLAYER_BAR_STYLE = """
QFrame#player_bar QPushButton { border: none; border-radius: 20px; }
QFrame#player_bar QPushButton:hover { background-color: #dcdcdc; }
QFrame#player_bar QPushButton:pressed { background-color: #bcbcbc; }
QFrame#player_bar QPushButton[active="true"] { background-color: rgba(255,85,0,70); }
"""

GHOST_BTN_STYLE = """
QPushButton { background-color: rgba(0,0,0,0); border: none; border-radius: 20px; }
QPushButton:hover { background-color: #dcdcdc; }
QPushButton:pressed { background-color: #bcbcbc; }
QPushButton[active="true"] { background-color: rgba(255,85,0,70); }
"""

ROUND_BTN_STYLE = """
QPushButton { background-color: #313131; border-radius: 20px; border: 1px solid rgba(255,255,255,30); }
QPushButton:hover { border-color: #dcdcdc; }
QPushButton:pressed { background-color: #bcbcbc; }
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

PAGE_STYLE = "color: #9e9e9e; font-size: 16px; background: transparent; border: none;"


def _icon_button(parent, name, icon_path, size=40, icon_size=24, style=""):
    """Круглая кнопка с иконкой — чтобы не дублировать 10 строк на каждую."""
    btn = QPushButton(parent)
    btn.setObjectName(name)
    btn.setMinimumSize(QSize(size, size))
    btn.setMaximumSize(QSize(size, size))
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if style:
        btn.setStyleSheet(style)
    btn.setIcon(QIcon(icon_path))
    btn.setIconSize(QSize(icon_size, icon_size))
    return btn


def _side_policy():
    """Панели плеера слева/справа: тянутся поровну и съедают лишнюю ширину."""
    policy = QSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    policy.setHorizontalStretch(1)
    policy.setVerticalStretch(0)
    return policy


class Ui_MainWindow(object):
    SIDEBAR_EXPANDED = 230
    SIDEBAR_COLLAPSED = 72
    PLAYER_HEIGHT = 84

    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1307, 787)
        MainWindow.setMinimumSize(QSize(800, 480))
        MainWindow.setStyleSheet(MAIN_STYLE)

        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.layout_main = QVBoxLayout(self.centralwidget)
        self.layout_main.setObjectName(u"layout_main")
        self.layout_main.setSpacing(0)
        self.layout_main.setContentsMargins(0, 0, 0, 0)

        # --- тело: сайдбар + контент ---
        self.body_container = QWidget(self.centralwidget)
        self.body_container.setObjectName(u"body_container")
        self.body_container.setMinimumSize(QSize(0, 84))
        self.body_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.layout_body = QHBoxLayout(self.body_container)
        self.layout_body.setObjectName(u"layout_body")
        self.layout_body.setSpacing(10)
        self.layout_body.setContentsMargins(0, 8, 10, 10)

        self.sidebar = QFrame(self.body_container)
        self.sidebar.setObjectName(u"sidebar")
        self.sidebar.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.sidebar.setMinimumSize(QSize(230, 0))
        self.sidebar.setMaximumSize(QSize(300, QWIDGETSIZE_MAX))
        self.sidebar.setStyleSheet(u"border-radius:15px;")
        self.sidebar.setFrameShape(QFrame.Shape.NoFrame)

        self.layout_sidebar = QVBoxLayout(self.sidebar)
        self.layout_sidebar.setObjectName(u"layout_sidebar")
        self.layout_sidebar.setSpacing(6)
        self.layout_sidebar.setContentsMargins(12, 10, 12, 10)

        self.sidebar_header = QWidget(self.sidebar)
        self.sidebar_header.setObjectName(u"sidebar_header")
        self.layout_sidebar_header = QHBoxLayout(self.sidebar_header)
        self.layout_sidebar_header.setObjectName(u"layout_sidebar_header")
        self.layout_sidebar_header.setSpacing(8)
        self.layout_sidebar_header.setContentsMargins(0, 0, 0, 8)

        self.label_brand = QLabel(self.sidebar_header)
        self.label_brand.setObjectName(u"label_brand")
        self.layout_sidebar_header.addWidget(self.label_brand)
        self.spacer_header = QSpacerItem(20, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.layout_sidebar_header.addItem(self.spacer_header)

        self.btn_toggle_sidebar = QPushButton(self.sidebar_header)
        self.btn_toggle_sidebar.setObjectName(u"btn_toggle_sidebar")
        self.btn_toggle_sidebar.setMinimumSize(QSize(32, 32))
        self.btn_toggle_sidebar.setMaximumSize(QSize(32, 32))
        self.btn_toggle_sidebar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.layout_sidebar_header.addWidget(self.btn_toggle_sidebar)
        self.layout_sidebar.addWidget(self.sidebar_header)

        self.btn_nav_home = QPushButton(self.sidebar)
        self.btn_nav_home.setObjectName(u"btn_nav_home")
        self.btn_nav_home.setCheckable(True)
        self.btn_nav_home.setChecked(True)
        self.btn_nav_home.setAutoExclusive(True)
        self.btn_nav_home.setProperty(u"nav", True)
        self.layout_sidebar.addWidget(self.btn_nav_home)

        # --- поиск ---
        self.frameSearch = QFrame(self.sidebar)
        self.frameSearch.setObjectName(u"frameSearch")
        self.frameSearch.setMinimumSize(QSize(0, 50))
        self.frameSearch.setMaximumSize(QSize(QWIDGETSIZE_MAX, 50))
        self.frameSearch.setStyleSheet(SEARCH_FRAME_STYLE)
        self.horizontalLayout_2 = QHBoxLayout(self.frameSearch)
        self.horizontalLayout_2.setObjectName(u"horizontalLayout_2")
        self.horizontalLayout_2.setSpacing(0)
        self.horizontalLayout_2.setContentsMargins(0, 0, 0, 0)

        self.lineEdit = QLineEdit(self.frameSearch)
        self.lineEdit.setObjectName(u"lineEdit")
        self.lineEdit.setMinimumSize(QSize(50, 40))
        self.lineEdit.setMaximumSize(QSize(QWIDGETSIZE_MAX, 40))
        self.lineEdit.setStyleSheet(SEARCH_EDIT_STYLE)
        self.horizontalLayout_2.addWidget(self.lineEdit, 1)

        self.pushButton = _icon_button(
            self.frameSearch, u"pushButton",
            u":/icons/icons/search_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            size=40, icon_size=20, style=SEARCH_BTN_STYLE,
        )
        self.horizontalLayout_2.addWidget(self.pushButton, 0)
        self.layout_sidebar.addWidget(self.frameSearch)

        self.spacer_sidebar = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self.layout_sidebar.addItem(self.spacer_sidebar)

        self.btn_about = QPushButton(self.sidebar)
        self.btn_about.setObjectName(u"btn_about")
        self.btn_about.setCheckable(True)
        self.btn_about.setAutoExclusive(True)
        self.btn_about.setProperty(u"nav", True)
        self.layout_sidebar.addWidget(self.btn_about)

        self.btn_account = QPushButton(self.sidebar)
        self.btn_account.setObjectName(u"btn_account")
        self.btn_account.setCheckable(True)
        self.btn_account.setAutoExclusive(True)
        self.btn_account.setProperty(u"nav", True)
        self.layout_sidebar.addWidget(self.btn_account)

        self.layout_body.addWidget(self.sidebar, 0)   # сайдбар своей ширины

        # --- контент: забирает ВСЁ свободное место (без потолка в 1000px) ---
        self.content_area = QFrame(self.body_container)
        self.content_area.setObjectName(u"content_area")
        self.content_area.setMinimumSize(QSize(400, 0))
        self.content_area.setMaximumSize(QSize(QWIDGETSIZE_MAX, QWIDGETSIZE_MAX))
        self.content_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.content_area.setStyleSheet(u"border-radius:10px")
        self.content_area.setFrameShape(QFrame.Shape.StyledPanel)
        self.layout_content = QVBoxLayout(self.content_area)
        self.layout_content.setObjectName(u"layout_content")
        self.layout_content.setContentsMargins(0, 0, 0, 0)

        self.stacked_pages = QStackedWidget(self.content_area)
        self.stacked_pages.setObjectName(u"stacked_pages")
        self.stacked_pages.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.page_home = QWidget()
        self.page_home.setObjectName(u"page_home")
        self.layout_home = QVBoxLayout(self.page_home)
        self.label_home = QLabel(self.page_home)
        self.label_home.setObjectName(u"label_home")
        self.label_home.setStyleSheet(PAGE_STYLE)
        self.label_home.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_home.addWidget(self.label_home)
        self.stacked_pages.addWidget(self.page_home)

        self.page_about = QWidget()
        self.page_about.setObjectName(u"page_about")
        self.layout_about = QVBoxLayout(self.page_about)
        self.label_about = QLabel(self.page_about)
        self.label_about.setObjectName(u"label_about")
        self.label_about.setStyleSheet(PAGE_STYLE)
        self.label_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_about.addWidget(self.label_about)
        self.stacked_pages.addWidget(self.page_about)

        self.page_account = QWidget()
        self.page_account.setObjectName(u"page_account")
        self.layout_account = QVBoxLayout(self.page_account)
        self.label_account = QLabel(self.page_account)
        self.label_account.setObjectName(u"label_account")
        self.label_account.setStyleSheet(PAGE_STYLE)
        self.label_account.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_logout = QPushButton(self.page_account)
        self.btn_logout.setObjectName(u"btn_logout")
        self.btn_logout.setMinimumSize(QSize(220, 44))
        self.btn_logout.setStyleSheet(ROUND_BTN_STYLE)
        self.btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)
        self.layout_account.addWidget(self.label_account)
        self.layout_account.addWidget(self.btn_logout, 0, Qt.AlignmentFlag.AlignHCenter)
        self.stacked_pages.addWidget(self.page_account)

        self.layout_content.addWidget(self.stacked_pages)
        self.layout_body.addWidget(self.content_area, 1)   # stretch = 1
        self.layout_body.setStretch(0, 0)
        self.layout_body.setStretch(1, 1)
        self.layout_main.addWidget(self.body_container, 1)

        # --- плеер: высота фиксированная, ширина на всё окно ---
        self.player_bar = QFrame(self.centralwidget)
        self.player_bar.setObjectName(u"player_bar")
        self.player_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.player_bar.setMinimumSize(QSize(0, self.PLAYER_HEIGHT))
        self.player_bar.setMaximumSize(QSize(QWIDGETSIZE_MAX, self.PLAYER_HEIGHT))
        self.player_bar.setStyleSheet(PLAYER_BAR_STYLE)
        self.player_bar.setFrameShape(QFrame.Shape.StyledPanel)
        self.player_bar.setFrameShadow(QFrame.Shadow.Raised)

        self.gridLayout = QGridLayout(self.player_bar)
        self.gridLayout.setObjectName(u"gridLayout")
        self.gridLayout.setContentsMargins(10, 6, 10, 6)
        self.gridLayout.setHorizontalSpacing(8)
        self.gridLayout.setVerticalSpacing(4)
        # лево и право тянутся поровну -> центр управления всегда по центру окна
        self.gridLayout.setColumnStretch(0, 0)
        self.gridLayout.setColumnStretch(1, 1)
        self.gridLayout.setColumnStretch(2, 0)
        self.gridLayout.setColumnStretch(3, 1)
        self.gridLayout.setColumnMinimumWidth(1, 170)
        self.gridLayout.setColumnMinimumWidth(3, 110)
        self.gridLayout.setRowStretch(0, 0)
        self.gridLayout.setRowStretch(1, 1)

        # лево: обложка + текст
        self.left_panel = QWidget(self.player_bar)
        self.left_panel.setObjectName(u"left_panel")
        self.left_panel.setSizePolicy(_side_policy())
        self.layout_left_panel = QHBoxLayout(self.left_panel)
        self.layout_left_panel.setObjectName(u"layout_left_panel")
        self.layout_left_panel.setSpacing(12)
        self.layout_left_panel.setContentsMargins(0, 0, 0, 0)

        self.label_cover = QLabel(self.left_panel)
        self.label_cover.setObjectName(u"label_cover")
        self.label_cover.setMinimumSize(QSize(56, 56))
        self.label_cover.setMaximumSize(QSize(56, 56))
        self.label_cover.setStyleSheet(u"background-color: #2b2b2b; border-radius: 6px;")
        self.label_cover.setScaledContents(True)
        self.label_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_left_panel.addWidget(self.label_cover, 0)

        self.track_text_panel = QWidget(self.left_panel)
        self.track_text_panel.setObjectName(u"track_text_panel")
        self.layout_track_text = QVBoxLayout(self.track_text_panel)
        self.layout_track_text.setObjectName(u"layout_track_text")
        self.layout_track_text.setSpacing(2)
        self.layout_track_text.setContentsMargins(0, 0, 0, 0)
        self.spacer_track_top = QSpacerItem(20, 4, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self.layout_track_text.addItem(self.spacer_track_top)
        self.label_title = QLabel(self.track_text_panel)
        self.label_title.setObjectName(u"label_title")
        self.label_title.setStyleSheet(u"font-size:14px; font-weight:bold; color:#ffffff;")
        self.layout_track_text.addWidget(self.label_title)
        self.label_artist = QLabel(self.track_text_panel)
        self.label_artist.setObjectName(u"label_artist")
        self.label_artist.setStyleSheet(u"font-size:12px; color:#9e9e9e;")
        self.layout_track_text.addWidget(self.label_artist)
        self.spacer_track_bottom = QSpacerItem(20, 4, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self.layout_track_text.addItem(self.spacer_track_bottom)
        self.layout_left_panel.addWidget(self.track_text_panel, 0)
        self.spacer_left = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.layout_left_panel.addItem(self.spacer_left)   # лишняя ширина уходит сюда
        self.gridLayout.addWidget(self.left_panel, 1, 1, 3, 1)

        # центр: управление (фиксированная группа)
        self.center_panel = QWidget(self.player_bar)
        self.center_panel.setObjectName(u"center_panel")
        self.center_panel.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.layout_center_panel = QHBoxLayout(self.center_panel)
        self.layout_center_panel.setObjectName(u"layout_center_panel")
        self.layout_center_panel.setSpacing(12)
        self.layout_center_panel.setContentsMargins(0, 0, 0, 0)

        self.controls_left = QWidget(self.center_panel)
        self.controls_left.setObjectName(u"controls_left")
        self.controls_left.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.layout_controls_left = QHBoxLayout(self.controls_left)
        self.layout_controls_left.setObjectName(u"layout_controls_left")
        self.layout_controls_left.setSpacing(8)
        self.layout_controls_left.setContentsMargins(0, 0, 0, 0)

        self.btn_like = _icon_button(
            self.controls_left, u"btn_like",
            u":/icons/icons/favorite_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            style=GHOST_BTN_STYLE,
        )
        self.btn_like.setCheckable(True)
        self.layout_controls_left.addWidget(self.btn_like)

        self.btn_shuffle = _icon_button(
            self.controls_left, u"btn_shuffle",
            u":/icons/icons/shuffle_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            style=GHOST_BTN_STYLE,
        )
        self.btn_shuffle.setCheckable(True)
        self.layout_controls_left.addWidget(self.btn_shuffle)
        self.layout_center_panel.addWidget(self.controls_left)

        self.controls_playback = QWidget(self.center_panel)
        self.controls_playback.setObjectName(u"controls_playback")
        self.controls_playback.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.layout_controls_playback = QHBoxLayout(self.controls_playback)
        self.layout_controls_playback.setObjectName(u"layout_controls_playback")
        self.layout_controls_playback.setSpacing(12)
        self.layout_controls_playback.setContentsMargins(0, 0, 0, 0)

        self.btn_prev = _icon_button(
            self.controls_playback, u"btn_prev",
            u":/icons/icons/arrow_back_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            style=ROUND_BTN_STYLE,
        )
        self.layout_controls_playback.addWidget(self.btn_prev)

        self.btn_play = _icon_button(
            self.controls_playback, u"btn_play",
            u":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            size=48, icon_size=28, style=PLAY_BTN_STYLE,
        )
        self.layout_controls_playback.addWidget(self.btn_play)

        self.btn_next = _icon_button(
            self.controls_playback, u"btn_next",
            u":/icons/icons/arrow_forward_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            style=ROUND_BTN_STYLE,
        )
        self.layout_controls_playback.addWidget(self.btn_next)
        self.layout_center_panel.addWidget(self.controls_playback)

        self.controls_right = QWidget(self.center_panel)
        self.controls_right.setObjectName(u"controls_right")
        self.controls_right.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.layout_controls_right = QHBoxLayout(self.controls_right)
        self.layout_controls_right.setObjectName(u"layout_controls_right")
        self.layout_controls_right.setSpacing(8)
        self.layout_controls_right.setContentsMargins(0, 0, 0, 0)

        self.btn_repeat = _icon_button(
            self.controls_right, u"btn_repeat",
            u":/icons/icons/repeat_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
        )
        self.btn_repeat.setCheckable(True)
        self.layout_controls_right.addWidget(self.btn_repeat)

        self.btn_dislike = _icon_button(
            self.controls_right, u"btn_dislike",
            u":/icons/icons/heart_minus_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
        )
        self.btn_dislike.setCheckable(True)
        self.layout_controls_right.addWidget(self.btn_dislike)
        self.layout_center_panel.addWidget(self.controls_right)
        self.gridLayout.addWidget(self.center_panel, 1, 2, 3, 1)

        # право: очередь + громкость (прижаты к правому краю на любой ширине)
        self.right_panel = QWidget(self.player_bar)
        self.right_panel.setObjectName(u"right_panel")
        self.right_panel.setSizePolicy(_side_policy())
        self.layout_right_panel = QHBoxLayout(self.right_panel)
        self.layout_right_panel.setObjectName(u"layout_right_panel")
        self.layout_right_panel.setSpacing(0)
        self.layout_right_panel.setContentsMargins(0, 0, 0, 0)

        self.volume_queue_panel = QWidget(self.right_panel)
        self.volume_queue_panel.setObjectName(u"volume_queue_panel")
        self.layout_volume_queue = QHBoxLayout(self.volume_queue_panel)
        self.layout_volume_queue.setObjectName(u"layout_volume_queue")
        self.layout_volume_queue.setSpacing(8)
        self.layout_volume_queue.setContentsMargins(0, 0, 0, 0)
        self.horizontalSpacer_2 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.layout_volume_queue.addItem(self.horizontalSpacer_2)

        self.btn_queue = _icon_button(
            self.volume_queue_panel, u"btn_queue",
            u":/icons/icons/queue_music_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
        )
        self.layout_volume_queue.addWidget(self.btn_queue)

        self.slider_volume = QSlider(self.volume_queue_panel)
        self.slider_volume.setObjectName(u"slider_volume")
        self.slider_volume.setMaximumSize(QSize(24, 64))
        self.slider_volume.setStyleSheet(VOLUME_STYLE)
        self.slider_volume.setOrientation(Qt.Orientation.Vertical)
        self.slider_volume.setRange(0, 100)
        self.layout_volume_queue.addWidget(self.slider_volume)

        self.layout_right_panel.addWidget(self.volume_queue_panel)
        self.gridLayout.addWidget(self.right_panel, 1, 3, 3, 1)

        # прогресс трека — на всю ширину плеера
        self.horizontalSliderProgress = QSlider(self.player_bar)
        self.horizontalSliderProgress.setObjectName(u"horizontalSliderProgress")
        self.horizontalSliderProgress.setMinimumSize(QSize(0, 4))
        self.horizontalSliderProgress.setMaximumSize(QSize(QWIDGETSIZE_MAX, 6))
        self.horizontalSliderProgress.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.horizontalSliderProgress.setStyleSheet(PROGRESS_STYLE)
        self.horizontalSliderProgress.setOrientation(Qt.Orientation.Horizontal)
        self.horizontalSliderProgress.setRange(0, 0)
        self.gridLayout.addWidget(self.horizontalSliderProgress, 0, 1, 1, 3)

        self.layout_main.addWidget(self.player_bar, 0)
        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)
        QMetaObject.connectSlotsByName(MainWindow)

    def retranslateUi(self, MainWindow):
        _tr = QCoreApplication.translate
        MainWindow.setWindowTitle(_tr("MainWindow", u"Fresh Void", None))
        self.label_brand.setText(_tr("MainWindow", u"Fresh Void", None))
        self.btn_toggle_sidebar.setToolTip(_tr("MainWindow", u"Свернуть / развернуть меню", None))
        self.btn_toggle_sidebar.setText(_tr("MainWindow", u"<", None))
        self.btn_nav_home.setText(_tr("MainWindow", u"Главная", None))
        self.lineEdit.setText("")
        self.lineEdit.setPlaceholderText(_tr("MainWindow", u"   Поиск", None))
        self.pushButton.setText("")
        self.btn_about.setText(_tr("MainWindow", u"О программе", None))
        self.btn_account.setText(_tr("MainWindow", u"Аккаунт", None))
        self.label_home.setText(_tr("MainWindow", u"Главная — здесь будет лента треков", None))
        self.label_about.setText(_tr("MainWindow", u"Fresh Void — fresh sound from the Void", None))
        self.label_account.setText(_tr("MainWindow", u"Аккаунт", None))
        self.btn_logout.setText(_tr("MainWindow", u"Выйти из аккаунта", None))
        self.label_title.setText(_tr("MainWindow", u"Название трека", None))
        self.label_artist.setText(_tr("MainWindow", u"Исполнитель", None))


# ===========================================================================
#  ЧАСТЬ 2. ОСНОВА — настройки + логика окна
# ===========================================================================
SETTINGS_FILE = "settings.json"

settings_var = {
    "resolution": {"w": 0, "h": 0},
    "Login_info": {"username": "none", "password": "none", "mail": "none"},
    "player": {"volume": 70, "shuffle": False, "repeat": False},
    "sidebar": {"collapsed": False},
}


def upload_userinfo():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
        print(f"Не удалось загрузить настройки: {e}")
        return
    for section, defaults in settings_var.items():
        data = loaded.get(section)
        if isinstance(data, dict):
            defaults.update(data)


def save_userinfo():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings_var, f, ensure_ascii=False, indent=4)
    except OSError as e:
        print(f"Не удалось сохранить настройки: {e}")


upload_userinfo()


class HomeWindow(QMainWindow):
    search_requested = Signal(str)
    play_requested = Signal(bool)     # True — играть, False — пауза
    seek_requested = Signal(int)      # перемотка, мс
    volume_changed = Signal(int)      # 0..100
    player_command = Signal(str)      # "prev", "next", "queue", "like", "shuffle:on"...
    logout_requested = Signal()

    def __init__(self, username=None):
        super().__init__()

        # таймер создаём ДО setupUi: resize() внутри setupUi может вызвать resizeEvent
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(400)
        self.save_timer.timeout.connect(save_userinfo)

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.username = username or settings_var["Login_info"]["username"]
        self._is_playing = False
        self._is_seeking = False
        self._sidebar_collapsed = False

        self._icon_play = self._icon(
            u":/icons/icons/play_arrow_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            QStyle.StandardPixmap.SP_MediaPlay,
        )
        self._icon_pause = self._icon(
            u":/icons/icons/pause_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg",
            QStyle.StandardPixmap.SP_MediaPause,
        )

        self._nav_items = [
            (self.ui.btn_nav_home, u"Главная", u"Г"),
            (self.ui.btn_about, u"О программе", u"О"),
            (self.ui.btn_account, u"Аккаунт", u"А"),
        ]

        self._connect_signals()
        self._restore_state()
        self.load_resolution()

    # ---------- инициализация ----------
    def _connect_signals(self):
        ui = self.ui
        ui.btn_toggle_sidebar.clicked.connect(self.toggle_sidebar)
        for index, (btn, _full, _short) in enumerate(self._nav_items):
            btn.clicked.connect(lambda _checked=False, i=index: self.show_page(i))

        ui.pushButton.clicked.connect(self._on_search)
        ui.lineEdit.returnPressed.connect(self._on_search)

        ui.btn_play.clicked.connect(self.toggle_play)
        ui.btn_prev.clicked.connect(lambda: self.player_command.emit("prev"))
        ui.btn_next.clicked.connect(lambda: self.player_command.emit("next"))
        ui.btn_queue.clicked.connect(lambda: self.player_command.emit("queue"))
        ui.btn_shuffle.toggled.connect(self._on_shuffle)
        ui.btn_repeat.toggled.connect(self._on_repeat)
        ui.btn_like.toggled.connect(self._on_like)
        ui.btn_dislike.toggled.connect(self._on_dislike)

        ui.slider_volume.valueChanged.connect(self._on_volume)
        ui.horizontalSliderProgress.sliderPressed.connect(self._on_seek_start)
        ui.horizontalSliderProgress.sliderReleased.connect(self._on_seek_end)

        ui.btn_logout.clicked.connect(self._on_logout)

    def _restore_state(self):
        ui = self.ui
        player = settings_var["player"]

        ui.slider_volume.blockSignals(True)
        ui.slider_volume.setValue(int(player.get("volume", 70)))
        ui.slider_volume.blockSignals(False)

        for btn, key in ((ui.btn_shuffle, "shuffle"), (ui.btn_repeat, "repeat")):
            btn.blockSignals(True)
            btn.setChecked(bool(player.get(key, False)))
            btn.blockSignals(False)
            self._set_active(btn, btn.isChecked())

        self._apply_sidebar(bool(settings_var["sidebar"].get("collapsed", False)))
        self.set_playing(False)
        self.set_track("", "")
        self.ui.label_account.setText(f"Пользователь: {self.username}")
        self.show_page(0)

    # ---------- сайдбар / страницы ----------
    def toggle_sidebar(self):
        self._apply_sidebar(not self._sidebar_collapsed)
        settings_var["sidebar"]["collapsed"] = self._sidebar_collapsed
        self.save_timer.start()

    def _apply_sidebar(self, collapsed):
        self._sidebar_collapsed = collapsed
        ui = self.ui
        width = ui.SIDEBAR_COLLAPSED if collapsed else ui.SIDEBAR_EXPANDED
        ui.sidebar.setMinimumWidth(width)
        ui.sidebar.setMaximumWidth(width)
        ui.btn_toggle_sidebar.setText(u">" if collapsed else u"<")
        ui.label_brand.setText(u"FV" if collapsed else u"Fresh Void")
        ui.frameSearch.setVisible(not collapsed)
        for btn, full, short in self._nav_items:
            btn.setText(short if collapsed else full)
            btn.setToolTip(full)
            btn.setProperty("collapsed", collapsed)
            self._repolish(btn)

    def show_page(self, index):
        self.ui.stacked_pages.setCurrentIndex(index)
        btn = self._nav_items[index][0]
        if not btn.isChecked():
            btn.setChecked(True)

    # ---------- поиск ----------
    def _on_search(self):
        text = self.ui.lineEdit.text().strip()
        if not text:
            return
        self.show_page(0)
        self.search_requested.emit(text)

    # ---------- плеер ----------
    def toggle_play(self):
        self.set_playing(not self._is_playing)
        self.play_requested.emit(self._is_playing)

    def set_playing(self, playing):
        self._is_playing = bool(playing)
        self.ui.btn_play.setIcon(self._icon_pause if playing else self._icon_play)
        self.ui.btn_play.setToolTip(u"Пауза" if playing else u"Играть")

    def set_track(self, title, artist, cover=None):
        self.ui.label_title.setText(title or u"Ничего не играет")
        self.ui.label_artist.setText(artist or u"Выберите трек")
        self.ui.label_cover.setPixmap(QPixmap(cover) if cover else QPixmap())

    def set_duration(self, ms):
        self.ui.horizontalSliderProgress.setRange(0, max(0, int(ms)))

    def set_position(self, ms):
        if not self._is_seeking:
            self.ui.horizontalSliderProgress.setValue(int(ms))

    def _on_volume(self, value):
        settings_var["player"]["volume"] = int(value)
        self.save_timer.start()
        self.volume_changed.emit(int(value))

    def _on_seek_start(self):
        self._is_seeking = True

    def _on_seek_end(self):
        self._is_seeking = False
        self.seek_requested.emit(self.ui.horizontalSliderProgress.value())

    def _on_shuffle(self, checked):
        settings_var["player"]["shuffle"] = bool(checked)
        self.save_timer.start()
        self._set_active(self.ui.btn_shuffle, checked)
        self.player_command.emit("shuffle:on" if checked else "shuffle:off")

    def _on_repeat(self, checked):
        settings_var["player"]["repeat"] = bool(checked)
        self.save_timer.start()
        self._set_active(self.ui.btn_repeat, checked)
        self.player_command.emit("repeat:on" if checked else "repeat:off")

    def _on_like(self, checked):
        if checked and self.ui.btn_dislike.isChecked():
            self._uncheck_silently(self.ui.btn_dislike)
        self._set_active(self.ui.btn_like, checked)
        self.player_command.emit("like" if checked else "unlike")

    def _on_dislike(self, checked):
        if checked and self.ui.btn_like.isChecked():
            self._uncheck_silently(self.ui.btn_like)
        self._set_active(self.ui.btn_dislike, checked)
        self.player_command.emit("dislike" if checked else "undislike")

    # ---------- аккаунт ----------
    def _on_logout(self):
        settings_var["Login_info"] = {"username": "none", "password": "none", "mail": "none"}
        save_userinfo()
        self.logout_requested.emit()

    # ---------- настройки / события окна ----------
    def load_resolution(self):
        try:
            w = int(settings_var["resolution"].get("w") or 0)
            h = int(settings_var["resolution"].get("h") or 0)
        except (TypeError, ValueError):
            return
        minimum = self.minimumSize()
        if w >= minimum.width() and h >= minimum.height():
            self.resize(w, h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # размер развёрнутого/фуллскрин окна не запоминаем — иначе сломается обычный запуск
        if not (self.isMaximized() or self.isFullScreen()):
            settings_var["resolution"]["w"] = event.size().width()
            settings_var["resolution"]["h"] = event.size().height()
            self.save_timer.start()   # пишем файл не на каждый пиксель, а через 400 мс

    def closeEvent(self, event):
        self.save_timer.stop()
        save_userinfo()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if (event.key() == Qt.Key.Key_Space
                and not isinstance(QApplication.focusWidget(), QLineEdit)):
            self.toggle_play()
            event.accept()
            return
        if event.key() == Qt.Key.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
            event.accept()
            return
        super().keyPressEvent(event)

    # ---------- мелочи ----------
    @staticmethod
    def _icon(res_path, fallback):
        icon = QIcon(res_path)
        return icon if not icon.isNull() else QApplication.style().standardIcon(fallback)

    @staticmethod
    def _repolish(widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _uncheck_silently(self, button):
        button.blockSignals(True)
        button.setChecked(False)
        button.blockSignals(False)
        self._set_active(button, False)

    def _set_active(self, button, active):
        button.setProperty("active", bool(active))
        self._repolish(button)


if __name__ == "__main__":
    from theme import apply_dark_theme

    app = QApplication(sys.argv)
    apply_dark_theme(app)
    window = HomeWindow()
    window.show()
    sys.exit(app.exec())