from enum import Enum, auto
from typing import TextIO
from pathlib import Path
from collections.abc import Iterator

ENCODING = "cp866"
MAX_SECTION_ROWS = 50

COLUMN_SEPARATOR = "│"
HEADER_START_SEPARATOR = (
    "┌─────────┬──────────┬──────────────────────────────────────────────────────────────────────────────────────────"
    "────────────────────────┐"
)
BODY_END_SEPARATOR = (
    "└─────┴─────────────┴─────────────┴───────────────┴────────────┴──────────────────┴────────────┴──────────────┴─"
    "───────────┴────────────┘"
)
HEADER_END_SEPARATOR = (
    "├─────┼─────────────┼─────────────┼───────────────┼────────────┼──────────────────┼────────────┼──────────────┼─"
    "───────────┼────────────┤"
)
EMPLOYEE_INFO_HEADER = (
    "│Подразд. │Таб.номер │    Фамилия И.О.                                                "
    "                                                  │"
)


class ReportError(Exception):
    def __init__(self, report_creator: CreateReport, message: str) -> None:
        error_location = (
            f"Обнаружена ошибка в разделе отчёта, содержащем строку {report_creator.line_number}.\n"
            if report_creator.line_number > 0
            else ""
        )
        super().__init__(
            f"{error_location}{message}\nОбработка отчёта прекращена.",
        )


class OutputMode(Enum):
    FULL = auto()
    EMPLOYEE_ONLY = auto()


class CreateReport:

    def __init__(
        self, mode: OutputMode, input_file_path: Path, output_file_path: Path
    ) -> None:

        self.mode: OutputMode = mode
        self.input_file_path: Path = input_file_path
        self.output_file_path: Path = output_file_path

        self.output_file: TextIO | None = None
        self.input_lines: Iterator[tuple[int, str]] | None = None

        self.line_number: int = 0
        self.total_employees: int = -1
        self.total_employees_with_changes: int = 0

        self.header: list[str] = []
        self.body: list[str] = []
        self.tail: list[str] = []
        self.correction_rows: list[str] = []

    def run(self) -> None:

        self.line_number = 0
        self.total_employees = -1
        self.total_employees_with_changes = 0

        try:
            if self.input_file_path.resolve() == self.output_file_path.resolve():
                raise ReportError(
                    self,
                    "Имена исходного и результирующего файлов должны различаться.",
                )

            with (
                open(self.input_file_path, encoding=ENCODING) as input_file,
                open(self.output_file_path, "wt", encoding=ENCODING) as output_file,
            ):

                self.input_lines = enumerate(input_file, start=1)
                self.output_file = output_file
                if self.mode == OutputMode.EMPLOYEE_ONLY:
                    self.write_employee_only_head()

                while self.read_report():
                    if self.has_differences(COLUMN_SEPARATOR):
                        self.write_employee_section()

                return None
        except OSError as e:
            raise ReportError(self, f"Ошибка при работе с файлом:\n{e}")

        except UnicodeError as e:
            raise ReportError(self, f"Ошибка кодировки файла:\n{e}")

    def write_employee_only_head(self) -> None:

        if self.output_file is None:
            raise ReportError(
                self,
                "Внутренняя ошибка программы (write_employee_only_head): результирующий файл не открыт.",
            )

        self.output_file.write(HEADER_START_SEPARATOR + "\n")
        self.output_file.write(EMPLOYEE_INFO_HEADER + "\n")
        separator = (
            HEADER_START_SEPARATOR.replace("┌", "├").replace("┐", "┤").replace("┬", "┼")
        )
        self.output_file.write(separator + "\n")

    def read_report(self) -> bool:
        self.header = self.read_header()
        self.body, self.tail = self.read_body_and_tail()

        return self.header != [""] or self.body != [""] or self.tail != [""]

    def read_header(self) -> list[str]:

        self.total_employees += 1
        header = self.skip_to_separator(HEADER_START_SEPARATOR)
        header += self.read_until_separator(HEADER_END_SEPARATOR)

        return header

    def read_body_and_tail(self) -> tuple[list[str], list[str]]:

        body = self.read_until_separator(BODY_END_SEPARATOR)

        if len(body) == 0:
            return [""], [""]

        tail = [body.pop()]
        return body, tail

    def skip_to_separator(self, end_separator: str) -> list[str]:

        line = ""
        if self.input_lines is None:
            raise ReportError(
                self,
                "Внутренняя ошибка программы (skip_to_separator): не создан итератор входного файла.",
            )

        line_count = 0
        for self.line_number, line in self.input_lines:
            line_count += 1
            if line_count > MAX_SECTION_ROWS:
                raise ReportError(
                    self,
                    f"В пределах допустимых {MAX_SECTION_ROWS} строк не найден разделитель:\n"
                    f"{end_separator}\n",
                )
            if end_separator in line:
                break
        else:
            if line_count != 0:
                raise ReportError(
                    self, f"Не найден обязательный разделитель:\n" f"{end_separator}"
                )

        return [line]

    def read_until_separator(self, end_separator: str) -> list[str]:

        lines: list[str] = []
        if self.input_lines is None:
            return [""]

        line_count = 0
        for self.line_number, line in self.input_lines:
            line_count += 1
            if line_count > MAX_SECTION_ROWS:
                raise ReportError(
                    self,
                    f"В пределах допустимых {MAX_SECTION_ROWS} строк не найден разделитель:\n"
                    f"{end_separator}\n",
                )

            lines.append(line)
            if end_separator in line:
                break
        else:
            if line_count != 0:
                raise ReportError(
                    self, f"Не найден обязательный разделитель:" f"\n{end_separator}"
                )

        return lines

    def has_differences(self, column_separator: str) -> bool:

        self.correction_rows = []

        for line in self.body:
            cells = [cell.strip() for cell in line.split(column_separator)]
            if len(cells) < 3:
                raise ReportError(
                    self,
                    "Нарушена структура исходного отчёта.   \n"
                    "Некорректная строка данных о доходе за месяц.",
                )

            last_two_cells = cells[-3:-1]
            if last_two_cells[0] != last_two_cells[1]:
                self.correction_rows.append(line)

        if len(self.correction_rows) == 0:
            return False

        return True

    def write_employee_section(self) -> None:

        if self.output_file is None:
            raise ReportError(
                self,
                "Внутренняя ошибка программы (write_employee_section): результирующий файл не открыт.",
            )

        output_lines = (
            self.header + self.correction_rows + self.tail
            if self.mode == OutputMode.FULL
            else self.get_employee_info(EMPLOYEE_INFO_HEADER)
        )

        self.total_employees_with_changes += 1
        for line in output_lines:
            self.output_file.write(line)

    def get_employee_info(self, head_separator: str) -> list[str]:

        header_iter = iter(self.header)
        for line in header_iter:
            if head_separator in line:
                break
        else:
            raise ReportError(
                self,
                f"Не найден заголовок персональных данных сотрудника\n"
                f"{head_separator}",
            )

        try:
            line = next(header_iter)
        except StopIteration:
            raise ReportError(
                self,
                f"После заголовка\n"
                f"{head_separator}\n"
                f"отсутствует строка с данными сотрудника",
            )

        return [line]
