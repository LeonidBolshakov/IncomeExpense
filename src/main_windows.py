import sys
import os
from pathlib import Path

from PyQt6 import QtCore, uic
from PyQt6.QtGui import QFont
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
)

from createreport import CreateReport, ModeResult

import traceback


def exception_hook(exc_type, exc_value, exc_traceback):
    traceback.print_exception(exc_type, exc_value, exc_traceback)


sys.excepthook = exception_hook

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE_NAME = "conudn.out"
OUTPUT_FILE_NAME = "conudn.txt"


class MainWindow(QMainWindow):

    checkBoxFull: QCheckBox
    view_input_path: QLabel
    pushButtonExit: QPushButton
    pushButtonSelectFolder: QPushButton
    pushButtonStart: QPushButton
    pushButtonView: QPushButton
    view_output_path: QLabel
    view_input_file_name: QLineEdit
    view_output_file_name: QLineEdit

    def __init__(self, parent=None) -> None:

        super().__init__(parent)

        uic.loadUi(str(BASE_DIR / "mainwindow.ui"), self)

        self.mode = (
            ModeResult.Full
            if self.checkBoxFull.checkState() == QtCore.Qt.CheckState.Checked
            else ModeResult.EmployeeOnly
        )
        self.input_file_path: Path | None = None
        self.output_file_path: Path | None = None

        self.output_file_name: str = OUTPUT_FILE_NAME

        self.init_fields()
        self.init_connects()

    def init_fields(self) -> None:

        self.view_input_file_name.setText(INPUT_FILE_NAME)
        self.view_output_file_name.setText(self.output_file_name)

    def init_connects(self) -> None:

        self.checkBoxFull.toggled.connect(self.on_extended_output_changed)
        self.pushButtonExit.clicked.connect(self.close)
        self.pushButtonSelectFolder.clicked.connect(self.on_clicked_select_folder)
        self.pushButtonStart.clicked.connect(self.on_cliced_start)
        self.pushButtonView.clicked.connect(self.show_report)
        self.view_output_file_name.editingFinished.connect(
            self.on_edited_output_file_name
        )

    def on_extended_output_changed(self, cheked: bool) -> None:

        self.mode = ModeResult.Full if cheked else ModeResult.EmployeeOnly

    def on_clicked_select_folder(self) -> None:

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            caption="Выберите файл отчёта",
            filter=f"{INPUT_FILE_NAME} ({INPUT_FILE_NAME})",
        )

        if file_path:
            self.input_file_path = Path(file_path).absolute()
            self.output_file_path = self.input_file_path.parent / self.output_file_name

            self.view_input_path.setText(str(self.input_file_path))
            self.show_error(None)

    def on_cliced_start(self):

        if self.input_file_path is not None and self.output_file_path is not None:
            create_report = CreateReport(
                self.mode, self.input_file_path, self.output_file_path
            )
            error_str = create_report.run()

            if error_str is not None:
                self.show_error(error_str)
            else:
                self.show_error(None)
                self.view_output_path.setText(str(self.output_file_path))
        else:
            self.show_error("Не выбран Файл отчёта")

    def on_edited_output_file_name(self) -> None:

        input_file_name = self.view_input_file_name.text().strip()
        output_file_name = self.view_output_file_name.text().strip()

        if self.is_invalid_file_name(output_file_name):
            self.show_error("Недопустимое имя файла результирующего отчёта")
            self.view_output_file_name.setText(self.output_file_name)
            return

        if input_file_name.casefold() == output_file_name.casefold():
            self.show_error(
                "Имена результирующего файла и файла отчёта не могут быть одинаковыми"
            )
            self.view_output_file_name.setText(self.output_file_name)
            return

        self.show_error(None)
        self.output_file_name = output_file_name

        if self.output_file_path is not None:
            self.output_file_path = self.output_file_path.parent / self.output_file_name

    def show_error(self, text_error: str | None) -> None:

        if text_error is None:
            self.view_output_path.setStyleSheet("color: black;")
            self.view_output_path.setText("")
        else:
            self.view_output_path.setStyleSheet("color: red;")
            self.view_output_path.setText(text_error)

    @staticmethod
    def is_invalid_file_name(name: str) -> bool:
        return (
            not name
            or name in (".", "..")
            or "\\" in name
            or "/" in name
            or os.path.isreserved(name)
        )

    def show_report(self) -> None:
        output_file = self.output_file_path
        try:
            text = (
                output_file.read_text(encoding="cp866")
                if output_file is not None
                else ""
            )
        except OSError:
            text = ""

        dialog = QDialog(self)
        if output_file is not None:
            dialog.setWindowTitle(output_file.name)
        dialog.resize(1200, 800)

        viewer = QPlainTextEdit()
        viewer.setPlainText(text)
        viewer.setReadOnly(True)
        viewer.setFont(QFont("Consolas", 11))
        viewer.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        layout = QVBoxLayout(dialog)
        layout.addWidget(viewer)

        dialog.exec()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
