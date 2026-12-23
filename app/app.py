from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from flask import Flask, abort, g, jsonify, redirect, render_template, request

import auth
import db

load_dotenv()

app = Flask(__name__)
app.register_blueprint(auth.bp)
db.init_db()

LONDON = ZoneInfo("Europe/London")
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def current_date():
    return datetime.now(LONDON).date()


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/")
def today():
    today_date = current_date()
    children = db.get_children(g.user["family_id"])
    tasks = db.get_tasks_for_day(g.user["family_id"], today_date.weekday(), today_date)
    for child in children:
        child["tasks"] = [t for t in tasks if t["child_id"] == child["id"]]
    return render_template(
        "today.html",
        children=children,
        day_name=DAY_NAMES[today_date.weekday()],
        today=today_date,
    )


@app.get("/week/<int:child_id>")
def week(child_id):
    child = db.get_child(g.user["family_id"], child_id)
    if child is None:
        abort(404)
    today_date = current_date()
    week_start = today_date - timedelta(days=today_date.weekday())
    tasks = db.get_week_for_child(child_id, week_start)
    days = []
    for number, name in enumerate(DAY_NAMES):
        day_tasks = [t for t in tasks if t["day_of_week"] == number]
        if day_tasks:
            days.append({"name": name, "date": week_start + timedelta(days=number), "tasks": day_tasks})
    done = sum(1 for t in tasks if t["done"])
    return render_template("week.html", child=child, days=days, done=done, total=len(tasks))


@app.post("/toggle/<int:task_id>")
def toggle(task_id):
    try:
        on_date = datetime.strptime(request.form["date"], "%Y-%m-%d").date()
    except (KeyError, ValueError):
        abort(400)
    if not db.toggle_task(g.user["family_id"], task_id, on_date):
        abort(404)
    next_url = request.form.get("next", "/")
    if not next_url.startswith("/") or next_url.startswith(("//", "/\\")):
        next_url = "/"
    return redirect(next_url)
