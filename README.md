# arandomtest123

Tools and bot jobs for [WikiProject Unreferenced articles](https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Unreferenced_articles).

https://arandomtest123.toolforge.org

## Files

* `ura/web`: the website
* `ura/jobs`: the bot jobs, started with `python -m ura.jobs <name>`
* `ura/tracker.py`: follows the two categories in the event stream
* `ura/settings.py`, `ura/db.py`, `ura/bot.py`: hosts and drive settings, ToolsDB, bot login
* `sql/schema.sql`: the tables
* `scripts/migrate.py`: copied the old files to ToolsDB

## Working on it

[docs/developers.md](docs/developers.md) has how to run it, how to add a job or a page, and what to change for a new backlog drive.

## Envvars

* `BOT_PASSWORD`: password of ARandomBot321
* `BOT_PASSWORD_NAME`: the part after the @, if it is a bot password
* `DRY_RUN`: with `1` the bot only prints what it would save

## Deploy

Every push to `main` is deployed. The repo needs the secret `TOOLS_DEPLOY_TOKEN`, from `toolforge components deploy-token create`.

## License

GPL-3.0-or-later. Brought to you by [ARandomName123](https://en.wikipedia.org/wiki/User:ARandomName123) and [Max](https://meta.wikimedia.org/wiki/User:Max), with SQL and PetScan queries from [SunloungerFrog](https://en.wikipedia.org/wiki/User:SunloungerFrog).
