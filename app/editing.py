"""Adding, editing and deleting children and tasks."""
from datetime import date

from flask import Blueprint, abort, g, redirect, render_template, request

import db

bp = Blueprint("editing", __name__)

COLOURS = ["purple", "blue", "green", "orange", "pink", "teal"]
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def parse_date(value):
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return None
    # Keeps out typing mistakes such as the year 0207
    return day if 2000 <= day.year <= 2100 else None


def safe_next(value):
    """Only ever send people back to a page on this site."""
    if value and value.startswith("/") and not value.startswith(("//", "/\\")):
        return value
    return "/"


def text(name, limit):
    return " ".join(request.form.get(name, "").split())[:limit]


# Children

def read_child_form():
    child = {
        "name": text("name", 60),
        "year_group": text("year_group", 40),
        "colour": request.form.get("colour"),
    }
    error = None
    if not child["name"]:
        error = "Please enter a name."
    elif child["colour"] not in COLOURS:
        error = "Please choose a colour."
    return child, error


def child_page(child, error=None):
    page = render_template("child_form.html", child=child, colours=COLOURS, error=error)
    return page, 400 if error else 200


@bp.get("/children/new")
def new_child():
    used = {child["colour"] for child in db.get_children(g.user["family_id"])}
    colour = next((c for c in COLOURS if c not in used), COLOURS[0])
    return child_page({"colour": colour})


@bp.post("/children/new")
def add_child():
    child, error = read_child_form()
    if error:
        return child_page(child, error)
    child_id = db.add_child(g.user["family_id"], child)
    return redirect(f"/week/{child_id}")


@bp.get("/children/<int:child_id>/edit")
def edit_child(child_id):
    child = db.get_child(g.user["family_id"], child_id)
    if child is None:
        abort(404)
    return child_page(child)


@bp.post("/children/<int:child_id>/edit")
def save_child(child_id):
    child, error = read_child_form()
    child["id"] = child_id
    if error:
        return child_page(child, error)
    if not db.update_child(g.user["family_id"], child_id, child):
        abort(404)
    return redirect("/")


@bp.post("/children/<int:child_id>/delete")
def delete_child(child_id):
    if not db.delete_child(g.user["family_id"], child_id):
        abort(404)
    return redirect("/")


# Tasks

def read_task_form():
    repeats = request.form.get("repeats") != "once"
    days = sorted({d for d in request.form.getlist("days", type=int) if 0 <= d <= 6})
    task = {
        "child_id": request.form.get("child_id", type=int),
        "subject": text("subject", 40),
        "title": text("title", 200),
        "days": days if repeats else None,
        "once_on": None if repeats else parse_date(request.form.get("once_on")),
    }
    error = None
    if not task["title"]:
        error = "Please say what the task is."
    elif not task["subject"]:
        error = "Please enter a subject."
    elif repeats and not days:
        error = "Please choose at least one day."
    elif not repeats and task["once_on"] is None:
        error = "Please choose a date."
    return task, error


def task_page(task, back, error=None):
    family_id = g.user["family_id"]
    children = db.get_children(family_id)
    if not children:
        return redirect("/children/new")
    page = render_template(
        "task_form.html", task=task, children=children, subjects=db.get_subjects(family_id),
        day_names=DAY_NAMES, back=back, error=error,
    )
    return page, 400 if error else 200


@bp.get("/tasks/new")
def new_task():
    on_date = parse_date(request.args.get("date"))
    task = {
        "child_id": request.args.get("child", type=int),
        "days": [on_date.weekday()] if on_date else [],
        "once_on": None,
        "suggested_date": on_date,
    }
    return task_page(task, safe_next(request.args.get("next")))


@bp.post("/tasks/new")
def add_task():
    task, error = read_task_form()
    back = safe_next(request.form.get("next"))
    if error:
        return task_page(task, back, error)
    if not db.add_task(g.user["family_id"], task):
        abort(404)
    return redirect(back)


@bp.get("/tasks/<int:task_id>/edit")
def edit_task(task_id):
    task = db.get_task(g.user["family_id"], task_id)
    if task is None:
        abort(404)
    return task_page(task, safe_next(request.args.get("next")))


@bp.post("/tasks/<int:task_id>/edit")
def save_task(task_id):
    task, error = read_task_form()
    task["id"] = task_id
    back = safe_next(request.form.get("next"))
    if error:
        return task_page(task, back, error)
    if not db.update_task(g.user["family_id"], task_id, task):
        abort(404)
    return redirect(back)


@bp.post("/tasks/<int:task_id>/delete")
def delete_task(task_id):
    if not db.delete_task(g.user["family_id"], task_id):
        abort(404)
    return redirect(safe_next(request.form.get("next")))
