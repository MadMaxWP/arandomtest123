# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
import time
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

from ura import bot, drives, settings, wiki

headers = {"User-Agent": settings.user_agent}
row = re.compile(r"\{\{GAN changes\|\d+\|(\d+)\|(\d+)\|\d+\|(\d+)\|")


def now():
    # the drive to work on. reviews go on for a while after the last day
    drive = drives.current()
    if not drive:
        return None, "no drive right now"
    if not settings.drive["bot"]:
        return None, "the bot is turned off for this drive"
    today = datetime.now(timezone.utc).date()
    if not drive["start"] <= today <= drive["end"] + timedelta(days=14):
        return None, "no drive right now"
    return drive, ""


def adjustments(site, drive):
    users = drives.rejected(wiki.enwiki(drive["reviews"]))
    text = "== Adjustments ==\n"
    for user, diffs in users.items():
        text += f"\n* {user}: -{len(diffs)} " + ", ".join(f"[[Special:Diff/{d}]]" for d in diffs)
    bot.save(bot.pywikibot.Page(site, drive["adjustments"]), text, f"Update adjustments from [[WP:{drive['tag']}/R]]")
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


def progress(site, title, number, initial, editors):
    page = bot.pywikibot.Page(site, title)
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
    drive, why = now()
    if not drive:
        return why
    site = bot.enwiki()
    note = f"{adjustments(site, drive)} rejected"
    if drive["start"] < datetime.now(timezone.utc).date() <= drive["end"]:
        editors = bot.pywikibot.Page(site, drive["participants"]).text.count("UTC")
        progress(site, drive["progress"], in_category(site), settings.drive["category_count"], editors)
        progress(site, drive["total_progress"], in_total(), settings.drive["total_count"], editors)
        note += ", progress updated"
    return note


def run_leaderboard():
    drive, why = now()
    if not drive:
        return why
    found = drives.board(drive, jobs=True)
    if not found["users"]:
        raise RuntimeError(f"no participants on {drive['participants']}")
    bot.save(bot.pywikibot.Page(bot.enwiki(), drive["leaderboard"]), drives.wikitext(found), "Update drive leaderboard")
    return f"{len(found['users'])} users, {drives.sums(found['users'])['total']:g} points"
