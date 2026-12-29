"""Database + templates + static -> site/."""

import shutil
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from . import db, export

# Only these folders of static/ are published.
ASSET_FOLDERS = ("css", "img")


def _paragraphs(text):
    blocks = text.replace("\r\n", "\n").split("\n\n")
    return [block.strip() for block in blocks if block.strip()]


def _skill_groups(skills, projects):
    groups = {}
    for skill in skills:
        used_in = [p for p in projects if skill["name"] in p["skills"]]
        groups.setdefault(skill["group"] or "Other", []).append({**skill, "projects": used_in})
    return groups


def _render(conn, root, out):
    env = Environment(
        loader=FileSystemLoader(root / "templates"),
        autoescape=select_autoescape(default=True),
        undefined=StrictUndefined,  # a typo in a template fails the build
        trim_blocks=True,
        lstrip_blocks=True,
    )
    data = export.to_data(conn)
    projects = [p for p in data["projects"] if p["visible"]]
    areas = {}
    for p in projects:
        areas.setdefault(p["area"] or "Other", []).append(p)

    for folder in ASSET_FOLDERS:
        source = root / "static" / folder
        if source.is_dir():
            shutil.copytree(source, out / folder)

    common = {
        "settings": data["settings"],
        "has_certifications": bool(data["certifications"]),
        "has_logo": (out / "img" / "logo" / "logo.svg").is_file(),
    }

    def page(template, address, **context):
        target = out / address / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(template).render(**{**common, "project_css": None, **context})
        target.write_text(html, encoding="utf-8")

    page("home.html", "",
         featured=[p for p in projects if p["featured"]],
         skills=[s for s in data["skills"] if s["featured"]])
    page("projects.html", "projects", areas=areas)
    page("skills.html", "skills", groups=_skill_groups(data["skills"], projects))
    if data["certifications"]:
        page("certifications.html", "certifications", certifications=data["certifications"])

    for p in projects:
        if p["has_page"]:
            css = f"css/projects/{p['slug']}.css"
            page("project.html", f"projects/{p['slug']}",
                 project=p, paragraphs=_paragraphs(p["body"]),
                 project_css=f"/{css}" if (out / css).is_file() else None)

    # Tells GitHub Pages to serve the files exactly as they are.
    (out / ".nojekyll").write_text("", encoding="utf-8")


def build_site(conn, root, out=None):
    """Build into a temporary folder, then swap it in. A failure changes nothing."""
    root = Path(root)
    out = Path(out) if out else root / "site"
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".build-", dir=out.parent) as work:
        new, old = Path(work) / "new", Path(work) / "old"
        new.mkdir()
        _render(conn, root, new)
        if out.exists():
            out.rename(old)
        try:
            new.rename(out)
        except OSError:
            if old.exists():
                old.rename(out)
            raise
    return out
