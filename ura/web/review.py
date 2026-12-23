# by ARandomName123, tidied by Max
# license: GPL-3.0-or-later
import re
from datetime import date

import requests

from ura import db, months, settings

longest = 62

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


def options(args):
    # the month gives the defaults, everything can be changed in the form
    month = args.get("month", "").strip()
    found = months.drive(month if months.from_label(month) else settings.drive["tag"])
    found["month"], problems = found["tag"], []
    tag, page = args.get("tag", "").strip(), args.get("page", "").replace("_", " ").strip()
    if tag and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]{1,29}", tag):
        problems.append("The tag can only have letters, numbers, spaces and hyphens.")
    elif tag:
        found["tag"] = tag
    if page:
        found["page"] = re.sub(r"^(wikipedia|wp|project)\s*:\s*", "", page, flags=re.IGNORECASE)[:200]
    for name, key in (("from", "start"), ("to", "end")):
        if args.get(name, "").strip():
            try:
                found[key] = date.fromisoformat(args[name].strip())
            except ValueError:
                problems.append(f"The {name} date is not a date.")
    if not 0 <= (found["end"] - found["start"]).days <= longest:
        problems.append(f"Pick dates in the right order and at most {longest} days apart.")
    return found, problems


def reviewed(page):
    r = requests.get("https://en.wikipedia.org/w/index.php", headers={"User-Agent": settings.user_agent}, timeout=20, params={
        "title": f"Wikipedia:{page}/Reviews", "action": "raw",
    })
    if r.status_code == 404:
        return None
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
    return [{**r, "title": r["title"].replace("_", " ")} for r in rows if r["diff"] not in (done or ())], done is not None
