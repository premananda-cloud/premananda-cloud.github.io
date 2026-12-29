from pathlib import Path

import pytest
import yaml

from src import db, export
from src.validate import ValidationError

OLD_YAML = Path(__file__).resolve().parents[2] / "assets" / "projects.yaml"


@pytest.fixture
def conn(tmp_path):
    with db.session(tmp_path / "test.db") as connection:
        yield connection


def project(**changes):
    data = {
        "slug": "demo", "title": "Demo", "status": "ongoing", "start": "2026-01-01",
        "links": [{"label": "Code", "url": "https://example.com/demo"}],
        "skills": ["Python"],
    }
    data.update(changes)
    return data


def test_new_database_has_tables_and_version(conn):
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"projects", "links", "skills", "project_skills",
            "certifications", "settings"} <= tables
    assert conn.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_add_read_edit_delete(conn):
    db.add_project(conn, project())
    saved = db.get_project(conn, "demo")
    assert saved["title"] == "Demo"
    assert saved["links"][0]["label"] == "Code"
    assert saved["skills"] == ["Python"]

    db.update_project(conn, "demo", {"title": "Renamed", "links": []})
    saved = db.get_project(conn, "demo")
    assert (saved["title"], saved["links"], saved["skills"]) == ("Renamed", [], ["Python"])

    db.delete_project(conn, "demo")
    assert db.get_project(conn, "demo") is None
    for table in ("links", "project_skills"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


@pytest.mark.parametrize("changes", [
    {"slug": "Bad Slug"},
    {"slug": "two--hyphens"},
    {"title": "  "},
    {"status": "done"},
    {"status": "completed"},
    {"status": "ongoing", "end": "2026-02-01"},
    {"status": "completed", "end": "2025-12-31"},
    {"start": "01/02/2026"},
    {"links": [{"label": "x", "url": "javascript:alert(1)"}]},
    {"tittle": "typo"},
])
def test_invalid_projects_are_rejected(conn, changes):
    with pytest.raises(ValidationError):
        db.add_project(conn, project(**changes))
    assert db.list_projects(conn) == []


def test_duplicate_slug_is_rejected(conn):
    db.add_project(conn, project())
    with pytest.raises(ValidationError):
        db.add_project(conn, project())
    assert len(db.list_projects(conn)) == 1


def test_invalid_edit_saves_nothing(conn):
    db.add_project(conn, project())
    with pytest.raises(ValidationError):
        db.update_project(conn, "demo", {"title": "Changed", "status": "completed"})
    assert db.get_project(conn, "demo")["title"] == "Demo"


def test_every_old_project_is_imported(conn):
    old = yaml.safe_load(OLD_YAML.read_text(encoding="utf-8"))
    expected = {p["id"] for area in old["areas"] for p in area["projects"]}
    assert export.import_old_yaml(conn, OLD_YAML) == len(expected)
    assert {p["slug"] for p in db.list_projects(conn)} == expected


def test_import_refuses_a_database_with_content(conn):
    db.add_project(conn, project())
    with pytest.raises(RuntimeError):
        export.import_old_yaml(conn, OLD_YAML)


def test_export_import_export_is_identical(conn, tmp_path):
    export.import_old_yaml(conn, OLD_YAML)
    db.add_project(conn, project(summary="Line one.\nनमस्ते: <b>", featured=True))
    with conn:
        conn.execute("INSERT INTO settings VALUES ('name', 'Test')")
        conn.execute("INSERT INTO certifications (title, date) VALUES ('Cert', '2026-05-01')")
    export.export_yaml(conn, tmp_path / "first.yaml")

    with db.session(tmp_path / "copy.db") as copy:
        export.import_yaml(copy, tmp_path / "first.yaml")
        export.export_yaml(copy, tmp_path / "second.yaml")

    assert (tmp_path / "first.yaml").read_bytes() == (tmp_path / "second.yaml").read_bytes()


def test_failed_restore_leaves_database_empty(conn, tmp_path):
    db.add_project(conn, project())
    export.export_yaml(conn, tmp_path / "e.yaml")
    data = yaml.safe_load((tmp_path / "e.yaml").read_text(encoding="utf-8"))
    data["projects"].append(project(slug="broken", status="nope"))
    (tmp_path / "e.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")

    with db.session(tmp_path / "copy.db") as copy:
        with pytest.raises(ValidationError):
            export.import_yaml(copy, tmp_path / "e.yaml")
        assert export.to_data(copy)["projects"] == []
        assert export.to_data(copy)["skills"] == []
