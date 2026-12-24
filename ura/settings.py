# Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
repo = "https://github.com/MadMaxWP/arandomtest123"
user_agent = "arandomtest123/2.0 (https://arandomtest123.toolforge.org; User:ARandomName123)"
cdn = "https://tools-static.wmflabs.org/cdnjs/ajax/libs/twitter-bootstrap"

write_host = os.environ.get("URA_WRITE_HOST", "tools.db.svc.wikimedia.cloud")
read_host = os.environ.get("URA_READ_HOST", "tools-readonly.db.svc.wikimedia.cloud")
database = os.environ.get("URA_DATABASE", "s55758__uratools_p")
wiki_host = "enwiki.web.db.svc.wikimedia.cloud"
wiki_jobs_host = "enwiki.analytics.db.svc.wikimedia.cloud"

bot = "ARandomBot321"
owner = "ARandomName123"
categories = ("All articles lacking sources", "All unreferenced BLPs")

# with this set the bot only prints what it would save
dry_run = os.environ.get("DRY_RUN") == "1"

project = "WikiProject Unreferenced articles"

drive = {
    # False when there is no drive: the bot does nothing and the tool says that no drive is running
    "active": False,
    # False stops only the bot, the leaderboard in the tool keeps counting
    "bot": True,
    # month and year of the drive. the dates and page names come from this
    "tag": "NOV26",
    # both are the numbers at the start of the drive, to work out how much was done since
    # total on Category:Articles lacking sources
    "category_count": 31495,
    # all numbers in the last row of Data:URAstats Data.tab on commons, added up
    "total_count": 36283,
    # fill these only if they are not the usual ones, shown here for NOV26
    "start": "",  # 2026-11-01
    "end": "",  # 2026-12-01
    "page": "",  # WikiProject Unreferenced articles/Backlog drives/November 2026
    "participants": "",  # Wikipedia:<page>/Participants
    "reviews": "",  # Wikipedia:<page>/Reviews
    "leaderboard": "",  # User:ARandomBot321/NOV26/leaderboard
    "adjustments": "",  # User:ARandomBot321/Nov26DriveAdjustments
    "progress": "",  # User:ARandomBot321/NOV26/progress
    "total_progress": "",  # User:ARandomBot321/NOV26/totalprogress
}
