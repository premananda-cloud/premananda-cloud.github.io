# Using the manager

## Start

    ./scripts/start.sh

It runs at `http://127.0.0.1:5000`. Press Ctrl+C to stop. Needs `uv` and git.

## Screens

| Screen | You can |
|---|---|
| Projects | add, edit, reorder, hide, delete, add a custom CSS file |
| Skills | add, edit, reorder, delete, tick the projects that show each one |
| Certifications | add, edit, delete |
| Site text | name, descriptor, story, public email |
| Preview and publish | build, preview, review changes, publish |

## Project fields

| Field | Note |
|---|---|
| Title | required |
| Slug | page address; made from the title if left empty |
| Summary | one or two sentences |
| Role | what you did, especially in team work |
| Area | groups the projects page |
| Status | `ongoing`, `paused`, `planned`, `completed` |
| Start date | required |
| End date | required for `completed`, empty otherwise |
| Links | one per line: `Label | https://...` |
| Skills | separated by commas |
| Full description | shown on the project's own page |
| Highlight | shows it on the home page |
| Own page | creates `/projects/<slug>/` |
| Show on the site | untick to keep it but leave it out |

## Publish
1. **Build and preview** builds `site/` and writes the YAML.
2. Open the preview and read the file list.
3. Tick the box and press **Publish**.

Publishing from a working branch does not change the live site; only `main`
deploys. Before the first merge into `main`, set on GitHub:
Settings > Pages > Source > **GitHub Actions**.

Publish does not commit code, docs or scripts. Commit those yourself.

## Another computer
A clone has no database. `start.sh` rebuilds it from `data/portfolio.yaml`.

If you pull newer data on a computer that already has a database, the database
does not update itself. Delete `data/portfolio.db` and start again. Anything not
yet published from that computer is lost, so publish before switching.

## Commands

    uv run python manager/app.py            # web manager
    uv run python manager/app.py build      # build site/
    uv run python manager/app.py export     # write the YAML
    uv run python manager/app.py restore    # fill an empty database from the YAML
    uv run python -m pytest                 # tests

## When something fails

| Message | Do this |
|---|---|
| push was refused | the commit is kept; `git pull --rebase`, then review and publish again |
| permission or passphrase error | `ssh-add`, then restart the manager |
| address already in use | stop whatever holds port 5000 or 5001 |
| database has no projects | restore it before publishing |
| files changed since you reviewed | press Build and preview again |

## Privacy
The repository is public. Everything in the YAML, including hidden projects, can
be read by anyone.
