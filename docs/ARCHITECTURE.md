# Architecture

A static site, generated on your own computer from a database.

## Data flow

    browser form -> validate -> data/portfolio.db
                                      |
                          "Build and preview"
                        +-------------+--------------+
                        v                            v
          site/ (with templates, static)     data/portfolio.yaml
                        |
                  preview :5001
                        |
                    "Publish"  ->  git commit and push
                                      |
                        push to main -> GitHub Actions uploads site/

GitHub builds nothing. What you preview is what is uploaded.

## Folders

| Path | What it is | Edit by hand? |
|---|---|---|
| `manager/app.py` | entry point | yes (code) |
| `manager/src/` | manager code and its screens | yes (code) |
| `manager/tests/` | tests, one file per phase | yes (code) |
| `templates/` | public page layouts (Jinja) | yes, this is the design |
| `static/css/`, `static/img/` | copied into `site/` | yes, this is the design |
| `data/portfolio.db` | source of truth, ignored by git | no, use the manager |
| `data/portfolio.yaml` | committed export and backup | no |
| `site/` | generated output | no, every build replaces it |
| `scripts/start.sh` | starts the manager | yes |
| `.github/workflows/deploy.yml` | deploys `site/` from `main` | rarely |

`dynamic/` is reserved for the later React and animation work. It is not built.

## Modules in `manager/src/`

| Module | Job |
|---|---|
| `db.py` | schema, reads and writes |
| `validate.py` | rules checked before saving |
| `export.py` | database to and from YAML |
| `build.py` | database to `site/` |
| `preview.py` | serves `site/` |
| `publish.py` | review, commit, push |
| `web.py` | project and publish screens |
| `content.py` | skill, certification and site text screens |

## Database
Tables: `projects`, `links`, `skills`, `project_skills`, `certifications`,
`settings`. Schema version is in `PRAGMA user_version` (currently 1).

## Pages

| Address | Template | Built when |
|---|---|---|
| `/` | `home.html` | always |
| `/projects/` | `projects.html` | always |
| `/projects/<slug>/` | `project.html` | the project is visible and has its own page |
| `/skills/` | `skills.html` | always |
| `/certifications/` | `certifications.html` | at least one certification exists |

`base.html` is the shared frame and `macros.html` holds shared pieces. Only
`static/css` and `static/img` are published.

## Decisions

| Decision | Reason |
|---|---|
| Database first, YAML as export | edit through forms; keep a readable history in git |
| Build locally, commit `site/` | preview and live site are the same files |
| Templates separate from content | change design without touching data |
| Build into a temporary folder, then swap | a failed build leaves the old site |
| Publish commits only `site/`, the YAML, `static/`, `templates/` | unrelated work is never published by accident |
| Manager listens on `127.0.0.1` only, with form tokens | other machines and websites cannot change your data |

## Leftovers to remove
These predate the manager and nothing uses them for the new site:
`assets/projects.yaml` (still read by the phase 1 import test),
`scripts/add_project.py`, `docs/cli.md`, `docs/yaml-structure.md`, `main.py`,
the HTML files under `static/` and `static/styling/`.
