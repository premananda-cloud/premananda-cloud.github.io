# Portfolio Manager: Plan

Status: draft, awaiting approval. No code yet.

## 1. Goal
A local web app to add, edit, remove, preview and publish portfolio content,
so no HTML is edited or uploaded by hand.

Out of scope for now: visual design, the landing page animation, the React
`dynamic/` part, logins, hosting the manager online.

## 2. Rules
1. SQLite is the only source of truth.
2. YAML is an export (readable backup and diff). It is never hand-edited.
3. `site/` is output only. Every build replaces it.
4. `templates/` and `static/` are the only places where look and layout live.
5. Publish never force-pushes and never stages files outside its own list.

## 3. Repository layout
    manager/
      app.py          entry point only: creates the app and starts it
      src/
        __init__.py
        web.py        routes (127.0.0.1 only)
        db.py         schema, reads, writes
        validate.py   checks before save and before build
        build.py      database -> site/
        preview.py    serves site/ on port 5001
        export.py     database <-> YAML
        publish.py    git steps
        templates/    the manager's own screens
    tests/            one file per phase
    templates/        public page layouts (Jinja)
      base.html  home.html  projects.html  project.html
      skills.html  certifications.html
    static/           copied into site/ unchanged
      css/base.css
      css/projects/<slug>.css     only where a project needs it
      img/logo/
    data/
      portfolio.db    local, ignored by git
      portfolio.yaml  export, committed
    site/             generated, committed
    docs/manager/

## 4. Published structure
    site/
      index.html
      projects/index.html
      projects/<slug>/index.html     major projects only
      skills/index.html
      certifications/index.html      only once one exists
      css/  img/

Using `<slug>/index.html` gives the address `/projects/<slug>/` instead of
`/projects/<slug>/<slug>.html`.

## 5. Data flow
    browser form -> validate -> portfolio.db
                                    |
              +---------------------+------------------+
              v                                        v
        build     (+ templates, static)            export.py
              v                                        v
           site/  -> preview                  data/portfolio.yaml
              v                                        v
              +------------ publish: commit, push -----+
                                    v
                      GitHub Actions uploads site/
                                    v
                               GitHub Pages

GitHub does not build anything. What you preview is what gets published.

## 6. Database
| Table | Fields |
|---|---|
| projects | id, slug, title, summary, body, area, role, status, start, end, featured, has_page, visible, sort_order |
| links | id, project_id, label, url, sort_order |
| skills | id, name, group, featured, sort_order |
| project_skills | project_id, skill_id |
| certifications | id, title, issuer, date, url |
| settings | key, value (name, descriptor, story, email) |

- `status`: ongoing, paused, planned, completed. Completed needs an end date;
  the others must not have one.
- `slug`: lowercase letters, digits, hyphens; unique.
- `body`: plain paragraphs for the project's own page.
- `visible = no`: kept in the database, left off the site.
- Schema version is stored in `PRAGMA user_version`.

## 7. Manager screens
| Screen | Actions |
|---|---|
| Projects | list, add, edit, hide, delete (asks first), reorder |
| Skills | add, edit, remove, link to projects |
| Certifications | add, edit, remove |
| Site text | name, descriptor, story, email |
| Publish | build, preview, review changes, publish |

"Add custom CSS" on a project creates `static/css/projects/<slug>.css` once.
It is never overwritten, and the project page links it when present.

## 8. Preview
Build into `site/`, then serve that folder on its own port (5001), so paths
behave as they do live. The manager runs on port 5000.

## 9. Publish
1. Show the current branch.
2. Validate. Stop on any error.
3. Build into a temporary folder, then swap it into `site/`.
4. Export the YAML.
5. Show which files changed, and ask to confirm.
6. Stage only `site/`, `data/portfolio.yaml`, `static/`, `templates/`.
7. Commit and push with your existing git setup.
8. If the push is rejected, stop and show git's message.

Only pushes to `main` deploy. On `refrac` you can publish safely while we work.
One-time setting on GitHub: Settings > Pages > Source > GitHub Actions.

## 10. Privacy
The repository is public. Everything in the YAML export, including hidden
projects, can be read by anyone. Keep private notes out of the manager.

## 11. Moving what exists
- Import `assets/projects.yaml` into the database once, then retire it.
- Retire `scripts/add_project.py`, `docs/cli.md`, `docs/yaml-structure.md`.
- Move `static/styling/index.css` to `static/css/base.css`.
- Replace the handwritten pages in `static/` with templates. Homepage text
  moves into Site text and project records.

## 12. Phases
Run all tests with `python -m pytest`. A phase is finished when its tests and
all earlier ones pass, and you have done its manual check. Tests use temporary
folders and databases, never your real data or remote.

### Phase 1: Data
Build: `db.py`, `validate.py`, `export.py`, one-time import of the old YAML.

Tests (`tests/test_phase1_data.py`):
- a new database has all tables and a schema version
- a project can be added, read, edited and deleted, with its links
- rejected: duplicate slug, bad slug, unknown status, completed without an end
  date, end date before start date
- every project in `assets/projects.yaml` is imported
- export, import into an empty database, export again: identical files

Manual check: read `data/portfolio.yaml` and confirm your projects are right.

### Phase 2: Site build
Build: `build.py` and plain public templates.

Tests (`tests/test_phase2_build.py`):
- home, projects and skills pages are generated
- only projects with `has_page` get their own page
- hidden projects appear on no page
- text such as `<script>` in a summary is shown as text, not run
- every internal link and CSS path points to a file that exists
- project CSS is linked only when the file exists
- a removed project leaves no old page behind
- a failed build leaves the previous `site/` untouched

Manual check: open the generated pages and read them.

### Phase 3: Project screens
Build: `app.py`, `web.py`, list, add, edit, hide, delete, reorder.

Tests (`tests/test_phase3_web.py`):
- each action changes the database as expected
- invalid input shows an error and saves nothing
- delete needs confirmation
- a form posted without a valid token is rejected

Manual check: add, edit and remove a dummy project in the browser.

### Phase 4: Preview and publish
Build: `preview.py`, `publish.py`, the Publish screen, the deploy workflow.

Tests (`tests/test_phase4_publish.py`, against a throwaway local repository):
- preview serves the built home page and project pages
- only the listed paths are staged; other changed files stay as they were
- a validation error stops before any commit
- nothing is committed until you confirm
- a rejected push is reported and never forced

Manual check: publish to `refrac`; the live site must not change.

### Phase 5: Skills, certifications, site text
Build: their screens and templates.

Tests (`tests/test_phase5_content.py`):
- add, edit and remove work for skills and certifications
- removing a skill or project also removes the link between them
- the certifications page exists only when there is at least one
- edited site text appears on the home page
- the new data survives export and import

Manual check: change your descriptor and preview it.

### Phase 6: Design
Build: your design in `templates/` and `static/`.

Tests: all earlier tests still pass, with no change to `manager/src/`
except where the design needs new data.

Manual check: phone and desktop widths, keyboard navigation, and the page with
reduced motion turned on. Then merge `refrac` into `main`.

Stack: Python, Flask, Jinja2, built-in `sqlite3`, PyYAML, pytest.
