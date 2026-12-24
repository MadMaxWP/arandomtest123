# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
from datetime import datetime, timezone

from ura import bot, db, months, settings

main = f"User:{settings.bot}/URAleaderboard"
yearly = f"User:{settings.bot}/URAyearly"
short = ["Jan.", "Feb.", "Mar.", "Apr.", "May.", "Jun.", "Jul.", "Aug.", "Sep.", "Oct.", "Nov.", "Dec."]


def entries(month):
    with db.read() as cur:
        cur.execute("SELECT actor, diff FROM leaderboard WHERE month = %s ORDER BY id", (month,))
        users = {}
        for row in cur.fetchall():
            users.setdefault(row["actor"], []).append(row["diff"])
    return sorted(users.items(), key=lambda x: -len(x[1]))


def month_table(users):
    lines = ['{| class="wikitable sortable"', "|-", "! User", "! number", "! diffs"]
    for user, diffs in users:
        lines += ["|-", f"| [[User:{user}]]", f"| {len(diffs)}", "| " + ", ".join(f"[[Special:diff/{d}]]" for d in diffs)]
    return "\n".join(lines + ["|}"])


def year_table(year, current, exists):
    all_months = [f"{year}{m:02d}" for m in range(1, 13)]
    counts = {}
    for month in all_months:
        for user, diffs in entries(month):
            counts.setdefault(user, {})[month] = len(diffs)
    # everyone with 5 or more in some month, with all their months
    totals = {user: sum(c.values()) for user, c in counts.items() if max(c.values()) >= 5}

    lines = ['{| class="wikitable sortable"', "|-", "! Rank", "! User", "! Total"]
    for name, month in zip(short, all_months):
        page = f"{main}/{months.label(month)}"
        if month == current:
            lines.append(f"! [[{main}|{name}]]")
        elif month < current and exists(page):
            lines.append(f"! [[{page}|{name}]]")
        else:
            lines.append(f"! {name}")
    rank, last = 0, None
    for user, total in sorted(totals.items(), key=lambda x: -x[1]):
        if total != last:
            rank, last = rank + 1, total
        lines += ["|-", f"| {rank}", f"| [[User:{user}]]", f"| {total}"]
        lines += [f"| {counts[user].get(month, '-')}" for month in all_months]
    return "\n".join(lines + ["|}"])


def stamped(table):
    return f"Last updated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} \n {table}"


def archive(site, old, current):
    # every step looks if it's done already, so a failed run can simply start again
    def page(title):
        return bot.pywikibot.Page(site, title)

    def exists(title):
        return page(title).exists()

    target = f"{main}/{months.label(old)}"
    if not exists(target):
        bot.save(page(main), stamped(month_table(entries(old))), "Final URA update for this month")
        bot.move(page(main), target, "Archive previous month")
    if old.endswith("12") and not exists(f"{main}/{old[:4]}"):
        bot.save(page(yearly), stamped(year_table(old[:4], current, exists)), "Final URA update for this year")
        bot.move(page(yearly), f"{main}/{old[:4]}", "Archive previous year")
    links = page(f"User:{settings.bot}")
    if f"[[{target}]]" not in links.text:
        bot.save(links, links.text + f"\n* [[{target}]]", "Archive link to previous month")
    if not settings.dry_run:
        with db.write() as cur:
            db.set_state(cur, "archived", old)


def run():
    site = bot.enwiki()
    current = datetime.now(timezone.utc).strftime("%Y%m")
    old = months.before(current)
    with db.read() as cur:
        archived = db.get_state(cur, "archived") or ""
        seen = db.get_state(cur, "last_seen") or ""
    if archived < old:
        if seen[:7].replace("-", "") < current:
            return "waiting for the tracker to finish the old month"
        archive(site, old, current)

    def exists(title):
        return bot.pywikibot.Page(site, title).exists()

    users = entries(current)
    bot.save(bot.pywikibot.Page(site, main), stamped(month_table(users)), "Update URA leaderboard")
    bot.save(bot.pywikibot.Page(site, yearly), stamped(year_table(current[:4], current, exists)), "Update URA leaderboard")
    return f"{len(users)} users, {sum(len(d) for _, d in users)} edits"
