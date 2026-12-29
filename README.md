# PublicEntityWatch SA (data and pipeline)

Data, change records and the static-site builder for PublicEntityWatch, the draft public record of South Africa's public entities (planned at entitywatch.grokforum.site).

- `data/entities.yaml`: Wave 1 entity register (PFMA Schedule 2 major public entities plus PRASA, SANRAL, RAF, NSFAS, UIF and SITA), each listing checked against the National Treasury PFMA schedules as at 21 November 2025.
- `data/entities/<id>.json`: one record per entity (`pew.entity/v1`).
- `data/reuse-manifest.json`: sibling exports reused by reference, pinned by SHA-256.
- `pipeline/build_site.py`: builds the draft site into `build/site`.
- `pipeline/site_gate.py`: checks every built page for the draft guards and shared header and footer.

Licences: code AGPL-3.0 (`LICENSE`); data and text CC BY-SA 4.0 (`LICENSE-DATA`).
