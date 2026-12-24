# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import re
import time
from datetime import datetime, timezone

import pymysql
import requests

from ura import db, drives as all_drives, months, settings

kept = {"until": 0, "drives": []}

query = """
SELECT CONVERT(actor_name USING utf8mb4) AS user, MIN(rev_id) AS diff, CONVERT(p.page_title USING utf8mb4) AS title
FROM revision_userindex
JOIN actor ON actor_id = rev_actor
JOIN comment ON comment_id = rev_comment_id
JOIN page p ON p.page_id = rev_page
WHERE p.page_namespace = 0
  AND rev_timestamp BETWEEN %(first)s AND %(last)s
  AND comment_text REGEXP %(tag)s
  AND comment_text NOT REGEXP %(review)s
  AND actor_name IN %(users)s
GROUP BY actor_name, rev_page, p.page_title
ORDER BY MIN(rev_timestamp)
"""


def clean(name):
    return all_drives.clean(re.sub(r"^\s*user(?:[ _]talk)?\s*:", "", name, flags=re.IGNORECASE))


def drives():
    # every drive with a review page on the wiki, newest first. looked up once an hour
    if kept["until"] > time.monotonic():
        return kept["drives"]
    start, found = f"{settings.project}/Backlog drives/".replace(" ", "_"), {settings.drive["tag"].upper()}
    try:
        with db.enwiki() as cur:
            cur.execute(
                "SELECT CONVERT(page_title USING utf8mb4) AS title FROM page WHERE page_namespace = 4 AND page_is_redirect = 0 AND page_title LIKE %s",
                (start.replace("_", r"\_") + "%/Reviews",),
            )
            names = [row["title"][len(start):-len("/Reviews")].replace("_", " ") for row in cur.fetchall()]
    except pymysql.Error as e:
        print(f"no list of drives: {e!r}", flush=True)
        return kept["drives"] or [months.drive(settings.drive["tag"])]
    for name in names:
        try:
            found.add(months.label(datetime.strptime(name, "%B %Y").strftime("%Y%m")))
        except ValueError:
            continue
    today = datetime.now(timezone.utc).date()
    started = [d for d in map(months.drive, found) if d["start"] <= today]
    started.sort(key=lambda d: d["start"], reverse=True)
    kept.update(drives=started or [months.drive(settings.drive["tag"])], until=time.monotonic() + 3600)
    return kept["drives"]


def reviewed(page):
    r = requests.get("https://en.wikipedia.org/w/index.php", headers={"User-Agent": settings.user_agent}, timeout=20, params={
        "title": page, "action": "raw",
    })
    r.raise_for_status()
    return {int(x) for x in re.findall(r"\[\[Special:Diff/(\d+)\]\]", r.text) + re.findall(r"oldid (\d+)\}\}", r.text)}


def waiting(user, drive):
    done = reviewed(drive["reviews"])
    users = [user] if user else all_drives.participants(drive["participants"])
    if not users:
        return []
    with db.enwiki() as cur:
        cur.execute(query, {
            "users": users, **all_drives.sql_values(drive),
            "review": f"{all_drives.any_case(drive['tag'])}[Rr][Ee][Vv][Ii][Ee][Ww]",
        })
        rows = cur.fetchall()
    return [{**r, "title": r["title"].replace("_", " ")} for r in rows if r["diff"] not in done]
