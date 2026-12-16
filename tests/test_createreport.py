from io import StringIO
import os

import pytest

from createreport import (
    COLUMN_SEPARATOR,
    ENCODING,
    MAX_SECTION_ROWS,
    HEADER_START_SEPARATOR,
    EMPLOYEE_INFO_HEADER,
    BODY_END_SEPARATOR,
    HEADER_END_SEPARATOR,
    CreateReport,
    OutputMode,
    ReportError,
)

PERSON_1 = "│Отдел 1│001│Иванов И.И.│\n"
PERSON_2 = "│Отдел 2│002│Петров П.П.│\n"
PERSON_3 = "│Отдел 3│003│Сидоров С.С.│\n"
MATCH = "│Январь│100│100│\n"
ERROR = "│Февраль│200│210│\n"
ERROR_2 = "│Март│300│310│\n"
EXPECTED_END_OF_FILE = "\n***** Конец отчёта *****"


def header(person):
    return (
        HEADER_START_SEPARATOR
        + "\n"
        + EMPLOYEE_INFO_HEADER
        + "\n"
        + person
        + HEADER_END_SEPARATOR
        + "\n"
    )


def block(person, *rows):
    return header(person) + "".join(rows) + BODY_END_SEPARATOR + "\n"


@pytest.fixture
def paths(tmp_path):
    return tmp_path / "conudn.out", tmp_path / "conudn.txt"


@pytest.fixture
def report(paths):
    return CreateReport(OutputMode.FULL, *paths, ENCODING)


def employee_header():
    separator = HEADER_START_SEPARATOR.translate(str.maketrans("┌┐┬", "├┤┼"))
    return "\n".join((HEADER_START_SEPARATOR, EMPLOYEE_INFO_HEADER, separator)) + "\n"


@pytest.mark.parametrize(
    "rows, expected_differences, errors",
    [
        ([MATCH], False, []),
        ([ERROR], True, [ERROR]),
        ([MATCH, ERROR, ERROR_2], True, [ERROR, ERROR_2]),
        ([], False, []),
        (["│Январь│ 100 │100│\n"], False, []),
        (["  │Январь│100│100│  \n"], False, []),
        (["│100│100│\n"], False, []),
        (["│100│200│\n"], True, ["│100│200│\n"]),
        (["│Январь││100│\n"], True, ["│Январь││100│\n"]),
        (["│Январь│││\n"], False, []),
    ],
)
def test_has_differences(report, rows, expected_differences, errors):
    report.body = rows
    assert report.has_differences(COLUMN_SEPARATOR) is expected_differences
    assert report.correction_rows == errors


def test_has_differences_clears_previous_errors(report):
    report.body = [ERROR]
    report.has_differences(COLUMN_SEPARATOR)
    report.body = [MATCH]
    assert report.has_differences(COLUMN_SEPARATOR) is False
    assert report.correction_rows == []


def test_read_report_and_eof(report):
    input_file = StringIO("Служебная строка\n" + block(PERSON_1, MATCH, ERROR))
    report.input_lines = enumerate(input_file, start=1)
    assert report.read_report() is True
    assert report.header == header(PERSON_1).splitlines(keepends=True)
    assert report.body == [MATCH, ERROR]
    assert report.tail == [BODY_END_SEPARATOR + "\n"]
    assert report.line_number == 8
    assert report.read_report() is False
    assert report.line_number == 8


def test_get_employee_info(report):
    report.header = header(PERSON_1).splitlines(keepends=True)
    assert report.get_employee_info(EMPLOYEE_INFO_HEADER) == [PERSON_1]


