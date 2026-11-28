"""Excel-отчёт по прогону."""
import os
import re
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font


def salary_str(comp):
    if not comp:
        return "не указана"
    if comp.get("noCompensation"):
        return "не указана"
    frm, to, cur = comp.get("from"), comp.get("to"), comp.get("currency")
    cur_map = {"RUR": "₽", "RUB": "₽", "USD": "$", "EUR": "€"}
    c = cur_map.get(cur, cur or "")
    gross = " до вычета" if comp.get("gross") else ""
    if frm and to:
        return f"{frm:,}–{to:,} {c}{gross}".replace(",", " ")
    if frm:
        return f"от {frm:,} {c}{gross}".replace(",", " ")
    if to:
        return f"до {to:,} {c}{gross}".replace(",", " ")
    return "не указана"


def safe_name(s):
    return re.sub(r"[^\w\-]+", "_", s or "unknown")[:40]


def write_report(path, applied, skipped, meta):
    wb = Workbook()
    ws = wb.active
    ws.title = "Отклики"
    ws.append(["Должность", "Компания", "Регион", "ЗП", "Ссылка", "Письмо"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for a in applied:
        ws.append([
            a.get("name"), a.get("company"), a.get("area"),
            salary_str(a.get("compensation")), a.get("url"), a.get("letter", ""),
        ])
    widths = [40, 30, 15, 22, 45, 80]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w

    ws2 = wb.create_sheet("Пропуски")
    ws2.append(["Должность", "Компания", "Регион", "ЗП", "Ссылка", "Причина"])
    for c in ws2[1]:
        c.font = Font(bold=True)
    for s in skipped:
        ws2.append([
            s.get("name"), s.get("company"), s.get("area"),
            salary_str(s.get("compensation")), s.get("url"), s.get("reason", ""),
        ])
    for i, w in enumerate(widths[:5] + [60], 1):
        ws2.column_dimensions[chr(64 + i)].width = w

    ws3 = wb.create_sheet("Сводка")
    ws3.append(["Параметр", "Значение"])
    for c in ws3[1]:
        c.font = Font(bold=True)
    for k, v in meta.items():
        ws3.append([k, v])
    ws3.column_dimensions["A"].width = 30
    ws3.column_dimensions["B"].width = 60

    wb.save(path)
    return path


def report_path(out_dir, surname, date=None):
    date = date or datetime.now().strftime("%Y-%m-%d")
    os.makedirs(out_dir, exist_ok=True)
    return os.path.join(out_dir, f"Отклики_hh_{safe_name(surname)}_{date}.xlsx")
