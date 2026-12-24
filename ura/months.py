# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
from datetime import date, datetime

from ura import settings

names = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


# 202612 in the database, DEC26 on the pages
def label(month):
    return names[int(month[4:]) - 1] + month[2:4]


def from_label(text):
    text = text.upper()
    if len(text) != 5 or text[:3] not in names or not (text[3:].isascii() and text[3:].isdigit()):
        return None
    return f"20{text[3:]}{names.index(text[:3]) + 1:02d}"


def title(month):
    return datetime.strptime(month, "%Y%m").strftime("%B %Y")


def before(month):
    year, m = int(month[:4]), int(month[4:])
    return f"{year - 1}12" if m == 1 else f"{year}{m - 1:02d}"


def drive(tag):
    # NOV26 is all you need to know the dates and the pages of a drive
    month = from_label(tag)
    year, number = int(month[:4]), int(month[4:])
    return {
        "tag": label(month), "name": title(month), "page": f"{settings.project}/Backlog drives/{title(month)}",
        # the first day of the next month still counts, for people in other time zones
        "start": date(year, number, 1), "end": date(year + number // 12, number % 12 + 1, 1),
    }
