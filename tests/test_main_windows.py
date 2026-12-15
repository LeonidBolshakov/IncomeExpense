import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QPlainTextEdit

from createreport import OutputMode
from main_windows import INPUT_FILE_NAME, OUTPUT_FILE_NAME, MainWindow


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
    window.pushButtonStart.click()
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


def test_start_missing_source(window, monkeypatch, tmp_path):
    beeps = []
    monkeypatch.setattr(QApplication, "beep", lambda: beeps.append(True))
    select_file(window, monkeypatch, tmp_path / INPUT_FILE_NAME)
    window.pushButtonStart.click()
    assert "Ошибка при работе с файлом:" in window.view_output_path.text()
    assert "red" in window.view_output_path.styleSheet()
    assert beeps == []


def test_preview_cp866(window, monkeypatch, tmp_path):
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    assert not window.pushButtonView.isEnabled()
    window.pushButtonStart.click()
    assert window.pushButtonView.isEnabled()

    output = tmp_path / OUTPUT_FILE_NAME
    sample = "┌────┐\n│Иван│\n└────┘"
    output.write_text(sample, encoding="cp866")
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
        assert captured == ["***** Ошибка чтения сформированного файла *****"]
    else:
        window.pushButtonView.click()
        assert captured == []
        # Check the defensive branch directly: the disabled button cannot invoke it.
        window.show_report()
        assert captured == [""]


def test_exception_hook(capsys):
    from main_windows import exception_hook

    try:
        raise ValueError("test error")
    except ValueError as exc:
        exception_hook(type(exc), exc, exc.__traceback__)
    assert "ValueError: test error" in capsys.readouterr().err


def test_entry_point(qapp, monkeypatch):
    import runpy
    import sys
    from PyQt6.QtWidgets import QApplication, QMainWindow
    import main_windows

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
                runpy.run_path(main_windows.__file__, run_name="__main__")
        assert exc.value.code == 0
        assert len(shown) == 1
        assert shown[0].isVisible()
    finally:
        for widget in shown:
            widget.close()


def test_initial_full_mode(qtbot, monkeypatch):
    from main_windows import uic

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
    assert window.output_file_path == tmp_path / "result.txt"


def test_show_error_and_clear(window):
    window.show_error("Тестовая ошибка")
    assert window.view_output_path.text() == "Тестовая ошибка"
    assert "red" in window.view_output_path.styleSheet()

    window.show_error(None)
    assert window.view_output_path.text() == ""
    assert "black" in window.view_output_path.styleSheet()


def test_select_file_clears_error(window, monkeypatch, tmp_path):
    window.pushButtonStart.click()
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
