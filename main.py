import os
import sys
import psycopg2
from psycopg2 import Error, connect
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from email_validator import validate_email, EmailNotValidError
from pathlib import Path


from PySide6.QtCore import (
    QCoreApplication,
    QMetaObject,
    QSize,
    Qt,
    Signal, QEvent,QTimer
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
import json

def upload_userinfo():
    global settings_var
    try:
        with open("settings.json", "r", encoding="utf-8") as f:
            loaded=json.load(f)
        settings_var["Login_info"].update(loaded.get("Login_info",{}))
    except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
        print(f"Не удалось загрузить настройки: {e}")

def load_userinfo(self):
    info = settings_var["Login_info"]
    if info["username"] == "none" or info["password"] == "none" or info["mail"] == "none":
        return
    print("avava")
    login_register_def(self, info["username"], info["password"], info["mail"])

SETTINGS_FILE = Path(__file__).parent / "settings.json"
if not SETTINGS_FILE.exists():
    settings_var = {
        "resolution": {
            "w":0,
            "h":0,
        },
        "Login_info": {
            "username": "none",
            "password": "none",
            "mail": "none",
        }
    }

upload_userinfo()

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")

        MainWindow.resize(765, 600)
        MainWindow.setMinimumSize(QSize(420, 560))

        MainWindow.setStyleSheet(
            u"background-color: qlineargradient("
            u"spread:pad, x1:0, y1:0, x2:1, y2:1, "
            u"stop:0 #0e0245, stop:0.5 #212121, stop:1 rgb(37, 33, 80));"
        )

        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")

        self.verticalLayout = QVBoxLayout(self.centralwidget)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.verticalLayout.setContentsMargins(20, 40, 20, 40)
        self.verticalLayout.setSpacing(10)

        # --- Шапка ---
        self.label = QLabel(self.centralwidget)
        self.label.setObjectName(u"label")

        font = QFont()
        font.setFamilies([u"Sitka Text"])
        font.setPointSize(48)
        self.label.setFont(font)

        self.label.setStyleSheet(
            u"color:#ffffff; background-color:rgba(21,21,21,0);"
        )
        self.label.setAlignment(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
        )

        # Заголовок не должен растягиваться по вертикали
        self.label.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed
        )

        self.label_3 = QLabel(self.centralwidget)
        self.label_3.setObjectName(u"label_3")

        font1 = QFont()
        font1.setFamilies([u"Century751 SeBd BT"])
        font1.setPointSize(12)
        font1.setBold(True)
        self.label_3.setFont(font1)

        self.label_3.setStyleSheet(
            u"color:#ffffff; background-color:rgba(21,21,21,0);"
        )

        # Подзаголовок не должен занимать лишнее место
        self.label_3.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed
        )

        self.verticalLayout.addWidget(
            self.label,
            0,
            Qt.AlignmentFlag.AlignHCenter
        )

        self.verticalLayout.addWidget(
            self.label_3,
            0,
            Qt.AlignmentFlag.AlignHCenter
        )

        self.verticalLayout.addSpacing(20)

        # --- Рамка с формой ---
        self.Frame = QFrame(self.centralwidget)
        self.Frame.setObjectName(u"Frame")
        self.Frame.setStyleSheet(
            u"background-color:rgba(35,35,35,150); border-radius:20px;"
        )

        # Форма не должна растягиваться на весь экран по вертикали
        self.Frame.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Maximum
        )

        # Максимальная ширина формы
        # 675 ширина полей + 25 слева + 25 справа = 725
        self.Frame.setMaximumWidth(725)

        self.verticalLayout_2 = QVBoxLayout(self.Frame)
        self.verticalLayout_2.setObjectName(u"verticalLayout_2")
        self.verticalLayout_2.setContentsMargins(25, 25, 25, 25)
        self.verticalLayout_2.setSpacing(20)

        line_edit_style = (
            u"background-color:rgba(255,255,255,10);"
            u"border:1px solid rgba(255,255,255,70);"
            u"border-radius:20px;"
            u"color:#ffffff;"
            u"padding-left:15px;"
        )

        def setup_line_edit(line_edit):
            line_edit.setMinimumSize(QSize(0, 50))
            line_edit.setMaximumWidth(675)
            line_edit.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
            line_edit.setStyleSheet(line_edit_style)

            self.verticalLayout_2.addWidget(line_edit)

        self.lineEdit = QLineEdit(self.Frame)
        self.lineEdit.setObjectName(u"lineEdit")
        setup_line_edit(self.lineEdit)

        self.lineEdit_2 = QLineEdit(self.Frame)
        self.lineEdit_2.setObjectName(u"lineEdit_2")
        setup_line_edit(self.lineEdit_2)

        self.lineEdit_3 = QLineEdit(self.Frame)
        self.lineEdit_3.setObjectName(u"lineEdit_3")
        setup_line_edit(self.lineEdit_3)

        self.verticalLayout_2.addSpacing(10)

        self.ErrorMessage = QLabel("",self.Frame)

        self.pushButton = QPushButton(self.Frame)
        self.pushButton.setObjectName(u"pushButton")

        self.pushButton.setMinimumSize(QSize(220, 50))
        self.pushButton.setMaximumHeight(50)
        self.pushButton.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed
        )


        font2 = QFont()
        font2.setPointSize(12)
        self.pushButton.setFont(font2)

        self.pushButton.setStyleSheet(
            u"color:#000000;"
            u"background-color:#ffffff;"
            u"border:1px solid rgba(255,255,255,70);"
            u"border-radius:10px;"
        )

        self.ErrorMessage.setFont(font1)

        self.ErrorMessage.setStyleSheet(
            u"color:rgba(255,255,255,255);"
        )
        self.ErrorMessage.setAlignment(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
        )

        self.verticalLayout_2.addWidget(
            self.pushButton,
            0,
            Qt.AlignmentFlag.AlignHCenter
        )

        self.verticalLayout_2.addWidget(
            self.ErrorMessage,
            0,
            Qt.AlignmentFlag.AlignHCenter
        )

        # Центрируем форму по горизонтали
        self.form_center_layout = QHBoxLayout()
        self.form_center_layout.setContentsMargins(0, 0, 0, 0)

        self.form_center_layout.addStretch(1)
        self.form_center_layout.addWidget(self.Frame, 10000)
        self.form_center_layout.addStretch(1)

        self.verticalLayout.addLayout(self.form_center_layout)

        # Лишнее пространство по вертикали уходит вниз
        self.verticalLayout.addStretch(1)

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
                u"Войти / Зарегистрироваться",
                None,
            )
        )


