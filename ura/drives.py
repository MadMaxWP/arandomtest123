# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timezone
from urllib.parse import unquote

from bs4 import BeautifulSoup

from ura import db, months, settings, wiki

# points needed, badge
badges = [(750, 10), (500, 9), (300, 8), (200, 7), (100, 6), (50, 5), (25, 4), (10, 3), (5, 2), (1, 1)]
places = {1: ("first", "gold"), 2: ("second", "silver"), 3: ("third", "bronze")}

pages_with_tag = """
SELECT CONVERT(actor_name USING utf8mb4) AS user, COUNT(DISTINCT rev_page) AS n
FROM revision_userindex
JOIN actor ON actor_id = rev_actor
JOIN comment ON comment_id = rev_comment_id
JOIN page ON page_id = rev_page
WHERE actor_name IN %(users)s
  AND page_namespace = 0
  AND rev_timestamp BETWEEN %(first)s AND %(last)s
  AND comment_text REGEXP %(tag)s
GROUP BY actor_name
"""

kept, locks = {}, defaultdict(threading.Lock)


def clean(name):
    name = name.replace("_", " ").strip()
    return name[:1].upper() + name[1:]


def any_case(tag):
    return "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in tag)


def sql_values(drive):
    return {
        "first": f"{drive['start']:%Y%m%d}000000", "last": f"{drive['end']:%Y%m%d}235959",
        "tag": f"(^|[^A-Za-z0-9]){any_case(drive['tag'])}([^A-Za-z0-9]|$)",
    }


def current():
    return months.drive(settings.drive["tag"]) if settings.drive["active"] else None


def state(drive):
    # upcoming, running or ended
    today = datetime.now(timezone.utc).date()
    return "upcoming" if today < drive["start"] else "running" if today <= drive["end"] else "ended"


def names(titles):
    # "User:Name", "User talk:Name" and subpages all mean the same user
    found = []
    for title in titles:
        match = re.match(r"\s*:?user(?: talk)?\s*:([^/#]+)", title.replace("_", " "), re.IGNORECASE)
        user = clean(match[1]) if match else None
        if user and user not in found:
            found.append(user)
    return found


def participants(title):
    # a mass message list, or a page with users in a list or in {{#target:}}
    text = wiki.enwiki(title)
    try:
        targets = json.loads(text)["targets"]
    except (ValueError, KeyError, TypeError):
        titles = re.findall(r"\{\{\s*#target\s*:([^|}]+)", text, re.IGNORECASE)
        for link in BeautifulSoup(wiki.enwiki(title, "render"), "html.parser").select("li a[href]"):
            match = re.search(r"(?:/wiki/|[?&]title=)([^&?#]+)", link["href"])
            if match:
                titles.append(unquote(match[1]))
        return names(titles)
    # lists can have pages of other wikis too
    return names(t["title"] for t in targets if t.get("site", "en.wikipedia.org") == "en.wikipedia.org")


def rejected(text):
    # a rejected article counts, unless somebody accepted it in the comments below
    users, current, comments = defaultdict(list), None, []

    def close():
        if current and "{{n}}" in current and not any("{{y}}" in c for c in comments):
            user = re.search(r"\[\[User:([^\]|]+)", current, re.IGNORECASE)
            diff = re.search(r"\[\[Special:Diff/(\d+)\]\]", current, re.IGNORECASE)
            if user and diff:
                users[clean(user[1])].append(int(diff[1]))

    for line in text.splitlines():
        if line.startswith("# [["):
            close()
            current, comments = line, []
        else:
            comments.append(line)
    close()
    return users


def reviews(text):
    # half a point for every line in the section of a user
    counts, user = {}, None
    for line in text.splitlines():
        if line.startswith("=="):
            title = re.fullmatch(r"==([^=].*?)==\s*", line)
            user = clean(title[1]) if title else None
            if user in counts:
                user = None
            elif user:
                counts[user] = 0
        elif user and line.strip().startswith("#") and not line.strip().startswith("#:"):
            counts[user] += 0.5
    return counts


def count(drive, jobs=False):
    users = participants(drive["participants"])
    text = wiki.enwiki(drive["reviews"])
    minus, plus, found = rejected(text), reviews(text), {}
    if users:
        with db.enwiki(jobs) as cur:
            cur.execute(pages_with_tag, {"users": users, **sql_values(drive)})
            found = {row["user"]: row["n"] for row in cur.fetchall()}
    rows = []
    for user in users:
        gone, points = len(minus.get(user, [])), plus.get(user, 0)
        references = found.get(user, 0) - gone
        rows.append({"rank": None, "user": user, "references": references, "rejected": gone, "reviews": points, "total": references + points})
    rows.sort(key=lambda r: -r["total"])
    for i, row in enumerate(rows):
        if row["total"] > 0:
            row["rank"] = rows[i - 1]["rank"] if i and rows[i - 1]["total"] == row["total"] else i + 1
    return rows


