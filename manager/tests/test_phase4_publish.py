import shutil
import subprocess
import urllib.request
from pathlib import Path

import pytest

from src import db, preview, publish
from src.web import create_app

REPO = Path(__file__).resolve().parents[2]


def run(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remote(tmp_path):
    run(tmp_path, "init", "--bare", "-b", "work", "remote.git")
    return tmp_path / "remote.git"


@pytest.fixture
def root(tmp_path, remote):
    """A throwaway copy of the project with its own local 'GitHub'."""
    root = tmp_path / "repo"
    for folder in ("templates", "static"):
        shutil.copytree(REPO / folder, root / folder)
    (root / "notes.txt").write_text("first")
    (root / ".gitignore").write_text("*.db\n")
    run(root, "init", "-b", "work")
    run(root, "config", "user.name", "Test")
    run(root, "config", "user.email", "test@example.com")
    run(root, "config", "commit.gpgsign", "false")
    run(root, "add", ".")
    run(root, "commit", "-m", "start")
    run(root, "remote", "add", "origin", str(remote))
    run(root, "push", "origin", "work")
    return root


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "test.db"
    with db.session(path) as conn:
        db.add_project(conn, {"slug": "alpha", "title": "Alpha", "status": "ongoing",
                              "start": "2026-01-01", "has_page": True})
    return path


def head(path, ref="HEAD"):
    return run(path, "rev-parse", ref)


def test_preview_serves_home_and_project_pages(database, root):
    publish.prepare(database, root)
    server = preview.start(root / "site", port=0)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        for address in ("/", "/projects/alpha/"):
            assert urllib.request.urlopen(base + address).status == 200
    finally:
        server.shutdown()
        server.server_close()


def test_prepare_commits_nothing(database, root, remote):
    before = head(root)
    review = publish.prepare(database, root)
    assert any(name == "site/index.html" for _, name in review["files"])
    assert head(root) == before == head(remote, "work")


def test_only_listed_paths_are_committed(database, root, remote):
    (root / "notes.txt").write_text("edited, not staged")
    (root / "private.txt").write_text("staged by hand")
    run(root, "add", "private.txt")
    review = publish.prepare(database, root)
    publish.publish(root, "msg", review["fingerprint"])

    committed = run(root, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert "data/portfolio.yaml" in committed
    assert all(n.startswith(("site/", "data/", "static/", "templates/")) for n in committed)
    status = run(root, "status", "--porcelain")
    assert "A  private.txt" in status and "notes.txt" in status
    assert head(remote, "work") == head(root)


def test_invalid_data_stops_before_any_commit(database, root):
    with db.session(database) as conn, conn:
        conn.execute("UPDATE projects SET status = 'completed'")
    before = head(root)
    with pytest.raises(publish.PublishError):
        publish.prepare(database, root)
    assert head(root) == before and not (root / "site").exists()


def test_empty_database_is_refused(tmp_path, root):
    with pytest.raises(publish.PublishError):
        publish.prepare(tmp_path / "empty.db", root)


def test_changes_after_review_need_a_new_review(database, root):
    review = publish.prepare(database, root)
    (root / "site/index.html").write_text("changed by hand")
    before = head(root)
    with pytest.raises(publish.PublishError):
        publish.publish(root, "msg", review["fingerprint"])
    assert head(root) == before


def test_web_publish_needs_confirmation(database, root):
    client = create_app(database, root).test_client()
    client.get("/publish")
    with client.session_transaction() as session:
        token = session["token"]
    before = head(root)
    response = client.post("/publish", data={"token": token, "action": "publish"})
    assert response.status_code == 400 and head(root) == before


def test_rejected_push_is_reported_and_not_forced(database, root, remote, tmp_path):
    run(tmp_path, "clone", str(remote), "other")
    other = tmp_path / "other"
    run(other, "-c", "user.name=O", "-c", "user.email=o@example.com",
        "commit", "--allow-empty", "-m", "from elsewhere")
    run(other, "push", "origin", "work")
    remote_before = head(remote, "work")

    review = publish.prepare(database, root)
    with pytest.raises(publish.PublishError, match="refused"):
        publish.publish(root, "msg", review["fingerprint"])
    assert head(remote, "work") == remote_before
    assert publish.unpushed_commits(root, "work")  # kept, and listed next time
