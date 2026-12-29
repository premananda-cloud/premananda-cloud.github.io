import shutil
from pathlib import Path

import pytest

from src import db, export
from src.build import build_site
from src.web import create_app

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def root(tmp_path):
    for folder in ("templates", "static"):
        shutil.copytree(REPO / folder, tmp_path / folder)
    return tmp_path


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "test.db"
    with db.session(path) as conn:
        db.add_project(conn, {"slug": "alpha", "title": "Alpha", "status": "ongoing",
                              "start": "2026-01-01"})
    return path


@pytest.fixture
def client(database, root):
    return create_app(database, root).test_client()


def post(client, address, **data):
    client.get("/site")
    with client.session_transaction() as session:
        data["token"] = session["token"]
    return client.post(address, data=data)


def query(database, function):
    with db.session(database) as conn:
        return function(conn)


def test_skill_add_edit_remove(client, database):
    post(client, "/skills", name="Python", group="Languages", projects="alpha")
    skill = query(database, db.list_skills)[0]
    assert skill["projects"] == ["alpha"]

    post(client, f"/skills/{skill['id']}", name="Python 3", featured="on", projects="alpha")
    assert query(database, db.list_skills)[0]["featured"] is True
    assert query(database, lambda c: db.get_project(c, "alpha"))["skills"] == ["Python 3"]

    post(client, f"/skills/{skill['id']}/delete", confirm="yes")
    assert query(database, db.list_skills) == []
    assert query(database, lambda c: db.get_project(c, "alpha"))["skills"] == []


def test_same_skill_in_other_case_is_not_duplicated(client, database):
    post(client, "/skills", name="Python")
    assert post(client, "/skills", name="python").status_code == 400
    query(database, lambda c: db.update_project(c, "alpha", {"skills": ["PYTHON"]}))
    assert [s["name"] for s in query(database, db.list_skills)] == ["Python"]


def test_deleting_a_project_removes_its_skill_link(database):
    query(database, lambda c: db.save_skill(c, {"name": "C", "projects": ["alpha"]}))
    query(database, lambda c: db.delete_project(c, "alpha"))
    assert query(database, db.list_skills)[0]["projects"] == []


def test_certification_add_edit_remove(client, database, root):
    assert not (build_site_from(database, root) / "certifications").exists()

    post(client, "/certifications", title="Cert", date="2026-05-01",
         url="https://example.com/c")
    cert = query(database, db.list_certifications)[0]
    site = build_site_from(database, root)
    assert "Cert" in (site / "certifications/index.html").read_text()

    post(client, f"/certifications/{cert['id']}", title="Renamed")
    assert query(database, db.list_certifications)[0]["title"] == "Renamed"

    post(client, f"/certifications/{cert['id']}/delete", confirm="yes")
    assert not (build_site_from(database, root) / "certifications").exists()


def build_site_from(database, root):
    return query(database, lambda conn: build_site(conn, root))


def test_site_text_appears_on_home_page(client, database, root):
    post(client, "/site", name="Test Name", descriptor="Short line",
         story="One.\r\n\r\nTwo.", email="me@example.com")
    home = (build_site_from(database, root) / "index.html").read_text()
    for text in ("Test Name", "Short line", "One.\n\nTwo.", "mailto:me@example.com"):
        assert text in home


@pytest.mark.parametrize("address, data", [
    ("/site", {"email": "not-an-email"}),
    ("/certifications", {"title": "X", "url": "javascript:alert(1)"}),
    ("/skills", {"name": "C, Rust"}),
])
def test_invalid_input_saves_nothing(client, database, address, data):
    assert post(client, address, **data).status_code == 400
    assert query(database, db.get_settings) == {}
    assert query(database, db.list_skills) == []
    assert query(database, db.list_certifications) == []


def test_new_content_survives_export_and_import(database, tmp_path):
    with db.session(database) as conn:
        db.save_skill(conn, {"name": "C", "featured": True, "projects": ["alpha"]})
        db.save_certification(conn, {"title": "Cert"})
        db.save_settings(conn, {"name": "N", "story": "a\nb"})
        export.export_yaml(conn, tmp_path / "a.yaml")
    with db.session(tmp_path / "copy.db") as copy:
        export.import_yaml(copy, tmp_path / "a.yaml")
        export.export_yaml(copy, tmp_path / "b.yaml")
    assert (tmp_path / "a.yaml").read_text() == (tmp_path / "b.yaml").read_text()
