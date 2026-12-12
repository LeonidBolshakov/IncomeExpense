
import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QDialog, QFileDialog, QPlainTextEdit

from createreport import ModeResult
from main_windows import INPUT_FILE_NAME, OUTPUT_FILE_NAME, MainWindow


@pytest.fixture
def window(qtbot):
    widget = MainWindow()
    qtbot.addWidget(widget)
    return widget


def select_file(window, monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **kw: (str(path), ""))
    window.pushButtonSelectFolder.click()


def test_initial_fields(window):
    assert window.view_input_file_name.text() == INPUT_FILE_NAME
    assert window.view_output_file_name.text() == OUTPUT_FILE_NAME
    assert window.input_file_path is None
    assert window.output_file_path is None
    assert window.mode == (
        ModeResult.Full if window.checkBoxFull.isChecked() else ModeResult.EmployeeOnly
    )


def test_toggle_mode(window):
    window.checkBoxFull.setChecked(True)
    assert window.mode == ModeResult.Full
    window.checkBoxFull.setChecked(False)
    assert window.mode == ModeResult.EmployeeOnly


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
    source = tmp_path / INPUT_FILE_NAME
    source.touch()
    select_file(window, monkeypatch, source)
    window.pushButtonStart.click()
    assert window.output_file_path.is_file()
    assert window.view_output_path.text() == str(window.output_file_path)
    assert "black" in window.view_output_path.styleSheet()


def test_start_missing_source(window, monkeypatch, tmp_path):
    select_file(window, monkeypatch, tmp_path / INPUT_FILE_NAME)
    window.pushButtonStart.click()
    assert "Ошибка работы с файлом:" in window.view_output_path.text()
    assert "red" in window.view_output_path.styleSheet()


def test_preview_cp866(window, monkeypatch, tmp_path):
    output = tmp_path / OUTPUT_FILE_NAME
    sample = "┌────┐\n│Иван│\n└────┘"
    output.write_text(sample, encoding="cp866")
    window.output_file_path = output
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
        window.output_file_path = tmp_path / "missing.txt"
    captured = []

    def inspect_dialog(dialog):
        viewer = dialog.findChild(QPlainTextEdit)
        assert viewer is not None
        captured.append(viewer.toPlainText())
        return 0

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    window.pushButtonView.click()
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
    assert widget.mode == ModeResult.Full
