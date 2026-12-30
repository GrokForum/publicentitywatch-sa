#!/usr/bin/env python3
"""Build the PublicEntityWatch draft site from data/entities/*.json.

Usage: python3 pipeline/build_site.py [output_dir]   (default: build/site)
Standard library only. Output is static HTML and CSS, with no scripts.
"""
import argparse
import html
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import popia_gate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "entities"
SITE_NAME = "PublicEntityWatch"
NF = "not found"
LABELS = ("Proven", "Established", "Alleged", "Disputed", "Not established")

DRAFT = ('<div class="draft" role="note"><p><strong>DRAFT.</strong> This site is an unfinished draft and is not published. '
         'It is not indexed. Every fact carries a source and a label.</p></div>')
NAV = [("/", "Home"), ("/method/", "Method"), ("/privacy/", "Privacy"), ("/soe/", "State-owned enterprises")]
FOOTER = (
    '<footer><p>Fact labels: Proven, Established, Alleged, Disputed, Not established (<a href="/method/">Method</a>). '
    '<a href="/privacy/">Privacy notice</a>.</p>\n'
    '<p><a href="https://watch.grokforum.site/" rel="noopener noreferrer">Part of the Watch network — watch.grokforum.site</a></p>\n'
    '<p>Software: AGPL-3.0. Data and text: CC BY-SA 4.0.</p>\n'
    '<p><abbr title="Errors and omissions excepted">E&amp;OE</abbr>. Findings are subject to the source data. Our methodology is '
    'published on the <a href="/method/">Method</a> page. Report errors to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a>; '
    'confirmed errors will be retracted.</p></footer>'
)
CSS = """body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5;margin:0;color:#1b1b1b;background:#fff}
.skip{position:absolute;left:-9999px}
.skip:focus{position:static}
.draft{background:#fff4d6;border-bottom:2px solid #c98a00;padding:.5rem 1rem}
header,main,footer{max-width:64rem;margin:0 auto;padding:0 1rem}
.brand{font-weight:700;font-size:1.2rem}
nav ul{list-style:none;padding:0;display:flex;gap:1rem;flex-wrap:wrap}
table{border-collapse:collapse;width:100%;margin:1rem 0}
th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:#f3f3f3}
.label{display:inline-block;border:1px solid #888;border-radius:3px;padding:0 .35rem;font-size:.85rem}
.nf{color:#555;font-style:italic}
footer{border-top:1px solid #ccc;margin-top:2rem;padding-top:1rem;font-size:.9rem}
"""

AFS_LINKS = {"schedule-2-eskom": "https://www.eskom.co.za/wp-content/uploads/2026/09/Eskom-annual-financial-statements-2026-August.pdf"}

SECTIONS = [
    ("mandate", "Mandate"),
    ("finances_and_guarantees", "Finances and guarantees"),
    ("audit_outcomes", "AGSA audit outcomes"),
    ("tenders", "Tenders"),
    ("budgets", "Budgets"),
    ("oversight", "Oversight (PMG, SCOPA)"),
    ("siu_proclamations", "SIU proclamations"),
    ("zondo_findings", "Zondo Commission findings"),
    ("operating_kpis", "Operating KPIs"),
    ("entity_response", "Entity response"),
]


def e(v):
    return html.escape(str(v), quote=True)


def nf():
    return f'<span class="nf">{NF}</span>'


def link(url, text):
    if not url:
        return nf()
    return f'<a href="{e(url)}" rel="noopener noreferrer">{e(text)}</a>'


def label(v):
    return f'<span class="label">{e(v)}</span>' if v in LABELS else nf()


def page(path, title, body):
    nav = "".join(
        f'<li><a href="{h}"{" aria-current=\"page\"" if h == path else ""}>{e(t)}</a></li>' for h, t in NAV
    )
    return f"""<!doctype html>
<html lang="en-ZA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<link rel="stylesheet" href="/assets/site.css">
<title>DRAFT · {e(title)} · {SITE_NAME}</title>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{DRAFT}
<header><p class="brand"><a href="/">{SITE_NAME}</a></p>
<nav aria-label="Site"><ul>{nav}</ul></nav></header>
<main id="main">
{body}
</main>
{FOOTER}
</body>
</html>
"""


