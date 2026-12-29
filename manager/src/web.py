"""The manager's web screens. Meant for this computer only."""

import re
import secrets
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from . import content, db, preview
from . import publish as publisher
from .validate import STATUSES, ValidationError

LOCAL_HOSTS = ("127.0.0.1", "localhost")
TEXT_FIELDS = ("slug", "title", "summary", "body", "area", "role", "status", "start", "end")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def read_form(form):
    """Turn the posted form into project data. Returns (data, errors)."""
    data = {name: form.get(name, "").strip() for name in TEXT_FIELDS}
    data["body"] = data["body"].replace("\r\n", "\n")
    data["slug"] = data["slug"] or slugify(data["title"])
    for flag in db.FLAGS:
        data[flag] = flag in form

    errors, links = [], []
    for line in form.get("links", "").splitlines():
        if not line.strip():
            continue
        label, separator, url = line.rpartition("|")
        if not separator:
            errors.append(f"write each link as Label | address: {line.strip()!r}")
            continue
        links.append({"label": label.strip(), "url": url.strip()})
    data["links"] = links
    data["skills"] = [s.strip() for s in form.get("skills", "").split(",") if s.strip()]
    return data, errors


def form_values(project):
    """What the form shows for a saved project."""
    values = dict(project)
    values["end"] = project["end"] or ""
    values["links"] = "\n".join(f"{link['label']} | {link['url']}" for link in project["links"])
    values["skills"] = ", ".join(project["skills"])
    return values


def create_app(database, root):
    root = Path(root)
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    app.config.update(SESSION_COOKIE_SAMESITE="Strict", PREVIEW_PORT=preview.PORT)
    servers = {}

    def preview_url():
        if "preview" not in servers:
            servers["preview"] = preview.start(root / "site", app.config["PREVIEW_PORT"])
        return f"http://127.0.0.1:{servers['preview'].server_port}/"

    def css_path(slug):
        return root / "static" / "css" / "projects" / f"{slug}.css"

    def token():
        if "token" not in session:
            session["token"] = secrets.token_hex(16)
        return session["token"]

    app.jinja_env.globals["token"] = token

    @app.before_request
    def protect():
        # Refuse other host names, so a web page cannot reach us through DNS tricks.
        if request.host.split(":")[0] not in LOCAL_HOSTS:
            abort(403)
        if request.method == "POST":
            sent = request.form.get("token", "")
            if not sent or not secrets.compare_digest(sent, session.get("token", "")):
                abort(403)

    def find(conn, slug):
        project = db.get_project(conn, slug)
        if project is None:
            abort(404)
        return project

    def show_form(conn, values, errors=(), original=None):
        areas = sorted({p["area"] for p in db.list_projects(conn) if p["area"]})
        page = render_template(
            "form.html", p=values, errors=errors, original=original, areas=areas,
            statuses=STATUSES, has_css=bool(original) and css_path(original).is_file())
        return page, 400 if errors else 200

    @app.get("/")
    def projects():
        with db.session(database) as conn:
            return render_template("list.html", projects=db.list_projects(conn))

    @app.route("/projects/new", methods=["GET", "POST"])
    def new():
        with db.session(database) as conn:
            if request.method == "GET":
                return show_form(conn, {"status": "ongoing", "visible": True})
            data, errors = read_form(request.form)
            if not errors:
                order = [p["sort_order"] for p in db.list_projects(conn)]
                data["sort_order"] = max(order, default=-1) + 1
                try:
                    db.add_project(conn, data)
                    flash(f"Added {data['title']}")
                    return redirect(url_for("projects"))
                except ValidationError as error:
                    errors = error.errors
            return show_form(conn, {**request.form, **flags(data)}, errors)

    def flags(data):
        return {name: data[name] for name in db.FLAGS}

    @app.route("/projects/<slug>/edit", methods=["GET", "POST"])
    def edit(slug):
        with db.session(database) as conn:
            project = find(conn, slug)
            if request.method == "GET":
                return show_form(conn, form_values(project), original=slug)
            data, errors = read_form(request.form)
            if not errors:
                try:
                    db.update_project(conn, slug, data)
                    old, new_css = css_path(slug), css_path(data["slug"])
                    if data["slug"] != slug and old.is_file() and not new_css.exists():
                        old.rename(new_css)
                    flash(f"Saved {data['title']}")
                    return redirect(url_for("projects"))
                except ValidationError as error:
                    errors = error.errors
            return show_form(conn, {**request.form, **flags(data)}, errors, original=slug)

    @app.post("/projects/<slug>/visibility")
    def visibility(slug):
        with db.session(database) as conn:
            project = find(conn, slug)
            db.update_project(conn, slug, {"visible": not project["visible"]})
        return redirect(url_for("projects"))

    @app.post("/projects/<slug>/move")
    def move(slug):
        step = {"up": -1, "down": 1}.get(request.form.get("direction"))
        if step is None:
            abort(400)
        with db.session(database) as conn:
            find(conn, slug)
            db.move_project(conn, slug, step)
        return redirect(url_for("projects"))

    @app.route("/projects/<slug>/delete", methods=["GET", "POST"])
    def delete(slug):
        with db.session(database) as conn:
            project = find(conn, slug)
            if request.method == "GET":
                return render_template("delete.html", p=project)
            if request.form.get("confirm") != "yes":
                abort(400)
            db.delete_project(conn, slug)
        flash(f"Deleted {project['title']}")
        return redirect(url_for("projects"))

    @app.post("/projects/<slug>/css")
    def add_css(slug):
        with db.session(database) as conn:
            find(conn, slug)
        path = css_path(slug)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"/* Styles for the {slug} page only. */\n", encoding="utf-8")
        flash(f"Custom CSS file: {path.relative_to(root)}")
        return redirect(url_for("edit", slug=slug))

    @app.route("/publish", methods=["GET", "POST"])
    def publish():
        review, url, error = None, None, None
        if request.method == "POST":
            action = request.form.get("action")
            try:
                if action == "review":
                    review = publisher.prepare(database, root)
                    url = preview_url()
                elif action == "publish" and request.form.get("confirm") == "yes":
                    branch = publisher.publish(
                        root, request.form.get("message", ""),
                        request.form.get("fingerprint", ""))
                    flash(f"Pushed to {branch}." + (
                        " The live site updates in a minute or two." if branch == "main"
                        else " The live site only changes from main."))
                    return redirect(url_for("publish"))
                else:
                    abort(400)
            except (publisher.PublishError, OSError) as problem:
                error = str(problem)
        page = render_template("publish.html", review=review, preview_url=url, error=error)
        return page, 400 if error else 200

    content.register(app, database)
    return app
