from io import StringIO

import pytest

from createreport import (
    COLUMN_SEPARATOR,
    ENCODING,
    START_HEAD_SEPARATOR,
    START_PERSONAL_INFORMATION,
    STOP_BODY_SEPARATOR,
    STOP_HEAD_SEPARATOR,
    CreateReport,
    ModeResult,
)


PERSON_1 = "│Отдел 1│001│Иванов И.И.│\n"
PERSON_2 = "│Отдел 2│002│Петров П.П.│\n"
PERSON_3 = "│Отдел 3│003│Сидоров С.С.│\n"
MATCH = "│Январь│100│100│\n"
ERROR = "│Февраль│200│210│\n"
ERROR_2 = "│Март│300│310│\n"


def header(person):
    return (
        START_HEAD_SEPARATOR + "\n"
        + START_PERSONAL_INFORMATION + "\n"
        + person
        + STOP_HEAD_SEPARATOR + "\n"
    )


def block(person, *rows):
    return header(person) + "".join(rows) + STOP_BODY_SEPARATOR + "\n"


@pytest.fixture
def paths(tmp_path):
    return tmp_path / "conudn.out", tmp_path / "conudn.txt"


@pytest.fixture
def report(paths):
    return CreateReport(ModeResult.Full, *paths)


def employee_header():
    separator = START_HEAD_SEPARATOR.translate(str.maketrans("┌┐┬", "├┤┼"))
    return "\n".join((START_HEAD_SEPARATOR, START_PERSONAL_INFORMATION, separator)) + "\n"


@pytest.mark.parametrize(
    "rows, expected_ok, errors",
    [
        ([MATCH], True, []),
        ([ERROR], False, [ERROR]),
        ([MATCH, ERROR, ERROR_2], False, [ERROR, ERROR_2]),
        ([], True, []),
        (["│Январь│ 100 │100│\n"], True, []),
    ],
)
def test_check_body(report, rows, expected_ok, errors):
    report.body = rows
    assert report.check_body(COLUMN_SEPARATOR) is expected_ok
    assert report.errors_body == errors


def test_check_body_clears_previous_errors(report):
    report.body = [ERROR]
    report.check_body(COLUMN_SEPARATOR)
    report.body = [MATCH]
    assert report.check_body(COLUMN_SEPARATOR) is True
    assert report.errors_body == []


def test_read_report_and_eof(report):
    report.input_file = StringIO("Служебная строка\n" + block(PERSON_1, MATCH, ERROR))
    assert report.read_report() is True
    assert report.head == header(PERSON_1).splitlines(keepends=True)
    assert report.body == [MATCH, ERROR]
    assert report.tail == [STOP_BODY_SEPARATOR + "\n"]
    assert report.read_report() is False


def test_get_person_info(report):
    report.head = header(PERSON_1).splitlines(keepends=True)
    assert report.get_person_info(START_PERSONAL_INFORMATION) == [PERSON_1]


@pytest.mark.parametrize("mode", list(ModeResult))
def test_run_filters_multiple_employees(paths, mode):
    source, output = paths
    original = (
        "Вступление\n"
        + block(PERSON_1, MATCH, ERROR, ERROR_2)
        + block(PERSON_2, MATCH)
        + block(PERSON_3, ERROR)
    )
    source.write_text(original, encoding=ENCODING)
    assert CreateReport(mode, source, output).run() is None
    expected = (
        block(PERSON_1, ERROR, ERROR_2) + block(PERSON_3, ERROR)
        if mode == ModeResult.Full
        else employee_header() + PERSON_1 + PERSON_3
    )
    assert output.read_text(encoding="cp866") == expected
    assert source.read_text(encoding=ENCODING) == original


@pytest.mark.parametrize("mode", list(ModeResult))
def test_run_without_discrepancies(paths, mode):
    source, output = paths
    source.write_text(block(PERSON_1, MATCH), encoding=ENCODING)
    assert CreateReport(mode, source, output).run() is None
    assert output.read_text(encoding=ENCODING) == (
        "" if mode == ModeResult.Full else employee_header()
    )


@pytest.mark.parametrize("mode", list(ModeResult))
def test_empty_input(paths, mode):
    source, output = paths
    source.touch()
    assert CreateReport(mode, source, output).run() is None
    assert output.read_text(encoding=ENCODING) == (
        "" if mode == ModeResult.Full else employee_header()
    )


def test_missing_input(paths):
    source, output = paths
    result = CreateReport(ModeResult.Full, source, output).run()
    assert result is not None
    assert result.startswith("Ошибка работы с файлом:")
    assert not output.exists()


def test_missing_output_directory(paths):
    source, output = paths
    source.touch()
    result = CreateReport(ModeResult.Full, source, output.parent / "missing" / output.name).run()
    assert result is not None
    assert result.startswith("Ошибка работы с файлом:")


def test_overwrites_existing_output(paths):
    source, output = paths
    source.write_text(block(PERSON_1, ERROR), encoding=ENCODING)
    output.write_text("старый отчёт", encoding=ENCODING)
    assert CreateReport(ModeResult.Full, source, output).run() is None
    assert output.read_text(encoding=ENCODING) == block(PERSON_1, ERROR)


def test_read_party_without_open_file(report):
    assert report.read_party(STOP_HEAD_SEPARATOR) == [""]


def test_skip_party_without_open_file(report):
    assert report.skip_party(START_HEAD_SEPARATOR) == [""]


def test_check_body_malformed_row(report):
    report.body = ["Некорректная строка\n"]
    assert report.check_body(COLUMN_SEPARATOR) is False
    assert report.errors_body == []


def test_write_without_open_output(report):
    report.head = ["Заголовок\n"]
    assert report.output_file is None
    assert report.write_report() is None


def test_person_info_missing(report):
    report.head = ["Заголовок\n"]
    assert report.get_person_info(START_PERSONAL_INFORMATION) == [""]


def test_encoding_error(paths, monkeypatch):
    # CP866 decodes all byte values; force an incompatible output character.
    source, output = paths
    source.write_text(block(PERSON_1, ERROR), encoding=ENCODING)
    report = CreateReport(ModeResult.Full, source, output)
    original_write = report.write_report

    def write_invalid_character():
        report.errors_body.append("🙂")
        original_write()

    monkeypatch.setattr(report, "write_report", write_invalid_character)
    result = report.run()
    assert result is not None
    assert result.startswith("Ошибка кодировки:")