def register_order():
    ids = []
    for line in (ROOT / "data" / "entities.yaml").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("- id:"):
            ids.append(json.loads(s[len("- id:"):].strip()))
    return ids


def load_entities():
    out = []
    for eid in register_order():
        out.append(json.loads((DATA / f"{eid}.json").read_text(encoding="utf-8")))
    return out


def entity_table(entities):
    rows = []
    for d in entities:
        p = d["profile"]
        rows.append(
            "<tr>"
            f'<td><a href="/entities/{e(d["id"])}/">{e(p["name"])}</a></td>'
            f'<td>{e(p["short_name"])}</td>'
            f'<td>{e(p["type_or_schedule"])}, item {e(p["schedule_item_number"])}</td>'
            f'<td>{e(p["parent_department"]) if p.get("parent_department") else nf()}</td>'
            f'<td>{link(p.get("website"), p["website"]) if p.get("website") else nf()}</td>'
            f'<td>{link(p["source_url"], "PFMA schedules, 21 November 2025")}</td>'
            "</tr>"
        )
    return (
        "<table><thead><tr><th scope=\"col\">Entity (as listed)</th><th scope=\"col\">Short name</th>"
        "<th scope=\"col\">PFMA schedule</th><th scope=\"col\">Shareholder or executive department</th>"
        "<th scope=\"col\">Official website</th><th scope=\"col\">Schedule source</th></tr></thead><tbody>\n"
        + "\n".join(rows) + "\n</tbody></table>"
    )


def render_item(key, it):
    """Render one record as a table row: record | label | source | entity response."""
    if key == "finances_and_guarantees":
        rec = f'{e(it["fy"])}: {e(it["metric"])}: {e(it["value"])}'
    elif key == "audit_outcomes":
        parts = [f'{e(it["fy"])}: {e(it["opinion"])}'.rstrip(".")]
        for f in ("basis", "going_concern", "submission_status", "auditor"):
            if it.get(f):
                parts.append(e(it[f]).rstrip("."))
        rec = ". ".join(parts)
    else:
        text = it.get("text", "")
        rec = (f'{e(it["topic"])}: ' if it.get("topic") else "") + (f"<q>{e(text)}</q>" if it.get("quote") else e(text))
    src = link(it.get("source_url"), it.get("source_locator") or "Source")
    return rec, label(it.get("label")), src


def section_html(d, key, title):
    h = f'<h2 id="{key}">{e(title)}</h2>'
    if key == "mandate":
        items = [m for m in (d.get("mandate"), d.get("mandate_secondary")) if m and m.get("text")]
    else:
        items = d.get(key) or []
    if key == "entity_response":
        # Responses are shown beside the findings they answer; this section lists them in full.
        pass
    if not items:
        extra = ""
        if key == "tenders" and d.get("tenders_ref"):
            r = d["tenders_ref"]
            counts = "; ".join(f"{e(k)}: {v} award rows" for k, v in r.get("award_rows", {}).items())
            extra = (f'<p>Award records are reused by reference from TenderWatch SA ({counts}). '
                     f'{link(r.get("tenderwatch_url"), "TenderWatch SA")}. Award details: {nf()}.</p>')
        if key == "budgets" and d.get("budgets_ref"):
            extra = f'<p>Budget records are reused by reference from PublicFunds SA. No budget rows for this entity were found in that export.</p>'
        if key == "operating_kpis" and d.get("operating_kpis_planned"):
            extra = "<p>KPIs to be recorded from the tabled annual report: " + e(", ".join(d["operating_kpis_planned"])) + f". Values: {nf()}.</p>"
        return h + f"<p>{nf()}</p>" + extra
    show_resp = key != "entity_response"
    head = "<tr><th scope=\"col\">Record</th><th scope=\"col\">Label</th><th scope=\"col\">Source</th>" + (
        "<th scope=\"col\">Entity response</th>" if show_resp else "") + "</tr>"
    rows = []
    responses = d.get("entity_response") or []
    for it in items:
        rec, lab, src = render_item(key, it)
        row = f"<tr><td>{rec}</td><td>{lab}</td><td>{src}</td>"
        if show_resp:
            resp = nf()
            if key == "audit_outcomes" and it["fy"] == "2025/26" and responses:
                resp = "<br>".join(f"<q>{e(r['text'])}</q> {label(r.get('label'))} {link(r.get('source_url'), r.get('source_locator') or 'Source')}" for r in responses)
            row += f"<td>{resp}</td>"
        rows.append(row + "</tr>")
    return h + f"<table><thead>{head}</thead><tbody>\n" + "\n".join(rows) + "\n</tbody></table>"



