# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import queue
import threading
import time

import pymysql

from ura import db

most = 40
columns = "id, category, page_name, actor, timestamp, action, diff, oldid, comment"

lock = threading.Lock()
viewers = set()
running = False


def after(cur, last):
    cur.execute(f"SELECT {columns} FROM category_events WHERE id > %s ORDER BY id LIMIT 101", (last,))
    return cur.fetchall()


def watch():
    # one thread looks for new entries for everybody, and only while somebody is watching
    global running
    last = seen = None
    while True:
        with lock:
            if not viewers:
                running = False
                return
            targets = list(viewers)
        try:
            with db.read() as cur:
                if last is None:
                    cur.execute("SELECT MAX(id) AS id FROM category_events")
                    # look back a bit, viewers skip what they already have
                    last = max(0, (cur.fetchone()["id"] or 0) - 20)
                rows, now = after(cur, last), db.get_state(cur, "last_seen")
        except (pymysql.Error, db.Busy) as e:
            print(f"live: {e!r}", flush=True)
            time.sleep(5)
            continue
        if rows or now != seen:
            last, seen = rows[-1]["id"] if rows else last, now
            for q in targets:
                try:
                    q.put_nowait((rows, seen))
                except queue.Full:
                    pass
        time.sleep(1)


def join():
    global running
    q = queue.Queue(maxsize=200)
    with lock:
        if len(viewers) >= most:
            return None
        viewers.add(q)
        if not running:
            running = True
            threading.Thread(target=watch, daemon=True).start()
    return q


def leave(q):
    with lock:
        viewers.discard(q)


def follow(q, last):
    # yields (new rows, seen), or None now and then to notice people who left
    try:
        with db.read() as cur:
            rows, seen = after(cur, last), db.get_state(cur, "last_seen")
        while True:
            rows = [r for r in rows if r["id"] > last]
            last = rows[-1]["id"] if rows else last
            yield rows, seen
            while True:
                try:
                    rows, seen = q.get(timeout=15)
                    break
                except queue.Empty:
                    yield None
    finally:
        leave(q)
