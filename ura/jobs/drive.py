# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

from ura import bot, months, settings

headers = {"User-Agent": settings.user_agent}
now = months.drive(settings.drive["tag"])
base = "Wikipedia:" + now["page"]
tag = now["tag"]
row = re.compile(r"\{\{GAN changes\|\d+\|(\d+)\|(\d+)\|\d+\|(\d+)\|")


def rejected(text):
    # a rejected article counts, unless somebody accepted it in the comments below
    users, current, comments = defaultdict(list), None, []

    def close():
        if current and "{{n}}" in current and not any("{{y}}" in c for c in comments):
            user = re.search(r"\[\[User:([^\]|]+)", current, re.IGNORECASE)
            diff = re.search(r"\[\[Special:Diff/(\d+)\]\]", current, re.IGNORECASE)
            if user and diff:
                users[user[1]].append(diff[1])

    for line in text.splitlines():
        if line.startswith("# [["):
            close()
            current, comments = line, []
        else:
            comments.append(line)
    close()
    return users


def adjustments(site):
    users = rejected(bot.pywikibot.Page(site, f"{base}/Reviews").text)
    text = "== Adjustments ==\n"
    for user, diffs in users.items():
        text += f"\n* {user}: -{len(diffs)} " + ", ".join(f"[[Special:Diff/{d}]]" for d in diffs)
    page = bot.pywikibot.Page(site, f"User:{settings.bot}/{now['name'][:3]}{tag[3:]}DriveAdjustments")
    bot.save(page, text, f"Update adjustments from [[WP:{tag}/R]]")
    return sum(len(d) for d in users.values())


def in_category(site):
    bot.pywikibot.Page(site, "Category:Articles lacking sources").purge()
    time.sleep(3)
    r = requests.get("https://en.wikipedia.org/wiki/Category:Articles_lacking_sources", headers=headers, timeout=60)
    r.raise_for_status()
    return int(BeautifulSoup(r.content, "html.parser").find("div", class_="maint-cat-progress-total").get_text(strip=True).replace(",", ""))


def in_total():
    data = json.loads(bot.pywikibot.Page(bot.commons(), "Data:URAstats Data.tab").text)
    return sum(x or 0 for x in data["data"][-1][1:])


def progress(site, name, number, initial, editors):
    page = bot.pywikibot.Page(site, f"User:{settings.bot}/{tag}/{name}")
    today = datetime.now(timezone.utc)
    rows = row.findall(page.text)
    if rows and (int(rows[-1][0]), int(rows[-1][1])) == (today.month, today.day):
        return
    before = rows[-1][2] if rows else initial
    new = f"{{{{GAN changes|{today:%Y}|{today:%m}|{today:%d}|{editors}|{number}|{before}|{initial}}}}}\n|}}"
    start, end, rest = page.text.rpartition("|}")
    if not end:
        raise RuntimeError(f"no table on {page.title()}")
    bot.save(page, start + new + rest, "Progress update")


def run():
    today, first, last = datetime.now(timezone.utc).date(), now["start"], now["end"]
    # reviews go on for a while after the drive
    if not first <= today <= last + timedelta(days=14):
        return "no drive right now"
    site = bot.enwiki()
    note = f"{adjustments(site)} rejected"
    if first < today <= last:
        editors = bot.pywikibot.Page(site, f"{base}/Participants").text.count("UTC")
        progress(site, "progress", in_category(site), settings.drive["category_count"], editors)
        progress(site, "totalprogress", in_total(), settings.drive["total_count"], editors)
        note += ", progress updated"
    return note
