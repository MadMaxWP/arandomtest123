# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import traceback
from datetime import datetime, timezone

from ura import db


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def load(name):
    if name == "leaderboard":
        from ura.jobs import leaderboard
        return leaderboard.run
    if name in ("statupdate", "wpnstatupdate"):
        from ura.jobs import stats
        return stats.run_ura if name == "statupdate" else stats.run_notability
    if name == "unrefupdate":
        from ura.jobs import unref
        return unref.run
    if name in ("drive", "driveleaderboard"):
        from ura.jobs import drive
        return drive.run if name == "drive" else drive.run_leaderboard
    sys.exit(f"no job called {name}")


def main(name):
    run = load(name)
    with db.write() as cur:
        cur.execute("INSERT INTO job_runs (job, started) VALUES (%s, %s)", (name, now()))
        number = cur.lastrowid
        cur.execute("DELETE FROM job_runs WHERE started < NOW() - INTERVAL 90 DAY")
    ok, note = True, ""
    try:
        note = run() or ""
    except BaseException as e:
        traceback.print_exc()
        ok, note = False, f"{type(e).__name__}: {e}"
    with db.write() as cur:
        cur.execute("UPDATE job_runs SET finished = %s, ok = %s, note = %s WHERE id = %s", (now(), ok, note[:1000], number))
    print(note, flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m ura.jobs leaderboard|statupdate|wpnstatupdate|unrefupdate|drive|driveleaderboard")
    main(sys.argv[1])
