import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
)

from PyQt6.QtCore import QMarginsF, QSizeF
from PyQt6.QtGui import QPageLayout, QTextDocument
from PyQt6.QtPrintSupport import QPrinter

import main_window
from createreport import (
    BODY_END_SEPARATOR,
    EMPLOYEE_INFO_HEADER,
    HEADER_END_SEPARATOR,
    HEADER_START_SEPARATOR,
    OutputMode,
)
from main_window import INPUT_FILE_NAME, OUTPUT_FILE_NAME, MainWindow


@pytest.fixture
def window(qtbot):
    widget = MainWindow()
    qtbot.addWidget(widget)
    return widget


def select_file(window, monkeypatch, path):
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *a, **kw: (str(path), "")
    )
    window.pushButtonSelectFolder.click()


def test_initial_fields(window):
    assert window.view_input_file_name.text() == INPUT_FILE_NAME
    assert window.view_output_file_name.text() == OUTPUT_FILE_NAME
    assert window.input_file_path is None
    assert window.output_file_path is None
    assert not window.pushButtonView.isEnabled()
    assert not window.pushButtonStart.isEnabled()
    assert window.pushButtonSelectAndStart.isEnabled()
    assert window.mode == (
        OutputMode.FULL if window.checkBoxFull.isChecked() else OutputMode.EMPLOYEE_ONLY
    )


def test_toggle_mode(window):
    window.checkBoxFull.setChecked(True)
    assert window.mode == OutputMode.FULL
    window.checkBoxFull.setChecked(False)
    assert window.mode == OutputMode.EMPLOYEE_ONLY


