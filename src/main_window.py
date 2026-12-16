import sys
import os
from pathlib import Path
import traceback

from PyQt6 import QtCore, uic
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtGui import QFont, QPageLayout, QTextDocument
from PyQt6.QtCore import QMarginsF, QSizeF
from PyQt6.QtWidgets import (
    QPushButton,
    QLabel,
    QCheckBox,
    QMainWindow,
    QFileDialog,
    QApplication,
    QLineEdit,
    QDialog,
    QPlainTextEdit,
    QVBoxLayout,
    QMessageBox,
    QComboBox,
)

from createreport import CreateReport, OutputMode, ReportError


def exception_hook(exc_type, exc_value, exc_traceback):
    message = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    if QApplication.instance() is not None:
        QMessageBox.critical(
            None, "Ошибка в программе", message, QMessageBox.StandardButton.Ok
        )


sys.excepthook = exception_hook

BASE_DIR = Path(__file__).resolve().parent
CHARACTER_ENCODINGS = (
    ("Галактика", "cp866"),
    ("Windows", "cp1251"),
    ("UTF-8", "utf-8"),
)
INPUT_FILE_NAME = "conudn.out"
OUTPUT_FILE_NAME = "conudn.txt"


class MainWindow(QMainWindow):

    checkBoxFull: QCheckBox
    comboBoxEncoding: QComboBox
    pushButtonExit: QPushButton
    pushButtonSelectAndStart: QPushButton
    pushButtonSelectFolder: QPushButton
    pushButtonStart: QPushButton
    pushButtonView: QPushButton
    view_input_file_name: QLineEdit
    view_input_path: QLabel
    view_output_file_name: QLineEdit
    view_output_path: QLabel

    def __init__(self, parent=None) -> None:

        super().__init__(parent)

        uic.loadUi(str(BASE_DIR / "mainwindow.ui"), self)

        self.mode = (
            OutputMode.FULL
            if self.checkBoxFull.checkState() == QtCore.Qt.CheckState.Checked
            else OutputMode.EMPLOYEE_ONLY
        )
        self.input_file_path: Path | None = None
        self.output_file_path: Path | None = None
        self.output_file_name: str = OUTPUT_FILE_NAME
        self.viewer = QPlainTextEdit()
        self.dialog = QDialog(self)

        self.init_fields()
        self.connect_signals()
        self.output_file_encoding = self.comboBoxEncoding.currentData()

    def init_fields(self) -> None:

        self.view_input_file_name.setText(INPUT_FILE_NAME)
        self.view_output_file_name.setText(self.output_file_name)
        for encoding in CHARACTER_ENCODINGS:
            self.comboBoxEncoding.addItem(*encoding)

    def connect_signals(self) -> None:

        self.checkBoxFull.toggled.connect(self.on_extended_output_changed)
        self.comboBoxEncoding.currentIndexChanged.connect(self.on_encodind_changed)
        self.pushButtonExit.clicked.connect(self.close)
        self.pushButtonSelectAndStart.clicked.connect(self.on_select_and_start)
        self.pushButtonSelectFolder.clicked.connect(self.on_clicked_select_file)
        self.pushButtonStart.clicked.connect(self.on_clicked_start)
        self.pushButtonView.clicked.connect(self.show_report)
        self.view_output_file_name.editingFinished.connect(
            self.on_edited_output_file_name
        )

    def on_extended_output_changed(self, checked: bool) -> None:

        self.mode = OutputMode.FULL if checked else OutputMode.EMPLOYEE_ONLY
        self.pushButtonView.setEnabled(False)

    def on_encodind_changed(self, checked: int) -> None:

        self.output_file_encoding = self.comboBoxEncoding.currentData()
        self.pushButtonView.setEnabled(False)

    def on_select_and_start(self) -> None:

        if self.on_clicked_select_file():
            self.on_clicked_start()

    def on_clicked_select_file(self) -> bool:

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            caption="Выберите файл отчёта",
            filter=f"{INPUT_FILE_NAME} ({INPUT_FILE_NAME})",
        )

        if file_path:
            self.input_file_path = Path(file_path).absolute()
            self.output_file_path = self.input_file_path.parent / self.output_file_name

            self.pushButtonView.setEnabled(False)

            self.view_input_path.setText(str(self.input_file_path))
            self.show_error(None)

            self.pushButtonStart.setEnabled(True)
            return True

        return False

    def on_clicked_start(self) -> None:

        self.pushButtonView.setEnabled(False)
        self.pushButtonStart.setEnabled(False)
        self.view_output_path.setText("")

        if self.input_file_path is None or self.output_file_path is None:
            self.show_error("Не выбран файл отчёта")
            return

        report_creator = CreateReport(
            self.mode,
            self.input_file_path,
            self.output_file_path,
            self.output_file_encoding,
        )
        try:
            report_creator.run()
        except ReportError as e:
            self.show_error(str(e))
        else:
            self.show_error(None)
            self.view_output_path.setStyleSheet("color: #16803c; font-weight: bold;")
            self.view_output_path.setText(
                f"✓ Результирующий файл успешно сформирован\n"
                f"{self.output_file_path}\n"
                f"Обработано сотрудников: {report_creator.total_employees}\n"
                f"Сотрудников с изменениями: {report_creator.total_employees_with_changes}"
            )
            self.pushButtonView.setEnabled(True)
            self.pushButtonStart.setEnabled(True)
            QApplication.beep()

    def on_edited_output_file_name(self) -> None:

        input_file_name = self.view_input_file_name.text().strip()
        output_file_name = self.view_output_file_name.text().strip()

        if self.is_invalid_file_name(output_file_name):
            self.show_error("Недопустимое имя файла результирующего отчёта")
            self.view_output_file_name.setText(self.output_file_name)
            return

        if input_file_name.casefold() == output_file_name.casefold():
            self.show_error(
                "Ошибка в имени результирующего файла. Это имя не может быть равно имени файла отчёта"
            )
            self.view_output_file_name.setText(self.output_file_name)
            return

        self.pushButtonView.setEnabled(False)
        self.show_error(None)
        self.output_file_name = output_file_name
        self.view_output_file_name.setText(output_file_name)

        if self.output_file_path is not None:
            self.output_file_path = self.output_file_path.parent / self.output_file_name

    def show_error(self, error_message: str | None) -> None:

        if error_message is None:
            self.view_output_path.setStyleSheet("color: black;")
            self.view_output_path.setText("")
        else:
            self.view_output_path.setStyleSheet("color: red;")
            self.view_output_path.setText(error_message)

    @staticmethod
    def is_invalid_file_name(name: str) -> bool:
        invalid_chars = set('\\/:*?"<>|')
        return (
            not name
            or name in (".", "..")
            or name.endswith((" ", "."))
            or any(ch in invalid_chars or ord(ch) < 32 for ch in name)
            or os.path.isreserved(name)
        )

    def show_report(self) -> None:
        output_file = self.output_file_path
        try:
            text = (
                output_file.read_text(encoding=self.output_file_encoding)
                if output_file is not None
                else ""
            )
        except (OSError, UnicodeError):
            text = "***** Ошибка чтения или перекодировки сформированного файла *****"

        if output_file is not None:
            self.dialog.setWindowTitle(output_file.name)
        self.dialog.resize(1200, 800)

        self.viewer.setPlainText(text)
        self.viewer.setReadOnly(True)
        self.viewer.setFont(QFont("Consolas", 10))
        self.viewer.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        if self.dialog.layout() is None:
            layout = QVBoxLayout(self.dialog)
            layout.addWidget(self.viewer)

            print_button = QPushButton("Печать")
            print_button.clicked.connect(self.print_report)
            layout.addWidget(print_button)

        self.dialog.exec()

    def print_report(self) -> None:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)

        print_dialog = QPrintDialog(printer, self.dialog)
        if print_dialog.exec() == QDialog.DialogCode.Accepted:
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)

            printer.setPageMargins(
                QMarginsF(15, 15, 10, 10),
                QPageLayout.Unit.Millimeter,
            )

            self.set_document_and_print(printer)

    def set_document_and_print(self, printer: QPrinter) -> None:
        document = QTextDocument()
        document.setDefaultFont(self.viewer.font())
        document.setPlainText(self.viewer.toPlainText())
        document.setDocumentMargin(0)

        document_layout = document.documentLayout()
        if document_layout is not None:
            document_layout.setPaintDevice(printer)

        document.setPageSize(
            QSizeF(printer.pageLayout().paintRectPixels(printer.resolution()).size())
        )

        document.print(printer)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
