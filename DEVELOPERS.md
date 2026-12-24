# Developer and maintainer guide

## Structure

| Path | Contents |
| --- | --- |
| `ura/web` | the tool: Flask app, templates, live updates |
| `ura/tracker.py` | reads the event stream and saves category changes to ToolsDB |
| `ura/jobs` | bot jobs, started with `python -m ura.jobs <name>` |
| `ura/bot.py`, `ura/db.py`, `ura/settings.py` | bot login, connection pools, settings |
| `ura/drives.py` | points, leaderboard and awards of backlog drives |
| `sql/schema.sql` | database tables |
| `scripts/migrate.py` | one-time import of the old files |
| `toolforge.yaml`, `Procfile` | Toolforge components and their commands |

## Commands

Run these on Toolforge after `become arandomtest123`.

| Command | Purpose |
| --- | --- |
| `toolforge jobs list` | list running components and jobs |
| `toolforge jobs logs <name>` | show the log of `web`, `tracker` or a job |
| `toolforge jobs restart <name>` | restart `web` or `tracker`, or run a job now |
| `toolforge components deployment list` | list deployments |
| `toolforge components deployment create` | deploy `main` manually |
| `toolforge envvars list` | list envvars |
| `toolforge envvars create <name>` | set or change an envvar, asks for the value |
| `toolforge envvars delete <name>` | delete an envvar |

## Envvars

| Name | Purpose |
| --- | --- |
| `BOT_PASSWORD` | bot password of ARandomBot321 |
| `BOT_PASSWORD_NAME` | name of the bot password, the part after the `@` |
| `DRY_RUN` | with `1`, the bot logs what it would save and doesn't edit |

The `TOOL_*` envvars are set by Toolforge. Jobs read a changed value on their next run.

## Bot password