def test_select_file(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    assert window.input_file_path == source
    assert window.output_file_path == tmp_path / OUTPUT_FILE_NAME
    assert window.view_input_path.text() == str(source)
    assert window.pushButtonStart.isEnabled()
    assert not window.pushButtonView.isEnabled()


def test_cancel_selection_preserves_paths(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    select_file(window, monkeypatch, "")
    assert window.input_file_path == source
    assert window.output_file_path == tmp_path / OUTPUT_FILE_NAME


def edit_name(window, name):
    window.view_output_file_name.setText(name)
    window.view_output_file_name.editingFinished.emit()


def test_rename_before_selection(window, monkeypatch, tmp_path):
    edit_name(window, "result.txt")
    assert window.output_file_name == "result.txt"
    assert window.output_file_path is None
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    assert window.output_file_path == tmp_path / "result.txt"


def test_rename_after_selection(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    edit_name(window, "result.txt")
    assert window.output_file_path == tmp_path / "result.txt"


def test_start_without_file(window):
    assert not window.pushButtonStart.isEnabled()
    previous_message = window.view_output_path.text()
    window.pushButtonStart.click()
    assert window.view_output_path.text() == previous_message

    # Exercise the defensive branch directly: a disabled button cannot invoke it.
    window.on_clicked_start()
    assert "Не выбран" in window.view_output_path.text()
    assert "red" in window.view_output_path.styleSheet()


def test_start_success(window, monkeypatch, tmp_path):
    beeps = []
    monkeypatch.setattr(QApplication, "beep", lambda: beeps.append(True))
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    window.pushButtonStart.click()
    assert window.output_file_path.is_file()
    assert window.view_output_path.text() == (
        f"✓ Результирующий файл успешно сформирован\n{window.output_file_path}\n"
        "Обработано сотрудников: 0\n"
        "Сотрудников с изменениями: 0"
    )
    assert "color: #16803c" in window.view_output_path.styleSheet()
    assert "font-weight: bold" in window.view_output_path.styleSheet()
    assert beeps == [True]
    assert window.pushButtonView.isEnabled()
    assert window.pushButtonStart.isEnabled()


def test_start_missing_source(window, monkeypatch, tmp_path):
    beeps = []
    monkeypatch.setattr(QApplication, "beep", lambda: beeps.append(True))
    select_file(window, monkeypatch, tmp_path / INPUT_FILE_NAME)
    window.pushButtonStart.click()
    assert "Ошибка при работе с файлом:" in window.view_output_path.text()
    assert "red" in window.view_output_path.styleSheet()
    assert beeps == []
    assert not window.pushButtonView.isEnabled()


@pytest.mark.parametrize(
    "encoding, sample",
    [
        ("cp866", "┌────┐\n│Иван│\n└────┘"),
        ("cp1251", "+----+\n|Иван|\n+----+"),
        ("utf-8", "┌────┐\n│Иван│\n└────┘"),
    ],
)
def test_preview_encoding(window, monkeypatch, tmp_path, encoding, sample):
    window.comboBoxEncoding.setCurrentIndex(
        window.comboBoxEncoding.findData(encoding)
    )
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    assert not window.pushButtonView.isEnabled()
    window.pushButtonStart.click()
    assert window.pushButtonView.isEnabled()

    output = tmp_path / OUTPUT_FILE_NAME
    output.write_text(sample, encoding=encoding)
    captured = []

    def inspect_dialog(dialog):
        viewer = dialog.findChild(QPlainTextEdit)
        assert viewer is not None
        captured.append(viewer.toPlainText())
        assert viewer.isReadOnly()
        assert viewer.lineWrapMode() == QPlainTextEdit.LineWrapMode.NoWrap
        assert dialog.windowTitle() == output.name
        return 0

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    window.pushButtonView.click()
    assert captured == [sample]


def test_exit(window):
    window.show()
    assert window.isVisible()
    window.pushButtonExit.click()
    assert not window.isVisible()


@pytest.mark.parametrize("missing_file", [False, True])
def test_preview_without_available_file(window, monkeypatch, tmp_path, missing_file):
    if missing_file:
        source = tmp_path / INPUT_FILE_NAME
        source.touch()
        select_file(window, monkeypatch, source)
        window.pushButtonStart.click()
        assert window.pushButtonView.isEnabled()
        output = tmp_path / OUTPUT_FILE_NAME
        output.unlink()
    else:
        assert not window.pushButtonView.isEnabled()
    captured = []

    def inspect_dialog(dialog):
        viewer = dialog.findChild(QPlainTextEdit)
        assert viewer is not None
        captured.append(viewer.toPlainText())
        return 0

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)

    if missing_file:
        window.pushButtonView.click()
        assert captured == ["***** Ошибка чтения или перекодировки сформированного файла *****"]
    else:
        window.pushButtonView.click()
        assert captured == []
        # Check the defensive branch directly: the disabled button cannot invoke it.
        window.show_report()
        assert captured == [""]


def test_exception_hook(qapp, monkeypatch):
    from main_window import exception_hook

    calls = []

    def critical(parent, title, message, buttons):
        calls.append((parent, title, message, buttons))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "critical", critical)
    try:
        raise ValueError("test error")
    except ValueError as exc:
        exception_hook(type(exc), exc, exc.__traceback__)

    assert len(calls) == 1
    parent, title, message, buttons = calls[0]
    assert parent is None
    assert title == "Ошибка в программе"
    assert buttons == QMessageBox.StandardButton.Ok
    assert "Traceback (most recent call last):" in message
    assert message.rstrip().endswith("ValueError: test error")


def test_exception_hook_without_application(monkeypatch):
    from types import SimpleNamespace
    import main_window

    # Simulate the absence of QApplication without destroying pytest-qt's instance.
    monkeypatch.setattr(
        main_window, "QApplication", SimpleNamespace(instance=lambda: None)
    )
    calls = []

    def critical(*args, **kwargs):
        calls.append((args, kwargs))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "critical", critical)
    try:
        raise ValueError("test error")
    except ValueError as exc:
        main_window.exception_hook(type(exc), exc, exc.__traceback__)

    assert calls == []


