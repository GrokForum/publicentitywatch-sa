# Standard change: entity data update

Status: draft, proposed 29 December 2026. It takes effect only after approval of the first live build.

Routine updates to existing entity data publish after their gates and reviews, with no separate approval for each update. Other changes still need approval.

## In scope
- Adding or updating facts on an existing entity record or page from a primary source: annual reports, Auditor-General outcomes, Budget Review figures, guarantees, parliamentary meetings, Special Investigating Unit proclamations, commission findings and operating indicators.
- Updating a source link, adding an archived copy, or correcting a figure to match its source.
- Changing "not found" to a sourced value, or a sourced value back to "not found" when the source is withdrawn.
- Updating an entity response or status label when the source supports the change.
- Rebuilding the static site from the data, with no change to the builder, template, gates or style.

## Out of scope
- New entities, new sections or page types, or a template, style, builder, gate, test or licence change.
- Naming any office holder for the first time, or any claim labelled Alleged or Disputed that is about a named person. These need a legal check first.
- Repository visibility, Pages, domain, directory listing, robots and noindex, schedules, and new external data sources.
- Deleting history, force pushes, and any change that fails a gate and needs a gate exception.
- Very large changes: more than 5 entities or more than 200 changed data lines in one change. Split these, or raise a normal change.

## Required checks
1. Every changed number has a primary-source URL and page reference, or reads "not found". Source files are pinned by SHA-256.
2. The data check, privacy gate and site gate report 0 errors. The full test suite passes in the working tree and in a clean export.
3. The review scan is clean, with the approved identity allowlist. The secret scan reports 0 leaks.
4. Link check: no new missing pages, and an archived fallback for any host that blocks automated requests.
5. No internal release wording in public output.
6. Two independent passing reviews bound to the same head commit. If any personal name or privacy-relevant field changes, a privacy review must also pass.

## Implementation
- A dated data branch and one change record in changes/, committed with the GrokForum noreply identity.
- After reviews pass on the head commit, merge that commit to main. The site is built from main.
- After the change, the built page matches the build for that commit, and noindex, robots and the DRAFT banner stay unchanged.

## Rollback
- Revert the merge on main, then rebuild. The prior main commit is recorded in the change record.
- Any correction, complaint or bad published update is logged in the shared incident register, with the cause recorded against the gate that missed it. Hold the affected claim at "Not established" or remove it through this standard change, and seek a legal check if it is a legal question.

## Reporting
- After each change: one short result line with the change, entities, commits before and after, and review results.
- Weekly: a count of standard changes, any rollbacks, and any change rejected as out of scope.
- Review this definition after the first 10 changes, or after any rollback, whichever comes first.
