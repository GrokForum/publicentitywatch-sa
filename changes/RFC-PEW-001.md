# RFC PEW-001: Initial release of the entity register and draft site

- Environment: DEV (working branch)
- Pre-change commit on main: e87f913013ca3386a3f3590cec23a9d643007dd3
- Branch: DEV (working branch)

## Goal
Set up the initial release of the entity register for 27 public entities: the 21 PFMA Schedule 2 major public entities plus PRASA, SANRAL, RAF, NSFAS, UIF and SITA, checked against the National Treasury PFMA schedules as at 21 November 2025; add one record per entity; fill Eskom and the other entities with sourced facts; and build a draft site with the shared header and footer, noindex and a DRAFT banner.

## Register and coverage
- The 27 record identifiers are the same in data/entities.yaml and data/entities/*.json.
- release_group in data/entities.yaml is "PFMA Schedule 2" for 21 entities and "added critical national entity" for 6 entities.
- release is "initial" in all 27 YAML entries and in profile.release of all 27 JSON records.
- Corresponding fields in data/entities.yaml match the JSON records: name, shareholder or executive department and its source, official website, archived website copy or note, latest annual report and its note, and 2024-25 audit outcomes.
- Coverage as at 29 December 2026: 2024-25 audit outcomes for 25 of 27; shareholder or executive department for 25 of 27; latest annual report for 14 of 27; mandate, finances and guarantees, and entity response for 1 of 27 (Eskom).
- SIU proclamations, Zondo Commission findings, tender records, budget records, oversight records and operating KPI values: not found or not yet entered, 0 of 27. Eskom reuses TenderWatch and PublicFunds exports by reference.
- Telkom and South African Express have no 2024-25 audit outcome recorded here. The Auditor-General excluded both from the 19 state-owned enterprises in its chart: Telkom is no longer majority-owned by government, and South African Express has been liquidated.

## Declared scope: data repository
- This change record file.
- data/entities.yaml, data/entities/*.json: the register and the 27 entity records, including sourced audit outcomes, departments, annual reports and archived website copies.
- data/reuse-manifest.json: sibling exports reused by reference and pinned by SHA-256, identified by repository and export names.
- data/privacy-rules.txt, data/public-office-holders.json: privacy rules and the public office holder list used by the privacy gate.
- pipeline/build_register.py: creates the register only when run directly; it refuses to overwrite existing curated data unless given an explicit flag.
- pipeline/build_site.py: builds the draft site.
- pipeline/site_gate.py, pipeline/popia_gate.py, pipeline/public_vocabulary.txt: site, privacy and public-wording gates, including a check of every repository text file and changes/.
- pipeline/banned_terms.sha256, pipeline/banned_terms.salt: HMAC-SHA256 digests of withheld terms and the non-secret salt for this repository.
- conftest.py, pytest.ini, tests/test_site.py, tests/test_popia_gate.py, tests/test_review_fixes.py, tests/test_build_register.py: test configuration and tests for the builder, gates and data protection.
- docs/SCHEDULE-DIFFERENCES.md, docs/FIGURE-VERIFICATION.md: differences between the schedule lists and verification of figures.
- STATUS.md: record of the change.
- README.md: documents the checks, the privacy gate, refresh cadence and site repository files, and uses reader wording.
- COMMERCIAL.md: added because line 50 of LICENSE-DATA refers to COMMERCIAL.md, which was missing.
- LICENSE-DATA: removes the grokforum.site attribution URL because that URL returned 404; the attribution name remains.

## Declared scope: site repository
- index.html, soe/index.html, method/index.html, privacy/index.html, entities/*/index.html, assets/site.css, manifest.json: the 31 generated draft pages, stylesheet and manifest.
- _config.yml: excludes repository documentation from publishing.
- README.md: explains which files are served and which are excluded.
- COMMERCIAL.md: added because line 50 of DATA-LICENSE refers to COMMERCIAL.md, which was missing.
- DATA-LICENSE: removes the grokforum.site attribution URL because that URL returned 404; the attribution name remains.
- A file in changes/ declaring the site repository's scope.

## Unchanged
The code licence (LICENSE), the robots.txt exclusion of all crawling, and data/sources/pfma-schedules-2025-11-21.pdf, which are part of the seed commit where present. The remaining licence terms are unchanged. No publishing or scheduled job.

## Success
python3 pipeline/build_site.py builds 31 pages; python3 pipeline/site_gate.py reports 0 errors; python3 pipeline/popia_gate.py --repo reports 0 errors; pytest passes.

## Rollback
git checkout main (e87f913), or delete the branch.

## Follow-up: privacy gate, refresh cadence and site repository files
- Pre-change commit: 5494e274439c36fa628e9ae83d6becc51996e32e
- Add a POPIA gate to every build, the site gate and every test session, with mutation tests.
- Add cadence_days: null to the manifest and validate it in the site gate.
- Add a site-repository mode for the gates: the two licences are served deliberately; _config.yml excludes repository documentation from publishing.
- Rollback: revert the follow-up commit in both repositories.

## Follow-up: sourced facts and public wording
- Pre-change commit: d02713305fb0108e7f73911ce3deb55ed9990704
- Tighten the privacy gate for names in any case, initials, name particles, hyphenated names and URL paths.
- Use reader wording in public files and reject process wording that describes the building of the site.
- Replace unresolved method, privacy and attribution URLs, and add archived website copies or a note for SITA, IDC and RAF.
- Rollback: revert the commits that made these changes.

## Follow-up: declared scope, register protection and change-record checks
- Pre-change commit: e1ff2d9cb8b54a8d63906a46bbdc19d100dfe291
- Declare every changed file on the branch.
- Make the register builder safe to import and protect existing curated data.
- Align the YAML register with the JSON records and extend the repository gate to changes/.
- Rollback: revert the commits that made these changes.
