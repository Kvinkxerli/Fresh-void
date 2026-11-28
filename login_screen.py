import sys
from PySide6.QtCore import (
    QCoreApplication,
    QMetaObject,
    QPoint,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtGui import QCursor, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(765, 600)
        MainWindow.setStyleSheet(
            u"background-color: qlineargradient(\n"
            "    spread:pad, \n"
            "    x1:0, y1:0, \n"
            "    x2:1, y2:1, \n"
            "    stop:0 #0e0245, \n"
            "    stop:0.5 #212121, \n"
            "    stop:1 rgb(37, 33, 80)\n"
            ");"
        )
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.widget = QWidget(self.centralwidget)
        self.widget.setObjectName(u"widget")
        self.widget.setGeometry(QRect(0, 0, 761, 151))
        self.widget.setStyleSheet(u"background-color:rgba(21,21,21,0);")
        self.label = QLabel(self.widget)
        self.label.setObjectName(u"label")
        self.label.setGeometry(QRect(220, 40, 321, 61))
        font = QFont()
        font.setFamilies([u"Sitka Text"])
        font.setPointSize(48)
        self.label.setFont(font)
        self.label.setStyleSheet(
            u"color:#ffffff;\n"
            "background-color:rgba(21,21,21,0)"
        )
        self.label_3 = QLabel(self.widget)
        self.label_3.setObjectName(u"label_3")
        self.label_3.setGeometry(QRect(280, 90, 201, 20))
        font1 = QFont()
        font1.setFamilies([u"Century751 SeBd BT"])
        font1.setPointSize(12)
        font1.setBold(True)
        self.label_3.setFont(font1)
        self.label_3.setStyleSheet(
            u"color:#ffffff;\n"
            "background-color:rgba(21,21,21,0);"
        )
        self.Frame = QFrame(self.centralwidget)
        self.Frame.setObjectName(u"Frame")
        self.Frame.setGeometry(QRect(10, 220, 741, 351))
        self.Frame.setStyleSheet(
            u"background-color:rgba(35,35,35,150);\n"
            "border-radius:20px;"
        )
        self.verticalLayout_2 = QVBoxLayout(self.Frame)
        self.verticalLayout_2.setObjectName(u"verticalLayout_2")
        self.lineEdit = QLineEdit(self.Frame)
        self.lineEdit.setObjectName(u"lineEdit")
        self.lineEdit.setMinimumSize(QSize(0, 50))
        self.lineEdit.setStyleSheet(
            u"background-color:rgba(255,255,255,10);\n"
            "border:1px solid rgba(255,255,255,70);\n"
            "border-radius:20px;\n"
            "color:#ffffff"
        )

        self.verticalLayout_2.addWidget(self.lineEdit)

        self.lineEdit_2 = QLineEdit(self.Frame)
        self.lineEdit_2.setObjectName(u"lineEdit_2")
        self.lineEdit_2.setMinimumSize(QSize(0, 50))
        self.lineEdit_2.setStyleSheet(
            u"background-color:rgba(255,255,255,10);\n"
            "border:1px solid rgba(255,255,255,70);\n"
            "border-radius:20px;\n"
            "color:#ffffff"
        )

        self.verticalLayout_2.addWidget(self.lineEdit_2)

        self.lineEdit_3 = QLineEdit(self.Frame)
        self.lineEdit_3.setObjectName(u"lineEdit_3")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.lineEdit_3.sizePolicy().hasHeightForWidth())
        self.lineEdit_3.setSizePolicy(sizePolicy)
        self.lineEdit_3.setMinimumSize(QSize(0, 50))
        self.lineEdit_3.setStyleSheet(
            u"background-color:rgba(255,255,255,10);\n"
            "border:1px solid rgba(255,255,255,70);\n"
            "border-radius:20px;\n"
            "color:#ffffff"
        )

        self.verticalLayout_2.addWidget(self.lineEdit_3)

        self.pushButton = QPushButton(self.Frame)
        self.pushButton.setObjectName(u"pushButton")
        self.pushButton.setEnabled(True)
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Maximum)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.pushButton.sizePolicy().hasHeightForWidth())
        self.pushButton.setSizePolicy(sizePolicy1)
        self.pushButton.setMinimumSize(QSize(220, 50))
        self.pushButton.setMaximumSize(QSize(220, 50))
        font2 = QFont()
        font2.setPointSize(14)
        self.pushButton.setFont(font2)
        self.pushButton.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self.pushButton.setStyleSheet(
            u"color:#000000;\n"
            "background-color:#ffffff;\n"
            "border:1px solid rgba(255,255,255,70);\n"
            "border-radius:10px;"
        )

        self.verticalLayout_2.addWidget(self.pushButton, 0, Qt.AlignmentFlag.AlignHCenter)

        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)

        QMetaObject.connectSlotsByName(MainWindow)

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(
            QCoreApplication.translate("MainWindow", u"register or log in", None)
        )
        self.label.setText(
            QCoreApplication.translate("MainWindow", u"Fresh Void", None)
        )
        self.label_3.setText(
            QCoreApplication.translate("MainWindow", u"Fresh sound from the Void", None)
        )
        self.lineEdit.setPlaceholderText(
            QCoreApplication.translate("MainWindow", u"username", None)
        )
        self.lineEdit_2.setPlaceholderText(
            QCoreApplication.translate("MainWindow", u"password", None)
        )
        self.lineEdit_3.setPlaceholderText(
            QCoreApplication.translate("MainWindow", u"mail", None)
        )
        self.pushButton.setText(
            QCoreApplication.translate(
                "MainWindow",
                u"\u0412\u043e\u0439\u0442\u0438 \n \u0417\u0430\u0440\u0435\u0433\u0438\u0441\u0442\u0440\u0438\u0440\u043e\u0432\u0430\u0442\u044c\u0441\u044f",
                None,
            )
        )


class LoginWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        # Скрываем ввод пароля точками
        self.ui.lineEdit_2.setEchoMode(QLineEdit.EchoMode.Password)
        self.ui.pushButton.clicked.connect(self._on_submit)

    def _on_submit(self):
        username = self.ui.lineEdit.text().strip()
        password = self.ui.lineEdit_2.text()
        mail = self.ui.lineEdit_3.text().strip()
        print("Ввод:", username, mail, "*" * len(password))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LoginWindow()
    window.show()
    sys.exit(app.exec())