@pytest.mark.parametrize("output_encoding", ["cp866", "cp1251", "utf-8"])
@pytest.mark.parametrize("mode", list(OutputMode))
def test_run_filters_multiple_employees(paths, mode, output_encoding):
    source, output = paths
    original = (
        "Вступление\n"
        + block(PERSON_1, MATCH, ERROR, ERROR_2)
        + block(PERSON_2, MATCH)
        + block(PERSON_3, ERROR)
    )
    source.write_text(original, encoding=ENCODING)
    report = CreateReport(mode, source, output, output_encoding)
    assert report.run() is None
    assert report.total_employees == 3
    assert report.total_employees_with_changes == 2
    expected = (
        block(PERSON_1, ERROR, ERROR_2) + block(PERSON_3, ERROR)
        if mode == OutputMode.FULL
        else employee_header() + PERSON_1 + PERSON_3
    )
    expected += EXPECTED_END_OF_FILE
    if output_encoding == "cp1251":
        expected = expected.translate(str.maketrans("─│┌┐└┘├┤┬┴┼", "-|+++++++++"))
    assert output.read_text(encoding=output_encoding) == expected
    # Compare bytes after platform newline normalization, not merely decoded text.
    assert output.read_bytes() == expected.replace("\n", os.linesep).encode(
        output_encoding
    )
    assert source.read_text(encoding=ENCODING) == original


@pytest.mark.parametrize("mode", list(OutputMode))
def test_run_without_discrepancies(paths, mode):
    source, output = paths
    source.write_text(block(PERSON_1, MATCH), encoding=ENCODING)
    report = CreateReport(mode, source, output, ENCODING)
    assert report.run() is None
    assert report.total_employees == 1
    assert report.total_employees_with_changes == 0
    assert output.read_text(encoding=ENCODING) == (
        ("" if mode == OutputMode.FULL else employee_header()) + EXPECTED_END_OF_FILE
    )


@pytest.mark.parametrize("mode", list(OutputMode))
def test_empty_input(paths, mode):
    source, output = paths
    source.touch()
    report = CreateReport(mode, source, output, ENCODING)
    assert report.run() is None
    assert report.total_employees == 0
    assert report.total_employees_with_changes == 0
    assert output.read_text(encoding=ENCODING) == (
        ("" if mode == OutputMode.FULL else employee_header()) + EXPECTED_END_OF_FILE
    )


def test_missing_input(paths):
    source, output = paths
    with pytest.raises(ReportError, match="Ошибка при работе с файлом:"):
        CreateReport(OutputMode.FULL, source, output, ENCODING).run()
    assert not output.exists()


def test_missing_output_directory(paths):
    source, output = paths
    source.touch()
    with pytest.raises(ReportError, match="Ошибка при работе с файлом:"):
        CreateReport(
            OutputMode.FULL, source, output.parent / "missing" / output.name, ENCODING
        ).run()


def test_overwrites_existing_output(paths):
    source, output = paths
    source.write_text(block(PERSON_1, ERROR), encoding=ENCODING)
    output.write_text("старый отчёт", encoding=ENCODING)
    assert CreateReport(OutputMode.FULL, source, output, ENCODING).run() is None
    assert output.read_text(encoding=ENCODING) == (
        block(PERSON_1, ERROR) + EXPECTED_END_OF_FILE
    )


@pytest.mark.parametrize("keep_all", [False, True])
def test_read_until_separator_without_open_file(report, keep_all):
    with pytest.raises(ReportError, match="не создан итератор входного файла"):
        report.read_until_separator(HEADER_END_SEPARATOR, keep_all=keep_all)


@pytest.mark.parametrize("row", ["Некорректная строка\n", "│100│\n", "││\n", "\n"])
def test_has_differences_malformed_row(report, row):
    report.body = [row]
    with pytest.raises(ReportError, match="Нарушена структура исходного отчёта"):
        report.has_differences(COLUMN_SEPARATOR)
    assert report.correction_rows == []


def test_write_without_open_output(report):
    report.header = ["Заголовок\n"]
    assert report.output_file is None
    with pytest.raises(ReportError, match="write_employee_section"):
        report.write_employee_section()


def test_person_info_missing(report):
    report.header = ["Заголовок\n"]
    with pytest.raises(
        ReportError, match="Не найден заголовок персональных данных сотрудника"
    ):
        report.get_employee_info(EMPLOYEE_INFO_HEADER)