def website_cell(p):
    if not p.get("website"):
        return nf()
    cell = link(p.get("website"), p["website"])
    if p.get("website_archive_url"):
        cell += " Archived copy: " + link(p.get("website_archive_url"), "Internet Archive")
    if p.get("website_archive_note"):
        cell += " " + e(p["website_archive_note"])
    return cell


def entity_page(d):
    p = d["profile"]
    body = [f'<h1>{e(p["short_name"])}</h1>',
            "<table><tbody>",
            f'<tr><th scope="row">Name as listed in the PFMA schedules</th><td>{e(p["name"])}</td></tr>',
            f'<tr><th scope="row">PFMA schedule</th><td>{e(p["type_or_schedule"])}, item {e(p["schedule_item_number"])}. {label("Proven")} {link(p["source_url"], "PFMA schedules, 21 November 2025")}</td></tr>',
            f'<tr><th scope="row">Shareholder or executive department</th><td>{(e(p["parent_department"]) + " " + link(p.get("parent_department_source_url"), "Source")) if p.get("parent_department") else nf()}</td></tr>',
            f'<tr><th scope="row">Official website</th><td>{website_cell(p)}</td></tr>',
            f'<tr><th scope="row">Latest annual report</th><td>{link(p.get("annual_report_url"), "Annual report") if p.get("annual_report_url") else nf()}{(" " + e(p["annual_report_note"])) if p.get("annual_report_note") else ""}{(" " + link(AFS_LINKS[d["id"]], "Annual financial statements")) if d["id"] in AFS_LINKS else ""}</td></tr>',
            "</tbody></table>"]
    for s in d.get("status_notes") or []:
        src = link(s.get("source_url"), s.get("source_locator") or "Source") if s.get("source_url") else ""
        body.append(f'<p>{e(s["claim"])} {label(s.get("label")) if s.get("label") else ""} {src}</p>')
    for key, title in SECTIONS:
        body.append(section_html(d, key, title))
    return page(f'/entities/{d["id"]}/', p["short_name"], "\n".join(body))


