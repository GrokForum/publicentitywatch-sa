# RFC PEW-002: Pull-request check and content hardening

- Environment: DEV (working branch)
- Pre-change commit on main: bce260556f737dc67d7e19bc99e4d492c9531e9e
- Site repository pre-change commit on main: 6a52cd660107e852e8f5d536c4fe18e86501e48f

## Goal
Add a read-only pull-request check, correct the Denel department source page, tighten the privacy and site gates, and publish the shared privacy section with an About this site section.

## Register figures
- 27 public entities, of which 21 are PFMA Schedule 2 major public entities.
- 2024-25 audit outcomes: 25 of 27
- shareholder or executive departments: 25 of 27
- annual reports: 14 of 27
- SIU proclamations: not found

## Declared scope: data repository
- this change record: this change record.
- changes/PROTECTION-SETTINGS.md: records the protection settings already active on both repositories. No setting is changed by this change.
- the named exception record: records the named exception for five local file-path values that remain in earlier history.
- changes/the standard-change record: records the proposed standard change for later entity data updates, in neutral wording.
- STATUS.md: records this change.
- .github/workflows/pr-check.yml: builds the site and runs the gates and tests on pull requests, with read-only permissions and pinned actions. It never deploys.
- .github/CODEOWNERS: names @GrokForum as owner of /.github/.
- data/entities/schedule-2-denel.json, data/entities.yaml: point the Denel department source to PDF page 505 of the 2026 Estimates of National Expenditure.
- pipeline/popia_gate.py: catches release labels written with spaces between letters, release labels in file names, and release labels in other text files such as CSV; loads the salt before scanning so a missing salt fails closed; treats a lone initial as a possible personal name; checks unpublished change records against a separate vocabulary; and excludes repository workflow files under .github/ from the served pages of the site repository.
- pipeline/site_gate.py: scans excluded change records, with full commit identifiers in those records left out of the word check, and checks that the privacy page contains the shared privacy section once, followed by About this site.
- pipeline/public_vocabulary.txt: removes job, gates, salt, case, banner, reader, ini and success, and adds ordinary words used by the shared privacy section.
- pipeline/changes_vocabulary.txt: vocabulary for unpublished change records, including the words removed from the public vocabulary.
- pipeline/build_register.py: rejects abbreviated option names, so --force is not accepted.
- pipeline/build_site.py: uses argparse, so --help exits 0 and writes nothing; builds the privacy page from the shared section and About this site.
- shared/watch-privacy-shared-section.html: the shared privacy section, copied byte for byte.
- tests/test_build_register.py: compares website, archive copy, acronym and status notes between the YAML register and the JSON records.
- tests/test_chg002.py: tests for the gate, builder, privacy and register-figure changes.

## Further checks
- pipeline/popia_gate.py: rejects a standalone initial, including when another word follows, as described under Known limits. Schedule and annexure labels such as "Schedule A." and "Annexure A" are not treated as initials. The rand amount marker is not treated as an initial. Also catches the release label that was previously omitted, including numbered, spaced and hyphen-split forms, and partial splits. The publisher path in the SABC annual-report URL is not treated as that label. The public vocabulary rejects job, gates, salt, case, banner, reader, ini and success if any of them is added back. Served file and folder names are checked for release labels.
- pipeline/site_gate.py: fails if the shared privacy section appears on any page other than the privacy page.
- pipeline/changes_vocabulary.txt: adds ordinary words used by the further notes in this change record.
- tests/test_chg002.py: tests for the initial variants and schedule-label controls, the privacy-gate call, the vocabulary denylist, the added release-label forms, the shared section on another page, and release labels in served file and folder names.
- the standard-change record: uses neutral wording for internal release labels.
- this change record: records the further checks.

## Restored release-label checks
- pipeline/popia_gate.py: applies the earlier release-label pattern alongside the current pattern, and applies those earlier boundaries to every release label. Also rejects lowercase dotless initials and quoted, hyphenated and possessive initials. The code names and error messages for this check now use neutral wording.
- pipeline/site_gate.py: uses the renamed code and error message for the release-label check.
- tests/test_chg002.py: tests the listed joined release-label forms in content, file names and folder names; tests dotless initials and negative controls; and shows that the test for the excluded change-record scan fails when that scan is turned off.
- pipeline/changes_vocabulary.txt: adds ordinary words used to describe the restored checks.
- tests/test_review_fixes.py: uses the renamed error message and test name for the release-label check.
- this change record: records these checks and the known limits for initials.

## Declared scope: site repository
- this change record: declares the site repository scope.
- changes/PROTECTION-SETTINGS.md: records the protection settings already active.
- .github/workflows/pr-check.yml: checks the site repository from a fresh checkout, using the data repository gates, with read-only permissions and pinned actions. It never deploys.
- .github/CODEOWNERS: names @GrokForum as owner of /.github/.
- entities/schedule-2-denel/index.html: regenerated page with the Denel department source on PDF page 505.
- privacy/index.html: regenerated page with the shared privacy section and About this site.

## Publishing
COMMERCIAL.md is served: the publishing configuration does not exclude it, and the data licence refers to it.

## SABC annual report link
The SABC annual report link stays on HTTP. On 29 December 2026 the HTTP address returned the PDF, and the HTTPS address failed during the TLS handshake, so HTTPS did not serve the same document.

## Known limits
- The privacy gate can miss a personal name that is also an ordinary approved word. A lone one-letter initial followed by a full stop is rejected.
- Dotless uppercase initials other than "A" and "I" are rejected, except for schedule and annexure labels, the rand amount marker and the compound words for electronic mail.
- Dotless lowercase single letters other than "a" and "i" are rejected when they stand alone, after words such as "by" and "from", or when quoted, hyphenated or possessive. Other uses, such as a letter in a legal paragraph reference, may pass.
- Single "A", "I", "a" and "i" without a full stop are allowed, because they are ordinary English words. The gate therefore cannot catch one of these four letters when it is used as a dotless personal initial.
- Release labels are caught when written as one word, with a number, with spaces between letters, with hyphens between letters, or as a partial split such as two letters, a space and the rest. The earlier pattern also applies, so release labels preceded by an underscore, a digit or a hyphen, or followed by an underscore, are caught in content, file names and folder names.
- The site repository check pins the data repository to one commit. A follow-up switches that pin to the data repository main branch after the data pull request is merged.
- The required status check is not added to the main-branch ruleset in this change. It is added after the check has run on main.
- Five local file-path values remain in earlier history, under the named exception in the named exception record.

## Unchanged
The draft safeguards stay: noindex, the DRAFT banner and robots.txt disallowing all crawling. Pages stays off. No domain is added. The ruleset is not changed.

## Success
The site builds 31 pages; the site, privacy and repository gates report 0 errors; pytest passes.

## Rollback
Revert the commits on this branch. The pre-change commits are bce260556f737dc67d7e19bc99e4d492c9531e9e and 6a52cd660107e852e8f5d536c4fe18e86501e48f.
