import pytest

from src import db
from src.web import create_app


@pytest.fixture
def database(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def client(database, tmp_path):
    return create_app(database, tmp_path).test_client()


def token(client):
    client.get("/projects/new")
    with client.session_transaction() as session:
        return session["token"]


def form(client, **changes):
    data = {
        "token": token(client), "title": "My Demo", "status": "ongoing",
        "start": "2026-01-01", "visible": "on",
        "links": "Code | https://example.com/x", "skills": "Python, C",
    }
    data.update(changes)
    return data


def projects(database):
    with db.session(database) as conn:
        return db.list_projects(conn)


def post(client, url, **data):
    return client.post(url, data={"token": token(client), **data})


def test_add_and_edit(client, database):
    assert client.post("/projects/new", data=form(client)).status_code == 302
    saved = projects(database)[0]
    assert (saved["slug"], saved["skills"]) == ("my-demo", ["C", "Python"])
    assert saved["links"] == [{"label": "Code", "url": "https://example.com/x"}]
    assert not saved["featured"] and saved["visible"]

    page = client.get("/projects/my-demo/edit").get_data(as_text=True)
    assert "Code | https://example.com/x" in page

    client.post("/projects/my-demo/edit",
                data=form(client, title="New name", slug="my-demo", featured="on"))
    saved = projects(database)[0]
    assert (saved["title"], saved["featured"]) == ("New name", True)


@pytest.mark.parametrize("changes", [
    {"status": "completed"},
    {"links": "https://example.com"},
    {"title": ""},
])
def test_invalid_input_shows_error_and_saves_nothing(client, database, changes):
    response = client.post("/projects/new", data=form(client, **changes))
    assert response.status_code == 400
    assert 'role="alert"' in response.get_data(as_text=True)
    assert projects(database) == []


def test_typed_text_survives_an_error(client):
    response = client.post("/projects/new",
                           data=form(client, status="completed", summary="Keep this"))
    assert "Keep this" in response.get_data(as_text=True)


def test_hide_and_show(client, database):
    client.post("/projects/new", data=form(client))
    post(client, "/projects/my-demo/visibility")
    assert projects(database)[0]["visible"] is False
    post(client, "/projects/my-demo/visibility")
    assert projects(database)[0]["visible"] is True


def test_reorder(client, database):
    for title in ("One", "Two", "Three"):
        client.post("/projects/new", data=form(client, title=title))
    post(client, "/projects/three/move", direction="up")
    assert [p["slug"] for p in projects(database)] == ["one", "three", "two"]


def test_delete_needs_confirmation(client, database):
    client.post("/projects/new", data=form(client))
    assert client.get("/projects/my-demo/delete").status_code == 200
    assert post(client, "/projects/my-demo/delete").status_code == 400
    assert len(projects(database)) == 1
    post(client, "/projects/my-demo/delete", confirm="yes")
    assert projects(database) == []


def test_post_without_valid_token_is_rejected(client, database):
    data = form(client)
    for bad in ("", "wrong"):
        assert client.post("/projects/new", data={**data, "token": bad}).status_code == 403
    assert projects(database) == []


def test_other_host_names_are_refused(client):
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 403


def test_custom_css_is_never_overwritten_and_follows_slug(client, tmp_path):
    client.post("/projects/new", data=form(client))
    post(client, "/projects/my-demo/css")
    css = tmp_path / "static/css/projects/my-demo.css"
    css.write_text("mine")
    post(client, "/projects/my-demo/css")
    assert css.read_text() == "mine"

    client.post("/projects/my-demo/edit", data=form(client, slug="renamed"))
    assert (tmp_path / "static/css/projects/renamed.css").read_text() == "mine"
