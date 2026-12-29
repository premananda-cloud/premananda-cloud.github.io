"""Database <-> YAML, and the one-time import of assets/projects.yaml."""

import os
from pathlib import Path

import yaml

from . import db

EXPORT_VERSION = 1


def _rows(conn, sql):
    return [dict(row) for row in conn.execute(sql)]


def to_data(conn):
    skills = _rows(conn, 'SELECT name, "group", featured, sort_order FROM skills '
                         "ORDER BY sort_order, name")
    for skill in skills:
        skill["featured"] = bool(skill["featured"])
    return {
        "version": EXPORT_VERSION,
        "settings": {
            r["key"]: r["value"]
            for r in conn.execute("SELECT key, value FROM settings ORDER BY key")
        },
        "skills": skills,
        "certifications": _rows(
            conn, "SELECT title, issuer, date, url FROM certifications "
                  "ORDER BY date, title, issuer, url"),
        "projects": db.list_projects(conn),
    }


def export_yaml(conn, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(to_data(conn), sort_keys=False, allow_unicode=True, width=1000)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)  # never leaves a half-written export


def _require_empty(conn):
    for table in ("projects", "skills", "certifications", "settings"):
        if conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
            raise RuntimeError("the database already has content; import needs an empty one")


def _read(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def import_yaml(conn, path):
    """Rebuild an empty database from an export. All or nothing."""
    _require_empty(conn)
    data = _read(path)
    if data.get("version") != EXPORT_VERSION:
        raise RuntimeError("this file is not a manager export")
    with conn:
        conn.executemany("INSERT INTO settings VALUES (?, ?)", data["settings"].items())
        conn.executemany(
            'INSERT INTO skills (name, "group", featured, sort_order) '
            "VALUES (:name, :group, :featured, :sort_order)", data["skills"])
        conn.executemany(
            "INSERT INTO certifications (title, issuer, date, url) "
            "VALUES (:title, :issuer, :date, :url)", data["certifications"])
        for project in data["projects"]:
            db.insert_project(conn, project)


def import_old_yaml(conn, path):
    """Import the old areas/projects file. Returns how many projects came in."""
    _require_empty(conn)
    count = 0
    with conn:
        for area in _read(path)["areas"]:
            for old in area.get("projects") or []:
                db.insert_project(conn, {
                    "slug": old["id"],
                    "title": old["title"],
                    "area": area["label"],
                    "status": old["status"],
                    "start": old["start"],
                    "end": old.get("end"),
                    "links": [
                        {"label": r["name"], "url": r["url"].removesuffix(".git")}
                        for r in old.get("repositories") or []
                    ],
                    "sort_order": count,
                })
                count += 1
    return count
