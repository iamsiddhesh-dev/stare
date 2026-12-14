# 0022: file only what survives a check against the upstream docs and code

status: accepted, 2026-12-14

## context
the build left a list of complaints about selfgraph and hydradb. maintainers there approve each
issue before a pull request may link it, so a weak report costs them and us.

## decision
- check every candidate against current docs, open issues and a run; drop what is documented,
  deliberate or already filed, and record why (`docs/oss/README.md`).
- file one measured hydradb performance bug, with a standalone repro.
- the pull request is a doc warning, not an engine fix: the fix is in rust on a path we have only
  read, and we cannot build and test it on this laptop.

## consequences
- four planned candidates produce nothing. the one report that remains was not on the list.
- if a maintainer fixes the engine, the doc bullet should be dropped rather than merged.
