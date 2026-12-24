# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import os
import tempfile

from ura import settings

# nothing on nfs, the login comes from envvars. pywikibot only uses the folder if it has a user-config.py
home = tempfile.mkdtemp(prefix="pywikibot-")
open(os.path.join(home, "user-config.py"), "w").close()
os.environ["PYWIKIBOT_DIR"] = home
os.environ["PYWIKIBOT_NO_USER_CONFIG"] = "2"

import pywikibot  # noqa: E402
from pywikibot import config  # noqa: E402

config.usernames["wikipedia"]["en"] = settings.bot
config.usernames["commons"]["commons"] = settings.bot
config.user_agent_description = "https://arandomtest123.toolforge.org"

if os.environ.get("BOT_PASSWORD"):
    secret = os.environ["BOT_PASSWORD"]
    name = os.environ.get("BOT_PASSWORD_NAME")
    config.password_file = os.path.join(home, "password")
    with open(os.open(config.password_file, os.O_CREAT | os.O_WRONLY, 0o600), "w", encoding="utf-8") as f:
        f.write(f"({settings.bot!r}, BotPassword({name!r}, {secret!r}))" if name else f"({settings.bot!r}, {secret!r})")


def enwiki():
    return pywikibot.Site("en", "wikipedia")


def commons():
    return pywikibot.Site("commons", "commons")


def save(page, text, summary):
    if page.exists() and page.text == text:
        return
    if settings.dry_run:
        print(f"would save {page.title()}, {len(text)} characters: {summary}", flush=True)
        return
    page.text = text
    page.save(summary=summary)


def move(page, title, summary):
    if settings.dry_run:
        print(f"would move {page.title()} to {title}", flush=True)
        return
    page.move(title, summary=summary, movetalk=True, noredirect=False, movesubpages=False)
