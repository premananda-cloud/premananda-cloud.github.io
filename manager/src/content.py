"""Screens for skills, certifications and site text."""

from flask import abort, flash, redirect, render_template, request, url_for

from . import db
from .validate import ValidationError


def _find(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item
    abort(404)


def register(app, database):
    def page(template, errors=(), **context):
        return render_template(template, errors=errors, **context), 400 if errors else 200

    def confirm_delete(title, back, delete):
        if request.method == "GET":
            return render_template("confirm.html", title=title, back=back)
        if request.form.get("confirm") != "yes":
            abort(400)
        delete()
        flash(f"Deleted {title}")
        return redirect(back)

    @app.route("/skills", methods=["GET", "POST"])
    @app.route("/skills/<int:skill_id>", methods=["GET", "POST"])
    def skills(skill_id=None):
        with db.session(database) as conn:
            current = _find(db.list_skills(conn), skill_id) if skill_id else {}
            errors = ()
            if request.method == "POST":
                data = {
                    "name": request.form.get("name", ""),
                    "group": request.form.get("group", ""),
                    "featured": "featured" in request.form,
                    "projects": request.form.getlist("projects"),
                }
                try:
                    db.save_skill(conn, data, skill_id)
                    flash(f"Saved {data['name'].strip()}")
                    return redirect(url_for("skills"))
                except ValidationError as error:
                    errors, current = error.errors, {**data, "id": skill_id}
            return page("skills.html", errors, skills=db.list_skills(conn),
                        projects=db.list_projects(conn), s=current, skill_id=skill_id)

    @app.post("/skills/<int:skill_id>/move")
    def move_skill(skill_id):
        step = {"up": -1, "down": 1}.get(request.form.get("direction"))
        if step is None:
            abort(400)
        with db.session(database) as conn:
            _find(db.list_skills(conn), skill_id)
            db.move_skill(conn, skill_id, step)
        return redirect(url_for("skills"))

    @app.route("/skills/<int:skill_id>/delete", methods=["GET", "POST"])
    def delete_skill(skill_id):
        with db.session(database) as conn:
            skill = _find(db.list_skills(conn), skill_id)
            return confirm_delete(skill["name"], url_for("skills"),
                                  lambda: db.delete_skill(conn, skill_id))

    @app.route("/certifications", methods=["GET", "POST"])
    @app.route("/certifications/<int:cert_id>", methods=["GET", "POST"])
    def certifications(cert_id=None):
        with db.session(database) as conn:
            current = _find(db.list_certifications(conn), cert_id) if cert_id else {}
            errors = ()
            if request.method == "POST":
                data = {name: request.form.get(name, "") for name in db.CERT_FIELDS}
                try:
                    db.save_certification(conn, data, cert_id)
                    flash(f"Saved {data['title'].strip()}")
                    return redirect(url_for("certifications"))
                except ValidationError as error:
                    errors, current = error.errors, data
            return page("certifications.html", errors, c=current, cert_id=cert_id,
                        certifications=db.list_certifications(conn))

    @app.route("/certifications/<int:cert_id>/delete", methods=["GET", "POST"])
    def delete_certification(cert_id):
        with db.session(database) as conn:
            cert = _find(db.list_certifications(conn), cert_id)
            return confirm_delete(cert["title"], url_for("certifications"),
                                  lambda: db.delete_certification(conn, cert_id))

    @app.route("/site", methods=["GET", "POST"])
    def site_text():
        with db.session(database) as conn:
            values, errors = db.get_settings(conn), ()
            if request.method == "POST":
                values = {key: request.form.get(key, "") for key in db.SETTINGS}
                try:
                    db.save_settings(conn, values)
                    flash("Saved site text")
                    return redirect(url_for("site_text"))
                except ValidationError as error:
                    errors = error.errors
            return page("site.html", errors, v=values)
