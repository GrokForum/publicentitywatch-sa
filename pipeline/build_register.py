#!/usr/bin/env python3
"""Build data/entities.yaml and the entity JSON skeletons from the PFMA schedule text."""
import argparse, json, re, subprocess, hashlib, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "data/sources/pfma-schedules-2025-11-21.pdf"
PINNED_SCHEDULE_SHA256 = "c0580a3841b37de866cc6a294383c27c8f6738a2f9441c6b2814c9fead38a4a0"
SCHED_URL = "https://www.treasury.gov.za/legislation/pfma/public%20entities/2025-11-21%20Public%20institutions%20Sch%201-3D.pdf"
NF = "not found"

def pages(pdf):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    return [subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-layout", str(pdf), "-"], capture_output=True, text=True).stdout for p in range(1, n + 1)]

P = []

def locate(name):
    """Return (schedule, item_no, pdf_page) for an exact listing line."""
    hits = []
    sched = None
    for pi, text in enumerate(P, 1):
        for line in text.splitlines():
            s = line.strip()
            if s == "SCHEDULE 2": sched = "2"
            elif s.startswith("Part A: National Public Entities"): sched = "3A"
            elif s.startswith("Part B: National Government Business Enterprises"): sched = "3B"
            elif s.startswith("Part C:"): sched = "3C"
            elif s.startswith("Part D:"): sched = "3D"
            elif s == "SCHEDULE 1": sched = "1"
            elif s == "ADDENDUM": sched = "addendum"
            m = re.match(r"^(\d+)\.\s+(.*\S)\s*$", s)
            if m and m.group(2) == name and sched in {"2", "3A", "3B"}:
                hits.append((sched, int(m.group(1)), pi))
    if len(hits) != 1:
        raise SystemExit(f"listing not unique for {name!r}: {hits}")
    return hits[0]

# (id, schedule name as printed, acronym, website, website_check, annual_report_url, annual_report_note)
SCH2 = [
 ("schedule-2-air-traffic-and-navigation-services-company", "Air Traffic and Navigation Services Company", "ATNS", "https://www.atns.com", "HTTP 200 on 2026-12-29"),
 ("schedule-2-airports-company", "Airports Company", "ACSA", "https://www.airports.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-alexkor-limited", "Alexkor Limited", "Alexkor", "https://www.alexkor.co.za", "HTTP 202 on 2026-12-29; page content confirmed by a second fetch"),
 ("schedule-2-armaments-corporation-of-south-africa", "Armaments Corporation of South Africa", "Armscor", "https://www.armscor.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-broadband-infrastructure-company-pty-ltd", "Broadband Infrastructure Company (Pty) Ltd", "Broadband Infraco", "https://www.infraco.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-cef-pty-ltd", "CEF (Pty) Ltd", "CEF", "https://www.cefgroup.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-denel", "DENEL", "Denel", "https://www.denel.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-development-bank-of-southern-africa", "Development Bank of Southern Africa", "DBSA", "https://www.dbsa.org", "HTTP 200 on 2026-12-29"),
 ("schedule-2-eskom", "ESKOM", "Eskom", "https://www.eskom.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-independent-development-trust", "Independent Development Trust", "IDT", "https://www.idt.org.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-industrial-development-corporation-of-south-afri", "Industrial Development Corporation of South Africa Limited", "IDC", "https://www.idc.co.za", "HTTP 403 to automated requests on 2026-12-29; URL taken from the entity universe list, not confirmed live"),
 ("schedule-2-land-and-agricultural-bank-of-south-africa", "Land and Agricultural Bank of South Africa", "Land Bank", "https://landbank.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-sa-broadcasting-corporation-limited", "SA Broadcasting Corporation Limited", "SABC", "https://www.sabc.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-sa-forestry-company-limited", "SA Forestry Company Limited", "SAFCOL", "https://www.safcol.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-sa-nuclear-energy-corporation", "SA Nuclear Energy Corporation", "Necsa", "https://www.necsa.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-sa-post-office-limited", "SA Post Office Limited", "SAPO", "https://www.postoffice.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-south-african-airways-limited", "South African Airways Limited", "SAA", "https://www.flysaa.com", "HTTP 200 on 2026-12-29"),
 ("schedule-2-south-african-express-pty-limited", "South African Express (Pty) Limited", "SA Express", NF, "no official website found"),
 ("schedule-2-telkom-sa-limited", "Telkom SA Limited", "Telkom", "https://www.telkom.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-trans-caledon-tunnel-authority", "Trans-Caledon Tunnel Authority", "TCTA", "https://www.tcta.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-2-transnet-limited", "Transnet Limited", "Transnet", "https://www.transnet.net", "HTTP 200 on 2026-12-29"),
]
EXTRA = [
 ("schedule-3b-passenger-rail-agency-of-south-africa", "Passenger Rail Agency of South Africa", "PRASA", "https://www.prasa.com", "HTTP 200 on 2026-12-29"),
 ("schedule-3a-the-south-african-national-roads-agency-soc-ltd", "The South African National Roads Agency SOC Ltd", "SANRAL", "https://www.nra.co.za", "HTTP 200 on 2026-12-29"),
 ("schedule-3a-road-accident-fund", "Road Accident Fund", "RAF", "https://www.raf.co.za", "HTTP 200 on 2026-12-29 (redirects to /Pages/Default.aspx)"),
 ("schedule-3a-national-student-financial-aid-scheme", "National Student Financial Aid Scheme", "NSFAS", "https://nsfas.org.za", "HTTP 200 on 2026-12-29 (https://www.nsfas.org.za failed the TLS check from the build host)"),
 ("schedule-3a-unemployment-insurance-fund", "Unemployment Insurance Fund", "UIF", "https://www.labour.gov.za", "HTTP 200 on 2026-12-29; Department of Employment and Labour site, UIF section not separately confirmed"),
 ("schedule-3a-state-information-technology-agency-soc-ltd", "State Information Technology Agency SOC Ltd", "SITA", "https://www.sita.co.za", "page content confirmed on 2026-12-29; TLS chain incomplete from the build host"),
]
SCHED_LABEL = {"2": "PFMA Schedule 2 (Major Public Entity)", "3A": "PFMA Schedule 3A (National Public Entity)", "3B": "PFMA Schedule 3B (National Government Business Enterprise)"}

# Shareholder / executive department: only where a primary source states it.
DEPT = {
 "schedule-2-eskom": ("Department of Electricity and Energy (acts as representative of the shareholder, the South African Government)",
                      "https://www.eskom.co.za/wp-content/uploads/2026/09/Eskom-integrated-report-August-2026.pdf#page=5", "Proven"),
}
for k, port in [("schedule-2-alexkor-limited", "Mineral and Petroleum Resources"), ("schedule-2-cef-pty-ltd", "Mineral and Petroleum Resources"),
                ("schedule-2-south-african-airways-limited", "Transport"), ("schedule-2-sa-forestry-company-limited", "Forestry, Fisheries and the Environment")]:
    DEPT[k] = (port + " portfolio (grouped under this portfolio heading by the Auditor-General)",
               "https://www.agsa.co.za/storage/app/media/reporting/pfma/PFMA-GR-2024-25-Interactive.pdf#page=" + ("153" if port == "Mineral and Petroleum Resources" else "154"), "Proven")

AR = {
 "schedule-2-eskom": ("https://www.eskom.co.za/wp-content/uploads/2026/09/Eskom-integrated-report-August-2026.pdf", "Integrated report for the year ended 31 March 2026"),
 "schedule-2-telkom-sa-limited": ("https://group.telkom.co.za/documents/ir/financial-information/integrated-report-2026/Telkom_Integrated_Report_FY2026.pdf", "Integrated report FY2026"),
}
STATUS = {
 "schedule-2-telkom-sa-limited": [
   {"claim": "Telkom's shareholder analysis as at 31 March 2026 lists the Government of the Republic of South Africa with 207 038 059 shares (40.51%) and the Government Employees Pension Fund with 56 619 564 shares (11.08%). The Public Investment Corporation is not shown as a separate holder.",
    "label": "Proven", "source_url": "https://www.telkom-reports.co.za/reports/ar-2026/shareholder-analysis.php", "source_locator": "Annexure A, beneficial shareholders of more than 2%"},
   {"claim": "The Auditor-General describes Telkom as no longer majority-owned by government.",
    "label": "Proven", "source_url": "https://www.agsa.co.za/storage/app/media/reporting/pfma/PFMA-GR-2024-25-Interactive.pdf#page=152", "source_locator": "PFMA general report 2024-25, PDF page 152 (printed page 148)"}],
 "schedule-2-south-african-express-pty-limited": [
   {"claim": "A briefing presented to the Select Committee on Public Petitions and Executive Undertakings on 24 February 2026 is headed 'SA Express SOC Ltd (In Liquidation)' and 'Status: First & Final Liquidation and Distribution Account Lodged'. It gives the Master's reference G316/2020 and the date of provisional liquidation as 28 April 2020, and says the estate is substantially administered.",
    "label": "Proven", "source_url": "https://pmg.org.za/files/260224SA_Express_Select_Committee_Briefing1.pdf", "source_locator": "slides 1-3 and 10"},
   {"claim": "Parliament reported that the committee met on 24 February 2026 with the South African Human Rights Commission, business rescue practitioners and liquidators to examine the impact of the airline's liquidation.",
    "label": "Proven", "source_url": "https://www.parliament.gov.za/press-releases/media-statement-petitions-committee-concerned-former-sa-express-directors-have-faced-no-consequences-collapse-airline", "source_locator": "media statement, 24 February 2026"},
   {"claim": "The Auditor-General describes South African Express as having been liquidated.",
    "label": "Proven", "source_url": "https://www.agsa.co.za/storage/app/media/reporting/pfma/PFMA-GR-2024-25-Interactive.pdf#page=152", "source_locator": "PFMA general report 2024-25, PDF page 152 (printed page 148)"},
   {"claim": "Court order for the liquidation: not found.", "label": None, "source_url": None, "source_locator": None}],
}

def q(v):
    if v is None: return "null"
    s = str(v)
    return json.dumps(s, ensure_ascii=False)


def existing_curated():
    found = []
    register = ROOT / "data" / "entities.yaml"
    if register.exists() or register.is_symlink():
        found.append(register)
    entities = ROOT / "data" / "entities"
    if entities.exists():
        found.extend(p for p in sorted(entities.rglob("*")) if p.is_file() or p.is_symlink())
    return found


def generate():
    global P
    P = pages(PDF)
    sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
    (ROOT / "data" / "entities").mkdir(parents=True, exist_ok=True)
    rows = []
    for group, items in (("schedule-2", SCH2), ("added", EXTRA)):
        for eid, name, acr, web, check in items:
            sched, no, page = locate(name)
            dept = DEPT.get(eid)
            ar = AR.get(eid)
            rows.append(dict(id=eid, group=group, name=name, acronym=acr, schedule=sched, schedule_label=SCHED_LABEL[sched], item=no, page=page,
                             dept=dept, website=web, website_check=check, ar=ar, status=STATUS.get(eid, [])))

    out = ["# Entity register: PublicEntityWatch",
           "# Schedule listings checked against the National Treasury list 'Public institutions listed in PFMA Schedules 1, 2, 3A, 3B, 3C and 3D as at 21 November 2025'.",
           f"schedule_source_url: {q(SCHED_URL)}",
           f"schedule_source_sha256: {q(sha)}",
           "schedule_source_note: \"Government Gazette No. 53708, Notice 3632, dated 21 November 2025 (amendments addendum in the same PDF)\"",
           "checked_on: \"2026-12-29\"",
           "entities:"]
    for r in rows:
        out += [f"  - id: {q(r['id'])}",
                f"    full_name: {q(r['name'])}",
                f"    acronym: {q(r['acronym'])}",
                f"    release_group: {q('PFMA Schedule 2' if r['group']=='schedule-2' else 'added critical national entity')}",
                '    release: "initial"',
                f"    pfma_schedule: {q(r['schedule'])}",
                f"    pfma_schedule_label: {q(r['schedule_label'])}",
                f"    schedule_item_number: {r['item']}",
                f"    schedule_pdf_page: {r['page']}",
                f"    schedule_source_url: {q(SCHED_URL + '#page=' + str(r['page']))}",
                f"    shareholder_or_executive_department: {q(r['dept'][0] if r['dept'] else NF)}",
                f"    department_source_url: {q(r['dept'][1] if r['dept'] else None)}",
                f"    official_website: {q(r['website'])}",
                f"    website_check: {q(r['website_check'])}",
                f"    latest_annual_report_url: {q(r['ar'][0] if r['ar'] else NF)}",
                f"    latest_annual_report_note: {q(r['ar'][1] if r['ar'] else NF)}"]
        if r["status"]:
            out.append("    status_notes:")
            for s in r["status"]:
                out += [f"      - claim: {q(s['claim'])}", f"        label: {q(s['label'])}", f"        source_url: {q(s['source_url'])}", f"        source_locator: {q(s['source_locator'])}"]
        else:
            out.append("    status_notes: []")
    out[6:6] = [
        f"entity_count: {len(rows)}",
        f"schedule_2_count: {sum(1 for r in rows if r['schedule'] == '2')}",
        f"added_critical_national_entities_count: {sum(1 for r in rows if r['group'] == 'added')}",
        "coverage:",
        f"  shareholder_or_executive_department: {sum(1 for r in rows if r['dept'])}",
        f"  latest_annual_report_url: {sum(1 for r in rows if r['ar'])}",
        "  audit_outcomes_2024_25: 0",
        "  siu_proclamations: 0",
    ]
    (ROOT / "data/entities.yaml").write_text("\n".join(out) + "\n", encoding="utf-8")

    SECTIONS = ["finances_and_guarantees", "audit_outcomes", "tenders", "budgets", "oversight", "siu_proclamations", "zondo_findings", "operating_kpis", "entity_response"]
    for r in rows:
        p = ROOT / "data/entities" / f"{r['id']}.json"
        rec = {"schema": "pew.entity/v1", "as_of": "2026-12-29", "id": r["id"],
               "profile": {"name": r["name"], "short_name": r["acronym"], "type_or_schedule": r["schedule_label"],
                           "schedule_item_number": r["item"], "parent_department": r["dept"][0] if r["dept"] else None,
                           "parent_department_source_url": r["dept"][1] if r["dept"] else None,
                           "website": None if r["website"] == NF else r["website"],
                           "annual_report_url": r["ar"][0] if r["ar"] else None,
                           "source_url": SCHED_URL + "#page=" + str(r["page"]), "release": "initial"},
               "status_notes": r["status"],
               "mandate": {"text": None, "label": None, "source_url": None}}
        for s in SECTIONS:
            rec[s] = []
        p.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(len(rows), "entities;", sum(1 for r in rows if r["schedule"] == "2"), "Schedule 2; sha", sha)
    for r in rows:
        print(r["id"], r["schedule"], r["item"], "p", r["page"])

    sys.path.insert(0, str(ROOT / "pipeline"))
    import popia_gate  # noqa: E402

    gate_errors = popia_gate.check_data()
    if gate_errors:
        raise SystemExit("POPIA gate failed on data:\n" + "\n".join(gate_errors))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Build data/entities.yaml and the entity JSON skeletons from the PFMA schedule text.",
        allow_abbrev=False)
    parser.add_argument(
        "--pdf",
        help="path to the National Treasury PFMA schedule PDF, checked against the pinned SHA-256",
    )
    parser.add_argument(
        "--force-overwrite-curated",
        action="store_true",
        help="overwrite all existing curated data in data/entities.yaml and data/entities/ with generated records")
    args = parser.parse_args(argv)
    existing = existing_curated()
    if existing and not args.force_overwrite_curated:
        print(
            f"Refusing to overwrite {len(existing)} existing curated data file(s). "
            "No files were changed. Use --force-overwrite-curated to replace them.",
            file=sys.stderr)
        return 1
    global PDF
    if args.pdf:
        PDF = Path(args.pdf)
    if not PDF.is_file():
        print("The schedule PDF is not stored in this repository. Pass --pdf with the source file.", file=sys.stderr)
        return 1
    digest = hashlib.sha256(PDF.read_bytes()).hexdigest()
    if digest != PINNED_SCHEDULE_SHA256:
        print("The schedule PDF does not match the pinned SHA-256. No files were changed.", file=sys.stderr)
        return 1
    generate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
