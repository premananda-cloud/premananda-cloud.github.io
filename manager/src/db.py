"""SQLite storage. The database is the only source of truth."""

import sqlite3
from contextlib import closing
from pathlib import Path

from .validate import ValidationError, check_project

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    area TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    start TEXT NOT NULL,
    "end" TEXT,
    featured INTEGER NOT NULL DEFAULT 0,
    has_page INTEGER NOT NULL DEFAULT 0,
    visible INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    url TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    "group" TEXT NOT NULL DEFAULT '',
    featured INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS project_skills (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    PRIMARY KEY (project_id, skill_id)
);
CREATE TABLE IF NOT EXISTS certifications (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    issuer TEXT NOT NULL DEFAULT '',
    date TEXT,
    url TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Column name -> default. Text defaults are "", flags are booleans.
FIELDS = {
    "slug": "", "title": "", "summary": "", "body": "", "area": "", "role": "",
    "status": "", "start": "", "end": None, "featured": False,
    "has_page": False, "visible": True, "sort_order": 0,
}
FLAGS = ("featured", "has_page", "visible")
COLUMNS = ", ".join(f'"{name}"' for name in FIELDS)


def connect(path):
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        conn.close()
        raise RuntimeError("this database was made by a newer version of the manager")
    conn.executescript(SCHEMA)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()
    return conn


def session(path):
    """Use as `with session(path) as conn:` so the file is always closed."""
    return closing(connect(path))


def _complete(data):
    unknown = set(data) - set(FIELDS) - {"links", "skills"}
    if unknown:
        raise ValidationError([f"unknown field: {name}" for name in sorted(unknown)])
    p = {name: data.get(name, default) for name, default in FIELDS.items()}
    for name in ("start", "end"):
        p[name] = str(p[name]) if p[name] else None
    p["links"] = [dict(link) for link in data.get("links") or []]
    p["skills"] = list(data.get("skills") or [])
    check_project(p)
    return p


def _write_children(conn, project_id, p):
    conn.execute("DELETE FROM links WHERE project_id = ?", (project_id,))
    conn.executemany(
        "INSERT INTO links (project_id, label, url, sort_order) VALUES (?, ?, ?, ?)",
        [(project_id, link["label"], link["url"], i) for i, link in enumerate(p["links"])],
    )
    conn.execute("DELETE FROM project_skills WHERE project_id = ?", (project_id,))
    for name in dict.fromkeys(p["skills"]):
        conn.execute("INSERT OR IGNORE INTO skills (name) VALUES (?)", (name,))
        conn.execute(
            "INSERT INTO project_skills SELECT ?, id FROM skills WHERE name = ?",
            (project_id, name),
        )


def _check_slug_free(conn, slug, ignore_id=None):
    row = conn.execute("SELECT id FROM projects WHERE slug = ?", (slug,)).fetchone()
    if row and row["id"] != ignore_id:
        raise ValidationError([f"another project already uses the slug {slug!r}"])


def insert_project(conn, data):
    """Insert without committing, so several inserts can share a transaction."""
    p = _complete(data)
    _check_slug_free(conn, p["slug"])
    marks = ", ".join("?" for _ in FIELDS)
    cursor = conn.execute(
        f"INSERT INTO projects ({COLUMNS}) VALUES ({marks})",
        [p[name] for name in FIELDS],
    )
    _write_children(conn, cursor.lastrowid, p)
    return cursor.lastrowid


def add_project(conn, data):
    with conn:
        return insert_project(conn, data)


def get_project(conn, slug):
    row = conn.execute("SELECT * FROM projects WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        return None
    p = {name: row[name] for name in FIELDS}
    for name in FLAGS:
        p[name] = bool(p[name])
    p["links"] = [
        dict(r) for r in conn.execute(
            "SELECT label, url FROM links WHERE project_id = ? ORDER BY sort_order",
            (row["id"],),
        )
    ]
    p["skills"] = [
        r["name"] for r in conn.execute(
            "SELECT name FROM skills JOIN project_skills ON skill_id = skills.id "
            "WHERE project_id = ? ORDER BY name",
            (row["id"],),
        )
    ]
    return p


def list_projects(conn):
    slugs = conn.execute("SELECT slug FROM projects ORDER BY sort_order, slug").fetchall()
    return [get_project(conn, row["slug"]) for row in slugs]


def update_project(conn, slug, changes):
    """Change only the fields given. Nothing is saved if the result is invalid."""
    current = get_project(conn, slug)
    if current is None:
        raise KeyError(slug)
    p = _complete({**current, **changes})
    with conn:
        project_id = conn.execute(
            "SELECT id FROM projects WHERE slug = ?", (slug,)
        ).fetchone()["id"]
        _check_slug_free(conn, p["slug"], ignore_id=project_id)
        assignments = ", ".join(f'"{name}" = ?' for name in FIELDS)
        conn.execute(
            f"UPDATE projects SET {assignments} WHERE id = ?",
            [p[name] for name in FIELDS] + [project_id],
        )
        _write_children(conn, project_id, p)


def delete_project(conn, slug):
    with conn:
        if conn.execute("DELETE FROM projects WHERE slug = ?", (slug,)).rowcount == 0:
            raise KeyError(slug)


def move_project(conn, slug, step):
    """Move a project one place up (step -1) or down (step 1) in the list."""
    slugs = [p["slug"] for p in list_projects(conn)]
    if slug not in slugs:
        raise KeyError(slug)
    old = slugs.index(slug)
    new = max(0, min(len(slugs) - 1, old + step))
    slugs.insert(new, slugs.pop(old))
    with conn:
        conn.executemany(
            "UPDATE projects SET sort_order = ? WHERE slug = ?",
            [(position, name) for position, name in enumerate(slugs)],
        )
