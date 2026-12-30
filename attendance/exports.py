from openpyxl import Workbook
from openpyxl.styles import Font
from datetime import timedelta

from .policy import day_records


def build_workbook(employee, start, end):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Attendance"
    sheet.append([f"{employee} (code {employee.code})"])
    sheet["A1"].data_type = "s"  # never treat a name as a formula
    sheet.append([f"{start} to {end}"])
    sheet.append(["Date", "First in", "Last out", "Hours", "Missing", "Leave",
                  "Half day", "Late", "Planned", "Extra day", "Absent"])
    for cell in sheet[1] + sheet[3]:
        cell.font = Font(bold=True)

    mark = lambda flag: "Yes" if flag else ""
    for r in day_records(employee, start, end):
        sheet.append([
            r["date"],
            r["first"].local.time() if r["first"] else None,
            r["last"].local.time() if r["last"] else None,
            timedelta(hours=r["hours"]) if r["last"] else None,
            mark(r["missing"]), mark(r["full_leave"]), mark(r["half"]),
            mark(r["late"]), r["planned"] or "", mark(r["extra"]), mark(r["absent"]),
        ])
        number = sheet.max_row
        sheet.cell(number, 2).number_format = "hh:mm:ss"
        sheet.cell(number, 3).number_format = "hh:mm:ss"
        sheet.cell(number, 4).number_format = "[h]:mm:ss"

    sheet.column_dimensions["A"].width = 14
    for column in "BCDEFGHIJK":
        sheet.column_dimensions[column].width = 11
    return workbook
