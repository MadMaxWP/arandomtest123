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

# change these three for every backlog drive, the rest comes from the month
project = "WikiProject Unreferenced articles"
drive = {
    "tag": "NOV26",
    "category_count": 31495,
    "total_count": 36283,
}
