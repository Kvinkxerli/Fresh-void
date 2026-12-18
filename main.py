import sys

from PySide6.QtWidgets import (
    QApplication)

from login_screen import LoginWindow
from theme import apply_dark_theme
from player import PlayerWindow
from home_window_upd1 import HomeWindow

def main():
    app=QApplication(sys.argv)
    apply_dark_theme(app)

    login_window=LoginWindow()
    home_window=None
    login_window.show()

    def on_login_successful(username: str):
        nonlocal home_window
        try:
            home_window=HomeWindow(username)
            home_window.setWindowTitle(f"Fresh Void - {username}")
            home_window.show()
            login_window.close()

        except Exception as e:
            print(f"Ошибка при создании PlayerWindow: {e}")
            import traceback
            traceback.print_exc()

    login_window.login_successful.connect(on_login_successful)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