def test_encoding_error(paths, monkeypatch):
    # CP866 decodes all byte values; force an incompatible output character.
    source, output = paths
    source.write_text(block(PERSON_1, ERROR), encoding=ENCODING)
    report = CreateReport(OutputMode.FULL, source, output, ENCODING)
    original_write = report.write_employee_section

    def write_invalid_character():
        report.correction_rows.append("🙂")
        original_write()

    monkeypatch.setattr(report, "write_employee_section", write_invalid_character)
    with pytest.raises(ReportError, match="Ошибка кодировки файла:"):
        report.run()
    assert EXPECTED_END_OF_FILE not in output.read_text(encoding=ENCODING)


@pytest.mark.parametrize("keep_all", [False, True])
def test_missing_separator(report, keep_all):
    input_file = StringIO("Строка без разделителя\n")
    report.input_lines = enumerate(input_file, start=1)
    with pytest.raises(ReportError, match="Не найден обязательный разделитель") as exc:
        report.read_until_separator(HEADER_END_SEPARATOR, keep_all=keep_all)
    assert report.line_number == 1
    assert "строку 1." in str(exc.value)
    assert "Обработка отчёта прекращена." in str(exc.value)


@pytest.mark.parametrize("keep_all", [False, True])
@pytest.mark.parametrize("line_number", [MAX_SECTION_ROWS, MAX_SECTION_ROWS + 1])
def test_separator_line_limit(report, keep_all, line_number):
    input_file = StringIO("Строка\n" * (line_number - 1) + HEADER_END_SEPARATOR + "\n")
    report.input_lines = enumerate(input_file, start=1)
    if line_number == MAX_SECTION_ROWS:
        result = report.read_until_separator(HEADER_END_SEPARATOR, keep_all=keep_all)
        assert result[-1] == HEADER_END_SEPARATOR + "\n"
        assert len(result) == (MAX_SECTION_ROWS if keep_all else 1)
    else:
        with pytest.raises(
            ReportError,
            match=f"В пределах допустимых {MAX_SECTION_ROWS} строк не найден разделитель",
        ) as exc:
            report.read_until_separator(HEADER_END_SEPARATOR, keep_all=keep_all)
        assert f"строку {line_number}." in str(exc.value)
    assert report.line_number == line_number


def test_person_info_missing_after_separator(report):
    report.header = [EMPLOYEE_INFO_HEADER + "\n"]
    with pytest.raises(ReportError, match="отсутствует строка с данными сотрудника"):
        report.get_employee_info(EMPLOYEE_INFO_HEADER)


def test_employee_header_without_open_output(report):
    with pytest.raises(ReportError, match="write_employee_only_head"):
        report.write_employee_only_head()


@pytest.mark.parametrize("mode", list(OutputMode))
def test_same_input_and_output(paths, mode):
    source, _ = paths
    original = block(PERSON_1, ERROR)
    source.write_text(original, encoding=ENCODING)

    with pytest.raises(
        ReportError, match="Имена исходного и результирующего файлов должны различаться"
    ):
        CreateReport(mode, source, source, ENCODING).run()

    assert source.read_text(encoding=ENCODING) == original


def test_line_number_across_sections(report):
    input_file = StringIO(
        "Служебная строка\n" + block(PERSON_1, MATCH) + block(PERSON_2, ERROR)
    )
    report.input_lines = enumerate(input_file, start=1)

    assert report.read_until_separator(HEADER_START_SEPARATOR, keep_all=False) == [
        HEADER_START_SEPARATOR + "\n"
    ]
    assert report.line_number == 2
    assert (
        report.read_until_separator(HEADER_END_SEPARATOR, keep_all=True)[-1]
        == HEADER_END_SEPARATOR + "\n"
    )
    assert report.line_number == 5
    assert report.read_body_and_tail() == ([MATCH], [BODY_END_SEPARATOR + "\n"])
    assert report.line_number == 7

    assert report.read_report() is True
    assert report.body == [ERROR]
    assert report.line_number == 13
    assert report.read_report() is False
    assert report.line_number == 13


