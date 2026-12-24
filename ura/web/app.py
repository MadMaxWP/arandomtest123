# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
import time
from datetime import datetime, timedelta, timezone

import pymysql
import requests
from flask import Flask, Response, abort, redirect, render_template, request, stream_with_context, url_for
from markupsafe import Markup

from ura import db, months, settings, version
from ura.web import live, review

app = Flask(__name__)
per_page = 100
schedule = {
    "leaderboard": "every hour", "statupdate": "every day", "wpnstatupdate": "every day", "unrefupdate": "every day", "drive": "every day, only does something during a drive",
}
kept = {}


@app.context_processor
def common():
    return {
        "cdn": settings.cdn, "repo": settings.repo, "commit": version.commit(), "owner": settings.owner,
        "label": months.label, "month_title": months.title,
    }


@app.template_filter("when")
def when(value):
    # takes 20261223182100, "2026-12-23 18:21:00" or a datetime. the script in base.html makes "5 minutes ago" of it
    if not isinstance(value, datetime):
        value = datetime.strptime(re.sub(r"\D", "", value), "%Y%m%d%H%M%S")
    return Markup('<time datetime="{0}T{1}Z" title="{0} {1} UTC">{0} {2}</time>').format(value.date(), f"{value:%H:%M:%S}", f"{value:%H:%M}")


@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.errorhandler(db.Busy)
@app.errorhandler(pymysql.Error)
def database_error(e):
    app.logger.error("database: %r", e)
    return render_template("error.html", title="Try again", text="The database is not answering right now. Please try again in a minute."), 503


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", title="Not found", text="There is no such page."), 404


@app.route("/healthz")
def healthz():
    return "ok", 200, {"Content-Type": "text/plain", "Cache-Control": "no-store"}


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/review", methods=["GET", "POST"])
def review_page():
    if request.method == "POST":
        return redirect(url_for("review_page", user=request.form.get("text", "")))
    drives = review.drives()
    drive = next((d for d in drives if d["tag"] == request.args.get("drive")), drives[0])
    page = {"drives": drives, "drive": drive, "user": review.clean(request.args.get("user", "")), "rows": None}
    if "user" not in request.args:
        return render_template("review.html", **page)
    try:
        page["rows"] = review.waiting(page["user"], drive)
    except (pymysql.Error, requests.RequestException) as e:
        app.logger.error("review: %r", e)
        return render_template("review.html", **page, error=True), 503
    return render_template("review.html", **page)


def page_number():
    value = request.args.get("page", "1")
    return int(value) if value.isascii() and value.isdigit() and 0 < int(value) < 10000 else 1


def filters():
    show = request.args.get("show")
    return {"user": review.clean(request.args.get("user", "")), "show": show if show in ("added", "removed") else ""}


def events(month, page):
    chosen = filters()
    where, values = "timestamp BETWEEN %s AND %s", [month + "00000000", month + "99999999"]
    if chosen["user"]:
        where += " AND actor = %s"
        values.append(chosen["user"])
    if chosen["show"]:
        where += " AND action = %s"
        values.append(int(chosen["show"] == "added"))
    with db.read() as cur:
        cur.execute("SELECT MAX(id) AS id FROM category_events")
        last = cur.fetchone()["id"] or 0
        cur.execute(f"SELECT COUNT(*) AS n FROM category_events WHERE {where}", values)
        total = cur.fetchone()["n"]
        pages = max(1, -(-total // per_page))
        page = min(page, pages)
        cur.execute(
            f"SELECT {live.columns} FROM category_events "
            f"WHERE {where} ORDER BY timestamp DESC, id DESC LIMIT %s OFFSET %s",
            (*values, per_page, (page - 1) * per_page),
        )
        rows = cur.fetchall()
        seen = db.get_state(cur, "last_seen")
    return {"rows": rows, "total": total, "page": page, "pages": pages, "seen": seen, "month": month, "last": last, "chosen": chosen, "filtered": {k: v for k, v in chosen.items() if v}}


@app.route("/tracker")
def tracker():
    found = events(datetime.now(timezone.utc).strftime("%Y%m"), page_number())
    return render_template("tracker.html", **found, live=True), 200, {"Cache-Control": "no-store"}


@app.route("/live")
def live_entries():
    # the browser sends the last id it has when it connects again
    last = request.headers.get("Last-Event-ID") or request.args.get("after", "")
    if not (last.isascii() and last.isdigit()):
        abort(404)
    chosen = filters()

    def wanted(row):
        return (
            (not chosen["user"] or row["actor"].casefold() == chosen["user"].casefold())
            and (not chosen["show"] or row["action"] == (chosen["show"] == "added"))
        )

    viewer = live.join()
    if not viewer:
        # 204 tells the browser to stop asking
        return "", 204

    @stream_with_context
    def send():
        for update in live.follow(viewer, int(last)):
            if update is None:
                yield ": still here\n\n"
                continue
            rows, seen = update
            if len(rows) > per_page:
                yield "event: reload\ndata: 1\n\n"
                return
            entries = [{"month": r["timestamp"][:6], "html": render_template("entry.html", r=r)} for r in rows if wanted(r)]
            place = f"id: {rows[-1]['id']}\n" if rows else ""
            yield f"{place}data: {json.dumps({'entries': entries, 'seen': seen})}\n\n"

    resp = Response(send(), mimetype="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
    # also when the browser leaves before the first line
    resp.call_on_close(lambda: live.leave(viewer))
    return resp


@app.route("/archive")
def archive():
    # counting everything takes a moment, once in 10 minutes is enough
    if kept.get("until", 0) < time.monotonic():
        with db.read() as cur:
            cur.execute("SELECT LEFT(timestamp, 6) AS month, SUM(action = 1) AS added, SUM(action = 0) AS removed FROM category_events GROUP BY month ORDER BY month DESC")
            kept.update(rows=cur.fetchall(), until=time.monotonic() + 600)
    return render_template("archive.html", rows=kept["rows"])


@app.route("/archive/<name>")
def archived(name):
    month = months.from_label(name)
    if not month:
        abort(404)
    found = events(month, page_number())
    if not found["total"] and not found["filtered"]:
        abort(404)
    return render_template("tracker.html", **found, live=False)


@app.route("/log")
def old_log():
    return redirect(url_for("status"))


@app.route("/status")
def status():
    with db.read() as cur:
        cur.execute("SELECT job, started, finished, ok, note FROM job_runs WHERE id IN (SELECT MAX(id) FROM job_runs GROUP BY job)")
        runs = {row["job"]: row for row in cur.fetchall()}
        seen = db.get_state(cur, "last_seen")
    late = not seen or datetime.now(timezone.utc).replace(tzinfo=None) - datetime.fromisoformat(seen) > timedelta(minutes=15)
    return render_template("status.html", runs=runs, schedule=schedule, seen=seen, late=late)


if __name__ == "__main__":
    app.run()
