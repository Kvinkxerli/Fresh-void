import sys

from PySide6.QtCore import (
    QCoreApplication,
    QMetaObject,
    QSize,
    Qt,
)
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
import os
import sys
from PySide6.QtCore import QObject, QUrl, Signal, Qt
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QPushButton,
    QApplication,
    QSlider,
    QGridLayout,
    QComboBox,
)

from login_screen import LoginWindow
from player import PlayerWindow

app=QApplication(sys.argv)

login_window=LoginWindow()
Player_window=PlayerWindow()
app_win=None

login_window.show()

sys.exit(app.exec())