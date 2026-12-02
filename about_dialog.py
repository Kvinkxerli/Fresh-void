from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class AboutDialog(QDialog):
    """Окно «О программе» с информацией о проекте и создателях."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("О программе — Fresh Void")
        self.setFixedSize(420, 260)
        self.setStyleSheet(
            "QDialog { background-color: #181818; color: #ffffff; }"
            "QLabel { color: #ffffff; background: transparent; }"
            "QPushButton {"
            "  background-color: #2b2b2b; color: #ffffff;"
            "  border: 1px solid #3c3c3c; border-radius: 6px; padding: 6px 18px;"
            "}"
            "QPushButton:hover { background-color: #3a3a3a; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)

        title = QLabel("Fresh Void")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("Кастомный музыкальный плеер на Python и PySide6.")
        subtitle.setWordWrap(True)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 13px; color: #cccccc;")

        creators = QLabel("<b>Создатели:</b> Kvinkxerli и Kniewew")
        creators.setAlignment(Qt.AlignmentFlag.AlignCenter)
        creators.setStyleSheet("font-size: 13px;")

        repo_link = QLabel(
            '<a href="https://github.com/Kvinkxerli/Fresh-void" '
            'style="color: #6cb4ff; text-decoration: none;">'
            "https://github.com/Kvinkxerli/Fresh-void</a>"
        )
        repo_link.setOpenExternalLinks(True)
        repo_link.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(6)
        layout.addWidget(creators)
        layout.addWidget(repo_link)
        layout.addStretch()
        layout.addWidget(btn_close, alignment=Qt.AlignmentFlag.AlignCenter)
