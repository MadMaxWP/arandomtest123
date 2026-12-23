# Working on the code

## Run it on your computer

You need Python 3.13 and MariaDB.

```bash
git clone https://github.com/MadMaxWP/arandomtest123.git
cd arandomtest123
python3.13 -m venv venv
. venv/bin/activate
pip install -r requirements.txt
```

Make a database, as a MariaDB admin:

```sql
CREATE DATABASE ura;
CREATE USER ura@localhost IDENTIFIED BY 'ura';
GRANT ALL ON ura.* TO ura@localhost;
```

Then:

```bash
export URA_WRITE_HOST=localhost URA_READ_HOST=localhost URA_DATABASE=ura
export TOOL_TOOLSDB_USER=ura TOOL_TOOLSDB_PASSWORD=ura DRY_RUN=1
mariadb -u ura -pura ura < sql/schema.sql
flask --app ura.web.app run
```

The site is on http://localhost:5000. Run `python -m ura.tracker` in a second terminal, with the same exports, to get entries. Searching on the review page needs the wiki replicas, so that only works on Toolforge.

## Add a bot job

A job is a file with a `run()` function. It returns a short note for the status page. If it raises an error, the run is marked as failed and Toolforge sends a mail.

As an example, a job that puts the length of the unref lists on a page. In `ura/jobs/listsizes.py`:

```python
# by YourName
# license: GPL-3.0-or-later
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

Then add its name in four places:

1. `ura/jobs/__main__.py`, in `load()`:

   ```python
   if name == "listsizes":
       from ura.jobs import listsizes
       return listsizes.run
   ```

2. `Procfile`:

   ```
   listsizes: python -m ura.jobs listsizes
   ```

3. `toolforge.yaml`, under `components`:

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

4. `ura/web/app.py`, in `schedule`, so it shows up on the status page:

   ```python
   "listsizes": "every day",
   ```

Try it with `DRY_RUN=1 python -m ura.jobs listsizes`. It prints what it would save and doesn't edit.

Some rules for jobs:

* Save with `bot.save()` and move with `bot.move()`. Calling `page.save()` ignores `DRY_RUN`.
* Collect everything first and save at the end, so an error doesn't leave half a page.
* A job can be started twice. Check if the work is already done.
* A new kind of edit may need approval at [Wikipedia:Bots/Requests for approval](https://en.wikipedia.org/wiki/Wikipedia:Bots/Requests_for_approval).

To remove a job, take it out of the same four places. To change when it runs, change `schedule` in `toolforge.yaml`. Times are UTC.

## Add a page to the site

Add a route in `ura/web/app.py` and a template in `ura/web/templates` that extends `base.html`, with the blocks `heading` and `main`. For the menu, add the function name and the title to the list in `base.html`. Styles are Bootstrap 3.3.7.

## Database

```python
with db.read() as cur:
    cur.execute("SELECT ...", (value,))
    rows = cur.fetchall()
```

* `db.read()` uses the read only host, `db.write()` the main one. Both commit at the end of the block and roll back on an error.
* Each has at most 5 connections. Get data from the web before the block, not inside it.
* `db.enwiki()` is for the wiki replicas, `db.enwiki(jobs=True)` for slow queries in jobs.
* New tables go in `sql/schema.sql`. Pushing doesn't create them, do that by hand on Toolforge after `become arandomtest123` and `sql tools`.

| Table | What is in it |
| --- | --- |
| `category_events` | everything the tracker saw |
| `leaderboard` | one row for each edit that counts |
| `unref_pages` | the unref lists |
| `link_templates` | templates that count as a source |
| `state` | how far the tracker is, last archived month |
| `job_runs` | job runs of the last 90 days |

## Start a new backlog drive

Before the drive, change `tag`, `category_count` and `total_count` in `ura/settings.py`. The counts are the numbers on the first day. These pages have to exist, for NOV26 for example:

* `Wikipedia:WikiProject Unreferenced articles/Backlog drives/November 2026/Participants` and `/Reviews`
* `User:ARandomBot321/NOV26/progress` and `/totalprogress`, each with a table that ends in `|}`

The review page finds drives by itself, from the pages that end in `/Reviews`. A new one can take an hour to show up.

## Deploy and look at it

A push to `main` runs a check and deploys. On Toolforge, after `become arandomtest123`:

```bash
toolforge components deployment list
toolforge jobs list
toolforge jobs logs tracker
```

If something is wrong, revert the commit and push.
