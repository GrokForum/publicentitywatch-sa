# PublicEntityWatch SA (data and pipeline)

Data, change records and the static-site builder for PublicEntityWatch, the draft public record of South Africa's public entities (planned at entitywatch.grokforum.site).

- `data/entities.yaml`: Entity register for the first release (PFMA Schedule 2 major public entities plus PRASA, SANRAL, RAF, NSFAS, UIF and SITA), each listing checked against the National Treasury PFMA schedules as at 21 November 2025.
- `data/entities/<id>.json`: one record per entity (`pew.entity/v1`).
- `data/reuse-manifest.json`: sibling exports reused by reference, pinned by SHA-256.
- `pipeline/build_site.py`: builds the draft site into `build/site`.
- `pipeline/site_gate.py`: checks every built page for the draft guards and shared header and footer.

Licences: code AGPL-3.0 (`LICENSE`); data and text CC BY-SA 4.0 (`LICENSE-DATA`).

## Checks

```sh
python3 pipeline/build_site.py
python3 pipeline/site_gate.py
python3 pipeline/popia_gate.py
python3 pipeline/popia_gate.py --data
pytest
```

Every build and every test session runs `pipeline/popia_gate.py`. The privacy check also runs as part of the site gate. Capitalised words on served pages must be in the reviewed list `pipeline/public_vocabulary.txt`. Office holders are listed in `data/public-office-holders.json` with their `name`, public `role` and an https `source_url`, and may appear only next to that role on a page linking to the source.

The manifest's `cadence_days` is `null` because no refresh is scheduled.

## Site repository

The builder excludes repository files from `build/site`. In the site repository, `LICENSE`, `DATA-LICENSE`, `COMMERCIAL.md`, `README.md`, `changes/` and `STATUS.md` stay in the repository, and `_config.yml` excludes them from publishing. Check a site repository with:

```sh
python3 pipeline/site_gate.py --site-repo ../publicentitywatch-site
python3 pipeline/popia_gate.py --site-repo ../publicentitywatch-site
```
