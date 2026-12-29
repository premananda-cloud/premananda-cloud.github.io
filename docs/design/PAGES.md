# Pages to design

Design these in `templates/` and `static/css/`. The manager fills in the content.

| Order | Page | Address | Template | Holds |
|---|---|---|---|---|
| 1 | Landing | `/` | `home.html` | name, descriptor, story, highlights, main skills, email |
| 2 | Shared frame | every page | `base.html` | navigation, logo, fonts, colors (no footer yet) |
| 3 | Projects | `/projects/` | `projects.html` | projects grouped by area |
| 4 | One project | `/projects/<slug>/` | `project.html` | title, status, role, dates, description, skills, links |
| 5 | Skills | `/skills/` | `skills.html` | skills by group, with the projects that show them |
| 6 | Certifications | `/certifications/` | `certifications.html` | list; only exists when you have one |
| 7 | Not found | `/404.html` | not built yet | a short message and a link home |

`macros.html` is not a page. It holds the project entry and link list that pages
1 and 3 share.

## Check each design with
- a long name and a long project title
- a project with no summary, role or links
- an empty section (no highlights, no skills)
- phone width, keyboard only, and reduced motion
