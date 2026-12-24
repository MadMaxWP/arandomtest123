# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123)
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import pymysql
import requests
from flask import Flask, Response, abort, jsonify, redirect, render_template, request, stream_with_context, url_for
from markupsafe import Markup

from ura import db, drives, months, settings, version
from ura.web import live, results, review

app = Flask(__name__)
app.json.sort_keys = False
per_page = 100
schedule = {
    "leaderboard": "every hour", "statupdate": "every day", "wpnstatupdate": "every day", "unrefupdate": "every day", "drive": "every day, only does something during a drive",
    "driveleaderboard": "every hour, only does something during a drive",
}
kept = {}


@app.context_processor
def common():
    return {
        "cdn": settings.cdn, "repo": settings.repo, "commit": version.commit(), "owner": settings.owner, "bot": settings.bot,
        "label": months.label, "month_title": months.title,
    }


@app.template_filter("when")
def when(value):
    # takes 20261223182100, "2026-12-23 18:21:00" or a datetime. the script in base.html makes "5 minutes ago" of it
    if not isinstance(value, datetime):
        value = datetime.strptime(re.sub(r"\D", "", value), "%Y%m%d%H%M%S")
    return Markup('<time datetime="{0}T{1}Z" title="{0} {1} UTC">{0} {2}</time>').format(value.date(), f"{value:%H:%M:%S}", f"{value:%H:%M}")


def wants_json():
    return request.args.get("format") == "json"


def answer(template, data, code=200, /, wikitext=None, **more):
    # every page is also there as json with ?format=json, some as wikitext with ?format=wikitext
    if wikitext is not None and request.args.get("format") == "wikitext":
        return Response(wikitext, code, {"Access-Control-Allow-Origin": "*"}, mimetype="text/plain")
    if not wants_json():
        args = request.args.to_dict()
        links = [("JSON", f"{request.path}?{urlencode({**args, 'format': 'json'})}")]
        if wikitext is not None:
            links.append(("Wikitext", f"{request.path}?{urlencode({**args, 'format': 'wikitext'})}"))
        return render_template(template, links=links, **more), code
    resp = jsonify(data)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp, code


def problem(code, title, text):
    if wants_json():
        return jsonify(error=text), code, {"Access-Control-Allow-Origin": "*"}
    return render_template("error.html", title=title, text=text), code


def iso(value):
    if value and not isinstance(value, datetime):
        value = datetime.strptime(re.sub(r"\D", "", value), "%Y%m%d%H%M%S")
    return f"{value:%Y-%m-%dT%H:%M:%SZ}" if value else None


@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.errorhandler(db.Busy)
@app.errorhandler(pymysql.Error)
def database_error(e):
    app.logger.error("database: %r", e)
    return problem(503, "Try again", "The database is not answering right now. Please try again in a minute.")


@app.errorhandler(requests.RequestException)
def wiki_error(e):
    app.logger.error("wiki: %r", e)
    return problem(503, "Try again", "Wikipedia did not answer. Please try again in a minute.")


@app.errorhandler(404)
def not_found(e):
    return problem(404, "Not found", "There is no such page.")


@app.errorhandler(500)
def broken(e):
    return problem(500, "Something went wrong", "This page has a problem. Please report it with the link at the bottom.")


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
    choices = review.drives()
    drive = next((d for d in choices if d["tag"] == request.args.get("drive", "").upper()), choices[0])
    page = {"drives": choices, "drive": drive, "user": review.clean(request.args.get("user", "")), "rows": None}
    data = {"drive": drive["tag"], "user": page["user"], "edits": []}
    if "user" not in request.args and not wants_json():
        return answer("review.html", data, **page)
    try:
        page["rows"] = data["edits"] = review.waiting(page["user"], drive)
    except (pymysql.Error, requests.RequestException) as e:
        app.logger.error("review: %r", e)
        return answer("review.html", {"error": "Wikipedia did not answer. Please try again in a minute."}, 503, **page, error=True)
    return answer("review.html", data, **page)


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


def tracker_page(found, live):
    data = {
        "month": months.label(found["month"]), "updated": iso(found["seen"]), "total": found["total"], "page": found["page"], "pages": found["pages"],
        "entries": [{
            "time": iso(r["timestamp"]), "action": "added" if r["action"] else "removed", "page": r["page_name"], "user": r["actor"],
            "category": r["category"], "diff": r["diff"], "oldid": r["oldid"], "summary": r["comment"],
        } for r in found["rows"]],
    }
    return answer("tracker.html", data, **found, live=live)


@app.route("/tracker")
def tracker():
    found = events(datetime.now(timezone.utc).strftime("%Y%m"), page_number())
    return *tracker_page(found, True), {"Cache-Control": "no-store"}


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
    data = [{"month": months.label(r["month"]), "added": int(r["added"]), "removed": int(r["removed"])} for r in kept["rows"]]
    return answer("archive.html", {"months": data}, rows=kept["rows"])


@app.route("/archive/<name>")
def archived(name):
    month = months.from_label(name)
    if not month:
        abort(404)
    found = events(month, page_number())
    if not found["total"] and not found["filtered"]:
        abort(404)
    return tracker_page(found, False)


