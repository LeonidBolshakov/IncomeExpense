from typing import TextIO

ENCODING = "cp866"
INPUT_FILE = r"C:\A\conudn.out"
OUTPUT_FILE = r"C:\A\conudn.txt"
COLUMN_SEPARATOR = "│"

START_HEAD_SEPARATOR = (
    "│Подразд. │Таб.номер │    Фамилия И.О.                                                                          "
    "                        │"
)
STOP_BODY_SEPARATOR = (
    "└─────┴─────────────┴─────────────┴───────────────┴────────────┴──────────────────┴────────────"
    "┴──────────────┴────────────┴────────────┘"
)
STOP_HEAD_SEPARATOR = (
    "├─────┼─────────────┼─────────────┼───────────────┼────────────┼──────────────────┼────────────"
    "┼──────────────┼────────────┼────────────┤"
)


class Main:

    def main(self):

        with (
            open(INPUT_FILE, encoding=ENCODING) as f_input,
            open(OUTPUT_FILE, "wt", encoding=ENCODING) as f_output,
        ):

            f_output.write(START_HEAD_SEPARATOR + "\n")
            while (report := self.read_report(f_input)) != [""]:
                out_report = self.check_report(report)
                if len(out_report) > 0:
                    self.write_report(f_output, out_report)

    @staticmethod
    def read_report(input_file: TextIO) -> list[str]:

        report = []
        line = ""
        for line in input_file:
            if START_HEAD_SEPARATOR in line:
                break
        report.append(line)

        for line in input_file:
            report.append(line)
            if STOP_BODY_SEPARATOR in line:
                break
        return report

    @staticmethod
    def check_report(report: list[str]) -> list[str]:

        report_employee = []
        report_body = []

        line = ""

        report_iter = iter(report)
        for line in report_iter:
            if START_HEAD_SEPARATOR in line:
                break
        try:
            line = next(report_iter)
        except StopIteration:
            return []

        report_employee.append(line)

        for line in report_iter:
            if STOP_HEAD_SEPARATOR in line:
                break

        for line in report_iter:
            if STOP_BODY_SEPARATOR in line:
                break
            cells = [cell.strip() for cell in line.split(COLUMN_SEPARATOR)]
            last_two = cells[-3:-1]
            if last_two[0] != last_two[1]:
                report_body.append(line)

        if len(report_body) == 0:
            return []

        return report_employee

    @staticmethod
    def write_report(f_output: TextIO, out_report: list[str]) -> None:

        for line in out_report:
            f_output.write(line)


if __name__ == "__main__":
    main = Main()
    main.main()