def board(drive, jobs=False):
    # counting takes a while, so only one at a time and at most every 10 minutes. others get the last one meanwhile
    tag = drive["tag"]
    until, found = kept.get(tag, (0, None))
    if until > time.monotonic():
        return found
    if not locks[tag].acquire(timeout=0 if found else 30):
        if found:
            return found
        raise db.Busy("the drive is still being counted")
    try:
        until, found = kept.get(tag, (0, None))
        if until < time.monotonic():
            found = {"updated": datetime.now(timezone.utc), "users": count(drive, jobs)}
            kept[tag] = (time.monotonic() + 600, found)
        return found
    finally:
        locks[tag].release()


def sums(rows):
    return {key: sum(r[key] for r in rows) for key in ("references", "rejected", "reviews", "total")}


def wikitext(found):
    text = f"''Last updated {found['updated']:%B %d, %Y, %H:%M} UTC''\n\n"
    text += '{| class="wikitable sortable"\n! Rank\n! User\n! Tally\n! References\n! Reviews\n! Total\n'
    for r in found["users"]:
        text += (
            f"|-\n| style='text-align:center;' | {r['rank'] or '-'}\n| [[User:{r['user']}|{r['user']}]]\n| {{{{Edit search tally|{r['user']}}}}}\n"
            f"| style='text-align:right;' | {r['references']}\n| style='text-align:right;' | {r['reviews']:.1f}\n| style='text-align:right;' | {r['total']:.1f}\n"
        )
    total = sums(found["users"])
    return text + (
        f"|-\n! colspan='3' | Total\n| style='text-align:right;' | {total['references']}\n"
        f"| style='text-align:right;' | {total['reviews']:.1f}\n| style='text-align:right;' | {total['total']:.1f}\n|}}"
    )


def barnstar(image, reason):
    return (
        '{| style="border: 1px solid grey; background-color: #fdffe7;"\n'
        f'|rowspan="2" style="vertical-align:middle;" | [[File:{image}|100px]]\n|rowspan="2" |\n'
        "|style=\"font-size: x-large; padding: 0; vertical-align: middle; height: 1.1em;\" |\n'''Citation Barnstar'''\n|-\n"
        f'|style="vertical-align: middle; border-top: 1px solid gray; width:100%;" |\n{reason}\n|}}'
    )


def awards(drive, found):
    # the first three get a barnstar for their place and one for their points, everyone else with a point gets the second one
    project = f"[[Wikipedia:{settings.project}|{settings.project}]]'s [[Wikipedia:{drive['page']}|{drive['name']}]]"
    references, winners = sums(found["users"])["references"], []
    for r in found["users"]:
        points = f"{r['total']:g} point{'' if r['total'] == 1 else 's'}"
        images, texts, reasons = [], [], []
        if r["rank"] in places:
            place, metal = places[r["rank"]]
            reasons.append((f"Citation badge N {metal}.svg", f"achieving {place} place with {points}"))
        level = next((n for needed, n in badges if r["total"] >= needed), None)
        if level:
            reasons.append((f"Citation badge {level}.svg", f"collecting {points}"))
        for image, reason in reasons:
            images.append(image)
            texts.append(barnstar(image, (
                f"This award is given in recognition to {{{{subst:PAGENAME}}}} for {reason} during the {project} backlog drive. "
                f"Your contributions played a crucial role in sourcing {references:,} unsourced articles during the drive. "
                "Thank you so much for participating and helping to reduce the backlog! ~~~~"
            )))
        if texts:
            winners.append({"rank": r["rank"], "user": r["user"], "total": r["total"], "images": images, "text": "\n\n".join(texts)})
    return winners


def awards_title(drive):
    return f"{drive['name']} {settings.project} backlog drive – award"


def awards_wikitext(winners):
    text = '{| class="wikitable sortable"\n! Rank\n! User\n! Total\n! Awards\n'
    for w in winners:
        text += f"|-\n| {w['rank']}\n| [[User:{w['user']}|{w['user']}]]\n| {w['total']:g}\n| {' '.join(f'[[File:{x}|40px]]' for x in w['images'])}\n"
    return text + "|}"