def test_entry_point(qapp, monkeypatch):
    import runpy
    import sys
    from PyQt6.QtWidgets import QApplication, QMainWindow
    import main_window

    # Reuse pytest-qt's QApplication and avoid entering a blocking event loop.
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)

    shown = []
    original_show = QMainWindow.show

    def show(widget):
        shown.append(widget)
        original_show(widget)

    monkeypatch.setattr(QMainWindow, "show", show)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    try:
        with monkeypatch.context() as patch:

            class ReusedApplication:
                translate = staticmethod(QApplication.translate)

                def __new__(cls, args):
                    return qapp

            patch.setattr("PyQt6.QtWidgets.QApplication", ReusedApplication)
            with pytest.raises(SystemExit) as exc:
                runpy.run_path(main_window.__file__, run_name="__main__")
        assert exc.value.code == 0
        assert len(shown) == 1
        assert shown[0].isVisible()
    finally:
        for widget in shown:
            widget.close()


def test_initial_full_mode(qtbot, monkeypatch):
    from main_window import uic

    original_load = uic.loadUi

    def load_checked(path, widget):
        result = original_load(path, widget)
        widget.checkBoxFull.setChecked(True)
        return result

    monkeypatch.setattr(uic, "loadUi", load_checked)
    widget = MainWindow()
    qtbot.addWidget(widget)
    assert widget.mode == OutputMode.FULL


@pytest.mark.parametrize("file_selected", [False, True])
@pytest.mark.parametrize("spaces", ["", "  "])
@pytest.mark.parametrize("name", [INPUT_FILE_NAME, INPUT_FILE_NAME.upper()])
def test_reject_input_file_name(
    window, monkeypatch, tmp_path, file_selected, spaces, name
):
    edit_name(window, "result.txt")
    if file_selected:
        source = tmp_path / INPUT_FILE_NAME
        source.touch()
        select_file(window, monkeypatch, source)

    previous_path = window.output_file_path
    edit_name(window, f"{spaces}{name}{spaces}")

    assert window.output_file_name == "result.txt"
    assert window.view_output_file_name.text() == "result.txt"
    assert window.output_file_path == previous_path
    assert window.view_output_path.text() == (
        "Ошибка в имени результирующего файла. Это имя не может быть равно имени файла отчёта"
    )
    assert "red" in window.view_output_path.styleSheet()


def test_rename_strips_whitespace(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)

    edit_name(window, "  result.txt  ")

    assert window.output_file_name == "result.txt"
    assert window.view_output_file_name.text() == "result.txt"
    assert window.output_file_path == tmp_path / "result.txt"


def test_show_error_and_clear(window):
    window.show_error("Тестовая ошибка")
    assert window.view_output_path.text() == "Тестовая ошибка"
    assert "red" in window.view_output_path.styleSheet()

    window.show_error(None)
    assert window.view_output_path.text() == ""
    assert "black" in window.view_output_path.styleSheet()


def test_select_file_clears_error(window, monkeypatch, tmp_path):
    window.on_clicked_start()
    assert "Не выбран" in window.view_output_path.text()
    assert "red" in window.view_output_path.styleSheet()

    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)

    assert window.view_output_path.text() == ""
    assert "black" in window.view_output_path.styleSheet()


def test_start_success_after_error(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)

    edit_name(window, INPUT_FILE_NAME)
    assert "red" in window.view_output_path.styleSheet()
    assert window.output_file_path == tmp_path / OUTPUT_FILE_NAME

    window.pushButtonStart.click()

    assert window.output_file_path.is_file()
    assert window.view_output_path.text() == (
        f"✓ Результирующий файл успешно сформирован\n{window.output_file_path}\n"
        "Обработано сотрудников: 0\n"
        "Сотрудников с изменениями: 0"
    )
    assert "color: #16803c" in window.view_output_path.styleSheet()
    assert "font-weight: bold" in window.view_output_path.styleSheet()


