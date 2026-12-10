# login_window.py
import sys
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit,
                             QPushButton, QMessageBox, QVBoxLayout)
import db


class AuthWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Рунические земли — вход")
        self.user = None
        self.setFixedSize(320, 300)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Логин"))
        self.login_edit = QLineEdit()
        layout.addWidget(self.login_edit)

        layout.addWidget(QLabel("Пароль"))
        self.pass_edit = QLineEdit()
        self.pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.pass_edit)

        btn_login = QPushButton("Войти")
        btn_login.clicked.connect(self.try_login)
        layout.addWidget(btn_login)

        btn_reg = QPushButton("Регистрация")
        btn_reg.clicked.connect(self.try_register)
        layout.addWidget(btn_reg)

        btn_reset = QPushButton("Забыли пароль?")
        btn_reset.clicked.connect(self.try_reset)
        layout.addWidget(btn_reset)

        btn_wipe = QPushButton("Сбросить аккаунт")
        btn_wipe.clicked.connect(self.try_wipe)
        layout.addWidget(btn_wipe)


    def try_login(self):
        user = db.login(self.login_edit.text().strip(), self.pass_edit.text())
        if user:
            self.user = user
            self.close()          # окно закрылось -> app.exec() завершится
        else:
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль")

    def try_register(self):
        ok, msg = db.register(self.login_edit.text().strip(), self.pass_edit.text())
        if ok:
            QMessageBox.information(self, "Готово", msg)
        else:
            QMessageBox.warning(self, "Ошибка", msg)

    def try_reset(self):
        from PyQt6.QtWidgets import QInputDialog
        username = self.login_edit.text().strip()
        if not username:
            QMessageBox.warning(self, "Ошибка", "Введи логин в поле выше")
            return
        new_pass, ok = QInputDialog.getText(
            self, "Сброс пароля", f"Новый пароль для {username}:",
            QLineEdit.EchoMode.Password)
        if not ok:
            return
        ok_result, msg = db.reset_password(username, new_pass)
        if ok_result:
            QMessageBox.information(self, "Готово", msg)
        else:
            QMessageBox.warning(self, "Ошибка", msg)

    def try_wipe(self):
        from PyQt6.QtWidgets import QInputDialog
        username = self.login_edit.text().strip()
        if not username:
            QMessageBox.warning(self, "Ошибка", "Введи логин в поле выше")
            return
        # подтверждение вводом слова ДА — от случайного клика
        text, ok = QInputDialog.getText(
            self, "Сброс аккаунта",
            f"Введи ДА, чтобы сбросить прогресс аккаунта {username}:")
        if not ok or text.strip().upper() != "ДА":
            return
        user = db.login(username, self.pass_edit.text())
        if not user:
            QMessageBox.warning(self, "Ошибка", "Неверный пароль — сброс запрещён")
            return
        db.reset_progress(user["id"])
        QMessageBox.information(self, "Готово", "Прогресс сброшен. Можно входить.")


def run_auth():
    """Открывает окно входа. Возвращает пользователя или None (отказ)."""
    app = QApplication(sys.argv)
    window = AuthWindow()
    window.show()
    app.exec()                    # блокирует, пока окно не закроют
    return window.user
