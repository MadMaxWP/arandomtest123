# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import re
import time
from datetime import datetime, timezone

import pymysql
import requests

from ura import db, months, settings

kept = {"until": 0, "drives": []}

users_on_page = """
JOIN (
  SELECT DISTINCT REPLACE(SUBSTRING_INDEX(lt_title, '/', 1), '_', ' ') AS name
  FROM pagelinks
  JOIN linktarget ON lt_id = pl_target_id
  JOIN page ON page_id = pl_from
  WHERE page_namespace = 4 AND page_title = %(participants)s AND lt_namespace = 2
) users ON users.name = actor_name
"""

query = """
SELECT CONVERT(actor_name USING utf8mb4) AS user, MIN(rev_id) AS diff, CONVERT(p.page_title USING utf8mb4) AS title
FROM revision_userindex
JOIN actor ON actor_id = rev_actor
JOIN comment ON comment_id = rev_comment_id
JOIN page p ON p.page_id = rev_page
{users}
WHERE p.page_namespace = 0
  AND rev_timestamp BETWEEN %(first)s AND %(last)s
  AND comment_text REGEXP %(tag)s
  AND comment_text NOT REGEXP %(review)s
  {user}
GROUP BY actor_name, rev_page, p.page_title
ORDER BY MIN(rev_timestamp)
"""


def clean(name):
    name = re.sub(r"^\s*user\s*:", "", name, flags=re.IGNORECASE).replace("_", " ").strip()
    return name[:1].upper() + name[1:]


def drives():
    # every drive with a review page on the wiki, newest first. looked up once an hour
    if kept["until"] > time.monotonic():
        return kept["drives"]
    start, found = f"{settings.project}/Backlog drives/".replace(" ", "_"), {settings.drive["tag"]}
    try:
        with db.enwiki() as cur:
            cur.execute(
                "SELECT CONVERT(page_title USING utf8mb4) AS title FROM page WHERE page_namespace = 4 AND page_is_redirect = 0 AND page_title LIKE %s",
                (start.replace("_", r"\_") + "%/Reviews",),
            )
            names = [row["title"][len(start):-len("/Reviews")].replace("_", " ") for row in cur.fetchall()]
    except pymysql.Error as e:
        print(f"no list of drives: {e!r}", flush=True)
        return [months.drive(settings.drive["tag"])]
    for name in names:
        try:
            found.add(months.label(datetime.strptime(name, "%B %Y").strftime("%Y%m")))
        except ValueError:
            continue
    today = datetime.now(timezone.utc).date()
    started = [d for d in map(months.drive, found) if d["start"] <= today]
    kept.update(drives=sorted(started, key=lambda d: d["start"], reverse=True), until=time.monotonic() + 3600)
    return kept["drives"]


def reviewed(page):
    r = requests.get("https://en.wikipedia.org/w/index.php", headers={"User-Agent": settings.user_agent}, timeout=20, params={
        "title": f"Wikipedia:{page}/Reviews", "action": "raw",
    })
    r.raise_for_status()
    return {int(x) for x in re.findall(r"\[\[Special:Diff/(\d+)\]\]", r.text) + re.findall(r"oldid (\d+)\}\}", r.text)}


def waiting(user, drive):
    done = reviewed(drive["page"])
    any_case = "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in drive["tag"])
    page = drive["page"].replace(" ", "_")
    with db.enwiki() as cur:
        cur.execute(query.format(users="" if user else users_on_page, user="AND actor_name = %(user)s" if user else ""), {
            "participants": f"{page[:1].upper()}{page[1:]}/Participants",
            "first": f"{drive['start']:%Y%m%d}000000", "last": f"{drive['end']:%Y%m%d}235959",
            "tag": f"(^|[^A-Za-z0-9]){any_case}([^A-Za-z0-9]|$)", "review": f"{any_case}[Rr][Ee][Vv][Ii][Ee][Ww]", "user": user,
        })
        rows = cur.fetchall()
    return [{**r, "title": r["title"].replace("_", " ")} for r in rows if r["diff"] not in done]
