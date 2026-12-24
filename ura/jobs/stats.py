# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# PetScan queries by SunloungerFrog (https://en.wikipedia.org/wiki/User:SunloungerFrog)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import time
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

from ura import bot, settings

# in the order of the columns on commons. optional ones stay empty for a day if petscan can't do them
ura = [("blps", 37249817, False), ("articles", 39391703, False), ("lists", 39391855, False), ("likely articles", 58371402, True), ("likely lists", 58371506, True)]
notability = [("lists", 54873069, False), ("orgs", 54873082, False), ("blps", 54873085, False), ("others", 54873084, False)]


def count(psid):
    r = requests.get(f"https://petscan.wmcloud.org/?psid={psid}", headers={"User-Agent": settings.user_agent}, timeout=120)
    r.raise_for_status()
    found = BeautifulSoup(r.content, "html.parser").find("span", id="num_results")
    if found is None or "num" not in found.attrs:
        raise ValueError("no number on the petscan page")
    return int(found["num"])


def update(title, queries, summary):
    page = bot.pywikibot.Page(bot.commons(), title)
    data = json.loads(page.text)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if data["data"] and data["data"][-1][0] == today:
        return "already done today"
    row, empty = [today], []
    for name, psid, optional in queries:
        value = None
        for attempt in range(5):
            try:
                value = count(psid)
                break
            except (requests.RequestException, ValueError) as e:
                print(f"{name}, try {attempt + 1}: {e!r}", flush=True)
                time.sleep(10)
        if value is None:
            if not optional:
                raise RuntimeError(f"petscan failed for {name}, nothing saved")
            empty.append(name)
        row.append(value)
    data["data"].append(row)
    bot.save(page, json.dumps(data, indent=4, ensure_ascii=False), summary)
    return ", ".join(str(x) for x in row) + (f" (empty: {', '.join(empty)})" if empty else "")


def run_ura():
    return update("Data:URAstats Data.tab", ura, "Daily statistics update for [[:en:Wikipedia:WikiProject Unreferenced articles]].")


def run_notability():
    return update("Data:Notability statistics data.tab", notability, "Daily statistics update for [[:en:Wikipedia:WikiProject Notability]].")
