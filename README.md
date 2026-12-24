# arandomtest123

Tool and bot for [WikiProject Unreferenced articles](https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Unreferenced_articles) on the English Wikipedia.

https://arandomtest123.toolforge.org

## Tool

| Page | Shows |
| --- | --- |
| Review | backlog drive edits that still need a review |
| Tracker | pages added to and removed from the unreferenced categories, live |
| Leaderboard | pages taken out of the categories, by user, for a month or a year |
| Lists | articles without references that the bot found |
| Statistics | daily numbers for unreferenced articles and notability |
| Drive | leaderboard, progress and awards of a backlog drive |
| Archive | the tracker for past months |
| Status | last run of the tracker and each bot job |

## JSON

Add `format=json` to any page, or use its JSON button. Filters work the same way.

| URL | Returns |
| --- | --- |
| `/leaderboard?period=DEC26&format=json` | leaderboard of a month, or of a year with `period=2026` |
| `/lists?format=json`, `/lists/4?format=json` | size of all lists, articles on one list |
| `/statistics?format=json` | all daily numbers |
| `/drive?drive=NOV26&format=json` | points of all participants of a drive |
| `/drive/awards?drive=NOV26&format=json` | users who get an award, with the barnstar as wikitext |
| `/drive/progress?drive=NOV26&format=json` | daily numbers of a drive |
| `/tracker?user=&show=removed&page=1&format=json` | current month, 100 entries a page |
| `/archive?format=json`, `/archive/DEC26?format=json` | totals of all months, entries of one month |
| `/review?drive=NOV26&user=&format=json` | edits that still need a review |
| `/status?format=json` | last run of the tracker and each bot job |

`/drive` and `/drive/awards` also have `format=wikitext`.

Times are UTC. Errors return `{"error": "..."}` with a 4xx or 5xx status.

## Bot

[ARandomBot321](https://en.wikipedia.org/wiki/User:ARandomBot321) runs these jobs. Times are UTC.

| Job | Updates | Runs |
| --- | --- | --- |
| `leaderboard` | [monthly](https://en.wikipedia.org/wiki/User:ARandomBot321/URAleaderboard) and [yearly](https://en.wikipedia.org/wiki/User:ARandomBot321/URAyearly) leaderboard | hourly at :28 |
| `unrefupdate` | lists `User:ARandomName123/unref1` to `unref8` | daily at 21:00 |
| `statupdate` | [URAstats Data](https://commons.wikimedia.org/wiki/Data:URAstats_Data.tab) on Commons | daily at 00:00 |
| `wpnstatupdate` | [Notability statistics](https://commons.wikimedia.org/wiki/Data:Notability_statistics_data.tab) on Commons | daily at 00:53 |
| `drive` | progress and adjustments pages of a backlog drive | daily at 01:30, during a drive |
| `driveleaderboard` | leaderboard of a backlog drive | hourly at :43, during a drive |

## Development

See [DEVELOPERS.md](DEVELOPERS.md) for setup, configuration, deployment and maintenance.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).

Brought to you by [ARandomName123](https://en.wikipedia.org/wiki/User:ARandomName123) and [Max](https://meta.wikimedia.org/wiki/User:Max), with some SQL and PetScan queries from [SunloungerFrog](https://en.wikipedia.org/wiki/User:SunloungerFrog).

The logo is [Question book magnify2.svg](https://commons.wikimedia.org/wiki/File:Question_book_magnify2.svg) by [Equazcion](https://en.wikipedia.org/wiki/User:Equazcion), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
