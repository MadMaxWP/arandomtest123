# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import time

import requests

from ura import settings

kept = {}


def read(host, title, action="raw"):
    # a page as wikitext, or as html with action=render. asked for at most every 10 minutes, empty if there is no such page
    until, text = kept.get((host, title, action), (0, None))
    if until < time.monotonic():
        try:
            r = requests.get(f"https://{host}/w/index.php", headers={"User-Agent": settings.user_agent}, timeout=30, params={
                "title": title, "action": action,
            })
            if r.status_code != 404:
                r.raise_for_status()
        except requests.RequestException:
            if text is None:
                raise
            # better a bit old than nothing
            return text
        text = "" if r.status_code == 404 else r.content.decode()
        kept[host, title, action] = (time.monotonic() + 600, text)
    return text


def enwiki(title, action="raw"):
    return read("en.wikipedia.org", title, action)
