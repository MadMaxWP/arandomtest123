# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import queue
import re
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import requests
from requests_sse import EventSource

from ura import db, settings

stream_url = "https://stream.wikimedia.org/v2/stream/recentchange"
api_url = "https://en.wikipedia.org/w/api.php"
headers = {"User-Agent": settings.user_agent}
titles = {"Category:" + c: c for c in settings.categories}
moved = re.compile(r"^\[\[:(.+?)\]\] (added to|removed from) category")

alive = time.monotonic()


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        ok = time.monotonic() - alive < 300
        self.send_response(200 if ok else 503)
        self.end_headers()
        self.wfile.write(b"ok" if ok else b"stuck")

    def log_message(self, *args):
        pass


def number(url, name):
    value = parse_qs(urlparse(url).query).get(name, [""])[0]
    return int(value) if value.isdigit() and int(value) else None


def revisions(diffs):
    # the stream doesn't have the edit summary. entries are saved without it if this fails
    found = {}
    for i in range(0, len(diffs), 50):
        try:
            r = requests.get(api_url, headers=headers, timeout=10, params={
                "action": "query", "format": "json", "formatversion": 2, "prop": "revisions",
                "revids": "|".join(map(str, diffs[i:i + 50])), "rvprop": "ids|comment|userid",
            })
            r.raise_for_status()
            for page in r.json()["query"].get("pages", []):
                for rev in page.get("revisions", []):
                    found[rev["revid"]] = {
                        "page_id": page.get("pageid"), "actor_id": rev.get("userid") or None,
                        "comment": rev.get("comment", "").replace("\n", " ") or None,
                    }
        except (requests.RequestException, ValueError, KeyError) as e:
            print(f"no summaries: {e!r}", flush=True)
    return found


def entry(change):
    found = moved.match(change.get("comment", ""))
    if change.get("type") != "categorize" or change["title"] not in titles or change.get("bot") or not found:
        return None
    # the name can be hidden
    if not change.get("user"):
        return None
    url = change.get("notify_url") or ""
    return {
        "category": titles[change["title"]], "page_name": found[1], "actor": change["user"],
        "timestamp": datetime.fromtimestamp(change["timestamp"], timezone.utc).strftime("%Y%m%d%H%M%S"),
        "action": int(found[2] == "added to"), "diff": number(url, "diff"), "oldid": number(url, "oldid"),
        "page_id": None, "actor_id": None, "comment": None,
    }


def save(batch):
    rows = [row for row, _, _ in batch if row]
    # ask wikipedia before taking a connection, not while holding one
    extra = revisions(sorted({row["diff"] for row in rows if row["diff"]}))
    for row in rows:
        row.update(extra.get(row["diff"], {}))
    # the position moves together with the entries, so a crash can't skip an edit
    with db.write() as cur:
        if rows:
            cur.executemany(
                "INSERT IGNORE INTO category_events (category, page_id, page_name, actor, actor_id, timestamp, action, diff, oldid, comment) "
                "VALUES (%(category)s, %(page_id)s, %(page_name)s, %(actor)s, %(actor_id)s, %(timestamp)s, %(action)s, %(diff)s, %(oldid)s, %(comment)s)",
                rows,
            )
        points = [(row["timestamp"][:6], row["actor"], row["diff"]) for row in rows if not row["action"] and row["diff"]]
        if points:
            cur.executemany("INSERT IGNORE INTO leaderboard (month, actor, diff) VALUES (%s, %s, %s)", points)
        db.set_state(cur, "last_id", batch[-1][1])
        db.set_state(cur, "last_seen", batch[-1][2])


class Writer(threading.Thread):
    # saves right away. what comes in meanwhile goes together, with one connection
    def __init__(self):
        super().__init__(daemon=True)
        self.waiting = queue.Queue(maxsize=5000)
        self.error = None

    def run(self):
        done = False
        while not done:
            batch = [self.waiting.get()]
            while len(batch) < 500 and not self.waiting.empty():
                batch.append(self.waiting.get())
            if batch[-1] is None:
                done = batch.pop() is None
            try:
                if batch:
                    save(batch)
            except Exception as e:
                self.error = e
                return

    def add(self, *item):
        if self.error:
            raise self.error
        self.waiting.put(item, timeout=60)

    def finish(self):
        if self.is_alive():
            self.waiting.put(None, timeout=60)
            self.join(timeout=120)


def listen(last_id):
    global alive
    told = 0
    writer = Writer()
    writer.start()
    try:
        with EventSource(stream_url, latest_event_id=last_id, headers=headers, timeout=60, max_connect_retry=0) as stream:
            for event in stream:
                alive = time.monotonic()
                if event.type != "message" or not event.data:
                    continue
                try:
                    change = json.loads(event.data)
                except ValueError:
                    continue
                if change.get("wiki") != "enwiki" or change.get("namespace") != 14 or change["meta"]["domain"] == "canary":
                    continue
                row = entry(change)
                # without new entries, still note how far we are
                if row or time.monotonic() - told > 10:
                    seen = datetime.fromtimestamp(change["timestamp"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                    writer.add(row, event.last_event_id, seen)
                    told = time.monotonic()
    finally:
        writer.finish()
    if writer.error:
        raise writer.error


def main():
    global alive
    threading.Thread(target=HTTPServer(("0.0.0.0", 8000), Health).serve_forever, daemon=True).start()
    wait = 5
    while True:
        alive = started = time.monotonic()
        try:
            with db.write() as cur:
                last_id = db.get_state(cur, "last_id")
            listen(last_id)
        except Exception as e:
            print(f"connection lost: {e!r}", flush=True)
        if time.monotonic() - started > 60:
            wait = 5
        alive = time.monotonic()
        time.sleep(wait)
        wait = min(wait * 2, 120)


if __name__ == "__main__":
    main()
