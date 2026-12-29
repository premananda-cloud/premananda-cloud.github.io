import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest

from src import db
from src.build import build_site

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def root(tmp_path):
    for folder in ("templates", "static"):
        shutil.copytree(REPO / folder, tmp_path / folder)
    return tmp_path


@pytest.fixture
def conn(tmp_path):
    with db.session(tmp_path / "test.db") as connection:
        yield connection


def add(conn, slug, **changes):
    data = {"slug": slug, "title": slug.title(), "status": "ongoing", "start": "2026-01-01"}
    data.update(changes)
    db.add_project(conn, data)


def read(site, address=""):
    return (site / address / "index.html").read_text(encoding="utf-8")


def everything(site):
    return "".join(f.read_text(encoding="utf-8") for f in site.rglob("*.html"))


class Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        self.found += [v for k, v in attrs if k in ("href", "src") and v]


def internal_refs(site):
    for file in site.rglob("*.html"):
        parser = Refs()
        parser.feed(file.read_text(encoding="utf-8"))
        for ref in parser.found:
            if ref.startswith("/"):
                yield file, ref


def test_main_pages_are_generated(conn, root):
    add(conn, "alpha", featured=True)
    site = build_site(conn, root)
    for address in ("", "projects", "skills"):
        assert (site / address / "index.html").is_file()
    assert "Alpha" in read(site) and "Alpha" in read(site, "projects")


def test_only_has_page_projects_get_a_page(conn, root):
    add(conn, "major", has_page=True, body="First.\n\nSecond.")
    add(conn, "minor")
    site = build_site(conn, root)
    assert "<p>Second.</p>" in read(site, "projects/major")
    assert not (site / "projects" / "minor").exists()


def test_hidden_projects_appear_nowhere(conn, root):
    add(conn, "secret", visible=False, featured=True, has_page=True, skills=["Rust"])
    site = build_site(conn, root)
    assert "Secret" not in everything(site)
    assert not (site / "projects" / "secret").exists()


def test_text_is_escaped(conn, root):
    add(conn, "alpha", summary="<script>alert(1)</script>")
    html = read(build_site(conn, root), "projects")
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_every_internal_link_exists(conn, root):
    add(conn, "major", has_page=True, featured=True, skills=["Python"])
    add(conn, "minor", skills=["Python"])
    with conn:
        conn.execute("INSERT INTO certifications (title) VALUES ('Cert')")
    site = build_site(conn, root)
    refs = list(internal_refs(site))
    assert refs
    for file, ref in refs:
        target = site / ref.lstrip("/")
        if ref.endswith("/"):
            target = target / "index.html"
        assert target.is_file(), f"{file.name}: broken link {ref}"


def test_project_css_is_linked_only_when_it_exists(conn, root):
    add(conn, "styled", has_page=True)
    add(conn, "plain", has_page=True)
    (root / "static/css/projects/styled.css").write_text("h1 {}")
    site = build_site(conn, root)
    assert "/css/projects/styled.css" in read(site, "projects/styled")
    assert "/css/projects/" not in read(site, "projects/plain")


def test_removed_project_leaves_no_old_page(conn, root):
    add(conn, "gone", has_page=True)
    site = build_site(conn, root)
    db.delete_project(conn, "gone")
    build_site(conn, root)
    assert not (site / "projects" / "gone").exists()


def test_failed_build_keeps_previous_site(conn, root):
    add(conn, "alpha")
    site = build_site(conn, root)
    before = read(site)
    (root / "templates/skills.html").write_text("{{ no_such_value }}")
    with pytest.raises(Exception):
        build_site(conn, root)
    assert read(site) == before
    assert not list(root.glob(".build-*"))
