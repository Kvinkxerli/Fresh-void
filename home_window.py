import os
import sys

from PySide6.QtCore import QEasingCurve, QFile, QParallelAnimationGroup, QPropertyAnimation
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QMainWindow

from about_dialog import AboutDialog
import res_rc  # noqa: F401
from theme import apply_dark_theme


class HomeWindow(QMainWindow):
    """Главное окно плеера на базе home_window.ui."""

    SIDEBAR_EXPANDED_WIDTH = 230
    SIDEBAR_COLLAPSED_WIDTH = 56

    def __init__(self, parent=None):
        super().__init__(parent)
        ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "home_window.ui")
        ui_file = QFile(ui_path)
        ui_file.open(QFile.OpenModeFlag.ReadOnly)
        self.ui = QUiLoader().load(ui_file, self)
        ui_file.close()

        self.setWindowTitle(self.ui.windowTitle())
        self.resize(self.ui.size())
        self.setMinimumSize(self.ui.minimumSize())
        self.setCentralWidget(self.ui.centralWidget())

        self._sidebar_collapsed = False
        self._sidebar_anim_group = None

        if hasattr(self.ui, "btn_about"):
            self.ui.btn_about.clicked.connect(self.open_about_dialog)
        if hasattr(self.ui, "btn_toggle_sidebar"):
            self.ui.btn_toggle_sidebar.clicked.connect(self.toggle_sidebar)

    def toggle_sidebar(self):
        """Плавно сворачивает и разворачивает левый сайдбар."""
        sidebar = self.ui.sidebar
        start_w = sidebar.width()
        end_w = (
            self.SIDEBAR_EXPANDED_WIDTH
            if self._sidebar_collapsed
            else self.SIDEBAR_COLLAPSED_WIDTH
        )
        self._sidebar_collapsed = not self._sidebar_collapsed

        for name in (
            "label_brand",
            "btn_nav_search",
            "btn_nav_home",
            "btn_nav_collection",
            "btn_about",
            "btn_account",
        ):
            widget = getattr(self.ui, name, None)
            if widget is not None:
                widget.setVisible(not self._sidebar_collapsed)

        self.ui.btn_toggle_sidebar.setText(">" if self._sidebar_collapsed else "<")

        anim_min = QPropertyAnimation(sidebar, b"minimumWidth")
        anim_max = QPropertyAnimation(sidebar, b"maximumWidth")
        for anim in (anim_min, anim_max):
            anim.setDuration(220)
            anim.setStartValue(start_w)
            anim.setEndValue(end_w)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        group = QParallelAnimationGroup(self)
        group.addAnimation(anim_min)
        group.addAnimation(anim_max)
        self._sidebar_anim_group = group
        group.start()

    def open_about_dialog(self):
        dialog = AboutDialog(self)
        dialog.exec()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    apply_dark_theme(app)
    window = HomeWindow()
    window.show()
    sys.exit(app.exec())
