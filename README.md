# arandomtest123

A website and a bot for [WikiProject Unreferenced articles](https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Unreferenced_articles) on the English Wikipedia.

Website: https://arandomtest123.toolforge.org

## What it does

**The website**

| Page | What it shows |
| --- | --- |
| Review | edits from a backlog drive that nobody has reviewed yet |
| Tracker | pages added to and removed from the unreferenced categories, live |
| Archive | the tracker for past months |
| Status | when each part ran last, and if it worked |

**The bot**, [ARandomBot321](https://en.wikipedia.org/wiki/User:ARandomBot321)

| Job | What it does | When (UTC) |
| --- | --- | --- |
| `leaderboard` | updates the [monthly](https://en.wikipedia.org/wiki/User:ARandomBot321/URAleaderboard) and [yearly](https://en.wikipedia.org/wiki/User:ARandomBot321/URAyearly) leaderboard | every hour, at :28 |
| `unrefupdate` | updates the lists `User:ARandomName123/unref1` to `unref8` | 21:00 |
| `statupdate` | adds the numbers of the day to [URAstats Data](https://commons.wikimedia.org/wiki/Data:URAstats_Data.tab) on Commons | 00:00 |
| `wpnstatupdate` | the same for [Notability statistics](https://commons.wikimedia.org/wiki/Data:Notability_statistics_data.tab) | 00:53 |
| `drive` | updates the progress and adjustments pages, only during a backlog drive | 01:30 |

**The tracker** runs all the time. It watches Wikipedia's live feed and writes every change to the database. The website and the leaderboard read from there. Nobody has to have the website open for any of this.

## Maintainers and developers

[DEVELOPERS.md](DEVELOPERS.md) has the commands, the bot password and settings, what to do for a backlog drive, and how to change the code.

## Folders

| Folder | What is in it |
| --- | --- |
| `ura/web` | the website |
| `ura/jobs` | the bot jobs |
| `ura` | the tracker, settings, database and bot login |
| `sql` | the database tables |
| `scripts` | the one-time move of the old files to the database |

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).

Brought to you by [ARandomName123](https://en.wikipedia.org/wiki/User:ARandomName123) and [Max](https://meta.wikimedia.org/wiki/User:Max), with some SQL and PetScan queries from [SunloungerFrog](https://en.wikipedia.org/wiki/User:SunloungerFrog).