@pytest.mark.parametrize(
    "name",
    [
        "",
        ".",
        "..",
        r"..\result.txt",
        "../result.txt",
        r"C:\result.txt",
        "C:/result.txt",
        "result:backup.txt",
        "result*.txt",
        "result?.txt",
        'result".txt',
        "result<.txt",
        "result>.txt",
        "result|.txt",
        "result\x00.txt",
        "result\x1f.txt",
        "result.txt.",
        "result.txt ",
        "   ",
        "CON",
        "PRN.txt",
        "aux.txt",
        "NUL.txt",
        "COM1.txt",
        "LPT9.txt",
    ],
)
def test_is_invalid_file_name(name):
    assert MainWindow.is_invalid_file_name(name) is True


@pytest.mark.parametrize(
    "name",
    [
        "result.txt",
        "result",
        "result.2026.txt",
        "Отчёт за год.txt",
        ".report.txt",
        "COM10.txt",
    ],
)
def test_is_valid_file_name(name):
    assert MainWindow.is_invalid_file_name(name) is False


@pytest.mark.parametrize("file_selected", [False, True])
@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        ".",
        "..",
        r"..\result.txt",
        "../result.txt",
        "result?.txt",
        "NUL.txt",
        "result.txt.",
    ],
)
def test_reject_invalid_output_file_name(
    window, monkeypatch, tmp_path, file_selected, name
):
    edit_name(window, "previous.txt")
    if file_selected:
        source = tmp_path / INPUT_FILE_NAME
        source.touch()
        select_file(window, monkeypatch, source)

    previous_path = window.output_file_path
    edit_name(window, name)

    assert window.output_file_name == "previous.txt"
    assert window.view_output_file_name.text() == "previous.txt"
    assert window.output_file_path == previous_path
    assert window.view_output_path.text() == (
        "Недопустимое имя файла результирующего отчёта"
    )
    assert "red" in window.view_output_path.styleSheet()


@pytest.mark.parametrize("file_selected", [False, True])
def test_valid_output_file_name_clears_error(
    window, monkeypatch, tmp_path, file_selected
):
    if file_selected:
        source = tmp_path / INPUT_FILE_NAME
        source.touch()
        select_file(window, monkeypatch, source)

    edit_name(window, "result?.txt")
    assert "red" in window.view_output_path.styleSheet()

    edit_name(window, "result.2026.txt")

    assert window.output_file_name == "result.2026.txt"
    assert window.view_output_file_name.text() == "result.2026.txt"
    assert window.output_file_path == (
        tmp_path / "result.2026.txt" if file_selected else None
    )
    assert window.view_output_path.text() == ""
    assert "black" in window.view_output_path.styleSheet()