def login_register_def(self,username,password,mail):
    if not username or not password:
        self.ui.ErrorMessage.setText('Заполните все данные')
        self.timer.start(5000)
        return

    user = zapros_to_bd("SELECT username FROM users WHERE username=%s", (username,), True)
    user_email = zapros_to_bd("SELECT mail FROM users WHERE username=%s", (username,), True)
    user_password = zapros_to_bd("SELECT password FROM users WHERE username=%s", (username,), True)

    # 1. Ошибка БД — проверяем первой и отдельно
    if None in (user, user_email, user_password):
        self.ui.ErrorMessage.setText("Ошибка базы данных, попробуйте позже")
        self.timer.start(5000)
        return

    if not user:
        # --- РЕГИСТРАЦИЯ ---
        res_correct_mail = check_email(mail)
        if not res_correct_mail["valid"]:
            self.ui.ErrorMessage.setText("Не валидная почта")
            self.timer.start(5000)
            return

        if user_email:
            self.ui.ErrorMessage.setText("Этот email уже используется другим пользователем")
            self.timer.start(5000)
            return

        result = zapros_to_bd('INSERT INTO users (username,mail,password,status) VALUES (%s,%s,%s,%s)',
                              (username, mail, password, "user"), False)
        if result is None:
            self.ui.ErrorMessage.setText("Ошибка базы данных, попробуйте позже")
            self.timer.start(5000)
            return

        print(f"Пользователь {username} успешно зарегистрирован и выполнен вход")
        self.login_successful.emit(username)

    else:
        # --- ВХОД ---
        if user_password[0][0] == password and user_email[0][0] == mail and user[0][0] == username:
            print(f"Успешный вход {username}")

            settings_var["Login_info"]["username"] = username
            settings_var["Login_info"]["password"] = password
            settings_var["Login_info"]["mail"] = mail

            with open("settings.json", "w", encoding="utf-8") as f:
                json.dump(settings_var, f, ensure_ascii=False, indent=4)

            self.login_successful.emit(username)
        else:
            self.ui.ErrorMessage.setText("Неверный логин, пароль или почта")
            self.timer.start(5000)

class LoginWindow(QMainWindow):
    login_successful = Signal(str)

    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.ui.lineEdit_2.setEchoMode(QLineEdit.EchoMode.Password) #заменяет пароль на звездочки в строке
        self.ui.pushButton.clicked.connect(self._on_submit)
        self.load_resolution()

        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self.ui.ErrorMessage.setText(""))
        if settings_var["Login_info"]["username"]=='none' or settings_var["Login_info"]["password"]=='none' or settings_var["Login_info"]["mail"]=='none':
            pass
        else:
            self.timer.singleShot(0,lambda: load_userinfo(self))

    def _on_submit(self):
        username = self.ui.lineEdit.text().strip()
        password = self.ui.lineEdit_2.text().strip()
        mail = self.ui.lineEdit_3.text().strip()
        login_register_def(self,username,password,mail)


    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = event.size().width()
        h = event.size().height()
        print(f"Окно изменилось: {w}x{h}")
        settings_var["resolution"]['w'] = w
        settings_var["resolution"]['h'] = h
        with open("settings.json", "w", encoding="utf-8") as f:
            json.dump(settings_var, f, ensure_ascii=False, indent=4)


    def load_resolution(self):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                settings=json.load(f)
                w = settings["resolution"]['w']
                h = settings["resolution"]['h']
            self.resize(w, h)
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            pass

def check_email(mail): #Проверка почты на валидность
    try:
        result = validate_email(mail, check_deliverability=False)
        return {
            "valid": True,
            "normalized": result.normalized,
            "local_part": result.local_part,
            "domain": result.domain,
        }
    except EmailNotValidError as e:
        return {"valid": False, "error": str(e)}

def zapros_to_bd(zapros,params=None,fetch=True):
    connection = None
    cursor = None
    try:
        # Подключение к существующей базе данных
        connection = psycopg2.connect(user="postgres",
                                      # пароль, который указали при установке PostgreSQL
                                      password="1111",
                                      host="127.0.0.1",
                                      port="5432",
                                      database="fresh_void")
        # Курсор для выполнения операций с базой данных
        cursor = connection.cursor()
        if params is not None:
            cursor.execute(zapros,params)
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


if __name__ == "__main__":
    from theme import apply_dark_theme
    app = QApplication(sys.argv)
    apply_dark_theme(app)
    window = LoginWindow()
    window.show()
    sys.exit(app.exec())
