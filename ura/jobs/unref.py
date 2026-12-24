# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123), with help from ChatGPT
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# Some SQL queries by SunloungerFrog (https://en.wikipedia.org/wiki/User:SunloungerFrog)
# SPDX-License-Identifier: GPL-3.0-or-later
import re
from datetime import datetime, timedelta, timezone

from ura import bot, db, settings
# after bot, that one sets up pywikibot
from pywikibot import pagegenerators

from ura.jobs.refs import has_references

lists = range(1, 9)
newest = 8
trusted = {settings.owner, settings.bot}

# pages with their last edit on the day before yesterday
edited = """
SELECT CONVERT(page_title USING utf8mb4) AS title
FROM revision
JOIN page ON page_id = rev_page AND page_latest = rev_id
WHERE rev_timestamp >= %s AND rev_timestamp < %s
  AND page_namespace = 0 AND page_is_redirect = 0
ORDER BY rev_timestamp DESC
"""


def list_page(site, number):
    return bot.pywikibot.Page(site, f"User:{settings.owner}/unref{number}")


def link_templates(site):
    # the list is edited on the wiki. an edit by someone else is ignored until the owner saves again
    page = bot.pywikibot.Page(site, f"User:{settings.owner}/templatelist")
    with db.read() as cur:
        cur.execute("SELECT name FROM link_templates")
        known = {row["name"] for row in cur.fetchall()}
    if page.exists() and page.latest_revision.user in trusted:
        names = {x.strip() for x in re.sub(r"</?pre>", "", page.text).splitlines() if x.strip()}
        if len(names) > len(known) / 2 and names != known:
            with db.write() as cur:
                cur.executemany("DELETE FROM link_templates WHERE name = %s", [(n,) for n in known - names])
                cur.executemany("INSERT IGNORE INTO link_templates (name) VALUES (%s)", [(n,) for n in sorted(names - known)])
            known = names
    if not known:
        raise RuntimeError("the list of link templates is empty")
    return {name.upper() for name in known}


def unsourced(page, templates, skip):
    title = page.title()
    return (
        title not in skip and page.exists() and not has_references(page.text, templates)
        and not title.lower().startswith(("index of", "bibliography")) and not page.isDisambig()
    )


def store(number, titles):
    if settings.dry_run:
        return
    with db.write() as cur:
        cur.execute("DELETE FROM unref_pages WHERE list = %s", (number,))
        cur.executemany("INSERT IGNORE INTO unref_pages (list, title) VALUES (%s, %s)", [(number, t) for t in titles])


def wikitext(titles):
    return "\n".join(f"*[[{t}]]" for t in titles)


def cull(site, number, templates, skip):
    # an error stops the job before the save, half a list never gets to the wiki
    page = list_page(site, number)
    linked = pagegenerators.RedirectFilterPageGenerator(page.linkedPages(), no_redirects=True)
    keep, gone = [], 0
    for p in pagegenerators.PreloadingGenerator(linked, quiet=True):
        if not p.exists():
            gone += 1
        elif unsourced(p, templates, skip):
            keep.append(p.title())
    bot.save(page, wikitext(keep), f"cull, {len(keep)} remaining (via PWB), {gone} redlinks removed.")
    store(number, keep)
    return keep


def add(site, found, templates, skip):
    today = datetime.now(timezone.utc).date()
    first, last = (f"{today - timedelta(days=d):%Y%m%d}000000" for d in (2, 1))
    with db.enwiki(jobs=True) as cur:
        cur.execute(edited, (first, last))
        titles = [row["title"].replace("_", " ") for row in cur.fetchall()]
    have = {t for pages in found.values() for t in pages}
    new = []
    for p in pagegenerators.PreloadingGenerator((bot.pywikibot.Page(site, t) for t in titles), quiet=True):
        if p.title() not in have and not p.isRedirectPage() and unsourced(p, templates, skip):
            new.append(p.title())
            have.add(p.title())
    full = found[newest] + new
    bot.save(list_page(site, newest), wikitext(full), f"add, {len(titles)} total checked, {len(new)} articles added.")
    store(newest, full)
    return new


def run():
    site = bot.enwiki()
    templates = link_templates(site)
    skip = {p.title() for p in bot.pywikibot.Page(site, f"User:{settings.owner}/unrefwhitelist").linkedPages()}
    found = {n: cull(site, n, templates, skip) for n in lists}
    # the newest list can only have what isn't in the others
    others = {t for n in lists if n != newest for t in found[n]}
    found[newest] = [t for t in found[newest] if t not in others]
    new = add(site, found, templates, skip)
    return f"{sum(len(x) for x in found.values()) + len(new)} pages, {len(new)} new"
