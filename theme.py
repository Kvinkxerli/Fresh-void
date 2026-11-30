from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QStyleFactory


def _dark_palette():
    pal = QPalette()
    r = QPalette.ColorRole
    pal.setColor(r.Window, QColor("#202020"))
    pal.setColor(r.WindowText, QColor("#ffffff"))
    pal.setColor(r.Base, QColor("#2d2d2d"))
    pal.setColor(r.AlternateBase, QColor("#333333"))
    pal.setColor(r.Text, QColor("#ffffff"))
    pal.setColor(r.Button, QColor("#2d2d2d"))
    pal.setColor(r.ButtonText, QColor("#ffffff"))
    pal.setColor(r.BrightText, QColor("#ff5555"))
    pal.setColor(r.Highlight, QColor("#ffffff"))
    pal.setColor(r.HighlightedText, QColor("#202020"))
    pal.setColor(r.ToolTipBase, QColor("#2d2d2d"))
    pal.setColor(r.ToolTipText, QColor("#ffffff"))
    pal.setColor(r.PlaceholderText, QColor("#9e9e9e"))
    pal.setColor(QPalette.ColorGroup.Disabled, r.Text, QColor("#7a7a7a"))
    pal.setColor(QPalette.ColorGroup.Disabled, r.ButtonText, QColor("#7a7a7a"))
    pal.setColor(QPalette.ColorGroup.Disabled, r.WindowText, QColor("#7a7a7a"))
    return pal


def _set_dark_scheme(app):
    try:
        # Qt 6.8+: сообщаем стилю, что тема тёмная, ДО его создания
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
        return True
    except (AttributeError, TypeError):
        return False


def apply_dark_theme(app):
    """Включает родной стиль Windows 11 на любом ПК.

    Стиль windows11 — это плагин Qt (qmodernwindowsstyle.dll), он уже
    поставляется вместе с PySide6 6.7+. Поэтому его не нужно копировать
    в проект: достаточно принудительно выбрать его по имени.
    """
    _set_dark_scheme(app)

    win11 = QStyleFactory.create("windows11")
    if win11 is not None:
        app.setStyle(win11)  # на Win10 тоже рисует в стиле Windows 11
        return

    # Старый PySide6 (< 6.7) — запасной вариант: Fusion + тёмная палитра
    app.setStyle("Fusion")
    app.setPalette(_dark_palette())