1. As ARandomBot321, create a password on [Special:BotPasswords](https://en.wikipedia.org/wiki/Special:BotPasswords) with the grants "High-volume (bot) access", "Edit existing pages" and "Create, edit, and move pages".
2. For a login like `ARandomBot321@toolforge`, set `BOT_PASSWORD` to the generated password and `BOT_PASSWORD_NAME` to `toolforge`, both without quotes.
3. Check it with `toolforge jobs restart leaderboard` and `toolforge jobs logs leaderboard`.

## Deployment

A push to `main` is checked and deployed by [GitHub Actions](https://github.com/MadMaxWP/arandomtest123/actions). Pull requests are only checked. Run `git pull --rebase` before pushing.

The repository secret `TOOLS_DEPLOY_TOKEN` holds the deploy token. To replace it, run `toolforge components deploy-token refresh` and update the secret.

To undo a deployment, revert the commit and push.

## Local setup

Requires Python 3.13 and MariaDB.

```bash
git clone https://github.com/MadMaxWP/arandomtest123.git
cd arandomtest123
python3.13 -m venv venv
. venv/bin/activate
pip install -r requirements.txt
```

Create a database:

```sql
CREATE DATABASE ura;
CREATE USER ura@localhost IDENTIFIED BY 'ura';
GRANT ALL ON ura.* TO ura@localhost;
```

Load the tables and start the tool on http://localhost:5000:

```bash
export URA_WRITE_HOST=localhost URA_READ_HOST=localhost URA_DATABASE=ura
export TOOL_TOOLSDB_USER=ura TOOL_TOOLSDB_PASSWORD=ura DRY_RUN=1
mariadb -u ura -pura ura < sql/schema.sql
flask --app ura.web.app run
```

`python -m ura.tracker` fills the tracker. The review search needs the wiki replicas and only works on Toolforge.

## Adding a job

Create `ura/jobs/<name>.py` with a `run()` function. Its return value is shown on the status page.

```python
# Authored by YourName (https://en.wikipedia.org/wiki/User:YourName)
# SPDX-License-Identifier: GPL-3.0-or-later
from ura import bot, db


def run():
    with db.read() as cur:
        cur.execute("SELECT list, COUNT(*) AS n FROM unref_pages GROUP BY list ORDER BY list")
        rows = cur.fetchall()
    text = "\n".join(f"* unref{row['list']}: {row['n']}" for row in rows)
    page = bot.pywikibot.Page(bot.enwiki(), "User:ARandomBot321/listsizes")
    bot.save(page, text, "Update list sizes")
    return f"{len(rows)} lists"
```

Register it in:

1. `load()` in `ura/jobs/__main__.py`
2. `Procfile`: `listsizes: python -m ura.jobs listsizes`
3. `toolforge.yaml`, as a copy of the `statupdate` component with its own `command` and `schedule`
4. `schedule` in `ura/web/app.py` and the links in `status.html`, for the status page

Use `bot.save()` and `bot.move()` for edits, they respect `DRY_RUN`. Test with `DRY_RUN=1 python -m ura.jobs listsizes`.

## Database

`db.read()` uses the read-only host and `db.write()` the primary. Each pool has up to 5 connections, and changes are committed at the end of the `with` block. `db.enwiki()` connects to the wiki replicas.

| Table | Contents |
| --- | --- |
| `category_events` | category changes from the tracker |
| `leaderboard` | edits that count for the leaderboard |
| `unref_pages` | pages on the unref lists |
| `link_templates` | templates that count as a source, from `User:ARandomName123/templatelist` |
| `state` | tracker position and last archived month |
| `job_runs` | job runs of the last 90 days |

New tables go in `sql/schema.sql` and are created by hand with `sql tools`.

## Backlog drives

Everything about a drive is in `drive` in `ura/settings.py`. A change is live after a push.

| Setting | Value |
| --- | --- |
| `active` | `True` during a drive. With `False` the bot doesn't run and the tool says that no drive is running |
| `bot` | `False` stops only the bot, the leaderboard in the tool keeps counting |
| `tag` | month and year, for example `NOV26` |
| `category_count` | total on [Category:Articles lacking sources](https://en.wikipedia.org/wiki/Category:Articles_lacking_sources) at the start |
| `total_count` | sum of the last row of [URAstats Data](https://commons.wikimedia.org/wiki/Data:URAstats_Data.tab) at the start |
| `start`, `end`, `page`, `participants`, `reviews`, `leaderboard`, `adjustments`, `progress`, `total_progress` | dates and pages, only if they differ from the usual ones |

These pages have to exist:

* the pages in `participants` and `reviews`
* the pages in `progress` and `total_progress`, each with a table that ends in `|}`

The bot creates the pages in `leaderboard` and `adjustments`. It goes on for 14 days after the end, for late reviews. Set `active` to `False` after that. Past drives stay available in the tool.

**Points**: a page with the tag in the edit summary is one point, a rejected one is taken off again, and a review is half a point. Only users on the participants page count. That can be a normal page with a list of users or a mass message list, with links to user or talk pages.

### Sending the awards

`/drive/awards?drive=NOV26` has the barnstars of a drive, `&format=json` has them for scripts. This one sends them from your own account with [Pywikibot](https://www.mediawiki.org/wiki/Manual:Pywikibot). With `send = False` it only shows who would get one. Users who already have the message are skipped, so it can be started again.

```python
import pywikibot
import requests

drive = "NOV26"
send = False

site = pywikibot.Site("en", "wikipedia")
url = f"https://arandomtest123.toolforge.org/drive/awards?drive={drive}&format=json"
data = requests.get(url, headers={"User-Agent": "URA awards script"}, timeout=300).json()
if data.get("drive") != drive or data["state"] != "ended":
    raise SystemExit(f"no finished drive {drive}: {data.get('error') or data['state']}")

heading = f"== {data['title']} =="
for award in data["awards"]:
    user = pywikibot.User(site, award["user"])
    try:
        talk = user.getUserTalkPage()
        if talk.isRedirectPage():
            talk = talk.getRedirectTarget()
        if not user.isRegistered() or heading in talk.text:
            print("skipped", award["user"])
            continue
        print(award["rank"], award["user"], award["total"], ", ".join(award["images"]))
        if send:
            talk.text = f"{talk.text.rstrip()}\n\n{heading}\n{award['text']}".strip()
            talk.save(summary=data["title"], minor=False)
    except pywikibot.exceptions.Error as e:
        print("failed", award["user"], e)
```

## Troubleshooting

| Problem | Solution |
| --- | --- |
| job failed | check `toolforge jobs logs <name>`, then restart it |
| login error in the log | create a new bot password |
| job is ok but the bot doesn't edit | delete the envvar `DRY_RUN`, and check `active` and `bot` for a drive |
| tracker is behind | restart `tracker`, it continues where it stopped |
| deployment fails with 403 | update the secret `TOOLS_DEPLOY_TOKEN` |
