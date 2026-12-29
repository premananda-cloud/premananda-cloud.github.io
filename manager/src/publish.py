"""Build, show what changed, then commit and push only the manager's paths."""

import hashlib
import os
import subprocess
from pathlib import Path

from . import db, export
from .build import build_site
from .validate import ValidationError, check_project

PATHS = ("site", "data/portfolio.yaml", "static", "templates")


class PublishError(RuntimeError):
    pass


def git(root, *args, check=True):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")  # fail, don't hang
    try:
        result = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args], cwd=root, env=env,
            capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        raise PublishError(f"git {args[0]} took too long and was stopped")
    if check and result.returncode:
        raise PublishError((result.stderr or result.stdout).strip())
    return result


def current_branch(root):
    result = git(root, "symbolic-ref", "--short", "HEAD", check=False)
    if result.returncode:
        raise PublishError("you are not on a branch; check one out first")
    return result.stdout.strip()


def changed_files(root):
    """[(state, path)] for files under PATHS that differ from the last commit."""
    out = git(root, "status", "--porcelain", "-z", "--no-renames",
              "--untracked-files=all", "--", *PATHS).stdout
    return [(entry[:2].strip(), entry[3:]) for entry in out.split("\0") if entry]


def unpushed_commits(root, branch):
    remote = f"refs/remotes/origin/{branch}"
    if git(root, "rev-parse", "--verify", "-q", remote, check=False).returncode:
        return []
    return git(root, "log", "--format=%h %s", f"{remote}..HEAD").stdout.splitlines()


def _fingerprint(root, files):
    """Changes whenever anything that would be committed changes."""
    digest = hashlib.sha256(git(root, "rev-parse", "HEAD").stdout.encode())
    for state, name in files:
        path = Path(root) / name
        content = path.read_bytes() if path.is_file() else b""
        digest.update(f"{state}\0{name}\0{len(content)}\0".encode() + content)
    return digest.hexdigest()


def _review(root):
    branch = current_branch(root)
    files = changed_files(root)
    return {
        "branch": branch,
        "files": files,
        "unpushed": unpushed_commits(root, branch),
        "fingerprint": _fingerprint(root, files),
    }


def prepare(database, root):
    """Validate, build and export. Commits nothing."""
    root = Path(root)
    current_branch(root)
    with db.session(database) as conn:
        projects = db.list_projects(conn)
        if not projects:
            raise PublishError("the database has no projects; restore it first, "
                               "or publishing would empty your site")
        for project in projects:
            try:
                check_project(project)
            except ValidationError as error:
                raise PublishError(f"{project['title']}: {error}")
        build_site(conn, root)
        export.export_yaml(conn, root / "data" / "portfolio.yaml")
    return _review(root)


def publish(root, message, fingerprint):
    """Commit what was reviewed and push it. Never forces."""
    review = _review(root)
    if review["fingerprint"] != fingerprint:
        raise PublishError("files changed since you reviewed them; review again")
    if git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0:
        raise PublishError("a merge is in progress; finish it first")

    if review["files"]:
        names = [name for _, name in review["files"]]
        git(root, "add", "-A", "--", *names)
        # Naming the files keeps anything else you have staged out of the commit.
        git(root, "commit", "-m", message.strip() or "Update portfolio", "--", *names)
    elif not review["unpushed"]:
        raise PublishError("there is nothing to publish")

    branch = review["branch"]
    result = git(root, "push", "origin", f"HEAD:refs/heads/{branch}", check=False)
    if result.returncode:
        raise PublishError(
            "the commit is saved on this computer, but the push was refused:\n"
            + result.stderr.strip())
    return branch
