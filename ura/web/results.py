# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re

from ura import db, months, wiki

commons = {"ura": "Data:URAstats Data.tab", "notability": "Data:Notability statistics data.tab"}
progress_row = re.compile(r"\{\{GAN changes\|(\d+)\|(\d+)\|(\d+)\|(\d+)\|(\d+)\|")


def ranked(users):
    rank, last = 0, None
    for user in sorted(users, key=lambda u: -u["edits"]):
        if user["edits"] != last:
            rank, last = rank + 1, user["edits"]
        yield {"rank": rank, **user}


def periods():
    with db.read() as cur:
        cur.execute("SELECT DISTINCT month FROM leaderboard ORDER BY month DESC")
        found = [row["month"] for row in cur.fetchall()]
    return found, sorted({m[:4] for m in found}, reverse=True)


def month_users(month):
    with db.read() as cur:
        cur.execute("SELECT actor, diff FROM leaderboard WHERE month = %s ORDER BY id", (month,))
        users = {}
        for row in cur.fetchall():
            users.setdefault(row["actor"], []).append(row["diff"])
    return list(ranked({"user": user, "edits": len(diffs), "diffs": diffs} for user, diffs in users.items()))


def year_users(year):
    with db.read() as cur:
        cur.execute("SELECT actor, month, COUNT(*) AS n FROM leaderboard WHERE month BETWEEN %s AND %s GROUP BY actor, month ORDER BY month", (year + "01", year + "12"))
        users = {}
        for row in cur.fetchall():
            users.setdefault(row["actor"], {})[months.label(row["month"])] = row["n"]
    # like on the wiki, everyone with 5 or more in some month
    return list(ranked({"user": user, "edits": sum(n.values()), "months": n} for user, n in users.items() if max(n.values()) >= 5))


def list_sizes():
    with db.read() as cur:
        cur.execute("SELECT list, COUNT(*) AS n FROM unref_pages GROUP BY list")
        sizes = {row["list"]: row["n"] for row in cur.fetchall()}
    return [{"list": n, "pages": sizes.get(n, 0)} for n in range(1, 9)]


def list_pages(number):
    with db.read() as cur:
        cur.execute("SELECT title FROM unref_pages WHERE list = %s ORDER BY id", (number,))
        return [row["title"] for row in cur.fetchall()]


def statistics(name):
    data = json.loads(wiki.read("commons.wikimedia.org", commons[name]) or '{"data": []}')
    fields = data.get("schema", {}).get("fields", [])
    return {
        "page": commons[name],
        "columns": [(f.get("title") or {}).get("en") or f["name"] for f in fields],
        "rows": data["data"],
    }


def progress(title):
    return [
        {"date": f"{year}-{int(month):02d}-{int(day):02d}", "editors": int(editors), "articles": int(number)}
        for year, month, day, editors, number in progress_row.findall(wiki.enwiki(title))
    ]
