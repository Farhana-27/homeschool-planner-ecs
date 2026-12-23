from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, abort, g, jsonify, redirect, render_template, request

import auth
import db
import editing
import events
from dates import DAY_NAMES, current_date, parse_date
from editing import safe_next

load_dotenv()

app = Flask(__name__)
app.logger.setLevel("INFO")
app.register_blueprint(auth.bp)
app.register_blueprint(editing.bp)
app.register_blueprint(events.bp)
db.init_db()


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/")
def today():
    today_date = current_date()
    children = db.get_children(g.user["family_id"])
    tasks = db.get_tasks_for_day(g.user["family_id"], today_date)
    for child in children:
        child["tasks"] = [t for t in tasks if t["child_id"] == child["id"]]
    return render_template(
        "today.html",
        children=children,
        events=db.get_events(g.user["family_id"], today_date, today_date),
        day_name=DAY_NAMES[today_date.weekday()],
        today=today_date,
    )


@app.get("/week/<int:child_id>")
def week(child_id):
    child = db.get_child(g.user["family_id"], child_id)
    if child is None:
        abort(404)
    chosen = parse_date(request.args.get("date")) or current_date()
    week_start = chosen - timedelta(days=chosen.weekday())
    tasks = db.get_week_for_child(child_id, week_start)
    days = []
    for number, name in enumerate(DAY_NAMES):
        on_date = week_start + timedelta(days=number)
        days.append({
            "name": name,
            "date": on_date,
            "tasks": [t for t in tasks if t["on_date"] == on_date],
        })
    return render_template(
        "week.html",
        child=child,
        days=days,
        done=sum(1 for t in tasks if t["done"]),
        total=len(tasks),
        previous_week=week_start - timedelta(days=7),
        next_week=week_start + timedelta(days=7),
    )


@app.post("/toggle/<int:task_id>")
def toggle(task_id):
    on_date = parse_date(request.form.get("date"))
    if on_date is None:
        abort(400)
    result = db.toggle_task(g.user["family_id"], task_id, on_date)
    if result is None:
        abort(404)
    if result == "ticked":
        app.logger.info("Task ticked")
    return redirect(safe_next(request.form.get("next")))
