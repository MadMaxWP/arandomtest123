# copies the old files to toolsdb. runs on the bastion, more than once is fine
# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ura import db, months, settings  # noqa: E402

old = Path(sys.argv[1] if len(sys.argv) > 1 else "/data/project/arandomtest123")
src = old / "www/python/src"
event = re.compile(
    r"^(?P<actor>.+?) (?P<action>added|removed) Category:(?P<category>All articles lacking sources|All unreferenced BLPs) (?:to|from) (?P<page>.+?) "
    r"at (?P<time>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(?: with edit summary ?(?P<comment>.*?))? on (?P<url>https?://\S+)$"
)
score = re.compile(r"\[\[User:(.+)\]\]: \[\[Special:diff/(\d+)\]\]")


def many(cur, sql, rows):
    # big inserts in parts
    for i in range(0, len(rows), 1000):
        cur.executemany(sql, rows[i:i + 1000])


def lines(path):
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def tables(cur):
    text = re.sub(r"^--.*$", "", (Path(settings.root) / "sql/schema.sql").read_text(), flags=re.M)
    for statement in filter(str.strip, text.split(";\n")):
        cur.execute(statement)
    cur.execute("SHOW INDEX FROM category_events WHERE Key_name = 'entry'")
    if not cur.fetchall():
        cur.execute("SELECT id FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY diff, action, category ORDER BY id) AS n FROM category_events WHERE diff IS NOT NULL) x WHERE n > 1")
        doubles = [(row["id"],) for row in cur.fetchall()]
        many(cur, "DELETE FROM category_events WHERE id = %s", doubles)
        cur.execute("ALTER TABLE category_events ADD UNIQUE KEY entry (diff, action, category)")
        print("doubles removed from category_events:", len(doubles))


def tracker_logs(cur):
    # up to 25 august 2026 it's in the database already
    cur.execute("SELECT value FROM state WHERE name = 'imported_until'")
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT MAX(timestamp) AS t FROM category_events")
        row = {"value": cur.fetchone()["t"] or "0"}
        db.set_state(cur, "imported_until", row["value"])
    rows, strange = [], 0
    for path in sorted((old / "wiki_changes").glob("*.log")):
        month = months.from_label(path.stem)
        if not month or month < row["value"][:6]:
            continue
        for line in lines(path):
            m = event.match(line.strip())
            if not m:
                strange += " Category:All " in line and not line.startswith(("Last change", "rewind"))
                continue
            time = re.sub(r"\D", "", m["time"])
            diff, oldid = (re.search(rf"[?&]{x}=(\d+)", m["url"]) for x in ("diff", "oldid"))
            if time >= row["value"] and diff:
                rows.append((m["category"], m["page"], m["actor"], time, int(m["action"] == "added"), int(diff[1]), int(oldid[1]) if oldid else None, (m["comment"] or "").strip() or None))
    many(cur, "INSERT IGNORE INTO category_events (category, page_name, actor, timestamp, action, diff, oldid, comment) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", rows)
    print("tracker lines read:", len(rows), "not understood:", strange)


def leaderboards(cur):
    total = 0
    for path in sorted((old / "leaderboards").glob("*.txt")):
        month, seen, rows = months.from_label(path.stem), {}, []
        if not month:
            continue
        for line in lines(path):
            m = score.search(line)
            if m:
                key = (m[1], int(m[2]))
                seen[key] = seen.get(key, -1) + 1
                rows.append((month, *key, seen[key]))
        many(cur, "INSERT IGNORE INTO leaderboard (month, actor, diff, copy) VALUES (%s, %s, %s, %s)", rows)
        cur.execute("SELECT COUNT(*) AS n FROM leaderboard WHERE month = %s", (month,))
        saved = cur.fetchone()["n"]
        print(f"leaderboard {path.stem}: {len(rows)} in the file, {saved} in the database", "" if saved >= len(rows) else "<- LOOK")
        total += saved
    print("leaderboard total:", total)


def lists(cur):
    for number in range(1, 9):
        titles = [m[1] for m in map(re.compile(r"\*\[\[(.+)\]\]").match, lines(src / f"unrefwikitext/{number}.txt")) if m]
        cur.execute("DELETE FROM unref_pages WHERE list = %s", (number,))
        many(cur, "INSERT IGNORE INTO unref_pages (list, title) VALUES (%s, %s)", [(number, t) for t in titles])
        print(f"unref{number}:", len(titles))
    names = [x.strip() for x in lines(src / "template_list.txt") if x.strip()]
    many(cur, "INSERT IGNORE INTO link_templates (name) VALUES (%s)", [(n,) for n in names])
    cur.execute("SELECT COUNT(*) AS n FROM link_templates")
    print("link templates:", len(set(names)), "in the file,", cur.fetchone()["n"], "in the database")


def position(cur):
    # don't go back if the new tracker is already ahead
    if (db.get_state(cur, "last_seen") or "") > (old / "time_file.txt").read_text().strip():
        return
    for name, path in (("last_id", "last_id.txt"), ("last_seen", "time_file.txt")):
        db.set_state(cur, name, (old / path).read_text().strip())


for step in (tables, tracker_logs, leaderboards, lists, position):
    with db.write() as cur:
        step(cur)
with db.write() as cur:
    cur.execute("SELECT COUNT(*) AS n, MIN(timestamp) AS a, MAX(timestamp) AS b FROM category_events")
    print("category_events:", cur.fetchone())
