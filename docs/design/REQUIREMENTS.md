# Design requirements

What has been asked for. The design itself is still to come.

## Feel
- clean and structured
- a soft, calm landing
- design should convey, not only state

## Do not
- neon gradients
- pill shapes
- the generic AI-generated look
- tiny text floating around

## Brand
- fonts and colors: [`assets/font_and_color.md`](../../assets/font_and_color.md)
- logo: the filler mark in `assets/logo/` (published copy in `static/img/logo/`)
- the brand file also says no gradients or drop shadows, and keeps the accent to
  one detail at about 5%

## Landing page
- the visitor arrives, then scrolls
- name and a short descriptor first
- a story section
- highlighted projects and main skills
- not filled with every project; details live on their own pages
- a tasteful feature or transition on scroll
- first define the layout in plain HTML, without JavaScript or plugins

## Other pages
- projects, skills and certifications each have their own page
- a major project may have its own page; others link out
- the look can have shared CSS, plus per-project CSS where needed

## Later
React and animation in `dynamic/`, separate from the static site.

## Content
- student moving toward quantitative finance; no job title claimed
- neither overstate nor understate the work

## How to work
1. Discuss, then confirm.
2. Write a plan.
3. Then build, trying a few versions before choosing.

## Not decided yet
- which of the three palettes
- body and heading fonts from the brand file
- landing page layout and the scroll effect
- light only, or dark mode too

## Suggested checks (not requested, proposed)
- works at phone width and by keyboard
- respects reduced motion
- readable contrast
- fonts served from the site itself