def test_start_with_renamed_output(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    edit_name(window, "result.2026.txt")

    window.pushButtonStart.click()

    output = tmp_path / "result.2026.txt"
    assert window.output_file_path == output
    assert output.is_file()
    assert not (tmp_path / OUTPUT_FILE_NAME).exists()
    assert window.view_output_path.text() == (
        f"✓ Результирующий файл успешно сформирован\n{output}\n"
        "Обработано сотрудников: 0\n"
        "Сотрудников с изменениями: 0"
    )
    assert "color: #16803c" in window.view_output_path.styleSheet()
    assert "font-weight: bold" in window.view_output_path.styleSheet()


@pytest.mark.parametrize("encoding", ["cp866", "cp1251", "utf-8"])
@pytest.mark.parametrize("full_mode", [False, True])
def test_select_and_start(window, monkeypatch, tmp_path, full_mode, encoding):
    window.checkBoxFull.setChecked(full_mode)
    window.comboBoxEncoding.setCurrentIndex(window.comboBoxEncoding.findData(encoding))
    source = tmp_path / INPUT_FILE_NAME
    first = "│Отдел 1│001│Иванов И.И.│\n"
    second = "│Отдел 2│002│Петров П.П.│\n"
    match = "│Январь│100│100│\n"
    difference = "│Январь│100│200│\n"

    def section(person, row):
        return (
            HEADER_START_SEPARATOR + "\n"
            + EMPLOYEE_INFO_HEADER + "\n"
            + person + HEADER_END_SEPARATOR + "\n"
            + row + BODY_END_SEPARATOR + "\n"
        )

    original = section(first, match) + section(second, difference)
    source.write_text(original, encoding="cp866")
    calls = []
    beeps = []

    def choose_file(*args, **kwargs):
        calls.append(True)
        return str(source), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose_file)
    monkeypatch.setattr(QApplication, "beep", lambda: beeps.append(True))
    window.pushButtonSelectAndStart.click()

    assert calls == [True]
    assert window.input_file_path == source
    assert window.output_file_path == tmp_path / OUTPUT_FILE_NAME
    if full_mode:
        expected = section(second, difference)
    else:
        separator = HEADER_START_SEPARATOR.translate(str.maketrans("┌┐┬", "├┤┼"))
        expected = (
            "\n".join((HEADER_START_SEPARATOR, EMPLOYEE_INFO_HEADER, separator))
            + "\n" + second
        )
    expected += "\n***** Конец отчёта *****"
    if encoding == "cp1251":
        expected = expected.translate(str.maketrans("─│┌┐└┘├┤┬┴┼", "-|+++++++++"))
    assert window.output_file_path.read_text(encoding=encoding) == expected
    assert source.read_text(encoding="cp866") == original
    assert window.pushButtonView.isEnabled()
    assert window.view_output_path.text() == (
        f"✓ Результирующий файл успешно сформирован\n{window.output_file_path}\n"
        "Обработано сотрудников: 2\n"
        "Сотрудников с изменениями: 1"
    )
    assert beeps == [True]


@pytest.mark.parametrize("state", ["initial", "selected", "processed"])
def test_select_and_start_cancel(window, monkeypatch, tmp_path, state):
    beeps = []
    monkeypatch.setattr(QApplication, "beep", lambda: beeps.append(True))
    output = tmp_path / OUTPUT_FILE_NAME
    if state != "initial":
        source = tmp_path / INPUT_FILE_NAME
        source.touch()
        select_file(window, monkeypatch, source)
        if state == "processed":
            window.pushButtonStart.click()
            assert output.is_file()
            assert window.pushButtonView.isEnabled()
            # A second processing would overwrite this sentinel.
            output.write_text("Предыдущий результат", encoding="cp866")

    previous_paths = (window.input_file_path, window.output_file_path)
    previous_message = window.view_output_path.text()
    previous_style = window.view_output_path.styleSheet()
    previous_enabled = window.pushButtonView.isEnabled()
    previous_input_text = window.view_input_path.text()
    beeps.clear()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **kw: ("", ""))
    window.pushButtonSelectAndStart.click()

    assert (window.input_file_path, window.output_file_path) == previous_paths
    if state == "processed":
        assert output.read_text(encoding="cp866") == "Предыдущий результат"
    else:
        assert not output.exists()
    assert window.pushButtonView.isEnabled() == previous_enabled
    assert window.view_output_path.text() == previous_message
    assert window.view_output_path.styleSheet() == previous_style
    assert window.view_input_path.text() == previous_input_text
    assert beeps == []


@pytest.mark.parametrize("action", ["mode", "rename", "select", "failed_restart"])
def test_preview_disabled_after_result_invalidated(window, monkeypatch, tmp_path, action):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    window.pushButtonStart.click()
    assert window.pushButtonView.isEnabled()

    if action == "mode":
        window.checkBoxFull.setChecked(not window.checkBoxFull.isChecked())
    elif action == "rename":
        edit_name(window, "new.txt")
    elif action == "select":
        new_source = tmp_path / "another" / INPUT_FILE_NAME
        new_source.parent.mkdir()
        new_source.touch()
        select_file(window, monkeypatch, new_source)
    else:
        source.unlink()
        window.pushButtonStart.click()
        assert "Ошибка при работе с файлом:" in window.view_output_path.text()

    assert not window.pushButtonView.isEnabled()


