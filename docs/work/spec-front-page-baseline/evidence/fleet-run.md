# M1 fleet regression run (2026-12-24), counts only

`spec_check.py` was run on every work item README of this repo and of the fleet root, once with the scripts of `main`
before the build and once with the scripts of this branch; the outputs stayed in a temp folder.

- Items checked: 208
- Items whose errors changed: 0 (the first pass of the build changed 30: items without a `created` key; fixed, see
  Build amendments)
