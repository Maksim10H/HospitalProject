
import sys
import html
import requests
import uuid
from datetime import date, datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from requests.auth import HTTPBasicAuth

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QTextDocument, QPageLayout
from PySide6.QtPrintSupport import QPrinter, QPrintDialog
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QDialog,
    QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox,
    QCheckBox, QComboBox, QTabWidget, QTextEdit,
    QDialogButtonBox, QDateEdit, QGroupBox, QFileDialog,
    QFrame, QGridLayout, QAbstractItemView, QScrollArea
)


API = "http://127.0.0.1:8000/api/"


class APIClient:
    def __init__(self, username, password):
        self.auth = HTTPBasicAuth(username, password)
        self.session = requests.Session()
        self.session.auth = self.auth
        self.session.headers.update({"Accept": "application/json"})

    def request(self, method, endpoint, **kwargs):
        response = self.session.request(
            method,
            API + endpoint,
            timeout=15,
            **kwargs
        )
        response.raise_for_status()

        if response.status_code == 204 or not response.content:
            return None

        return response.json()

    def get(self, endpoint, params=None):
        return self.request("GET", endpoint, params=params)

    def post(self, endpoint, data):
        return self.request("POST", endpoint, json=data)

    def patch(self, endpoint, data):
        return self.request("PATCH", endpoint, json=data)

    def delete(self, endpoint):
        return self.request("DELETE", endpoint)


def show_error(parent, error):
    if isinstance(error, requests.HTTPError):
        response = error.response
        try:
            details = response.json()
        except Exception:
            details = response.text

        QMessageBox.critical(
            parent,
            "Ошибка сервера",
            f"HTTP {response.status_code}\n\n{details}"
        )
    else:
        QMessageBox.critical(parent, "Ошибка", str(error))



def calculate_age(value):
    """Возраст на текущую дату по ISO-дате рождения."""
    if not value:
        return "Не указан"
    try:
        born = datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
        today = date.today()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        return f"{age} лет"
    except (ValueError, TypeError):
        return "Не указан"


def make_date_edit(value=None):
    widget = QDateEdit()
    widget.setCalendarPopup(True)
    widget.setDisplayFormat("dd.MM.yyyy")
    widget.setSpecialValueText("Не указана")
    widget.setMinimumDate(QDate(1900, 1, 1))
    widget.setDate(widget.minimumDate())

    if value:
        date = QDate.fromString(str(value), "yyyy-MM-dd")
        if date.isValid():
            widget.setDate(date)

    return widget


def date_value(widget):
    if widget.date() == widget.minimumDate():
        return None
    return widget.date().toString("yyyy-MM-dd")


def display_date(value):
    if not value:
        return "Не указана"
    date = QDate.fromString(str(value), "yyyy-MM-dd")
    return date.toString("dd.MM.yyyy") if date.isValid() else str(value)


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Вход в реестр пациентов")
        self.setMinimumWidth(350)
        self.client = None

        layout = QVBoxLayout(self)

        title = QLabel("Реестр пациентов")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)

        form = QFormLayout()

        self.username = QLineEdit()
        self.username.setPlaceholderText("Введите логин")
        self.username.setText("doctor")

        self.password = QLineEdit()
        self.password.setPlaceholderText("Введите пароль")
        self.password.setEchoMode(QLineEdit.Password)

        form.addRow("Логин:", self.username)
        form.addRow("Пароль:", self.password)
        layout.addLayout(form)

        self.login_button = QPushButton("Войти")
        self.login_button.clicked.connect(self.login)
        layout.addWidget(self.login_button)

        self.password.returnPressed.connect(self.login)

    def login(self):
        username = self.username.text().strip()
        password = self.password.text()

        if not username or not password:
            QMessageBox.warning(
                self, "Вход", "Введите логин и пароль."
            )
            return

        self.login_button.setEnabled(False)

        try:
            client = APIClient(username, password)
            client.get("patients/")

            self.client = client
            self.accept()

        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code in (401, 403):
                QMessageBox.warning(
                    self, "Ошибка входа",
                    "Неверный логин или пароль."
                )
            else:
                show_error(self, error)

        except requests.RequestException:
            QMessageBox.critical(
                self, "Нет соединения",
                "Не удалось подключиться к серверу Django.\n"
                "Проверьте, запущен ли сервер."
            )

        finally:
            self.login_button.setEnabled(True)


