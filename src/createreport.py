from enum import Enum, auto
from typing import TextIO
from pathlib import Path

ENCODING = "cp866"

COLUMN_SEPARATOR = "│"
START_HEAD_SEPARATOR = (
    "┌─────────┬──────────┬──────────────────────────────────────────────────────────────────────────────────────────"
    "────────────────────────┐"
)
STOP_BODY_SEPARATOR = (
    "└─────┴─────────────┴─────────────┴───────────────┴────────────┴──────────────────┴────────────┴──────────────┴─"
    "───────────┴────────────┘"
)
STOP_HEAD_SEPARATOR = (
    "├─────┼─────────────┼─────────────┼───────────────┼────────────┼──────────────────┼────────────┼──────────────┼─"
    "───────────┼────────────┤"
)
START_PERSONAL_INFORMATION = (
    "│Подразд. │Таб.номер │    Фамилия И.О.                                                "
    "                                                  │"
)


class ModeResult(Enum):
    Full = auto()
    EmployeeOnly = auto()


class CreateReport:

    def __init__(
        self, mode: ModeResult, input_file_path: Path, output_file_path: Path
    ) -> None:

        self.mode: ModeResult = mode
        self.input_file_path: Path = input_file_path
        self.output_file_path: Path = output_file_path

        self.input_file: TextIO | None = None
        self.output_file: TextIO | None = None

        self.head: list[str] = []
        self.body: list[str] = []
        self.tail: list[str] = []
        self.errors_body: list[str] = []

    def run(self) -> str | None:

        try:
            with (
                open(self.input_file_path, encoding=ENCODING) as input_file,
                open(self.output_file_path, "wt", encoding=ENCODING) as output_file,
            ):

                self.input_file = input_file
                self.output_file = output_file
                if self.mode == ModeResult.EmployeeOnly:
                    self.output_file.write(START_HEAD_SEPARATOR + "\n")
                    self.output_file.write(START_PERSONAL_INFORMATION + "\n")
                    separator = (
                        START_HEAD_SEPARATOR.replace("┌", "├")
                        .replace("┐", "┤")
                        .replace("┬", "┼")
                    )
                    self.output_file.write(separator + "\n")
                while self.read_report():
                    if not self.check_body(COLUMN_SEPARATOR):
                        self.write_report()

                return None
        except OSError as e:
            return f"Ошибка работы с файлом:\n{e}"

        except UnicodeError as e:
            return f"Ошибка кодировки:\n{e}"

    def read_report(self) -> bool:
        self.head = self.read_head()
        self.body, self.tail = self.read_body_tail()

        return self.head != [""] or self.body != [""] or self.tail != [""]

    def read_head(self) -> list[str]:

        head = self.skip_party(START_HEAD_SEPARATOR)
        head += self.read_party(STOP_HEAD_SEPARATOR)

        return head

    def read_body_tail(self) -> tuple[list[str], list[str]]:

        body = self.read_party(STOP_BODY_SEPARATOR)

        if len(body) == 0:
            return [""], [""]

        tail = [body.pop()]
        return body, tail

    def read_party(self, end_separator: str) -> list[str]:

        party: list[str] = []
        if self.input_file is None:
            return [""]

        for line in self.input_file:
            party.append(line)
            if end_separator in line:
                break

        return party

    def skip_party(self, end_separator: str) -> list[str]:
        line = ""
        if self.input_file is None:
            return [""]
        for line in self.input_file:
            if end_separator in line:
                break

        return [line]

    def check_body(self, column_separator: str) -> bool:

        self.errors_body = []

        for line in self.body:
            cells = [cell.strip() for cell in line.split(column_separator)]
            if len(cells) < 3:
                return False
            last_two = cells[-3:-1]
            if last_two[0] != last_two[1]:
                self.errors_body.append(line)

        if len(self.errors_body) == 0:
            return True

        return False

    def write_report(self) -> None:

        out_report = (
            self.head + self.errors_body + self.tail
            if self.mode == ModeResult.Full
            else self.get_person_info(START_PERSONAL_INFORMATION)
        )

        for line in out_report:
            if self.output_file is not None:
                self.output_file.write(line)

    def get_person_info(self, head_separator: str) -> list[str]:

        head_iter = iter(self.head)
        for line in head_iter:
            if head_separator in line:
                break

        try:
            line = next(head_iter)
        except StopIteration:
            line = ""

        return [line]
