"""The calendar: month and year views, and adding, editing and deleting events."""
import calendar
from datetime import date, time, timedelta

from flask import Blueprint, abort, current_app, g, redirect, render_template, request

import db
from dates import DAY_NAMES, current_date, parse_date

bp = Blueprint("events", __name__)

MONTHS = calendar.Calendar(firstweekday=0)
LONGEST_EVENT_DAYS = 366


def events_by_day(events, first, last):
    """List each event under every day it covers between two dates."""
    days = {}
    for event in events:
        day = max(event["starts_on"], first)
        while day <= min(event["ends_on"], last):
            days.setdefault(day, []).append(event)
            day += timedelta(days=1)
    return days


def month_link(day):
    return f"/calendar?month={day:%Y-%m}"


@bp.get("/calendar")
def month():
    today = current_date()
    first = parse_date(request.args.get("month", "") + "-01") or today.replace(day=1)
    weeks = MONTHS.monthdatescalendar(first.year, first.month)
    events = db.get_events(g.user["family_id"], weeks[0][0], weeks[-1][-1])
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    return render_template(
        "calendar.html",
        first=first,
        weeks=weeks,
        day_names=DAY_NAMES,
        by_day=events_by_day(events, weeks[0][0], weeks[-1][-1]),
        events=[e for e in events if e["starts_on"] <= last and e["ends_on"] >= first],
        today=today,
        previous_month=month_link(first - timedelta(days=1)),
        next_month=month_link(last + timedelta(days=1)),
    )


@bp.get("/calendar/year")
def year():
    today = current_date()
    number = request.args.get("year", type=int) or today.year
    if not 2000 <= number <= 2100:
        number = today.year
    first, last = date(number, 1, 1), date(number, 12, 31)
    events = db.get_events(g.user["family_id"], first, last)
    return render_template(
        "year.html",
        year=number,
        months=[(date(number, m, 1), MONTHS.monthdatescalendar(number, m)) for m in range(1, 13)],
        by_day=events_by_day(events, first, last),
        today=today,
    )


def can_edit(event):
    if event["family_id"] is not None:
        return event["family_id"] == g.user["family_id"]
    return event["created_by"] == g.user["id"] or g.user["is_organiser"]


def get_event_or_404(event_id):
    event = db.get_event(g.user["family_id"], event_id)
    if event is None:
        abort(404)
    return event


def get_editable_event(event_id):
    event = get_event_or_404(event_id)
    if not can_edit(event):
        abort(404)
    return event


def parse_time(value):
    try:
        return time.fromisoformat(value or "").replace(second=0, microsecond=0, tzinfo=None)
    except ValueError:
        return None


def read_event_form():
    starts_on = parse_date(request.form.get("starts_on"))
    event = {
        "title": " ".join(request.form.get("title", "").split())[:120],
        "location": " ".join(request.form.get("location", "").split())[:200],
        "description": request.form.get("description", "").strip()[:2000],
        "starts_on": starts_on,
        "ends_on": parse_date(request.form.get("ends_on")) or starts_on,
        "start_time": parse_time(request.form.get("start_time")),
        "end_time": parse_time(request.form.get("end_time")),
        "family_id": g.user["family_id"] if request.form.get("who") == "family" else None,
    }
    error = None
    if not event["title"]:
        error = "Please enter a title."
    elif starts_on is None:
        error = "Please choose a date."
    elif event["ends_on"] < starts_on:
        error = "The last day can't be before the first day."
    elif (event["ends_on"] - starts_on).days > LONGEST_EVENT_DAYS:
        error = "An event can't last longer than a year."
    elif event["end_time"] and not event["start_time"]:
        error = "Please add a start time, or leave both times empty for all day."
    elif event["end_time"] and event["ends_on"] == starts_on and event["end_time"] < event["start_time"]:
        error = "The end time can't be before the start time."
    return event, error


def event_page(event, choose_who, error=None):
    page = render_template("event_form.html", event=event, choose_who=choose_who, error=error)
    return page, 400 if error else 200


@bp.get("/events/new")
def new_event():
    day = parse_date(request.args.get("date")) or current_date()
    return event_page({"starts_on": day, "family_id": None}, True)


@bp.post("/events/new")
def add_event():
    event, error = read_event_form()
    if error:
        return event_page(event, True, error)
    db.add_event(g.user["id"], event)
    current_app.logger.info("Event added")
    return redirect(month_link(event["starts_on"]))


@bp.get("/events/<int:event_id>")
def show_event(event_id):
    event = get_event_or_404(event_id)
    return render_template("event.html", event=event, can_edit=can_edit(event))


@bp.get("/events/<int:event_id>/edit")
def edit_event(event_id):
    event = get_editable_event(event_id)
    return event_page(event, event["created_by"] == g.user["id"])


@bp.post("/events/<int:event_id>/edit")
def save_event(event_id):
    existing = get_editable_event(event_id)
    event, error = read_event_form()
    event["id"] = event_id
    # Only the person who added an event decides who can see it
    choose_who = existing["created_by"] == g.user["id"]
    if not choose_who:
        event["family_id"] = existing["family_id"]
    if error:
        return event_page(event, choose_who, error)
    db.update_event(event)
    return redirect(f"/events/{event_id}")


@bp.post("/events/<int:event_id>/delete")
def delete_event(event_id):
    event = get_editable_event(event_id)
    db.delete_event(event_id)
    return redirect(month_link(event["starts_on"]))
