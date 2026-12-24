# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import os
import re

from ura import settings


def from_git():
    # commit for the footer, the build keeps .git in the image
    git = os.path.join(settings.root, ".git")
    try:
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
        if not head.startswith("ref: "):
            return head
        ref = head[5:]
        path = os.path.join(git, ref)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return f.read().strip()
        with open(os.path.join(git, "packed-refs"), encoding="utf-8") as f:
            for line in f:
                if line.strip().endswith(" " + ref):
                    return line.split()[0]
    except OSError:
        pass
    return ""


def find():
    found = (os.environ.get("URA_COMMIT") or "").strip() or from_git()
    return found if re.fullmatch(r"[0-9a-f]{7,40}", found) else ""


_commit = find()


def commit():
    return _commit
