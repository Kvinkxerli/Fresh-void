import sys

from PySide6.QtWidgets import (
    QApplication)

from login_screen import LoginWindow
from player import PlayerWindow
from theme import apply_dark_theme

def main():
    app=QApplication(sys.argv)
    apply_dark_theme(app)

    login_window=LoginWindow()
    player_window=PlayerWindow()

    login_window.show()

    def on_login_successful(username: str):
        player_window.setWindowTitle(f"Fresh Void — {username}")
        player_window.show()
        login_window.close()

    login_window.login_successful.connect(on_login_successful)
    login_window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
