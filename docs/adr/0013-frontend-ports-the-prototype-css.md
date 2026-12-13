# 0013: the frontend keeps the prototype's css, on tailwind tokens without its reset

status: accepted, 2026-12-13

## context
the approved design is a working html and css prototype with its own tokens, element defaults and
component classes. the app is react, typescript and tailwind, and has to look like the prototype,
not like a second reading of it.

## decision
- the prototype's `:root` values are the tailwind theme (`frontend/src/styles/index.css`), so
  `bg-paper`, `font-serif` and `rounded-lg` mean what the design means.
- its component classes are copied into the `components` layer, page rules scoped under one class
  per page. they were not rewritten as utility strings.
- tailwind's preflight reset is not imported: the prototype has its own element defaults, and
  preflight changes headings, lists and buttons.
- no component library, chart library or graph library. the path diagram is two dozen lines of
  svg over ordinary grid boxes.

## consequences
a screenshot of the app and of the prototype line up to within a few pixels, which made review a
side-by-side comparison. the cost: styling lives mostly in css files rather than in jsx, and a new
screen should reuse the existing classes before adding utilities. the built app is about 104 kb of
javascript and 14 kb of css, gzipped.