def test_initial_encoding(window):
    combo = window.comboBoxEncoding
    assert [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())] == [
        ("Галактика", "cp866"),
        ("Windows", "cp1251"),
        ("UTF-8", "utf-8"),
    ]
    assert combo.currentIndex() == 0
    assert window.output_file_encoding == "cp866"


@pytest.mark.parametrize("encoding", ["cp866", "cp1251", "utf-8"])
def test_encoding_changed(window, encoding):
    combo = window.comboBoxEncoding
    # Force a real change even when checking the original default.
    combo.setCurrentIndex(1 if encoding == "cp866" else 0)
    combo.setCurrentIndex(combo.findData(encoding))
    assert window.output_file_encoding == encoding


def test_encoding_change_disables_preview(window, monkeypatch, tmp_path):
    # A new encoding must not be used to decode a result produced in the old one.
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    window.pushButtonStart.click()
    assert window.pushButtonView.isEnabled()

    window.comboBoxEncoding.setCurrentIndex(window.comboBoxEncoding.findData("utf-8"))
    assert not window.pushButtonView.isEnabled()


def test_retry_after_processing_error(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    select_file(window, monkeypatch, source)
    window.pushButtonStart.click()
    assert "Ошибка при работе с файлом:" in window.view_output_path.text()
    assert not window.pushButtonView.isEnabled()

    source.touch()
    select_file(window, monkeypatch, source)
    assert window.pushButtonStart.isEnabled()
    window.pushButtonStart.click()
    assert window.pushButtonView.isEnabled()
    assert window.output_file_path.is_file()


def test_print_button_in_preview(window, monkeypatch, tmp_path):
    output = tmp_path / OUTPUT_FILE_NAME
    output.write_text("Отчёт", encoding="cp866")
    window.output_file_path = output
    print_calls = []
    monkeypatch.setattr(window, "print_report", lambda: print_calls.append(True))

    def inspect_dialog(dialog):
        buttons = [
            button for button in dialog.findChildren(QPushButton)
            if button.text() == "Печать"
        ]
        assert len(buttons) == 1
        buttons[0].click()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    window.show_report()
    assert print_calls == [True]


def test_preview_reopens_with_one_layout_and_print_button(window, monkeypatch, tmp_path):
    output = tmp_path / OUTPUT_FILE_NAME
    window.output_file_path = output
    texts = []
    layouts = []

    def inspect_dialog(dialog):
        texts.append(window.viewer.toPlainText())
        layouts.append(dialog.layout())
        assert dialog.layout().indexOf(window.viewer) >= 0
        buttons = [b for b in dialog.findChildren(QPushButton) if b.text() == "Печать"]
        assert len(buttons) == 1
        assert dialog.layout().indexOf(buttons[0]) >= 0
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    for text in ("Первый отчёт", "Второй отчёт"):
        output.write_text(text, encoding="cp866")
        window.show_report()
    assert texts == ["Первый отчёт", "Второй отчёт"]
    assert layouts[0] is layouts[1]


def test_preview_invalid_encoding(window, monkeypatch, tmp_path):
    output = tmp_path / OUTPUT_FILE_NAME
    output.write_bytes(b"\xff")
    window.output_file_path = output
    window.comboBoxEncoding.setCurrentIndex(window.comboBoxEncoding.findData("utf-8"))
    captured = []
    monkeypatch.setattr(
        QDialog, "exec", lambda dialog: captured.append(window.viewer.toPlainText()) or 0
    )
    window.show_report()
    assert captured == ["***** Ошибка чтения или перекодировки сформированного файла *****"]


@pytest.fixture
def pdf_printers(monkeypatch, tmp_path):
    # Substitute a real PDF-only QPrinter so no test sends a job to a printer.
    printers = []

    class PdfPrinter(QPrinter):
        def __init__(self, mode):
            super().__init__(mode)
            self.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            self.setOutputFileName(str(tmp_path / "default.pdf"))
            printers.append(self)

    monkeypatch.setattr(main_window, "QPrinter", PdfPrinter)
    return printers


def test_print_report_cancel(window, monkeypatch, pdf_printers):
    calls = []

    class CancelDialog:
        def __init__(self, printer, parent):
            assert parent is window.dialog
            assert printer.pageLayout().orientation() == QPageLayout.Orientation.Landscape

        def exec(self):
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(main_window, "QPrintDialog", CancelDialog)
    monkeypatch.setattr(window, "set_document_and_print", lambda p: calls.append(p))
    window.print_report()
    assert len(pdf_printers) == 1
    assert calls == []


def test_print_report_uses_selected_printer_and_layout(
    window, monkeypatch, tmp_path, pdf_printers
):
    selected_printers = []
    printed = []
    selected_file = tmp_path / "selected.pdf"

    class AcceptDialog:
        def __init__(self, printer, parent):
            self.printer = printer
            selected_printers.append(printer)
            assert parent is window.dialog

        def exec(self):
            self.printer.setOutputFileName(str(selected_file))
            self.printer.setPageOrientation(QPageLayout.Orientation.Portrait)
            return QDialog.DialogCode.Accepted

    monkeypatch.setattr(main_window, "QPrintDialog", AcceptDialog)
    monkeypatch.setattr(window, "set_document_and_print", lambda p: printed.append(p))
    window.print_report()

    assert len(printed) == 1
    actual = printed[0]
    assert actual.pageLayout().orientation() == QPageLayout.Orientation.Landscape
    margins = actual.pageLayout().margins(QPageLayout.Unit.Millimeter)
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (
        pytest.approx((15, 15, 10, 10))
    )
    # Settings selected in the dialog must survive until the print call.
    assert actual is selected_printers[0]
    assert actual.outputFileName() == str(selected_file)
    assert len(pdf_printers) == 1


def test_set_document_and_print(window, monkeypatch, tmp_path):
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    result = tmp_path / "report.pdf"
    printer.setOutputFileName(str(result))
    printer.setPageOrientation(QPageLayout.Orientation.Landscape)
    assert printer.setPageMargins(
        QMarginsF(15, 15, 10, 10), QPageLayout.Unit.Millimeter
    )
    sample = "┌────┐\n│Иван│\n└────┘"
    window.viewer.setPlainText(sample)

    original_print = QTextDocument.print
    calls = []

    def inspect_document(document, device):
        assert device is printer
        assert document.toPlainText() == sample
        assert document.defaultFont() == window.viewer.font()
        assert document.documentMargin() == 0
        assert document.documentLayout().paintDevice() is printer
        assert document.pageSize() == QSizeF(
            printer.pageLayout().paintRectPixels(printer.resolution()).size()
        )
        calls.append(True)
        original_print(document, device)

    monkeypatch.setattr(QTextDocument, "print", inspect_document)
    window.set_document_and_print(printer)
    assert calls == [True]
    assert result.read_bytes().startswith(b"%PDF")



def test_set_document_and_print_without_layout(window, monkeypatch, tmp_path):
    """Имитируем отсутствие компоновки документа. На принтер ничего не уходит."""
    from unittest.mock import Mock

    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "report.pdf"))
    window.viewer.setPlainText("Отчёт без компоновки")

    document = Mock(spec=QTextDocument)
    document.documentLayout.return_value = None
    monkeypatch.setattr(main_window, "QTextDocument", lambda: document)

    window.set_document_and_print(printer)

    document.documentLayout.assert_called_once_with()
    document.setPlainText.assert_called_once_with(window.viewer.toPlainText())
    document.setDocumentMargin.assert_called_once_with(0)
    expected_size = printer.pageLayout().paintRectPixels(printer.resolution()).size()
    document.setPageSize.assert_called_once_with(QSizeF(expected_size))
    document.print.assert_called_once_with(printer)