class PatientDialog(QDialog):
    def __init__(self, parent=None, patient=None, client=None, include_related=False):
        super().__init__(parent)
        self.patient = patient or {}
        self.client = client
        self.include_related = include_related
        self.related_cases = []
        self.related_examinations = []
        self.setWindowTitle(
            "Редактирование пациента" if patient else
            ("Новая анкета пациента" if include_related else "Новый пациент")
        )
        self.resize(1100 if include_related else 760, 900 if include_related else 650)
        self.setMinimumSize(760, 620)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.last_name = QLineEdit(self.patient.get("last_name", ""))
        self.first_name = QLineEdit(self.patient.get("first_name", ""))
        self.patronymic = QLineEdit(self.patient.get("patronymic", ""))

        self.birth_date = make_date_edit(
            self.patient.get("birth_date")
        )

        self.sex = QComboBox()
        self.sex.addItem("Неизвестно", "U")
        self.sex.addItem("Мужской", "M")
        self.sex.addItem("Женский", "F")
        index = self.sex.findData(self.patient.get("sex", "U"))
        self.sex.setCurrentIndex(max(index, 0))

        self.workplace = QLineEdit(
            self.patient.get("workplace", "")
        )

        address = {}
        addresses = self.patient.get("addresses", [])
        if addresses:
            address = addresses[0]

        self.region = QLineEdit(address.get("region", ""))
        self.district = QLineEdit(address.get("district", ""))
        self.locality = QLineEdit(address.get("locality", ""))
        self.street = QLineEdit(address.get("street", ""))
        self.house = QLineEdit(address.get("house", ""))
        self.building = QLineEdit(address.get("building", ""))
        self.apartment = QLineEdit(address.get("apartment", ""))

        form.addRow("Фамилия:", self.last_name)
        form.addRow("Имя:", self.first_name)
        form.addRow("Отчество:", self.patronymic)
        form.addRow("Дата рождения:", self.birth_date)
        form.addRow("Пол:", self.sex)
        form.addRow("Место работы:", self.workplace)

        address_group = QGroupBox("Адрес")
        address_form = QFormLayout(address_group)
        address_form.addRow("Регион:", self.region)
        address_form.addRow("Район:", self.district)
        address_form.addRow("Населённый пункт:", self.locality)
        address_form.addRow("Улица:", self.street)
        address_form.addRow("Дом:", self.house)
        address_form.addRow("Корпус:", self.building)
        address_form.addRow("Квартира:", self.apartment)

        layout.addLayout(form)
        layout.addWidget(address_group)

        if self.include_related:
            self.related_tabs = QTabWidget()
            self.related_tabs.addTab(self.create_related_editor("case"), "Случаи заболеваний")
            self.related_tabs.addTab(self.create_related_editor("examination"), "Обследования")
            layout.addWidget(self.related_tabs, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def create_related_editor(self, kind):
        page = QWidget()
        layout = QVBoxLayout(page)
        table = QTableWidget()
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setDefaultSectionSize(34)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        if kind == "case":
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(["Диагноз", "Тип", "Дата выявления", "Статус"])
            self.case_intake_table = table
            add_callback = self.add_intake_case
            edit_callback = self.edit_intake_case
            remove_callback = self.remove_intake_case
        else:
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(["Вид обследования", "Дата", "Результат", "Связанный случай"])
            self.examination_intake_table = table
            add_callback = self.add_intake_examination
            edit_callback = self.edit_intake_examination
            remove_callback = self.remove_intake_examination

        layout.addWidget(table, 1)
        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить")
        add_button.setObjectName("primaryButton")
        edit_button = QPushButton("Изменить")
        remove_button = QPushButton("Убрать")
        add_button.clicked.connect(add_callback)
        edit_button.clicked.connect(edit_callback)
        remove_button.clicked.connect(remove_callback)
        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(remove_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        return page

    def refresh_intake_tables(self):
        if not self.include_related:
            return
        self.case_intake_table.setRowCount(len(self.related_cases))
        for row, record in enumerate(self.related_cases):
            case_type_names = {
                "new": "Впервые выявленный", "relapse": "Рецидив",
                "other": "Другой", "unknown": "Неизвестно"
            }
            status_names = {
                "active": "Активный", "closed": "Завершён", "unknown": "Неизвестно"
            }
            values = [
                record.get("_label", "Диагноз не указан"),
                case_type_names.get(record.get("case_type"), "Не указан"),
                display_date(record.get("detection_date")),
                status_names.get(record.get("status"), "Неизвестно"),
            ]
            for col, value in enumerate(values):
                self.case_intake_table.setItem(row, col, QTableWidgetItem(str(value or "")))
            self.case_intake_table.item(row, 0).setData(Qt.UserRole, row)

        self.examination_intake_table.setRowCount(len(self.related_examinations))
        for row, record in enumerate(self.related_examinations):
            linked = record.get("_case_label") or ("Без привязки" if not record.get("disease_case") else str(record.get("disease_case")))
            result_names = {
                "positive": "Положительный", "negative": "Отрицательный",
                "unknown": "Неизвестно", "not_examined": "Не исследовалось",
                "not_applicable": "Не применимо"
            }
            values = [
                record.get("_label", "Обследование"),
                display_date(record.get("examination_date")),
                result_names.get(record.get("result"), "Не указан"),
                linked,
            ]
            for col, value in enumerate(values):
                self.examination_intake_table.setItem(row, col, QTableWidgetItem(str(value or "")))
            self.examination_intake_table.item(row, 0).setData(Qt.UserRole, row)

    def selected_intake_index(self, table, title):
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, title, "Сначала выберите запись в таблице.")
            return None
        return row

    def add_intake_case(self):
        try:
            dialog = DiseaseCaseDialog(self.client, None, self)
            if not dialog.exec():
                return
            record = dialog.get_data()
            record["_local_id"] = f"local_case_{uuid.uuid4().hex}"
            record["_label"] = dialog.diagnosis.currentText()
            self.related_cases.append(record)
            self.refresh_intake_tables()
        except Exception as error:
            show_error(self, error)

    def edit_intake_case(self):
        row = self.selected_intake_index(self.case_intake_table, "Случаи заболеваний")
        if row is None:
            return
        old = self.related_cases[row]
        try:
            dialog = DiseaseCaseDialog(self.client, None, self, old)
            if dialog.exec():
                updated = dialog.get_data()
                updated["_local_id"] = old.get("_local_id")
                updated["_label"] = dialog.diagnosis.currentText()
                self.related_cases[row] = updated
                self.refresh_intake_tables()
        except Exception as error:
            show_error(self, error)

    def remove_intake_case(self):
        row = self.selected_intake_index(self.case_intake_table, "Случаи заболеваний")
        if row is None:
            return
        local_id = self.related_cases[row].get("_local_id")
        self.related_cases.pop(row)
        for exam in self.related_examinations:
            if exam.get("disease_case") == local_id:
                exam["disease_case"] = None
                exam["_case_label"] = "Без привязки"
        self.refresh_intake_tables()

    def add_intake_examination(self):
        try:
            dialog = ExaminationDialog(
                self.client, None, self, local_cases=self.related_cases
            )
            if not dialog.exec():
                return
            record = dialog.get_data()
            record["_local_id"] = f"local_exam_{uuid.uuid4().hex}"
            record["_label"] = dialog.types.currentText()
            record["_case_label"] = dialog.cases.currentText()
            self.related_examinations.append(record)
            self.refresh_intake_tables()
        except Exception as error:
            show_error(self, error)

    def edit_intake_examination(self):
        row = self.selected_intake_index(self.examination_intake_table, "Обследования")
        if row is None:
            return
        old = self.related_examinations[row]
        try:
            dialog = ExaminationDialog(
                self.client, None, self, old, local_cases=self.related_cases
            )
            if dialog.exec():
                updated = dialog.get_data()
                updated["_local_id"] = old.get("_local_id")
                updated["_label"] = dialog.types.currentText()
                updated["_case_label"] = dialog.cases.currentText()
                self.related_examinations[row] = updated
                self.refresh_intake_tables()
        except Exception as error:
            show_error(self, error)

    def remove_intake_examination(self):
        row = self.selected_intake_index(self.examination_intake_table, "Обследования")
        if row is None:
            return
        self.related_examinations.pop(row)
        self.refresh_intake_tables()

    def get_related_cases(self):
        return [dict(item) for item in self.related_cases]

    def get_related_examinations(self):
        return [dict(item) for item in self.related_examinations]

    def validate_and_accept(self):
        if not self.last_name.text().strip():
            QMessageBox.warning(
                self, "Проверка", "Введите фамилию пациента."
            )
            return

        if not self.first_name.text().strip():
            QMessageBox.warning(
                self, "Проверка", "Введите имя пациента."
            )
            return

        self.accept()

    def get_data(self):
        addresses = self.patient.get("addresses", [])
        address = addresses[0] if addresses else {}

        address_data = {
            "address_type": address.get("address_type", "actual"),
            "region": self.region.text().strip(),
            "district": self.district.text().strip(),
            "locality": self.locality.text().strip(),
            "street": self.street.text().strip(),
            "house": self.house.text().strip(),
            "building": self.building.text().strip(),
            "apartment": self.apartment.text().strip(),
            "full_address": ", ".join(part for part in [
                self.region.text().strip(), self.district.text().strip(),
                self.locality.text().strip(), self.street.text().strip(),
                self.house.text().strip(), self.building.text().strip(),
                self.apartment.text().strip()
            ] if part),
        }

        if address.get("id"):
            address_data["id"] = address["id"]

        return {
            "last_name": self.last_name.text().strip(),
            "first_name": self.first_name.text().strip(),
            "patronymic": self.patronymic.text().strip(),
            "birth_date": date_value(self.birth_date),
            "sex": self.sex.currentData(),
            "workplace": self.workplace.text().strip(),
            "addresses": [address_data],
        }


class DiseaseCaseDialog(QDialog):
    def __init__(self, client, patient_id, parent=None, record=None):
        super().__init__(parent)
        self.client = client
        self.patient_id = patient_id
        self.record = record or {}

        self.setWindowTitle(
            "Редактирование случая заболевания"
            if record else "Новый случай заболевания"
        )
        self.setMinimumWidth(450)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.diagnosis = QComboBox()
        diagnoses = self.client.get("diagnoses/")
        for item in diagnoses:
            self.diagnosis.addItem(
                f'{item["code"]} — {item["name"]}', item["id"]
            )

        current = self.record.get("diagnosis")
        index = self.diagnosis.findData(current)
        if index >= 0:
            self.diagnosis.setCurrentIndex(index)

        self.case_type = QComboBox()
        self.case_type.addItem("Впервые выявленный", "new")
        self.case_type.addItem("Рецидив", "relapse")
        self.case_type.addItem("Другой", "other")
        self.case_type.addItem("Неизвестно", "unknown")

        self.status = QComboBox()
        self.status.addItem("Активный", "active")
        self.status.addItem("Завершён", "closed")
        self.status.addItem("Неизвестно", "unknown")

        self.detection_date = make_date_edit(
            self.record.get("detection_date")
        )
        self.confirmation_date = make_date_edit(
            self.record.get("confirmation_date")
        )
        self.registration_date = make_date_edit(
            self.record.get("registration_date")
        )

        self.detection_place = QLineEdit(
            self.record.get("detection_place", "")
        )
        self.detection_method = QLineEdit(
            self.record.get("detection_method", "")
        )
        self.localization = QLineEdit(
            self.record.get("disease_localization", "")
        )

        self.decay = QComboBox()
        self.decay.addItem("Неизвестно", "unknown")
        self.decay.addItem("Есть", "yes")
        self.decay.addItem("Нет", "no")
        self.decay.addItem("Не исследовалось", "not_examined")

        self.notes = QTextEdit()
        self.notes.setPlainText(self.record.get("notes", ""))

        self.set_combo(self.case_type, self.record.get("case_type"))
        self.set_combo(self.status, self.record.get("status"))
        self.set_combo(self.decay, self.record.get("decay_present"))

        form.addRow("Диагноз:", self.diagnosis)
        form.addRow("Тип случая:", self.case_type)
        form.addRow("Статус:", self.status)
        form.addRow("Дата выявления:", self.detection_date)
        form.addRow("Дата подтверждения:", self.confirmation_date)
        form.addRow("Дата постановки на учёт:", self.registration_date)
        form.addRow("Место выявления:", self.detection_place)
        form.addRow("Метод выявления:", self.detection_method)
        form.addRow("Локализация:", self.localization)
        form.addRow("Наличие распада:", self.decay)
        form.addRow("Примечания:", self.notes)

        layout.addLayout(form)
        self.add_buttons(layout)

    @staticmethod
    def set_combo(combo, value):
        if value is not None:
            index = combo.findData(value)
            if index >= 0:
                combo.setCurrentIndex(index)

    def add_buttons(self, layout):
        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        return {
            "patient": self.patient_id,
            "diagnosis": self.diagnosis.currentData(),
            "case_type": self.case_type.currentData(),
            "status": self.status.currentData(),
            "detection_date": date_value(self.detection_date),
            "confirmation_date": date_value(self.confirmation_date),
            "registration_date": date_value(self.registration_date),
            "detection_place": self.detection_place.text().strip(),
            "detection_method": self.detection_method.text().strip(),
            "disease_localization": self.localization.text().strip(),
            "decay_present": self.decay.currentData(),
            "notes": self.notes.toPlainText().strip(),
        }


class ExaminationDialog(QDialog):
    def __init__(self, client, patient_id, parent=None, record=None, local_cases=None):
        super().__init__(parent)
        self.client = client
        self.patient_id = patient_id
        self.record = record or {}

        self.setWindowTitle(
            "Редактирование обследования"
            if record else "Новое обследование"
        )
        self.setMinimumWidth(450)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.types = QComboBox()
        types = self.client.get("examination-types/")
        for item in types:
            self.types.addItem(item["name"], item["id"])

        index = self.types.findData(
            self.record.get("examination_type")
        )
        if index >= 0:
            self.types.setCurrentIndex(index)

        self.cases = QComboBox()
        self.cases.addItem("Не привязывать к случаю", None)

        if local_cases is None:
            cases = self.client.get(
                "disease-cases/",
                params={"patient": patient_id}
            )
            for item in cases:
                label = (
                    f'{item.get("diagnosis_code") or "Без диагноза"}'
                    f' — {item.get("detection_date") or "Дата не указана"}'
                )
                self.cases.addItem(label, item["id"])
        else:
            for item in local_cases:
                label = item.get("_label", "Случай заболевания")
                date_label = display_date(item.get("detection_date"))
                self.cases.addItem(
                    f"{label} — {date_label}", item.get("_local_id")
                )

        index = self.cases.findData(
            self.record.get("disease_case")
        )
        if index >= 0:
            self.cases.setCurrentIndex(index)

        self.date = make_date_edit(
            self.record.get("examination_date")
        )
        self.method = QLineEdit(self.record.get("method", ""))

        self.result = QComboBox()
        self.add_results(self.result)
        self.set_combo(self.result, self.record.get("result"))

        self.details = QTextEdit()
        self.details.setPlainText(
            self.record.get("result_details", "")
        )

        self.bacteriology = QComboBox()
        self.add_results(self.bacteriology)
        self.set_combo(
            self.bacteriology,
            self.record.get("bacteriological_result")
        )

        self.sensitivity = QTextEdit()
        self.sensitivity.setPlainText(
            self.record.get("drug_sensitivity", "")
        )

        self.notes = QTextEdit()
        self.notes.setPlainText(self.record.get("notes", ""))

        form.addRow("Вид обследования:", self.types)
        form.addRow("Случай заболевания:", self.cases)
        form.addRow("Дата обследования:", self.date)
        form.addRow("Метод исследования:", self.method)
        form.addRow("Результат:", self.result)
        form.addRow("Подробности результата:", self.details)
        form.addRow("Бактериологический результат:", self.bacteriology)
        form.addRow("Лекарственная чувствительность:", self.sensitivity)
        form.addRow("Примечания:", self.notes)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def add_results(combo):
        combo.addItem("Неизвестно", "unknown")
        combo.addItem("Положительный", "positive")
        combo.addItem("Отрицательный", "negative")
        combo.addItem("Не исследовалось", "not_examined")
        combo.addItem("Не применимо", "not_applicable")

    @staticmethod
    def set_combo(combo, value):
        if value is not None:
            index = combo.findData(value)
            if index >= 0:
                combo.setCurrentIndex(index)

    def validate_and_accept(self):
        if self.types.currentData() is None:
            QMessageBox.warning(
                self, "Проверка",
                "Сначала добавьте хотя бы один вид обследования."
            )
            return
        self.accept()

    def get_data(self):
        return {
            "patient": self.patient_id,
            "disease_case": self.cases.currentData(),
            "examination_type": self.types.currentData(),
            "examination_date": date_value(self.date),
            "method": self.method.text().strip(),
            "result": self.result.currentData(),
            "result_details": self.details.toPlainText().strip(),
            "bacteriological_result": self.bacteriology.currentData(),
            "drug_sensitivity": self.sensitivity.toPlainText().strip(),
            "notes": self.notes.toPlainText().strip(),
        }


class PatientCard(QDialog):
    """Карточка пациента: основные данные, случаи и обследования."""

    def __init__(self, client, patient, parent=None):
        super().__init__(parent)
        self.client = client
        self.patient = patient
        self.patient_id = patient["id"]

        self.setWindowTitle(f"Карточка пациента — {self.patient_fio()}")
        self.resize(1180, 760)
        self.setMinimumSize(980, 650)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(14)

        header = QFrame()
        header.setObjectName("cardHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 14, 18, 14)
        header_text = QVBoxLayout()
        self.header_name = QLabel(self.patient_fio())
        self.header_name.setObjectName("cardTitle")
        self.header_subtitle = QLabel(
            f"Карточка пациента · ID {self.patient_id} · Возраст: {calculate_age(self.patient.get('birth_date'))}"
        )
        self.header_subtitle.setObjectName("mutedText")
        header_text.addWidget(self.header_name)
        header_text.addWidget(self.header_subtitle)
        header_layout.addLayout(header_text)
        header_layout.addStretch()
        root.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self.create_info_tab(), "Основные данные")
        self.tabs.addTab(self.create_cases_tab(), "Случаи заболеваний")
        self.tabs.addTab(self.create_examinations_tab(), "Обследования")
        root.addWidget(self.tabs, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        close_button = QPushButton("Закрыть")
        close_button.setMinimumWidth(130)
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        root.addLayout(footer)

    def patient_fio(self):
        return " ".join(filter(None, [
            self.patient.get("last_name"),
            self.patient.get("first_name"),
            self.patient.get("patronymic"),
        ])) or "Пациент"

    def address_text(self):
        addresses = self.patient.get("addresses", [])
        address = addresses[0] if addresses else {}
        if address.get("full_address"):
            return str(address["full_address"])
        parts = [
            address.get("region"), address.get("district"),
            address.get("locality"), address.get("street"),
            address.get("house"), address.get("building"),
            address.get("apartment"),
        ]
        return ", ".join(str(part) for part in parts if part) or "Не указан"

    def info_value(self, value):
        label = QLabel(str(value or "Не указано"))
        label.setObjectName("infoValue")
        label.setWordWrap(True)
        return label

    def create_info_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(14, 16, 14, 14)
        layout.setSpacing(14)

        intro = QFrame()
        intro.setObjectName("infoHero")
        intro_layout = QVBoxLayout(intro)
        intro_layout.setContentsMargins(20, 17, 20, 17)
        name = QLabel(self.patient_fio())
        name.setObjectName("infoHeroTitle")
        description = QLabel("Основная информация и контактные сведения пациента")
        description.setObjectName("mutedText")
        intro_layout.addWidget(name)
        intro_layout.addWidget(description)
        layout.addWidget(intro)

        info = QGroupBox("Персональные сведения")
        grid = QGridLayout(info)
        grid.setContentsMargins(18, 22, 18, 18)
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(18)

        sex = {"M": "Мужской", "F": "Женский", "U": "Неизвестно"}.get(
            self.patient.get("sex"), "Неизвестно"
        )
        fields = [
            ("ФИО", self.patient_fio()),
            ("Дата рождения / возраст", f"{display_date(self.patient.get('birth_date'))} · {calculate_age(self.patient.get('birth_date'))}"),
            ("Пол", sex),
            ("Место работы", self.patient.get("workplace") or "Не указано"),
            ("Адрес", self.address_text()),
        ]
        for index, (caption, value) in enumerate(fields):
            row = index // 2
            col = (index % 2) * 2
            key = QLabel(caption)
            key.setObjectName("infoCaption")
            val = self.info_value(value)
            grid.addWidget(key, row, col)
            grid.addWidget(val, row, col + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        layout.addWidget(info)

        edit_button = QPushButton("Изменить данные пациента")
        edit_button.setObjectName("primaryButton")
        edit_button.setMinimumHeight(40)
        edit_button.clicked.connect(self.edit_patient_data)
        layout.addWidget(edit_button, 0, Qt.AlignLeft)
        layout.addStretch(1)
        return widget

    def edit_patient_data(self):
        dialog = PatientDialog(self, self.patient)
        if not dialog.exec():
            return
        try:
            self.client.patch(
                f"patients/{self.patient_id}/", dialog.get_data()
            )
            self.patient = self.client.get(f"patients/{self.patient_id}/")
            self.setWindowTitle(f"Карточка пациента — {self.patient_fio()}")
            self.header_name.setText(self.patient_fio())
            old_info_tab = self.tabs.widget(0)
            self.tabs.removeTab(0)
            old_info_tab.deleteLater()
            self.tabs.insertTab(0, self.create_info_tab(), "Основные данные")
            self.tabs.setCurrentIndex(0)
        except Exception as error:
            show_error(self, error)

    def create_table_tab(self, headers, record_kind):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        section_header = QHBoxLayout()
        section_title = QLabel(
            "История случаев заболевания" if record_kind == "case"
            else "История обследований"
        )
        section_title.setObjectName("sectionTitle")
        section_header.addWidget(section_title)
        section_header.addStretch()
        archive_filter = QComboBox()
        archive_filter.addItem("Активные записи", "false")
        archive_filter.addItem("Архивные записи", "true")
        archive_filter.addItem("Все записи", "all")
        archive_filter.setMinimumWidth(180)
        section_header.addWidget(QLabel("Показать:"))
        section_header.addWidget(archive_filter)
        layout.addLayout(section_header)

        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setDefaultSectionSize(38)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.horizontalHeader().setMinimumHeight(38)
        table.setSortingEnabled(True)
        layout.addWidget(table, 1)

        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить")
        view_button = QPushButton("Просмотр")
        edit_button = QPushButton("Изменить")
        archive_button = QPushButton("В архив")
        archive_button.setObjectName("warningButton")
        restore_button = QPushButton("Восстановить")
        buttons.addWidget(add_button)
        buttons.addWidget(view_button)
        buttons.addWidget(edit_button)
        buttons.addStretch()
        buttons.addWidget(archive_button)
        buttons.addWidget(restore_button)
        layout.addLayout(buttons)

        def update_buttons():
            mode = archive_filter.currentData()
            selected_item = table.item(table.currentRow(), 0) if table.currentRow() >= 0 else None
            selected_archived = (
                bool(selected_item.data(Qt.UserRole + 1))
                if selected_item is not None else None
            )
            if mode == "all":
                add_button.setEnabled(False)
                edit_button.setEnabled(False)
                archive_button.setEnabled(selected_archived is False)
                restore_button.setEnabled(selected_archived is True)
            else:
                add_button.setEnabled(mode == "false")
                edit_button.setEnabled(mode == "false")
                archive_button.setEnabled(mode == "false")
                restore_button.setEnabled(mode == "true")

        archive_filter.currentIndexChanged.connect(update_buttons)
        table.itemSelectionChanged.connect(update_buttons)
        update_buttons()
        return (widget, table, add_button, view_button, edit_button,
                archive_button, restore_button, archive_filter)

    def create_cases_tab(self):
        (widget, self.cases_table, add, view, edit, archive, restore,
         self.case_archive_filter) = self.create_table_tab([
            "ID", "Диагноз", "Тип случая", "Дата выявления", "Статус"
        ], "case")
        add.clicked.connect(self.add_case)
        view.clicked.connect(self.view_case)
        edit.clicked.connect(self.edit_case)
        archive.clicked.connect(self.archive_case)
        restore.clicked.connect(self.restore_case)
        self.case_archive_filter.currentIndexChanged.connect(self.load_cases)
        self.cases_table.cellDoubleClicked.connect(self.edit_case_from_row)
        self.load_cases()
        return widget

    def create_examinations_tab(self):
        (widget, self.examinations_table, add, view, edit, archive, restore,
         self.examination_archive_filter) = self.create_table_tab([
            "ID", "Вид обследования", "Дата", "Результат", "Бактериология"
        ], "examination")
        add.clicked.connect(self.add_examination)
        view.clicked.connect(self.view_examination)
        edit.clicked.connect(self.edit_examination)
        archive.clicked.connect(self.archive_examination)
        restore.clicked.connect(self.restore_examination)
        self.examination_archive_filter.currentIndexChanged.connect(
            self.load_examinations
        )
        self.examinations_table.cellDoubleClicked.connect(
            self.edit_examination_from_row
        )
        self.load_examinations()
        return widget

    def current_record_mode(self, kind):
        combo = self.case_archive_filter if kind == "case" else self.examination_archive_filter
        return combo.currentData()

    def selected_id(self, table):
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(
                self, "Выбор записи", "Сначала выберите запись в таблице."
            )
            return None
        item = table.item(row, 0)
        if item is None:
            return None
        stored_id = item.data(Qt.UserRole)
        return int(stored_id if stored_id is not None else item.text())

    def show_record_details(self, title, lines):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.resize(680, 600)
        layout = QVBoxLayout(dialog)
        details = QTextEdit()
        details.setReadOnly(True)
        details.setPlainText("\n".join(lines))
        layout.addWidget(details)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button, 0, Qt.AlignRight)
        dialog.exec()

    def view_case(self):
        record_id = self.selected_id(self.cases_table)
        if record_id is None:
            return
        try:
            mode = self.current_record_mode("case")
            record = self.client.get(
                f"disease-cases/{record_id}/", params={"archived": mode}
            )
            case_types = {
                "new": "Впервые выявленный", "relapse": "Рецидив",
                "other": "Другой", "unknown": "Неизвестно"
            }
            statuses = {"active": "Активный", "closed": "Завершён", "unknown": "Неизвестно"}
            decay = {"yes": "Есть", "no": "Нет", "unknown": "Неизвестно", "not_examined": "Не исследовалось"}
            diagnosis = " — ".join(filter(None, [
                record.get("diagnosis_code"), record.get("diagnosis_name")
            ])) or "Не указан"
            lines = [
                f"ID: {record.get('id', '')}", f"Диагноз: {diagnosis}",
                f"Тип случая: {case_types.get(record.get('case_type'), 'Не указан')}",
                f"Статус: {statuses.get(record.get('status'), 'Не указан')}",
                f"Дата выявления: {display_date(record.get('detection_date'))}",
                f"Дата подтверждения: {display_date(record.get('confirmation_date'))}",
                f"Дата постановки на учёт: {display_date(record.get('registration_date'))}",
                f"Место выявления: {record.get('detection_place') or 'Не указано'}",
                f"Метод выявления: {record.get('detection_method') or 'Не указан'}",
                f"Локализация: {record.get('disease_localization') or 'Не указана'}",
                f"Наличие распада: {decay.get(record.get('decay_present'), 'Не указано')}",
                "", "Примечания:", record.get("notes") or "Нет"
            ]
            self.show_record_details("Сведения о случае заболевания", lines)
        except Exception as error:
            show_error(self, error)

    def view_examination(self):
        record_id = self.selected_id(self.examinations_table)
        if record_id is None:
            return
        try:
            mode = self.current_record_mode("examination")
            record = self.client.get(
                f"examinations/{record_id}/", params={"archived": mode}
            )
            result_names = {
                "positive": "Положительный", "negative": "Отрицательный",
                "unknown": "Неизвестно", "not_examined": "Не исследовалось",
                "not_applicable": "Не применимо"
            }
            lines = [
                f"ID: {record.get('id', '')}",
                f"Вид обследования: {record.get('examination_type_name') or 'Не указан'}",
                f"Случай заболевания: {record.get('disease_case') or 'Не привязан'}",
                f"Дата обследования: {display_date(record.get('examination_date'))}",
                f"Метод исследования: {record.get('method') or 'Не указан'}",
                f"Результат: {result_names.get(record.get('result'), 'Не указан')}",
                "", "Подробности результата:", record.get("result_details") or "Нет",
                "", "Бактериологический результат:",
                result_names.get(record.get("bacteriological_result"), "Не указан"),
                "", "Лекарственная чувствительность:", record.get("drug_sensitivity") or "Нет",
                "", "Примечания:", record.get("notes") or "Нет"
            ]
            self.show_record_details("Сведения об обследовании", lines)
        except Exception as error:
            show_error(self, error)

    def load_cases(self):
        try:
            mode = self.current_record_mode("case")
            records = self.client.get(
                "disease-cases/",
                params={"patient": self.patient_id, "archived": mode}
            )
            case_types = {
                "new": "Впервые выявленный", "relapse": "Рецидив",
                "other": "Другой", "unknown": "Неизвестно"
            }
            statuses = {"active": "Активный", "closed": "Завершён", "unknown": "Неизвестно"}
            self.cases_table.setSortingEnabled(False)
            self.cases_table.setRowCount(len(records))
            for row, record in enumerate(records):
                diagnosis = " ".join(filter(None, [
                    record.get("diagnosis_code"), record.get("diagnosis_name")
                ]))
                values = [
                    record.get("id", ""), diagnosis,
                    case_types.get(record.get("case_type"), "Неизвестно"),
                    display_date(record.get("detection_date")),
                    statuses.get(record.get("status"), "Неизвестно")
                ]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(str(value or ""))
                    if col == 0:
                        item.setData(Qt.UserRole, record["id"])
                        item.setData(Qt.UserRole + 1, bool(record.get("is_archived", False)))
                    self.cases_table.setItem(row, col, item)
            self.cases_table.setSortingEnabled(True)
        except Exception as error:
            show_error(self, error)

    def load_examinations(self):
        try:
            mode = self.current_record_mode("examination")
            records = self.client.get(
                "examinations/",
                params={"patient": self.patient_id, "archived": mode}
            )
            result_names = {
                "positive": "Положительный", "negative": "Отрицательный",
                "unknown": "Неизвестно", "not_examined": "Не исследовалось",
                "not_applicable": "Не применимо"
            }
            self.examinations_table.setSortingEnabled(False)
            self.examinations_table.setRowCount(len(records))
            for row, record in enumerate(records):
                values = [
                    record.get("id", ""),
                    record.get("examination_type_name", ""),
                    display_date(record.get("examination_date")),
                    result_names.get(record.get("result"), "Не указано"),
                    result_names.get(record.get("bacteriological_result"), "Не указано")
                ]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(str(value or ""))
                    if col == 0:
                        item.setData(Qt.UserRole, record["id"])
                        item.setData(Qt.UserRole + 1, bool(record.get("is_archived", False)))
                    self.examinations_table.setItem(row, col, item)
            self.examinations_table.setSortingEnabled(True)
        except Exception as error:
            show_error(self, error)

    def archive_record(self, kind):
        table = self.cases_table if kind == "case" else self.examinations_table
        record_id = self.selected_id(table)
        if record_id is None:
            return
        title = "случай заболевания" if kind == "case" else "обследование"
        endpoint = "disease-cases" if kind == "case" else "examinations"
        answer = QMessageBox.question(
            self, "Перемещение в архив", f"Переместить выбранную запись ({title}) в архив?"
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.client.post(f"{endpoint}/{record_id}/archive/", {})
            self.load_cases() if kind == "case" else self.load_examinations()
        except Exception as error:
            show_error(self, error)

    def restore_record(self, kind):
        table = self.cases_table if kind == "case" else self.examinations_table
        record_id = self.selected_id(table)
        if record_id is None:
            return
        endpoint = "disease-cases" if kind == "case" else "examinations"
        try:
            self.client.post(f"{endpoint}/{record_id}/restore/", {})
            self.load_cases() if kind == "case" else self.load_examinations()
        except Exception as error:
            show_error(self, error)

    def archive_case(self):
        self.archive_record("case")

    def restore_case(self):
        self.restore_record("case")

    def archive_examination(self):
        self.archive_record("examination")

    def restore_examination(self):
        self.restore_record("examination")

    def add_case(self):
        try:
            dialog = DiseaseCaseDialog(self.client, self.patient_id, self)
            if dialog.exec():
                self.client.post("disease-cases/", dialog.get_data())
                self.load_cases()
        except Exception as error:
            show_error(self, error)

    def edit_case_from_row(self, row, column):
        self.cases_table.selectRow(row)
        if self.current_record_mode("case") != "true":
            self.edit_case()

    def edit_case(self):
        if self.current_record_mode("case") == "true":
            QMessageBox.information(self, "Архивная запись", "Сначала восстановите запись, чтобы изменить её.")
            return
        record_id = self.selected_id(self.cases_table)
        if record_id is None:
            return
        try:
            record = self.client.get(f"disease-cases/{record_id}/")
            dialog = DiseaseCaseDialog(self.client, self.patient_id, self, record)
            if dialog.exec():
                self.client.patch(f"disease-cases/{record_id}/", dialog.get_data())
                self.load_cases()
        except Exception as error:
            show_error(self, error)

    def add_examination(self):
        try:
            dialog = ExaminationDialog(self.client, self.patient_id, self)
            if dialog.exec():
                self.client.post("examinations/", dialog.get_data())
                self.load_examinations()
        except Exception as error:
            show_error(self, error)

    def edit_examination_from_row(self, row, column):
        self.examinations_table.selectRow(row)
        if self.current_record_mode("examination") != "true":
            self.edit_examination()

    def edit_examination(self):
        if self.current_record_mode("examination") == "true":
            QMessageBox.information(self, "Архивная запись", "Сначала восстановите запись, чтобы изменить её.")
            return
        record_id = self.selected_id(self.examinations_table)
        if record_id is None:
            return
        try:
            record = self.client.get(f"examinations/{record_id}/")
            dialog = ExaminationDialog(self.client, self.patient_id, self, record)
            if dialog.exec():
                self.client.patch(f"examinations/{record_id}/", dialog.get_data())
                self.load_examinations()
        except Exception as error:
            show_error(self, error)


class StatisticsDialog(QDialog):
    """Сводная выборка: одна строка на пациента со всеми дочерними записями."""

    SEX_NAMES = {"M": "Мужской", "F": "Женский", "U": "Неизвестно"}
    RESULT_NAMES = {
        "positive": "Положительный", "negative": "Отрицательный",
        "unknown": "Неизвестно", "not_examined": "Не исследовалось",
        "not_applicable": "Не применимо"
    }
    STATUS_NAMES = {"active": "Активный", "closed": "Завершён", "unknown": "Неизвестно"}

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.patients = []
        self.cases = []
        self.examinations = []
        self.filtered_records = []

        self.setWindowTitle("Формирование списков")
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1500, screen.width() - 40), min(850, screen.height() - 50))
        self.setMinimumSize(900, 500)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        title = QLabel("Формирование списков")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        # Все настройки выборки собраны в отдельную панель, которую можно свернуть.
        self.parameters_panel = QWidget()
        parameters_layout = QVBoxLayout(self.parameters_panel)
        parameters_layout.setContentsMargins(0, 0, 0, 0)
        parameters_layout.setSpacing(6)

        self.toggle_parameters_button = QPushButton("Свернуть параметры выборки")
        self.toggle_parameters_button.setCheckable(True)
        self.toggle_parameters_button.setChecked(False)
        self.toggle_parameters_button.clicked.connect(self.toggle_parameters)
        root.addWidget(self.toggle_parameters_button)

        filters = QGroupBox("Параметры выборки")
        filters.setCheckable(True)
        filters.setChecked(True)
        filter_body = QWidget()
        filter_grid = QGridLayout(filter_body)
        self.search = QLineEdit()
        self.search.setPlaceholderText("ФИО, адрес, место работы, диагноз, обследование...")
        self.search.returnPressed.connect(self.apply_filters)
        self.sex_filter = QComboBox()
        self.sex_filter.addItem("Любой пол", None)
        self.sex_filter.addItem("Мужской", "M")
        self.sex_filter.addItem("Женский", "F")
        self.diagnosis_filter = QComboBox()
        self.diagnosis_filter.addItem("Все диагнозы", None)
        self.case_status_filter = QComboBox()
        self.case_status_filter.addItem("Любой статус", None)
        self.case_status_filter.addItem("Активный", "active")
        self.case_status_filter.addItem("Завершён", "closed")
        self.case_status_filter.addItem("Неизвестно", "unknown")
        self.exam_type_filter = QComboBox()
        self.exam_type_filter.addItem("Все виды обследований", None)
        self.date_from = make_date_edit()
        self.date_to = make_date_edit()
        self.archive_filter = QComboBox()
        self.archive_filter.addItem("Все записи", "all")
        self.archive_filter.addItem("Активные записи", "false")
        self.archive_filter.addItem("Архивные записи", "true")
        self.case_detail_filter = QLineEdit()  # совместимость со старой логикой
        self.exam_detail_filter = QLineEdit()

        filter_grid.addWidget(QLabel("Поиск:"), 0, 0)
        filter_grid.addWidget(self.search, 0, 1, 1, 3)
        filter_grid.addWidget(QLabel("Пол:"), 0, 4)
        filter_grid.addWidget(self.sex_filter, 0, 5)
        filter_grid.addWidget(QLabel("Диагноз:"), 1, 0)
        filter_grid.addWidget(self.diagnosis_filter, 1, 1)
        filter_grid.addWidget(QLabel("Статус случая:"), 1, 2)
        filter_grid.addWidget(self.case_status_filter, 1, 3)
        filter_grid.addWidget(QLabel("Обследование:"), 1, 4)
        filter_grid.addWidget(self.exam_type_filter, 1, 5)
        filter_grid.addWidget(QLabel("Дата с:"), 2, 0)
        filter_grid.addWidget(self.date_from, 2, 1)
        filter_grid.addWidget(QLabel("по:"), 2, 2)
        filter_grid.addWidget(self.date_to, 2, 3)
        filter_grid.addWidget(QLabel("Записи:"), 2, 4)
        filter_grid.addWidget(self.archive_filter, 2, 5)
        filter_group_layout = QVBoxLayout(filters)
        filter_group_layout.addWidget(filter_body)
        filters.toggled.connect(filter_body.setVisible)
        parameters_layout.addWidget(filters)

        fields_box = QGroupBox("Поля, включаемые в печать и экспорт")
        fields_box.setCheckable(True)
        fields_box.setChecked(True)
        fields_layout = QVBoxLayout(fields_box)
        fields_scroll = QScrollArea()
        fields_scroll.setWidgetResizable(True)
        fields_scroll.setMinimumHeight(170)
        fields_scroll.setMaximumHeight(260)
        fields_content = QWidget()
        fields_grid = QGridLayout(fields_content)
        self.print_fields = {}
        field_groups = {
            "Пациент": ["ID", "Фамилия", "Имя", "Отчество", "Дата рождения", "Возраст", "Пол", "Место работы", "Регион", "Район", "Населённый пункт", "Улица", "Дом", "Корпус", "Квартира", "Полный адрес"],
            "Случай заболевания": ["Диагноз", "Тип случая", "Статус", "Дата выявления", "Дата подтверждения", "Дата регистрации", "Место выявления", "Метод выявления", "Локализация", "Наличие распада", "Примечания случая"],
            "Обследование": ["Вид обследования", "Дата обследования", "Метод обследования", "Результат", "Подробности результата", "Бактериологический результат", "Лекарственная чувствительность", "Примечания обследования"]
        }
        for col, (group_name, names) in enumerate(field_groups.items()):
            group = QGroupBox(group_name)
            group_l = QVBoxLayout(group)
            for name in names:
                cb = QCheckBox(name)
                cb.setChecked(True)
                self.print_fields[name] = cb
                group_l.addWidget(cb)
            fields_grid.addWidget(group, 0, col)
        fields_scroll.setWidget(fields_content)
        fields_layout.addWidget(fields_scroll)
        field_buttons = QHBoxLayout()
        all_fields = QPushButton("Выбрать все поля")
        no_fields = QPushButton("Снять все")
        all_fields.clicked.connect(lambda: [x.setChecked(True) for x in self.print_fields.values()])
        no_fields.clicked.connect(lambda: [x.setChecked(False) for x in self.print_fields.values()])
        field_buttons.addWidget(all_fields)
        field_buttons.addWidget(no_fields)
        field_buttons.addStretch()
        fields_layout.addLayout(field_buttons)
        fields_box.toggled.connect(fields_scroll.setVisible)
        parameters_layout.addWidget(fields_box)

        self.field_filter_box = QGroupBox("Фильтры выбранных полей")
        self.field_filter_box.setCheckable(True)
        self.field_filter_box.setChecked(True)
        field_filter_outer = QVBoxLayout(self.field_filter_box)
        field_filter_scroll = QScrollArea()
        field_filter_scroll.setWidgetResizable(True)
        field_filter_scroll.setMinimumHeight(170)
        field_filter_scroll.setMaximumHeight(260)
        field_filter_content = QWidget()
        self.field_filter_layout = QGridLayout(field_filter_content)
        field_filter_scroll.setWidget(field_filter_content)
        field_filter_outer.addWidget(field_filter_scroll)
        self.field_filter_inputs = {}
        self.field_filter_labels = {}
        field_groups_for_filters = {
            "Пациент": field_groups["Пациент"],
            "Случай заболевания": field_groups["Случай заболевания"],
            "Обследование": field_groups["Обследование"],
        }
        row_index = 0
        for group_name, names in field_groups_for_filters.items():
            group_label = QLabel(group_name)
            group_label.setStyleSheet("font-weight: 600; color: #355C7D;")
            self.field_filter_layout.addWidget(group_label, row_index, 0, 1, 4)
            row_index += 1
            for index, name in enumerate(names):
                label = QLabel(name + ":")
                edit = QLineEdit()
                edit.setPlaceholderText("Любое значение")
                grid_row = row_index + index // 2
                grid_col = (index % 2) * 2
                self.field_filter_layout.addWidget(label, grid_row, grid_col)
                self.field_filter_layout.addWidget(edit, grid_row, grid_col + 1)
                self.field_filter_inputs[name] = edit
                self.field_filter_labels[name] = label
                label.hide(); edit.hide()
                self.print_fields[name].toggled.connect(lambda checked, n=name: self._toggle_field_filter(n, checked))
                self._toggle_field_filter(name, self.print_fields[name].isChecked())
            row_index += (len(names) + 1) // 2
        self.field_filter_box.toggled.connect(field_filter_scroll.setVisible)
        self.field_filter_layout.setHorizontalSpacing(8)
        self.field_filter_layout.setVerticalSpacing(4)
        parameters_layout.addWidget(self.field_filter_box)
        root.addWidget(self.parameters_panel)

        action_row = QHBoxLayout()
        apply_button = QPushButton("Сформировать таблицу")
        apply_button.setObjectName("primaryButton")
        reset_button = QPushButton("Сбросить")
        refresh_button = QPushButton("Обновить данные")
        apply_button.clicked.connect(self.apply_and_collapse_parameters)
        reset_button.clicked.connect(self.reset_filters)
        refresh_button.clicked.connect(self.load_data)
        action_row.addWidget(apply_button)
        action_row.addWidget(reset_button)
        action_row.addWidget(refresh_button)
        action_row.addStretch()
        self.summary_label = QLabel("Загрузка данных...")
        self.summary_label.setObjectName("mutedText")
        action_row.addWidget(self.summary_label)
        root.addLayout(action_row)

        self.table = QTableWidget()
        self.table.setMinimumHeight(180)
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "ID", "ФИО", "Дата рождения / возраст", "Пол", "Адрес",
            "Случаи заболеваний", "Обследования"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setDefaultSectionSize(76)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for col, width in enumerate([55, 190, 105, 100, 210, 390, 390]):
            self.table.setColumnWidth(col, width)
        root.addWidget(self.table, 1)

        footer = QHBoxLayout()
        print_button = QPushButton("Печать списков")
        print_button.setObjectName("primaryButton")
        pdf_button = QPushButton("Сохранить PDF")
        excel_button = QPushButton("Экспорт Excel")
        close_button = QPushButton("Закрыть")
        print_button.clicked.connect(self.print_report)
        pdf_button.clicked.connect(self.save_pdf)
        excel_button.clicked.connect(self.export_excel)
        close_button.clicked.connect(self.accept)
        footer.addWidget(print_button)
        footer.addWidget(pdf_button)
        footer.addWidget(excel_button)
        footer.addStretch()
        footer.addWidget(close_button)
        root.addLayout(footer)

        self.load_data()

    def toggle_parameters(self, collapsed=None):
        if collapsed is None:
            collapsed = self.toggle_parameters_button.isChecked()
        self.parameters_panel.setVisible(not collapsed)
        self.toggle_parameters_button.setText(
            "Развернуть параметры выборки" if collapsed else "Свернуть параметры выборки"
        )
        self.toggle_parameters_button.setChecked(collapsed)

    def apply_and_collapse_parameters(self):
        self.apply_filters()
        self.toggle_parameters(True)

    def _toggle_field_filter(self, name, checked):
        self.field_filter_labels[name].setVisible(checked)
        self.field_filter_inputs[name].setVisible(checked)

    def _field_filter_matches(self, name, value):
        query = self.field_filter_inputs[name].text().strip().casefold()
        if not query:
            return True
        text = "---пусто---" if value in (None, "") else str(value)
        return query in text.casefold()

    def _active_field_filters(self):
        return {name: edit.text().strip().casefold() for name, edit in self.field_filter_inputs.items()
                if self.print_fields[name].isChecked() and edit.text().strip()}

    def open_matrix_statistics(self):
        dialog = MatrixStatisticsDialog(self.patients, self.cases, self)
        dialog.exec()

    @staticmethod
    def _id(value):
        return str(value) if value is not None else ""

    @staticmethod
    def _date_in_range(value, date_from, date_to):
        if not date_from and not date_to:
            return True
        if not value:
            return False
        raw = str(value)[:10]
        if date_from and raw < date_from:
            return False
        if date_to and raw > date_to:
            return False
        return True

    def fetch_archive_records(self, endpoint, archive_mode):
        if archive_mode == "all":
            active = self.client.get(endpoint, params={"archived": "false"})
            archived = self.client.get(endpoint, params={"archived": "true"})
            return list(active or []) + list(archived or [])
        return self.client.get(endpoint, params={"archived": archive_mode})

    def load_data(self):
        try:
            archive_mode = self.archive_filter.currentData()
            self.patients = self.fetch_archive_records("patients/", archive_mode)
            self.cases = self.fetch_archive_records("disease-cases/", archive_mode)
            self.examinations = self.fetch_archive_records("examinations/", archive_mode)

            diagnoses = self.client.get("diagnoses/")
            current_diagnosis = self.diagnosis_filter.currentData()
            self.diagnosis_filter.blockSignals(True)
            self.diagnosis_filter.clear()
            self.diagnosis_filter.addItem("Все диагнозы", None)
            for item in diagnoses:
                label = f'{item.get("code", "")} — {item.get("name", "")}'.strip(" —")
                self.diagnosis_filter.addItem(label, item.get("id"))
            index = self.diagnosis_filter.findData(current_diagnosis)
            self.diagnosis_filter.setCurrentIndex(max(index, 0))
            self.diagnosis_filter.blockSignals(False)

            types = self.client.get("examination-types/")
            current_type = self.exam_type_filter.currentData()
            self.exam_type_filter.blockSignals(True)
            self.exam_type_filter.clear()
            self.exam_type_filter.addItem("Все виды обследований", None)
            for item in types:
                self.exam_type_filter.addItem(item.get("name", "Без названия"), item.get("id"))
            index = self.exam_type_filter.findData(current_type)
            self.exam_type_filter.setCurrentIndex(max(index, 0))
            self.exam_type_filter.blockSignals(False)
            self.apply_filters()
        except Exception as error:
            show_error(self, error)

    def reset_filters(self):
        self.search.clear()
        self.sex_filter.setCurrentIndex(0)
        self.diagnosis_filter.setCurrentIndex(0)
        self.case_status_filter.setCurrentIndex(0)
        self.exam_type_filter.setCurrentIndex(0)
        self.date_from.setDate(self.date_from.minimumDate())
        self.date_to.setDate(self.date_to.minimumDate())
        self.archive_filter.setCurrentIndex(0)
        self.case_detail_filter.clear()
        self.exam_detail_filter.clear()
        for edit in self.field_filter_inputs.values(): edit.clear()
        self.load_data()

    def apply_filters(self):
        try:
            query = self.search.text().strip().casefold()
            sex = self.sex_filter.currentData()
            diagnosis_id = self.diagnosis_filter.currentData()
            case_status = self.case_status_filter.currentData()
            exam_type_id = self.exam_type_filter.currentData()
            case_detail_query = self.case_detail_filter.text().strip().casefold()
            exam_detail_query = self.exam_detail_filter.text().strip().casefold()
            date_from = date_value(self.date_from)
            date_to = date_value(self.date_to)
            if date_from and date_to and date_from > date_to:
                QMessageBox.warning(self, "Период", "Начальная дата позже конечной.")
                return

            field_filters = self._active_field_filters()
            case_filter_active = diagnosis_id is not None or case_status is not None or bool(case_detail_query) or any(n in field_filters for n in self._case_field_values({}))
            exam_filter_active = exam_type_id is not None or bool(exam_detail_query) or any(n in field_filters for n in self._exam_field_values({}))
            date_filter_active = bool(date_from or date_to)

            cases_by_patient = {}
            for case in self.cases:
                pid = self._id(case.get("patient"))
                if not pid:
                    continue
                if diagnosis_id is not None and str(case.get("diagnosis")) != str(diagnosis_id):
                    continue
                if case_status is not None and case.get("status") != case_status:
                    continue
                if date_filter_active and not self._date_in_range(case.get("detection_date"), date_from, date_to):
                    continue
                case_blob = " ".join(str(v) for k, v in case.items() if k not in ("id", "patient")).casefold()
                if case_detail_query and case_detail_query not in case_blob:
                    continue
                case_values = self._case_field_values(case)
                if any(not self._field_filter_matches(n, case_values.get(n)) for n in case_values if n in field_filters):
                    continue
                cases_by_patient.setdefault(pid, []).append(case)

            exams_by_patient = {}
            for exam in self.examinations:
                pid = self._id(exam.get("patient"))
                if not pid:
                    continue
                if exam_type_id is not None and str(exam.get("examination_type")) != str(exam_type_id):
                    continue
                if date_filter_active and not self._date_in_range(exam.get("examination_date"), date_from, date_to):
                    continue
                exam_blob = " ".join(str(v) for k, v in exam.items() if k not in ("id", "patient")).casefold()
                if exam_detail_query and exam_detail_query not in exam_blob:
                    continue
                exam_values = self._exam_field_values(exam)
                if any(not self._field_filter_matches(n, exam_values.get(n)) for n in exam_values if n in field_filters):
                    continue
                exams_by_patient.setdefault(pid, []).append(exam)

            records = []
            for patient in self.patients:
                if sex is not None and patient.get("sex") != sex:
                    continue
                pid = self._id(patient.get("id"))
                patient_cases = cases_by_patient.get(pid, [])
                patient_exams = exams_by_patient.get(pid, [])
                patient_values_for_filter = self._patient_field_values(patient)
                if any(not self._field_filter_matches(n, patient_values_for_filter.get(n)) for n in patient_values_for_filter if n in field_filters):
                    continue

                if (case_filter_active or (date_filter_active and not exam_filter_active)) and not patient_cases:
                    if not (date_filter_active and patient_exams and not case_filter_active):
                        continue
                if exam_filter_active and not patient_exams:
                    continue
                if date_filter_active and not patient_cases and not patient_exams:
                    continue

                addresses = patient.get("addresses", [])
                address = addresses[0] if addresses else {}
                address_text = address.get("full_address") or ", ".join(
                    str(x) for x in [
                        address.get("region"), address.get("district"),
                        address.get("locality"), address.get("street"),
                        address.get("house"), address.get("building"),
                        address.get("apartment")
                    ] if x
                ) or "Не указан"
                fio = " ".join(filter(None, [
                    patient.get("last_name"), patient.get("first_name"), patient.get("patronymic")
                ]))

                case_lines = []
                for case in patient_cases:
                    diagnosis = " — ".join(filter(None, [
                        case.get("diagnosis_code"), case.get("diagnosis_name")
                    ])) or "Диагноз не указан"
                    case_lines.append(
                        f"Диагноз: {diagnosis}; Тип: {case.get('case_type') or '—'}; "
                        f"Статус: {self.STATUS_NAMES.get(case.get('status'), case.get('status') or '—')}; "
                        f"Выявление: {display_date(case.get('detection_date'))}; "
                        f"Подтверждение: {display_date(case.get('confirmation_date'))}; "
                        f"Регистрация: {display_date(case.get('registration_date'))}; "
                        f"Место: {case.get('detection_place') or '—'}; Метод: {case.get('detection_method') or '—'}; "
                        f"Локализация: {case.get('disease_localization') or '—'}; "
                        f"Распад: {case.get('decay_present')}; Примечания: {case.get('notes') or '—'}"
                    )
                exam_lines = []
                for exam in patient_exams:
                    exam_lines.append(
                        f"Вид: {exam.get('examination_type_name') or 'Обследование'}; "
                        f"Дата: {display_date(exam.get('examination_date'))}; "
                        f"Метод: {exam.get('method') or '—'}; "
                        f"Результат: {self.RESULT_NAMES.get(exam.get('result'), exam.get('result') or '—')}; "
                        f"Подробности: {exam.get('result_details') or '—'}; "
                        f"Бактериология: {exam.get('bacteriological_result') or '—'}; "
                        f"Чувствительность: {exam.get('drug_sensitivity') or '—'}; "
                        f"Примечания: {exam.get('notes') or '—'}"
                    )

                searchable = " ".join([
                    fio, address_text, patient.get("workplace") or "",
                    " ".join(case_lines), " ".join(exam_lines)
                ]).casefold()
                if query and query not in searchable:
                    continue

                records.append({
                    "patient": patient,
                    "id": patient.get("id"),
                    "fio": fio or "Не указано",
                    "birth_date": display_date(patient.get("birth_date")),
                    "age": calculate_age(patient.get("birth_date")),
                    "sex": self.SEX_NAMES.get(patient.get("sex"), "Неизвестно"),
                    "address": address_text,
                    "cases": case_lines,
                    "examinations": exam_lines,
                    "patient_cases": patient_cases,
                    "patient_exams": patient_exams,
                })

            self.filtered_records = records
            self.render_records()
        except Exception as error:
            show_error(self, error)

    def render_records(self):
        """Показывает в таблице только отмеченные поля; состав колонок динамический."""
        selected = self.selected_field_names()
        patient_names = set(self._patient_field_values({}).keys())
        case_names = set(self._case_field_values({}).keys())
        exam_names = set(self._exam_field_values({}).keys())
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setColumnCount(len(selected) + 1)
        self.table.setHorizontalHeaderLabels(["Пациент / запись"] + selected)
        self.table.setRowCount(len(self.filtered_records))
        total_cases = total_exams = 0
        for row, record in enumerate(self.filtered_records):
            total_cases += len(record["cases"])
            total_exams += len(record["examinations"])
            patient_values = self._patient_field_values(record["patient"])
            child_values = {}
            for name in selected:
                if name in case_names:
                    vals = [self._case_field_values(x).get(name) for x in record["patient_cases"]]
                elif name in exam_names:
                    vals = [self._exam_field_values(x).get(name) for x in record["patient_exams"]]
                else:
                    vals = [patient_values.get(name)]
                vals = [str(v) if v not in (None, "") else "---пусто---" for v in vals]
                child_values[name] = "\n".join(vals) if vals else "---пусто---"
            first = QTableWidgetItem(record["fio"] or "---пусто---")
            first.setData(Qt.UserRole, record)
            self.table.setItem(row, 0, first)
            for col, name in enumerate(selected, 1):
                item = QTableWidgetItem(child_values.get(name, "---пусто---"))
                item.setToolTip(item.text())
                self.table.setItem(row, col, item)
            self.table.setRowHeight(row, 56)
        self.table.setWordWrap(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.setColumnWidth(0, 190)
        for col in range(1, len(selected) + 1):
            self.table.setColumnWidth(col, 150)
        self.table.setSortingEnabled(True)
        self.table.resizeRowsToContents()
        self.summary_label.setText(
            f"Пациентов: {len(self.filtered_records)} · Случаев: {total_cases} · Обследований: {total_exams} · Столбцов: {len(selected)}"
        )

    def selected_or_all_records(self):
        selected_rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        if not selected_rows:
            return self.filtered_records
        result = []
        for row in selected_rows:
            item = self.table.item(row, 0)
            if item is not None:
                data = item.data(Qt.UserRole)
                if data:
                    result.append(data)
        return result

    def selected_field_names(self):
        return [name for name, checkbox in self.print_fields.items() if checkbox.isChecked()]

    def _patient_field_values(self, patient):
        addresses = patient.get("addresses") or [{}]
        a = addresses[0] or {}
        return {
            "ID": patient.get("id"), "Фамилия": patient.get("last_name"),
            "Имя": patient.get("first_name"), "Отчество": patient.get("patronymic"),
            "Дата рождения": display_date(patient.get("birth_date")),
            "Возраст": calculate_age(patient.get("birth_date")),
            "Пол": self.SEX_NAMES.get(patient.get("sex"), patient.get("sex")),
            "Место работы": patient.get("workplace"), "Регион": a.get("region"),
            "Район": a.get("district"), "Населённый пункт": a.get("locality"),
            "Улица": a.get("street"), "Дом": a.get("house"),
            "Корпус": a.get("building"), "Квартира": a.get("apartment"),
            "Полный адрес": a.get("full_address") or self._address_of(patient),
        }

    @staticmethod
    def _address_of(patient):
        a = (patient.get("addresses") or [{}])[0] or {}
        return ", ".join(str(a.get(k)) for k in ("region", "district", "locality", "street", "house", "building", "apartment") if a.get(k))

    def _case_field_values(self, case):
        return {
            "Диагноз": " — ".join(filter(None, [case.get("diagnosis_code"), case.get("diagnosis_name")])),
            "Тип случая": case.get("case_type"), "Статус": self.STATUS_NAMES.get(case.get("status"), case.get("status")),
            "Дата выявления": display_date(case.get("detection_date")),
            "Дата подтверждения": display_date(case.get("confirmation_date")),
            "Дата регистрации": display_date(case.get("registration_date")),
            "Место выявления": case.get("detection_place"), "Метод выявления": case.get("detection_method"),
            "Локализация": case.get("disease_localization"), "Наличие распада": case.get("decay_present"),
            "Примечания случая": case.get("notes"),
        }

    def _exam_field_values(self, exam):
        return {
            "Вид обследования": exam.get("examination_type_name"),
            "Дата обследования": display_date(exam.get("examination_date")),
            "Метод обследования": exam.get("method"), "Результат": self.RESULT_NAMES.get(exam.get("result"), exam.get("result")),
            "Подробности результата": exam.get("result_details"),
            "Бактериологический результат": exam.get("bacteriological_result"),
            "Лекарственная чувствительность": exam.get("drug_sensitivity"),
            "Примечания обследования": exam.get("notes"),
        }

    def report_html(self, records):
        selected = self.selected_field_names()
        if not selected:
            return "<html><body><p>Не выбрано ни одного поля для печати.</p></body></html>"
        patient_fields = [n for n in selected if n in self._patient_field_values({})]
        case_fields = [n for n in selected if n in self._case_field_values({})]
        exam_fields = [n for n in selected if n in self._exam_field_values({})]
        headers = ["Пациент", "Раздел", "№"] + selected
        rows = []
        for rec in records:
            pv = self._patient_field_values(rec["patient"])
            base = [rec["fio"], "Пациент", ""]
            rows.append(base + [pv.get(n) if pv.get(n) not in (None, "") else "---пусто---" for n in selected])
            for section, entries, mapper, names in (
                ("Случай заболевания", rec["patient_cases"], self._case_field_values, case_fields),
                ("Обследование", rec["patient_exams"], self._exam_field_values, exam_fields),
            ):
                for number, entry in enumerate(entries, 1):
                    values = mapper(entry)
                    rows.append([rec["fio"], section, str(number)] + [
                        (values.get(n) if values.get(n) not in (None, "") else "---пусто---") if n in names else ""
                        for n in selected
                    ])
        head = "".join(f"<th>{html.escape(str(x))}</th>" for x in headers)
        body = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in row) + "</tr>" for row in rows)
        return ("<html><head><meta charset='utf-8'><style>body{font-family:Arial;font-size:8pt;color:#233746}"
                "h1{font-size:15pt}table{border-collapse:collapse;width:100%}th,td{border:1px solid #9eacb8;padding:4px;vertical-align:top}"
                "th{background:#dce9f2}tr:nth-child(even){background:#f5f8fa}</style></head><body>"
                f"<h1>Реестр пациентов — печать списков</h1><p>Пациентов: {len(records)}</p><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></body></html>")

    def print_report(self):
        records = self.selected_or_all_records()
        if not records:
            QMessageBox.information(self, "Печать", "Нет записей для печати.")
            return
        if not self.selected_field_names():
            QMessageBox.information(self, "Печать", "Выберите хотя бы одно поле для печати.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("Печать сводной выборки")
        if dialog.exec() != QDialog.Accepted:
            return
        document = QTextDocument()
        document.setHtml(self.report_html(records))
        document.print(printer)

    def save_pdf(self):
        records = self.selected_or_all_records()
        if not self.selected_field_names():
            QMessageBox.information(self, "PDF", "Выберите хотя бы одно поле для печати.")
            return
        if not records:
            QMessageBox.information(self, "PDF", "Нет записей для сохранения.")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить сводную выборку в PDF", "Сводная_выборка.pdf",
            "PDF (*.pdf)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"
        try:
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(file_path)
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)
            document = QTextDocument()
            document.setHtml(self.report_html(records))
            document.print(printer)
            QMessageBox.information(
                self, "PDF сохранён", f"Файл сохранён:\n{file_path}"
            )
        except Exception as error:
            show_error(self, error)

    def export_excel(self):
        records = self.selected_or_all_records()
        if not self.selected_field_names():
            QMessageBox.information(self, "Экспорт", "Выберите хотя бы одно поле для экспорта.")
            return
        if not records:
            QMessageBox.information(self, "Экспорт", "Нет записей для выгрузки.")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить сводную выборку", "Сводная_выборка.xlsx",
            "Книга Excel (*.xlsx)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".xlsx"):
            file_path += ".xlsx"
        try:
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Сводная выборка"
            headers = ["Пациент", "Раздел", "Номер записи", "Поле", "Значение"]
            sheet.append(headers)
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(fill_type="solid", fgColor="355C7D")
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            selected = self.selected_field_names()
            for rec in records:
                patient_values = self._patient_field_values(rec["patient"])
                for field in selected:
                    if field in patient_values:
                        sheet.append([rec["fio"], "Пациент", "", field, patient_values.get(field) or "—"])
                for section, entries, mapper in (("Случай заболевания", rec["patient_cases"], self._case_field_values), ("Обследование", rec["patient_exams"], self._exam_field_values)):
                    for number, entry in enumerate(entries, 1):
                        for field, value in mapper(entry).items():
                            if field in selected:
                                sheet.append([rec["fio"], section, number, field, value if value not in (None, "") else "---пусто---"])
            widths = [30, 24, 14, 32, 60]
            for index, width in enumerate(widths, 1):
                sheet.column_dimensions[get_column_letter(index)].width = width
            for row in sheet.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            sheet.row_dimensions[1].height = 30
            workbook.save(file_path)
            QMessageBox.information(
                self, "Экспорт завершён",
                f"Выгружено пациентов: {len(records)}\n\nФайл сохранён:\n{file_path}"
            )
        except Exception as error:
            show_error(self, error)


