"""Logging in with an emailed code, logging out, and inviting people."""
import hashlib
import re
import secrets
from functools import wraps

import psycopg
from flask import (
    Blueprint, abort, current_app, g, make_response, redirect, render_template, request, url_for,
)

import cognito
import db

bp = Blueprint("auth", __name__)

SESSION_COOKIE = "planner_session"
LOGIN_COOKIE = "planner_login"
SESSION_DAYS = 30
LOGIN_MINUTES = 10
MAX_CODE_TRIES = 5
PUBLIC_PAGES = {"health", "static", "auth.login", "auth.send_code", "auth.code", "auth.check_code"}

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def clean_email(value):
    email = value.strip().lower()
    return email if len(email) <= 254 and EMAIL_PATTERN.fullmatch(email) else None


def set_cookie(response, name, token, max_age):
    # Lax stops other websites from sending forms to the planner as a logged-in user
    on_https = request.headers.get("X-Forwarded-Proto", request.scheme) == "https"
    response.set_cookie(
        name, token, max_age=max_age, httponly=True, samesite="Lax", secure=on_https
    )


@bp.before_app_request
def require_login():
    g.user = None
    if request.endpoint in PUBLIC_PAGES:
        return None
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        g.user = db.get_session_user(hash_token(token))
    if g.user is None:
        return redirect(url_for("auth.login"))
    return None


@bp.after_app_request
def do_not_store_private_pages(response):
    if request.endpoint not in {"static", "health"}:
        response.headers["Cache-Control"] = "no-store"
    return response


def organiser_only(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user["is_organiser"]:
            abort(404)
        return view(*args, **kwargs)
    return wrapped


@bp.get("/login")
def login():
    return render_template("login.html")


@bp.post("/login")
def send_code():
    email = clean_email(request.form.get("email", ""))
    if email is None:
        return render_template("login.html", error="Please enter a valid email address."), 400
    if not db.can_request_code(email):
        message = "Too many codes requested. Please wait 15 minutes and try again."
        return render_template("login.html", error=message, email=email), 429

    # Someone who hasn't been invited sees the same next page, but gets no email
    cognito_session = None
    if db.user_exists(email):
        try:
            cognito_session = cognito.send_code(email)
        except (*cognito.ERRORS, RuntimeError) as error:
            current_app.logger.error("Login code not sent: %s", cognito.error_code(error))
            message = "We couldn't send your code just now. Please try again in a few minutes."
            return render_template("login.html", error=message, email=email), 503

    token = secrets.token_urlsafe(32)
    db.create_login_attempt(hash_token(token), email, cognito_session)
    response = make_response(redirect(url_for("auth.code")))
    set_cookie(response, LOGIN_COOKIE, token, LOGIN_MINUTES * 60)
    return response


def current_attempt():
    token = request.cookies.get(LOGIN_COOKIE)
    return db.get_login_attempt(hash_token(token), LOGIN_MINUTES) if token else None


@bp.get("/login/code")
def code():
    attempt = current_attempt()
    if attempt is None:
        return redirect(url_for("auth.login"))
    return render_template("code.html", email=attempt["email"])


@bp.post("/login/code")
def check_code():
    attempt = current_attempt()
    if attempt is None:
        message = "That code has expired. Please ask for a new one."
        return render_template("login.html", error=message), 400

    email = attempt["email"]
    typed = re.sub(r"\D", "", request.form.get("code", ""))
    # Counted before checking, so sending guesses at the same time can't beat the limit
    if db.count_code_try(attempt["token_hash"]) > MAX_CODE_TRIES:
        db.finish_login_attempt(attempt["token_hash"])
        message = "Too many wrong codes. Please ask for a new one."
        return render_template("login.html", error=message, email=email), 400

    wrong = render_template("code.html", email=email, error="That code isn't right. Please try again.")
    if not typed or attempt["cognito_session"] is None:
        return wrong, 400
    try:
        cognito_sub = cognito.check_code(email, attempt["cognito_session"], typed)
    except (*cognito.ERRORS, RuntimeError) as error:
        reason = cognito.error_code(error)
        if reason in cognito.WRONG_CODE:
            current_app.logger.warning("Login failed: wrong code")
            return wrong, 400
        db.finish_login_attempt(attempt["token_hash"])
        if reason in cognito.EXPIRED_CODE:
            message = "That code didn't work or has expired. Please ask for a new one."
            return render_template("login.html", error=message, email=email), 400
        current_app.logger.error("Login code not checked: %s", reason)
        message = "Something went wrong. Please ask for a new code."
        return render_template("login.html", error=message, email=email), 503

    db.finish_login_attempt(attempt["token_hash"])
    token = secrets.token_urlsafe(32)
    user_id = db.create_session(hash_token(token), email, cognito_sub, SESSION_DAYS)
    if user_id is None:
        return redirect(url_for("auth.login"))
    current_app.logger.warning("Login succeeded: user %s", user_id)
    response = make_response(redirect("/"))
    set_cookie(response, SESSION_COOKIE, token, SESSION_DAYS * 24 * 60 * 60)
    response.delete_cookie(LOGIN_COOKIE)
    return response


@bp.post("/logout")
def logout():
    db.delete_session(hash_token(request.cookies[SESSION_COOKIE]))
    response = make_response(redirect(url_for("auth.login")))
    response.delete_cookie(SESSION_COOKIE)
    return response


def people_page(status=200, **values):
    return render_template(
        "people.html", people=db.get_people(), families=db.get_families(), **values
    ), status


@bp.get("/people")
@organiser_only
def people():
    return people_page(invited=request.args.get("invited"))


@bp.post("/people")
@organiser_only
def invite():
    name = request.form.get("name", "").strip()[:80]
    email = clean_email(request.form.get("email", ""))
    new_family = request.form.get("new_family", "").strip()[:80]
    family_id = request.form.get("family_id", type=int)
    form = {"name": name, "email": request.form.get("email", ""), "new_family": new_family,
            "family_id": family_id}

    if not name or email is None:
        return people_page(400, error="Please enter a name and a valid email address.", form=form)
    if bool(family_id) == bool(new_family):
        message = "Choose an existing family or type a new family name, but not both."
        return people_page(400, error=message, form=form)
    try:
        # If Cognito fails, the planner's own changes are undone too
        db.add_person(name, email, family_id, new_family, before_saving=cognito.add_user)
    except psycopg.errors.UniqueViolation:
        return people_page(400, error="That email address has already been invited.", form=form)
    except psycopg.errors.ForeignKeyViolation:
        return people_page(400, error="That family no longer exists.", form=form)
    except cognito.ERRORS as error:
        current_app.logger.error("Invite failed: %s", cognito.error_code(error))
        message = "They couldn't be added just now. Please try again."
        return people_page(503, error=message, form=form)
    return redirect(url_for("auth.people", invited=name))


@bp.post("/people/<int:user_id>/remove")
@organiser_only
def remove(user_id):
    if user_id == g.user["id"]:
        return people_page(400, error="You can't remove yourself.")
    try:
        db.remove_person(user_id, before_saving=cognito.remove_user)
    except cognito.ERRORS as error:
        current_app.logger.error("Remove failed: %s", cognito.error_code(error))
        return people_page(503, error="They couldn't be removed just now. Please try again.")
    return redirect(url_for("auth.people"))