def test_run_resets_line_number(paths):
    source, output = paths
    report = CreateReport(OutputMode.FULL, source, output, ENCODING)

    source.write_text(
        block(PERSON_1, MATCH) + block(PERSON_2, ERROR), encoding=ENCODING
    )
    report.run()
    assert report.line_number == 12
    assert report.total_employees == 2
    assert report.total_employees_with_changes == 1

    source.write_text(block(PERSON_3, ERROR), encoding=ENCODING)
    report.run()
    assert report.line_number == 6
    assert report.total_employees == 1
    assert report.total_employees_with_changes == 1

    source.write_text("", encoding=ENCODING)
    report.run()
    assert report.line_number == 0
    assert report.total_employees == 0
    assert report.total_employees_with_changes == 0


@pytest.mark.parametrize("keep_all", [False, True])
def test_read_until_separator_keeps_requested_lines(report, keep_all):
    before = ["Служебная строка\n", "Следующая строка\n"]
    separator = HEADER_END_SEPARATOR + "\n"
    after = "Строка после разделителя\n"
    report.input_lines = enumerate(
        StringIO("".join(before) + separator + after), start=1
    )

    expected = before + [separator] if keep_all else [separator]
    assert (
        report.read_until_separator(HEADER_END_SEPARATOR, keep_all=keep_all) == expected
    )
    assert report.line_number == 3
    assert next(report.input_lines) == (4, after)


@pytest.mark.parametrize("keep_all, expected", [(False, [""]), (True, [])])
def test_read_until_separator_exhausted_iterator(report, keep_all, expected):
    report.input_lines = enumerate(StringIO(), start=1)
    report.line_number = 12
    assert (
        report.read_until_separator(HEADER_END_SEPARATOR, keep_all=keep_all) == expected
    )
    assert report.line_number == 12


def test_has_differences_empty_last_cell(report):
    # The actual last two cells are '100' and '', not '100' and '100'.
    row = "│Январь│100│100││\n"
    report.body = [row]
    assert report.has_differences(COLUMN_SEPARATOR) is True
    assert report.correction_rows == [row]


@pytest.mark.parametrize("mode", list(OutputMode))
def test_incomplete_report_has_no_end_marker(paths, mode):
    source, output = paths
    # A complete first section is followed by a second section without its closing separator.
    source.write_text(
        block(PERSON_1, ERROR) + header(PERSON_2) + MATCH, encoding=ENCODING
    )
    report = CreateReport(mode, source, output, ENCODING)
    with pytest.raises(ReportError, match="Не найден обязательный разделитель"):
        report.run()
    partial = output.read_text(encoding=ENCODING)
    assert PERSON_1 in partial
    assert PERSON_2 not in partial
    assert EXPECTED_END_OF_FILE not in partial


@pytest.mark.parametrize(
    "encoding, expected",
    [
        ("cp866", "─│┌┐└┘├┤┬┴┼ Иванов"),
        ("cp1251", "-|+++++++++ Иванов"),
        ("utf-8", "─│┌┐└┘├┤┬┴┼ Иванов"),
    ],
)
def test_write_line_pseudographics(paths, encoding, expected):
    report = CreateReport(OutputMode.FULL, *paths, encoding)
    output = StringIO()
    report.output_file = output
    report.write_line("─│┌┐└┘├┤┬┴┼ Иванов")
    assert output.getvalue() == expected


def test_cp1251_unrepresentable_character(paths):
    # CP866 contains this double-line character, but the CP1251 translation
    # table only handles single-line borders. The error must be reported.
    source, output = paths
    source.write_text(block(PERSON_1, "│Февраль│200│210╔│\n"), encoding=ENCODING)
    report = CreateReport(OutputMode.FULL, source, output, "cp1251")
    with pytest.raises(ReportError, match="Ошибка кодировки файла:"):
        report.run()
    assert EXPECTED_END_OF_FILE not in output.read_text(encoding="cp1251")



def test_write_line_without_open_output(report, paths):
    """Без открытого потока write_line пропускает запись."""
    _, output = paths
    assert report.output_file is None
    assert report.write_line("Строка отчёта\n") is None
    assert report.output_file is None
    assert not output.exists()
