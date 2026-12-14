<!-- pr for hydra-db/hydradb. open only after a maintainer has /approved the issue. -->
<!-- branch: iamsiddhesh-dev/hydradb, docs/relationship-property-map-latency (one commit) -->
<!-- title: docs(using): prefer WHERE over a relationship property map for common values -->
<!-- keep every section of their pull request template and fill the rest in yourself. -->

## Summary

adds one bullet to "Limits that look like bugs" in `USING-HYDRADB.md`: filter relationship
properties in `WHERE`, because the property map in the pattern is much slower for common values
and times out, with or without `LIMIT`. docs only; it describes current behaviour and does not
change it.

## Linked issue

Closes #<issue number>

## Checklist

- [ ] Implements an issue a maintainer has `/approved`.
- [x] Small and scoped to that issue.
- [x] Breaking changes described below, or none.

### Breaking changes

None.