@app.route("/log")
def old_log():
    return redirect(url_for("status"))


@app.route("/status")
def status():
    with db.read() as cur:
        cur.execute("SELECT job, started, finished, ok, note FROM job_runs WHERE id IN (SELECT MAX(id) FROM job_runs GROUP BY job)")
        runs = {row["job"]: row for row in cur.fetchall()}
        seen = db.get_state(cur, "last_seen")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    late = not seen or now - datetime.fromisoformat(seen) > timedelta(minutes=15)
    for r in runs.values():
        # no job may take longer than 10 hours, so this one was killed
        if r["ok"] is None and now - r["started"] > timedelta(hours=10):
            r.update(ok=0, note="stopped before it was done")
    data = {"tracker": {"updated": iso(seen), "late": late}, "jobs": []}
    for job, how in schedule.items():
        r = runs.get(job) or {}
        ok = None if r.get("ok") is None else bool(r["ok"])
        data["jobs"].append({"job": job, "runs": how, "started": iso(r.get("started")), "finished": iso(r.get("finished")), "ok": ok, "note": r.get("note")})
    return answer("status.html", data, runs=runs, schedule=schedule, seen=seen, late=late)


@app.route("/leaderboard")
def leaderboard():
    # a month like DEC26 or a year like 2026
    all_months, years = results.periods()
    chosen = request.args.get("period", "").strip()
    current = datetime.now(timezone.utc).strftime("%Y%m")
    page = {"months": all_months, "years": years}
    if chosen in years:
        users = results.year_users(chosen)
        columns = [months.label(f"{chosen}{m:02d}") for m in range(1, 13)]
        wiki_page = "URAyearly" if chosen == current[:4] else f"URAleaderboard/{chosen}"
        return answer("leaderboard.html", {"year": chosen, "users": users}, **page, year=chosen, columns=columns, users=users, wiki_page=wiki_page)
    month = months.from_label(chosen)
    if month not in all_months:
        month = all_months[0] if all_months else current
    users = results.month_users(month)
    wiki_page = "URAleaderboard" if month == current else f"URAleaderboard/{months.label(month)}"
    return answer("leaderboard.html", {"month": months.label(month), "users": users}, **page, month=month, users=users, wiki_page=wiki_page)


@app.route("/lists")
def lists():
    sizes = results.list_sizes()
    return answer("lists.html", {"lists": sizes}, sizes=sizes)


@app.route("/lists/<int:number>")
def one_list(number):
    if not 1 <= number <= 8:
        abort(404)
    pages = results.list_pages(number)
    return answer("list.html", {"list": number, "pages": pages}, number=number, pages=pages)


@app.route("/statistics")
def statistics():
    data = {name: results.statistics(name) for name in results.commons}
    return answer("statistics.html", data, tables=[("ura", "Unreferenced articles", data["ura"]), ("notability", "Notability", data["notability"])])


def pick_drive():
    # the drive in the link, or the one that is running
    choices, now = review.drives(), drives.current()
    if now and now["tag"] not in [d["tag"] for d in choices]:
        choices = [now, *choices]
    chosen = next((d for d in choices if d["tag"] == request.args.get("drive", "").upper()), now)
    page = {"drives": choices, "drive": chosen, "state": drives.state(chosen) if chosen else None, "tab": request.endpoint}
    data = {"drive": chosen["tag"] if chosen else None, "active": bool(now and chosen and now["tag"] == chosen["tag"]), "state": page["state"]}
    if chosen:
        data.update(start=chosen["start"].isoformat(), end=chosen["end"].isoformat())
    return chosen, page, data


@app.route("/drive")
def drive():
    chosen, page, data = pick_drive()
    if not chosen or page["state"] == "upcoming":
        return answer("drive.html", {**data, "users": []}, **page)
    found = drives.board(chosen)
    total = drives.sums(found["users"])
    data.update(updated=iso(found["updated"]), totals=total, users=found["users"])
    return answer("drive.html", data, wikitext=drives.wikitext(found), **page, users=found["users"], total=total, updated=found["updated"], saved=data["active"] and settings.drive["bot"])


@app.route("/drive/progress")
def drive_progress():
    chosen, page, data = pick_drive()
    tables = [("Articles in the category", "progress"), ("All unreferenced articles", "total_progress")] if chosen else []
    data.update({key: results.progress(chosen[key]) for _, key in tables})
    return answer("progress.html", data, **page, tables=[(name, chosen[key], data[key]) for name, key in tables])


@app.route("/drive/awards")
def drive_awards():
    chosen, page, data = pick_drive()
    if not chosen or page["state"] == "upcoming":
        return answer("awards.html", {**data, "awards": []}, **page)
    winners = drives.awards(chosen, drives.board(chosen))
    data.update(title=drives.awards_title(chosen), awards=winners)
    return answer("awards.html", data, wikitext=drives.awards_wikitext(winners), **page, winners=winners, title=data["title"])


if __name__ == "__main__":
    app.run()