SHARED_PRIVACY_PATH = ROOT / "shared" / "watch-privacy-shared-section.html"
ABOUT_THIS_SITE = """<section id="about-this-site">
<h2>About this site</h2>

<h3>What this site is</h3>
<p>PublicEntityWatch is a fact-first, zero-bias public record of South Africa's public entities. This site covers the major public entities listed in Schedule 2 of the Public Finance Management Act (PFMA), as listed by the National Treasury on 21 November 2025, plus the Passenger Rail Agency of South Africa, the South African National Roads Agency, the Road Accident Fund, the National Student Financial Aid Scheme, the Unemployment Insurance Fund and the State Information Technology Agency. Our methodology is published on the <a href="/method/">Method</a> page.</p>

<h3>Sources</h3>
<ul>
<li>Primary sources such as the National Treasury, the Auditor-General of South Africa, tabled annual reports and Parliament. If a figure cannot be found in a primary source, the field shows "not found".</li>
<li>The PFMA schedules published by the National Treasury on 21 November 2025.</li>
<li>Tender award records reused from TenderWatch SA, and budget and audit datasets reused from PublicFunds SA, by reference to pinned exports.</li>
</ul>

<h3>What this site publishes and holds</h3>
<p>A register of public entities, with each entity's PFMA schedule and item, shareholder or executive department, official website and schedule source, and a page for each entity.</p>

<h3>Names and masking on this site</h3>
<p>Office holders are named only in their public role. Private persons are not named.</p>

<h3>Scores, ratings and replies</h3>
<p>This site does not publish scores or ratings. Where an entity has responded to a finding, its response is shown beside the finding.</p>

<h3>Visitor counter on this site</h3>
<p>This site does not use a visitor counter.</p>

<h3>How long information stays</h3>
<p>Each build replaces the published pages. Earlier versions stay in the site's repository history. E-mail sent to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a> is kept in that mailbox while the request is handled.</p>

<h3>Corrections on this site</h3>
<p>To ask us to correct or remove an entry, write to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a>.</p>
</section>"""


def privacy_body():
    shared = SHARED_PRIVACY_PATH.read_text(encoding="utf-8")
    return "<h1>Privacy notice</h1>\n" + shared + "\n" + ABOUT_THIS_SITE


