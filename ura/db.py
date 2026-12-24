# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import configparser
import os
import threading
import time
from contextlib import contextmanager

import pymysql

from ura import settings

size = 5
idle_seconds = 10


class Busy(Exception):
    pass


def login(kind):
    user, password = os.environ.get(f"TOOL_{kind}_USER"), os.environ.get(f"TOOL_{kind}_PASSWORD")
    if not user:
        # only the bastion has this file
        cnf = configparser.ConfigParser()
        cnf.read(os.path.expanduser("~/replica.my.cnf"))
        user, password = (cnf["client"][k].strip("'\"") for k in ("user", "password"))
    return {"user": user, "password": password}


def connect(host, database, kind="TOOLSDB", timeout=30):
    return pymysql.connect(
        host=host, database=database, charset="utf8mb4", autocommit=False, connect_timeout=10,
        read_timeout=timeout, write_timeout=timeout, **login(kind),
    )


class Pool:
    # connections open when needed, come back here after use and close when nobody wants them
    def __init__(self, host):
        self.host = host
        self.free = []
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(size)
        self.cleaner = None

    def take(self):
        while True:
            with self.lock:
                if not self.free:
                    break
                conn, since = self.free.pop()
            try:
                if time.monotonic() - since > 1:
                    conn.ping(reconnect=False)
                return conn
            except pymysql.Error:
                close(conn)
        return connect(self.host, settings.database)

    def give(self, conn):
        with self.lock:
            self.free.append((conn, time.monotonic()))
            if not self.cleaner:
                self.cleaner = threading.Thread(target=self.clean, daemon=True)
                self.cleaner.start()

    def clean(self):
        while True:
            time.sleep(2)
            limit = time.monotonic() - idle_seconds
            with self.lock:
                old = [c for c, since in self.free if since < limit]
                self.free = [x for x in self.free if x[1] >= limit]
                done = not self.free
                if done:
                    self.cleaner = None
            for conn in old:
                close(conn)
            if done:
                return

    @contextmanager
    def cursor(self):
        if not self.slots.acquire(timeout=10):
            raise Busy("all database connections are in use")
        conn = None
        try:
            conn = self.take()
            with conn.cursor(pymysql.cursors.DictCursor) as cur:
                yield cur
            conn.commit()
        except BaseException:
            if conn:
                close(conn)
            raise
        else:
            self.give(conn)
        finally:
            self.slots.release()


def close(conn):
    try:
        conn.close()
    except Exception:
        pass


read = Pool(settings.read_host).cursor
write = Pool(settings.write_host).cursor


@contextmanager
def enwiki(jobs=False):
    # the replicas want no idle connections at all
    host = settings.wiki_jobs_host if jobs else settings.wiki_host
    conn = connect(host, "enwiki_p", "REPLICA", 900 if jobs else 60)
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            yield cur
    finally:
        close(conn)


def get_state(cur, name):
    cur.execute("SELECT value FROM state WHERE name = %s", (name,))
    row = cur.fetchone()
    return row["value"] if row else None


def set_state(cur, name, value):
    cur.execute("INSERT INTO state (name, value) VALUES (%s, %s) ON DUPLICATE KEY UPDATE value = VALUES(value)", (name, value))
