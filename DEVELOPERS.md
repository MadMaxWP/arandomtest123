# For maintainers and developers

* [Looking after the live tool](#looking-after-the-live-tool): commands, bot password, settings, backlog drives, and what to do when something breaks.
* [Changing the code](#changing-the-code): running it on your computer, adding a job or a page, the database.

## How the parts fit together

```
Wikipedia's live feed -> tracker -> database -> website
                                            -> bot jobs -> wiki pages
```

* `ura/tracker.py` writes changes to the database, all day.
* `ura/web` shows them.
* `ura/jobs` has the bot jobs. Each one starts at its own time, does its work and stops.

## Looking after the live tool

### Get in

```bash
ssh YOUR-SHELL-NAME@login.toolforge.org
become arandomtest123
```

All `toolforge` commands below are for after `become`.

### Is everything fine?

Open https://arandomtest123.toolforge.org/status first. The tracker should be updated a moment ago, and every job should say "ok".

To see more:

| Command | What it does |
| --- | --- |
| `toolforge jobs list` | shows the website, the tracker and all jobs |
| `toolforge jobs logs tracker` | shows what the tracker printed |
| `toolforge jobs logs leaderboard` | the same for a job, use any job name |
| `toolforge jobs restart tracker` | restarts the tracker, nothing gets lost |
| `toolforge jobs restart web` | restarts the website |
| `toolforge jobs restart leaderboard` | runs a job now instead of waiting for its time |
| `toolforge components deployment list` | shows the last deploys |
| `toolforge components deployment create` | deploys what is on GitHub now |

The job names are `leaderboard`, `unrefupdate`, `statupdate`, `wpnstatupdate` and `drive`.

### Settings on Toolforge

Passwords and switches are not in the code. Toolforge keeps them as envvars, which are named values that the tool can read when it starts.

| Name | What it is | Who sets it |
| --- | --- | --- |
| `BOT_PASSWORD` | password of the bot | you |
| `BOT_PASSWORD_NAME` | name of the bot password, see below | you |
| `DRY_RUN` | set to `1`, the bot only prints what it would save and doesn't edit | you, only for tests |
| `TOOL_TOOLSDB_USER`, `TOOL_TOOLSDB_PASSWORD` | login for our database | Toolforge, leave it |
| `TOOL_REPLICA_USER`, `TOOL_REPLICA_PASSWORD` | login for the copy of the Wikipedia database | Toolforge, leave it |
| `TOOL_DEPLOY_TOKEN` | belongs to the deploys | leave it |

| Command | What it does |
| --- | --- |
| `toolforge envvars list` | shows them all, with the values |
| `toolforge envvars create NAME` | sets one, or changes it. It asks for the value |
| `toolforge envvars delete NAME` | removes one |

Jobs use a new value the next time they run.

### Bot password

The bot logs in with a bot password, not with the normal password of the account. To make a new one:

1. Log in on Wikipedia as ARandomBot321 and open [Special:BotPasswords](https://en.wikipedia.org/wiki/Special:BotPasswords).
2. Type a name, for example `toolforge`, and press Create.
3. Tick "High-volume (bot) access", "Edit existing pages" and "Create, edit, and move pages", and save.
4. Wikipedia shows a login like `ARandomBot321@toolforge` and a long password. The password is shown only once.
5. On Toolforge, run this and paste the long password when it asks:

   ```bash
   toolforge envvars create BOT_PASSWORD
   ```

6. Run this and type only the part after the `@`, here `toolforge`:

   ```bash
   toolforge envvars create BOT_PASSWORD_NAME
   ```

7. Check that it works:

   ```bash
   toolforge jobs restart leaderboard
   toolforge jobs logs leaderboard
   ```

Type the values without quotes. The same password works on Commons.

### Test without editing

```bash
toolforge envvars create DRY_RUN 1
toolforge jobs restart leaderboard
toolforge jobs logs leaderboard
```

The log says "would save" for every page. To turn it off:

```bash
toolforge envvars delete DRY_RUN
```

A job still says "ok" on the status page during a test. A test doesn't check the bot password.

### Before a backlog drive

1. Make these pages on Wikipedia. The examples are for November 2026, so the tag is `NOV26`:
   * `Wikipedia:WikiProject Unreferenced articles/Backlog drives/November 2026/Participants`
   * `Wikipedia:WikiProject Unreferenced articles/Backlog drives/November 2026/Reviews`
   * `User:ARandomBot321/NOV26/progress`
   * `User:ARandomBot321/NOV26/totalprogress`

   The last two need a table that ends with `|}`. Copy them from the drive before.

2. Change these in [ura/settings.py](ura/settings.py) and push:

   | Name | What to write | Where to find it |
   | --- | --- | --- |
   | `tag` | month and year, like `NOV26` | |
   | `category_count` | unreferenced articles on the first day | the total on [Category:Articles lacking sources](https://en.wikipedia.org/wiki/Category:Articles_lacking_sources) |
   | `total_count` | the wider count on the first day | the last row of [URAstats Data](https://commons.wikimedia.org/wiki/Data:URAstats_Data.tab), all numbers added up |

The two counts are the starting point. Every day the bot writes the new number next to them, so people can see how much was done. If you forget this step, the progress pages don't get updated.

The review page doesn't need any of it. It shows every drive that has a `/Reviews` page. A new one can take an hour to show up.

### Deploys

Every push to `main` on GitHub goes live by itself, in a few minutes. See how it went under [Actions](https://github.com/MadMaxWP/arandomtest123/actions).

GitHub needs a token for that. It is saved in the repo under Settings, Secrets and variables, Actions, as `TOOLS_DEPLOY_TOKEN`. If it stops working:

```bash
toolforge components deploy-token refresh
```

Put the new token there. The old one stops working right away.

### When something is wrong

| What you see | What to do |
| --- | --- |
| a job says "failed" | read `toolforge jobs logs NAME`, then `toolforge jobs restart NAME` |
| the log has a login or password error | make a new bot password, see above |
| jobs say "ok" but the bot doesn't edit | look for `DRY_RUN` in `toolforge envvars list` and delete it |
| the tracker is behind | `toolforge jobs restart tracker`, it catches up by itself |
| the website is down | `toolforge jobs logs web`, then `toolforge jobs restart web` |
| it broke after a push | revert that commit on GitHub, the old version goes live again |
| the deploy fails with error 403 | the token on GitHub is missing or old, see Deploys |

## Changing the code

### Make a change

Somebody else may have pushed since you last looked, so get the newest code first:

```bash
git clone https://github.com/MadMaxWP/arandomtest123.git
```

or, if you have it already:

```bash
git pull --rebase
```

Then change, commit, and pull once more before you push:

```bash
git add FILE
git commit -m "say what the change does"
git pull --rebase
git push
```

A push to `main` goes live by itself. A pull request is only checked, and goes live when it is merged.

### Run it on your computer

You need Python 3.13 and MariaDB.

1. Install what the code needs, in the folder of the repo:

   ```bash
   python3.13 -m venv venv
   . venv/bin/activate
   pip install -r requirements.txt
   ```

2. Make an empty database. Run this in MariaDB as admin:

   ```sql
   CREATE DATABASE ura;
   CREATE USER ura@localhost IDENTIFIED BY 'ura';
   GRANT ALL ON ura.* TO ura@localhost;
   ```

3. Tell the code to use it, and make the tables. `DRY_RUN=1` keeps the bot from editing:

   ```bash
   export URA_WRITE_HOST=localhost URA_READ_HOST=localhost URA_DATABASE=ura
   export TOOL_TOOLSDB_USER=ura TOOL_TOOLSDB_PASSWORD=ura DRY_RUN=1
   mariadb -u ura -pura ura < sql/schema.sql
   ```

4. Start the website and open http://localhost:5000:

   ```bash
   flask --app ura.web.app run
   ```

The tracker page is empty at first. To fill it, open a second terminal, repeat the `. venv/bin/activate` and `export` lines, and run `python -m ura.tracker`.

Searching on the review page only works on Toolforge, because it needs the copy of the Wikipedia database there.

### Add a bot job

A job is a file in `ura/jobs` with a function called `run`. What it returns is shown on the status page. If there is an error, the status page says "failed" and Toolforge sends a mail to the maintainers.

This example counts the pages on each unref list and saves the result on a wiki page. The file is `ura/jobs/listsizes.py`:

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

Now add its name in four places.

1. `ura/jobs/__main__.py`, inside `load()`, so it can be started:

   ```python
   if name == "listsizes":
       from ura.jobs import listsizes
       return listsizes.run
   ```

2. `Procfile`, so Toolforge knows the command:

   ```
   listsizes: python -m ura.jobs listsizes
   ```

3. `toolforge.yaml`, under `components`, so it runs on time. This one runs every day at 02:15 UTC:

   ```yaml
     listsizes:
       component_type: scheduled
       build:
         reuse_from: web
       run:
         command: listsizes
         schedule: "15 2 * * *"
         cpu: "0.5"
         memory: 512Mi
         timeout: 3600
         mount: none
         emails: onfailure
   ```

4. `ura/web/app.py`, in `schedule`, so the status page shows it:

   ```python
   "listsizes": "every day",
   ```

Try it. With `DRY_RUN=1` it prints what it would save and doesn't edit:

```bash
DRY_RUN=1 python -m ura.jobs listsizes
```

* Save with `bot.save()` and move with `bot.move()`. `page.save()` would edit even with `DRY_RUN`.
* Collect everything first and save at the end, so an error never leaves half a page on the wiki.

To remove a job, take it out of the same four places and delete its file. To run it at another time, change `schedule` in `toolforge.yaml`. The five parts are minute, hour, day, month and weekday, in UTC.

### Add a page to the site

1. Add a function with `@app.route(...)` in `ura/web/app.py`. The one for `/status` is a short example.
2. Add a template in `ura/web/templates`. Start with `{% extends "base.html" %}` and fill the blocks `heading` and `main`.
3. To have it in the menu, add the function name and the title to the list in `base.html`.

The styles are from [Bootstrap 3.3.7](https://getbootstrap.com/docs/3.3/).

### Use the database

```python
with db.read() as cur:
    cur.execute("SELECT ...", (value,))
    rows = cur.fetchall()
```

* `db.read()` is for reading, `db.write()` for changes. A change is saved at the end of the `with` block, or not at all if there was an error.
* At most 5 connections are open at once for each. Download things before the block, not inside it.
* `db.enwiki()` reads the copy of the Wikipedia database. Use `db.enwiki(jobs=True)` for slow queries in jobs.
* Add new tables to `sql/schema.sql`. A push doesn't create them. On Toolforge, run `become arandomtest123`, then `sql tools`, and paste the new part after `USE s55758__uratools_p;`.

| Table | What is in it |
| --- | --- |
| `category_events` | everything the tracker saw |
| `leaderboard` | one row for each edit that counts for the leaderboard |
| `unref_pages` | the pages on the unref lists |
| `link_templates` | templates that count as a source, from `User:ARandomName123/templatelist` |
| `state` | how far the tracker got, and the last archived month |
| `job_runs` | job runs of the last 90 days |