def build(out):
    out = Path(out)
    errors = popia_gate.check_data()
    if errors:
        raise SystemExit("POPIA gate failed on data:\n" + "\n".join(errors))
    errors = popia_gate.check_repo()
    if errors:
        raise SystemExit("repository check failed:\n" + "\n".join(errors))
    resolved = out.resolve()
    if (out / ".git").exists() or resolved == ROOT or resolved in ROOT.parents or ROOT / "data" == resolved or (ROOT / "data") in resolved.parents:
        raise SystemExit("refusing to replace a repository or source directory; build into a separate directory")
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    (out / "assets" / "site.css").write_text(CSS, encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    ents = load_entities()
    table = entity_table(ents)
    intro = ("<p>A fact-first, zero-bias public record of South Africa&#x27;s public entities. This first release covers the major public entities "
             "listed in Schedule 2 of the Public Finance Management Act (PFMA), as listed by the National Treasury on 21 November 2025, "
             "plus the Passenger Rail Agency of South Africa, the South African National Roads Agency, the Road Accident Fund, the National "
             "Student Financial Aid Scheme, the Unemployment Insurance Fund and the State Information Technology Agency.</p>")
    pages = {
        "index.html": page("/", "Home", f"<h1>{SITE_NAME}</h1>\n{intro}\n<h2>Entities in this first release</h2>\n{table}"),
        "soe/index.html": page("/soe/", "State-owned enterprises", f"<h1>State-owned enterprises and critical national entities</h1>\n{table}"),
        "method/index.html": page("/method/", "Method", METHOD),
        "privacy/index.html": page("/privacy/", "Privacy", privacy_body()),
    }
    for d in ents:
        pages[f'entities/{d["id"]}/index.html'] = entity_page(d)
    pages["404.html"] = page(
        "/404.html",
        "Page not found",
        '<h1>Page not found</h1>\n<p>This page is not on the draft site. The <a href="/">home page</a> is on this draft site.</p>',
    )
    for rel, content in pages.items():
        fp = out / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")
    manifest = {
        "schema": "publicentitywatch.manifest/v1", "site_id": "publicentitywatch-sa", "name": SITE_NAME, "status": "DRAFT",
        "data_as_of": "2026-12-29",
        # No refresh is scheduled; set to a positive whole number only when one is running.
        "cadence_days": None, "indexable": False,
        "methodology_url": "/method/", "privacy_url": "/privacy/",
        "licence_code": "AGPL-3.0", "licence_data": "CC BY-SA 4.0", "contact": "privacy@grokforum.site",
        "pages": ["/", "/soe/", "/method/", "/privacy/"] + [f'/entities/{d["id"]}/' for d in ents],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    errors = popia_gate.check_site(out)
    if errors:
        shutil.rmtree(out)
        raise SystemExit("POPIA gate failed on built site; output removed:\n" + "\n".join(errors))
    return len(pages)


METHOD = """<h1>Method</h1>
<p>Every figure on this site links to a primary source, such as the National Treasury, the Auditor-General of South Africa, a tabled annual report or Parliament. If a figure cannot be found in a primary source, the field shows "not found".</p>
<h2>Fact labels</h2>
<table><thead><tr><th scope="col">Label</th><th scope="col">Meaning</th></tr></thead><tbody>
<tr><td>Proven</td><td>Established by an official primary record, such as an audit report, a National Treasury publication, a court judgment, a Government Gazette proclamation or a tabled annual report.</td></tr>
<tr><td>Established</td><td>Corroborated by more than one independent official or parliamentary record.</td></tr>
<tr><td>Alleged</td><td>Reported in a complaint, investigation scope, parliamentary question or news report, but not yet proven or ruled on.</td></tr>
<tr><td>Disputed</td><td>Formally contested by the entity or another party. Both positions are linked side by side.</td></tr>
<tr><td>Not established</td><td>Investigated or tested and found unsubstantiated or inconclusive.</td></tr>
</tbody></table>
<h2>Entity responses</h2>
<p>Where an entity has responded to a finding, its response is shown beside the finding.</p>
<h2>Reused data</h2>
<p>Tender award records are reused from <a href="https://tenderwatch.grokforum.site/" rel="noopener noreferrer">TenderWatch SA</a>, and budget and audit datasets from <a href="https://publicfunds.grokforum.site/" rel="noopener noreferrer">PublicFunds SA</a>, by reference to pinned exports.</p>
<h2>People named</h2>
<p>Office holders are named only in their public role. Private persons are not named.</p>"""


SITE_REPO_KEEP = {
    ".git", ".github", "changes", "README.md", "STATUS.md", "_config.yml",
    "LICENSE", "DATA-LICENSE", "COMMERCIAL.md",
}


def sync_site_repo(built, site_repo):
    """Copy a built site into the site repository without removing repository files."""
    built = Path(built)
    site_repo = Path(site_repo)
    if not built.is_dir() or not site_repo.is_dir():
        raise SystemExit("built site or site repository missing")
    for required in (".github/CODEOWNERS", ".github/workflows/pr-check.yml"):
        if not (site_repo / required).is_file() or (site_repo / required).is_symlink():
            raise SystemExit(f"{required} missing from the site repository")
    for root in (built, site_repo):
        for path in root.rglob("*"):
            if path.is_symlink():
                raise SystemExit("symbolic link in the built site or site repository")
    generated = set()
    for src in sorted(built.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(built)
        if rel.parts[0] in SITE_REPO_KEEP:
            continue
        dest = site_repo / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
        generated.add(rel.as_posix())
    for dest in sorted(site_repo.rglob("*")):
        if not dest.is_file():
            continue
        rel = dest.relative_to(site_repo)
        if rel.parts[0] in SITE_REPO_KEEP:
            continue
        if rel.as_posix() not in generated and dest.suffix.lower() in {".html", ".css", ".txt", ".json", ".xml"}:
            dest.unlink()
    return len(generated)

def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the PublicEntityWatch draft site from data/entities/*.json.")
    parser.add_argument("output_dir", nargs="?", default=str(ROOT / "build" / "site"), help="directory for the generated site")
    parser.add_argument("--sync-site-repo", help="copy the built site into this site repository and keep repository files")
    args = parser.parse_args(argv)
    print(f"built {build(args.output_dir)} pages")
    if args.sync_site_repo:
        print(f"synced {sync_site_repo(args.output_dir, args.sync_site_repo)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