class MatrixStatisticsDialog(QDialog):
    """Компактная отчётная матрица пациентов по диагнозам, полу и возрасту."""
    AGE_GROUPS = [
        ("0–4", 0, 4), ("5–6", 5, 6), ("7–14", 7, 14),
        ("15–17", 15, 17), ("18–24", 18, 24), ("25–34", 25, 34),
        ("35–44", 35, 44), ("45–54", 45, 54), ("55–64", 55, 64),
        ("65+", 65, 200),
    ]

    def __init__(self, patients, cases, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Статистика пациентов")
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1450, screen.width() - 40), min(760, screen.height() - 50))
        self.setMinimumSize(900, 500)
        self.patients = list(patients or [])
        self.cases = list(cases or [])
        self._rows = []

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        heading = QLabel("Статистика пациентов по диагнозам и возрастным группам")
        heading.setObjectName("pageTitle")
        root.addWidget(heading)
        subtitle = QLabel("Число пациентов с активными случаями заболеваний. Один пациент учитывается один раз в каждой строке.")
        subtitle.setObjectName("mutedText")
        root.addWidget(subtitle)

        filter_box = QGroupBox("Фильтр таблицы")
        filter_row = QHBoxLayout(filter_box)
        self.search_filter = QLineEdit()
        self.search_filter.setPlaceholderText("Поиск по названию показателя или диагнозу...")
        self.sex_filter = QComboBox()
        self.sex_filter.addItem("Оба пола", "all")
        self.sex_filter.addItem("Мужчины", "M")
        self.sex_filter.addItem("Женщины", "F")
        self.diagnosis_filter = QComboBox()
        self.diagnosis_filter.addItem("Все диагнозы", "all")
        self.search_filter.textChanged.connect(self.apply_table_filter)
        self.sex_filter.currentIndexChanged.connect(self.apply_table_filter)
        self.diagnosis_filter.currentIndexChanged.connect(self.apply_table_filter)
        filter_row.addWidget(QLabel("Поиск:"))
        filter_row.addWidget(self.search_filter, 2)
        filter_row.addWidget(QLabel("Пол:"))
        filter_row.addWidget(self.sex_filter, 1)
        filter_row.addWidget(QLabel("Диагноз:"))
        filter_row.addWidget(self.diagnosis_filter, 2)
        root.addWidget(filter_box)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("mutedText")
        root.addWidget(self.summary_label)

        self.table = QTableWidget()
        headers = ["Наименование показателя", "Пол", "№", "Код МКБ-10", "Всего"] + [f"{name} лет" for name, _, _ in self.AGE_GROUPS]
        self.table.setMinimumHeight(180)
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setMinimumHeight(42)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 310)
        self.table.setColumnWidth(3, 125)
        root.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        refresh_btn = QPushButton("Обновить")
        print_btn = QPushButton("Печать статистики")
        close_btn = QPushButton("Закрыть")
        refresh_btn.clicked.connect(self.rebuild_table)
        print_btn.setObjectName("primaryButton")
        print_btn.clicked.connect(self.print_statistics)
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(refresh_btn)
        buttons.addWidget(print_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        root.addLayout(buttons)
        self.rebuild_table()

    @staticmethod
    def _patient_age(patient):
        try:
            born = datetime.strptime(str(patient.get("birth_date"))[:10], "%Y-%m-%d").date()
            today = date.today()
            return today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _sex_code(patient):
        value = str(patient.get("sex") or "").upper()
        if value in ("M", "MALE", "М", "МУЖСКОЙ"):
            return "M"
        if value in ("F", "FEMALE", "Ж", "ЖЕНСКИЙ"):
            return "F"
        return "U"

    def rebuild_table(self):
        patient_by_id = {str(p.get("id")): p for p in self.patients}
        active_cases = [c for c in self.cases if c.get("status") == "active" and not c.get("is_archived")]
        diagnosis_map = {}
        all_active_ids = set()
        for case in active_cases:
            pid = str(case.get("patient"))
            if pid not in patient_by_id:
                continue
            all_active_ids.add(pid)
            label = " — ".join(filter(None, [case.get("diagnosis_code"), case.get("diagnosis_name")])) or "---пусто---"
            code = case.get("diagnosis_code") or "---пусто---"
            diagnosis_map.setdefault((label, code), set()).add(pid)

        self.diagnosis_filter.blockSignals(True)
        current = self.diagnosis_filter.currentData()
        self.diagnosis_filter.clear()
        self.diagnosis_filter.addItem("Все диагнозы", "all")
        for label, code in sorted(diagnosis_map):
            self.diagnosis_filter.addItem(label, label)
        idx = self.diagnosis_filter.findData(current)
        if idx >= 0:
            self.diagnosis_filter.setCurrentIndex(idx)
        self.diagnosis_filter.blockSignals(False)

        rows = []
        def add_row(label, sex, number, code, ids):
            selected_ids = {pid for pid in ids if self._sex_code(patient_by_id[pid]) == sex}
            counts = []
            for _, low, high in self.AGE_GROUPS:
                counts.append(sum(1 for pid in selected_ids if (self._patient_age(patient_by_id[pid]) is not None and low <= self._patient_age(patient_by_id[pid]) <= high)))
            rows.append({"label": label, "sex": sex, "number": str(number), "code": code,
                         "total": len(selected_ids), "ages": counts})

        for label, sex in (("Болеют активным туберкулёзом / активным заболеванием — всего", "M"),
                           ("Болеют активным туберкулёзом / активным заболеванием — всего", "F")):
            add_row(label, sex, len(rows) + 1, "Все диагнозы", all_active_ids)
        for (label, code), ids in sorted(diagnosis_map.items()):
            add_row(label, "M", len(rows) + 1, code, ids)
            add_row(label, "F", len(rows) + 1, code, ids)
        self._rows = rows
        self.apply_table_filter()

    def apply_table_filter(self, *_):
        query = self.search_filter.text().strip().casefold()
        sex_value = self.sex_filter.currentData()
        diagnosis_value = self.diagnosis_filter.currentData()
        visible = []
        for row in self._rows:
            if sex_value != "all" and row["sex"] != sex_value:
                continue
            if diagnosis_value != "all" and row["label"] != diagnosis_value:
                continue
            if query and query not in (row["label"] + " " + row["code"] + " " + row["sex"]).casefold():
                continue
            visible.append(row)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(visible))
        for r, row in enumerate(visible):
            values = [row["label"], "м" if row["sex"] == "M" else "ж", row["number"], row["code"], str(row["total"])] + [str(v) for v in row["ages"]]
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                if c >= 2:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, item)
        self.table.setSortingEnabled(True)
        total_active = sum(1 for c in self.cases if c.get("status") == "active" and not c.get("is_archived"))
        unique_active = len({str(c.get("patient")) for c in self.cases if c.get("status") == "active" and not c.get("is_archived")})
        self.summary_label.setText(f"Пациентов в реестре: {len(self.patients)} · С активным заболеванием: {unique_active} · Активных случаев: {total_active} · Строк показано: {len(visible)}")

    def statistics_html(self):
        headers = [self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount())]
        html_rows = []
        for r in range(self.table.rowCount()):
            cells = []
            for c in range(self.table.columnCount()):
                item = self.table.item(r, c)
                cells.append(f"<td>{html.escape(item.text() if item else '')}</td>")
            html_rows.append("<tr>" + "".join(cells) + "</tr>")
        return ("<html><head><meta charset='utf-8'><style>"
                "body{font-family:Arial;font-size:9pt}h2{font-size:14pt}"
                "table{border-collapse:collapse;width:100%}th,td{border:1px solid #777;padding:4px;text-align:center}"
                "th{background:#e5edf3}td:first-child{text-align:left}</style></head><body>"
                "<h2>Статистика пациентов по диагнозам и возрастным группам</h2>"
                f"<p>{html.escape(self.summary_label.text())}</p><table><tr>"
                + "".join(f"<th>{html.escape(x)}</th>" for x in headers) + "</tr>"
                + "".join(html_rows) + "</table></body></html>")

    def print_statistics(self):
        if self.table.rowCount() == 0:
            QMessageBox.information(self, "Печать", "Нет строк для печати с текущими фильтрами.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("Печать статистики")
        if dialog.exec() == QDialog.Accepted:
            document = QTextDocument()
            document.setHtml(self.statistics_html())
            document.print(printer)


class MainWindow(QMainWindow):
    def __init__(self, client, username):
        super().__init__()
        self.client = client
        self.username = username

        self.setWindowTitle("Реестр пациентов")
        self.resize(1500, 850)
        self.setMinimumSize(1100, 680)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("Реестр пациентов")
        title.setObjectName("pageTitle")
        self.user_label = QLabel(f"Пользователь: {username}")
        self.user_label.setObjectName("mutedText")
        self.logout_button = QPushButton("Выйти")
        self.logout_button.setMinimumWidth(120)
        self.logout_button.clicked.connect(self.logout)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.user_label)
        top.addSpacing(14)
        top.addWidget(self.logout_button)
        layout.addLayout(top)

        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по фамилии, имени или адресу...")
        self.search.setMinimumHeight(48)
        self.search.returnPressed.connect(self.load_patients)
        self.archived = QCheckBox("Показывать архив")
        self.archived.stateChanged.connect(self.load_patients)
        search_row.addWidget(self.search, 1)
        search_row.addWidget(self.archived)
        layout.addLayout(search_row)

        controls = QHBoxLayout()
        controls.setSpacing(10)
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.load_patients)
        add = QPushButton("Добавить пациента")
        add.setObjectName("primaryButton")
        add.clicked.connect(self.add_patient)
        edit = QPushButton("Изменить")
        edit.clicked.connect(self.edit_patient)
        archive = QPushButton("В архив")
        archive.setObjectName("warningButton")
        archive.clicked.connect(self.archive_patient)
        restore = QPushButton("Восстановить")
        restore.clicked.connect(self.restore_patient)
        export = QPushButton("Экспорт Excel")
        export.clicked.connect(self.export_excel)
        print_lists = QPushButton("Печать списков")
        print_lists.clicked.connect(self.open_list_selection)
        statistics = QPushButton("Статистика")
        statistics.clicked.connect(self.open_statistics)
        self.archive_button = archive
        self.restore_button = restore
        for button in (refresh, add, edit, archive, restore, export, print_lists, statistics):
            button.setMinimumHeight(48)
            button.setSizePolicy(button.sizePolicy().horizontalPolicy(), button.sizePolicy().verticalPolicy())
            controls.addWidget(button, 1)
        layout.addLayout(controls)
        self.archived.stateChanged.connect(self.update_patient_archive_buttons)
        self.update_patient_archive_buttons()

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "ID", "Фамилия", "Имя", "Отчество",
            "Дата рождения", "Пол", "Адрес"
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setMinimumHeight(42)
        self.table.cellDoubleClicked.connect(self.open_patient_card)
        layout.addWidget(self.table, 1)

        self.status_label = QLabel("Записей: 0")
        self.status_label.setObjectName("mutedText")
        layout.addWidget(self.status_label)

        self.load_patients()

    def update_patient_archive_buttons(self):
        show_archive = self.archived.isChecked()
        self.archive_button.setEnabled(not show_archive)
        self.restore_button.setEnabled(show_archive)

    def load_patients(self):
        try:
            params = {"archived": "true" if self.archived.isChecked() else "false"}
            search = self.search.text().strip()
            if search:
                params["search"] = search
            patients = self.client.get("patients/", params=params)

            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(patients))
            for row, patient in enumerate(patients):
                addresses = patient.get("addresses", [])
                address = addresses[0] if addresses else {}
                address_text = address.get("full_address") or ", ".join(
                    str(value) for value in [
                        address.get("locality"), address.get("street"),
                        address.get("house"), address.get("building"),
                        address.get("apartment")
                    ] if value
                )
                sex = {"M": "Мужской", "F": "Женский", "U": "Неизвестно"}.get(
                    patient.get("sex"), "Неизвестно"
                )
                values = [
                    patient.get("id"), patient.get("last_name"),
                    patient.get("first_name"), patient.get("patronymic"),
                    display_date(patient.get("birth_date")), sex, address_text
                ]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(str(value or ""))
                    if col == 0:
                        item.setData(Qt.UserRole, patient["id"])
                    self.table.setItem(row, col, item)
                self.table.setRowHeight(row, 42)
            self.table.setSortingEnabled(True)
            mode_text = "архивные" if self.archived.isChecked() else "активные"
            self.status_label.setText(f"Найдено записей: {len(patients)} · Показаны {mode_text} пациенты")
        except Exception as error:
            show_error(self, error)

    def export_excel(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить реестр пациентов", "Реестр_пациентов.xlsx",
            "Книга Excel (*.xlsx)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".xlsx"):
            file_path += ".xlsx"
        try:
            params = {"archived": "true" if self.archived.isChecked() else "false"}
            search = self.search.text().strip()
            if search:
                params["search"] = search
            patients = self.client.get("patients/", params=params)
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Пациенты"
            headers = [
                "ID", "Фамилия", "Имя", "Отчество", "Дата рождения", "Пол",
                "Регион", "Район", "Населённый пункт", "Улица", "Дом",
                "Корпус", "Квартира", "В архиве"
            ]
            sheet.append(headers)
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(fill_type="solid", fgColor="355C7D")
                cell.alignment = Alignment(horizontal="center", vertical="center")
            sex_names = {"M": "Мужской", "F": "Женский", "U": "Неизвестно"}
            for patient in patients:
                addresses = patient.get("addresses", [])
                address = addresses[0] if addresses else {}
                sheet.append([
                    patient.get("id"), patient.get("last_name", ""),
                    patient.get("first_name", ""), patient.get("patronymic", ""),
                    display_date(patient.get("birth_date")),
                    sex_names.get(patient.get("sex"), "Неизвестно"),
                    address.get("region", ""), address.get("district", ""),
                    address.get("locality", ""), address.get("street", ""),
                    address.get("house", ""), address.get("building", ""),
                    address.get("apartment", ""),
                    "Да" if patient.get("is_archived") else "Нет"
                ])
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            sheet.row_dimensions[1].height = 30
            for column_cells in sheet.columns:
                max_length = max(len(str(cell.value or "")) for cell in column_cells)
                letter = get_column_letter(column_cells[0].column)
                sheet.column_dimensions[letter].width = min(max(max_length + 2, 12), 32)
            for row in sheet.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical="center")
            workbook.save(file_path)
            QMessageBox.information(
                self, "Экспорт завершён",
                f"Выгружено записей: {len(patients)}\n\nФайл сохранён:\n{file_path}"
            )
        except Exception as error:
            show_error(self, error)

    def selected_patient(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Выбор пациента", "Сначала выберите пациента в таблице.")
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        stored_id = item.data(Qt.UserRole)
        return int(stored_id if stored_id is not None else item.text())

    def add_patient(self):
        dialog = PatientDialog(
            self, client=self.client, include_related=True
        )
        if not dialog.exec():
            return

        patient_created = False
        patient_id = None
        saved_cases = 0
        saved_examinations = 0
        try:
            created_patient = self.client.post("patients/", dialog.get_data())
            patient_created = True
            patient_id = created_patient.get("id") if isinstance(created_patient, dict) else None
            if not patient_id:
                raise RuntimeError(
                    "Пациент создан, но сервер не вернул его ID. "
                    "Дочерние записи не были сохранены. Обновите список и откройте карточку пациента."
                )

            case_id_map = {}
            for local_case in dialog.get_related_cases():
                payload = {
                    key: value for key, value in local_case.items()
                    if not key.startswith("_")
                }
                payload["patient"] = patient_id
                created_case = self.client.post("disease-cases/", payload)
                saved_cases += 1
                if isinstance(created_case, dict) and created_case.get("id"):
                    case_id_map[local_case.get("_local_id")] = created_case["id"]

            for local_exam in dialog.get_related_examinations():
                payload = {
                    key: value for key, value in local_exam.items()
                    if not key.startswith("_")
                }
                payload["patient"] = patient_id
                linked_case = payload.get("disease_case")
                if isinstance(linked_case, str) and linked_case.startswith("local_case_"):
                    payload["disease_case"] = case_id_map.get(linked_case)
                created_exam = self.client.post("examinations/", payload)
                saved_examinations += 1

            self.load_patients()
            QMessageBox.information(
                self, "Анкета сохранена",
                f"Пациент успешно добавлен.\n\n"
                f"Случаев заболеваний: {saved_cases}\n"
                f"Обследований: {saved_examinations}"
            )
        except Exception as error:
            self.load_patients()
            if patient_created:
                QMessageBox.warning(
                    self, "Анкета сохранена частично",
                    f"Пациент создан (ID: {patient_id}), случаев сохранено: {saved_cases}, "
                    f"обследований сохранено: {saved_examinations}.\n\n"
                    f"Остальные данные не удалось сохранить.\n{error}"
                )
            else:
                show_error(self, error)

    def open_list_selection(self):
        try:
            dialog = StatisticsDialog(self.client, self)
            dialog.exec()
        except Exception as error:
            show_error(self, error)

    def open_statistics(self):
        try:
            patients = self.client.get("patients/", params={"archived": "false"})
            cases = self.client.get("disease-cases/", params={"archived": "false"})
            dialog = MatrixStatisticsDialog(patients or [], cases or [], self)
            dialog.exec()
        except Exception as error:
            show_error(self, error)

    def edit_patient(self):
        patient_id = self.selected_patient()
        if patient_id is None:
            return
        try:
            patient = self.client.get(f"patients/{patient_id}/")
            dialog = PatientDialog(self, patient)
            if dialog.exec():
                self.client.patch(f"patients/{patient_id}/", dialog.get_data())
                self.load_patients()
        except Exception as error:
            show_error(self, error)

    def archive_patient(self):
        patient_id = self.selected_patient()
        if patient_id is None:
            return
        answer = QMessageBox.question(self, "Архивирование", "Переместить пациента в архив?")
        if answer == QMessageBox.Yes:
            try:
                self.client.delete(f"patients/{patient_id}/")
                self.load_patients()
            except Exception as error:
                show_error(self, error)

    def restore_patient(self):
        patient_id = self.selected_patient()
        if patient_id is None:
            return
        try:
            self.client.patch(f"patients/{patient_id}/", {"is_archived": False})
            self.load_patients()
        except Exception as error:
            show_error(self, error)

    def open_patient_card(self, row, column):
        item = self.table.item(row, 0)
        if item is None:
            return
        stored_id = item.data(Qt.UserRole)
        patient_id = int(stored_id if stored_id is not None else item.text())
        try:
            patient = self.client.get(f"patients/{patient_id}/")
            dialog = PatientCard(self.client, patient, self)
            dialog.exec()
            self.load_patients()
        except Exception as error:
            show_error(self, error)

    def logout(self):
        answer = QMessageBox.question(self, "Выход", "Выйти из учётной записи?")
        if answer == QMessageBox.Yes:
            self.close()



APP_STYLE = """
QWidget {
    font-family: "Segoe UI";
    font-size: 10pt;
    color: #263746;
}
QMainWindow, QDialog { background: #f1f6fa; }
QLabel#pageTitle { font-size: 25pt; font-weight: 700; color: #203d54; padding: 2px 0 8px 0; }
QLabel#cardTitle { font-size: 18pt; font-weight: 700; color: #203d54; }
QLabel#infoHeroTitle { font-size: 17pt; font-weight: 700; color: #203d54; }
QLabel#sectionTitle { font-size: 13pt; font-weight: 700; color: #294b63; }
QLabel#mutedText { color: #718392; }
QLabel#infoCaption { color: #6b7c89; font-weight: 600; }
QLabel#infoValue { color: #263746; font-size: 11pt; }
QFrame#cardHeader, QFrame#infoHero { background: #e7f0f7; border: 1px solid #d5e1ea; border-radius: 12px; }
QLineEdit, QComboBox, QDateEdit, QTextEdit {
    background: #ffffff; border: 1px solid #cbd7e0; border-radius: 8px;
    padding: 8px 10px; selection-background-color: #3d718d;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QTextEdit:focus { border: 1px solid #4d86a4; }
QPushButton {
    background: #ffffff; border: 1px solid #cbd6df; border-radius: 8px;
    padding: 10px 15px; min-height: 20px; font-weight: 600;
}
QPushButton:hover { background: #edf4f8; border-color: #9eb4c3; }
QPushButton:pressed { background: #dce8ef; }
QPushButton:disabled { color: #a4afb7; background: #f2f4f6; }
QPushButton#primaryButton { background: #376f8b; color: #ffffff; border-color: #376f8b; }
QPushButton#primaryButton:hover { background: #2f627c; }
QPushButton#warningButton { background: #fffaf3; color: #95643b; border-color: #e6d4bb; }
QTabWidget::pane { background: #ffffff; border: 1px solid #d5e0e8; border-radius: 10px; top: -1px; }
QTabBar::tab { background: #eaf1f6; color: #455d6d; padding: 12px 20px; margin-right: 4px; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { background: #ffffff; color: #315f79; font-weight: 700; }
QGroupBox { background: #ffffff; border: 1px solid #d7e0e7; border-radius: 10px; margin-top: 12px; padding: 12px; font-weight: 700; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: #40586a; }
QTableWidget { background: #ffffff; alternate-background-color: #f5f8fb; border: 1px solid #d7e0e7; border-radius: 8px; gridline-color: #e4ebf0; selection-background-color: #dceaf3; selection-color: #203d54; }
QHeaderView::section { background: #e8f0f6; color: #334e61; border: 0; border-bottom: 1px solid #d3dee7; padding: 10px 8px; font-weight: 700; }
QTableWidget::item { padding: 7px; }
QCheckBox { spacing: 8px; color: #596d7b; }
"""


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)

    while True:
        login = LoginDialog()

        if login.exec() != QDialog.Accepted:
            break

        username = login.username.text().strip()
        window = MainWindow(login.client, username)
        window.show()

        app.exec()

        if not window.isVisible():
            continue

        break

    sys.exit(0)


if __name__ == "__main__":
    main()
