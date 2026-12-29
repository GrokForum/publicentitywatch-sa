# RFC PEW-001: Wave 1 scaffold (data repository)

- Environment: DEV (local repository only)
- Pre-change commit on main: e87f913013ca3386a3f3590cec23a9d643007dd3
- Branch: dev/chg-pew-001-wave1-soe

## Goal
Set up the Wave 1 entity register for the 21 PFMA Schedule 2 major public entities plus PRASA, SANRAL, RAF, NSFAS, UIF and SITA, checked against the National Treasury PFMA schedules as at 21 November 2025; add one record per entity; fill the Eskom pilot with sourced facts; and build a draft site with the shared header and footer, noindex and a DRAFT banner.

## Changes
- data/entities.yaml, data/entities/*.json, data/sources/pfma-schedules-2025-11-21.pdf, data/reuse-manifest.json, data/privacy-rules.txt
- pipeline/build_register.py, pipeline/build_site.py, pipeline/site_gate.py
- tests/test_site.py
- docs/SCHEDULE-DIFFERENCES.md, docs/FIGURE-VERIFICATION.md
- STATUS.md

## Unchanged
Licences and README from the seed commit. No remote repository, push, publishing or scheduled job.

## Success
python3 pipeline/build_site.py builds 31 pages; python3 pipeline/site_gate.py reports 0 errors; pytest passes.

## Rollback
git checkout main (e87f913), or delete the branch.

## Follow-up: privacy gate, refresh cadence and site repository files
- Pre-change commit: 5494e274439c36fa628e9ae83d6becc51996e32e
- Add a POPIA gate to every build, the site gate and every test session, with mutation tests.
- Add `cadence_days: null` to the manifest and validate it in the site gate.
- Add a site-repository mode for the gates: the two licences are served deliberately; `_config.yml` excludes repository documentation from publishing.
- Rollback: revert the follow-up commit in both repositories.
