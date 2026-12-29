# Wave 1 entity list: differences between the research brief and the PFMA schedule

Schedule source: National Treasury, "Public institutions listed in PFMA Schedules 1, 2, 3A, 3B, 3C and 3D as at 21 November 2025".
URL: https://www.treasury.gov.za/legislation/pfma/public%20entities/2025-11-21%20Public%20institutions%20Sch%201-3D.pdf
SHA-256: c0580a3841b37de866cc6a294383c27c8f6738a2f9441c6b2814c9fead38a4a0 (downloaded 29 December 2026). The amendments addendum in the same PDF cites Government Gazette No. 53708, Notice 3632, dated 21 November 2025.

Compared with: the Wave 1 list in the research brief (Part B) and ENTITY_UNIVERSE.csv.

## Result

- Schedule 2 in the PDF has **21** numbered entries (PDF pages 1-2). All 21 match the 21 Schedule 2 rows in ENTITY_UNIVERSE.csv by id and name.
- The six added entities are confirmed: PRASA is Schedule 3 Part B item 9 (PDF page 6); SANRAL is Schedule 3 Part A item 146, RAF item 112, UIF item 153 and SITA item 140 (PDF page 5); NSFAS is Schedule 3 Part A item 93 (PDF page 4).
- Wave 1 stays at **27** entities. No entity's schedule could not be confirmed.

## Differences and notes

| # | Item | Brief / universe list | PFMA schedule PDF (21 Nov 2025) | Treatment |
|---|---|---|---|---|
| 1 | Telkom SA Limited | Listed as Schedule 2; flagged as a listed company that is probably not Schedule 2 | Listed: Schedule 2, item 19 (PDF page 2) | Kept in Wave 1 as Schedule 2, as the schedule says. Status note added: Telkom's shareholder analysis as at 31 March 2026 shows the Government of the Republic of South Africa with 40.51% and the Government Employees Pension Fund with 11.08%; the PIC is not shown separately (https://www.telkom-reports.co.za/reports/ar-2026/shareholder-analysis.php). AGSA's PFMA general report 2024-25 (PDF page 152) says Telkom "is no longer majority-owned by government". |
| 2 | South African Express (Pty) Limited | Listed as Schedule 2; flagged as in liquidation | Listed: Schedule 2, item 18 (PDF page 2) | Kept in Wave 1 as Schedule 2, as the schedule says. Status note added: a briefing to the Select Committee on Public Petitions and Executive Undertakings dated 24 February 2026 is headed "SA Express SOC Ltd (In Liquidation)", gives the provisional liquidation date as 28 April 2020 and says the first and final liquidation and distribution account has been lodged (https://pmg.org.za/files/260224SA_Express_Select_Committee_Briefing1.pdf). The court order itself was not found. |
| 3 | Schedule 2 count | 21 | 21 | No difference. |
| 4 | AGSA description | Brief: "21 PFMA Schedule 2 Major Public Entities" | AGSA PFMA general report 2024-25, PDF page 152: "State-owned enterprises (SOEs) are the 21 major public entities listed in schedule 2", including Telkom and South African Express; "The remaining 19 SOEs" | Consistent with 21 listed entries. |
| 5 | Names | Universe uses schedule names | Schedule names used exactly, e.g. "Airports Company", "DENEL", "ESKOM", "Transnet Limited" | Schedule names used as full names; common acronyms kept as short names. |
| 6 | Shareholder or executive department | Universe list has truncated values for some rows (e.g. "Public Works and", "Forestry, Fisheries and the", "Mineral and Petroleum") and "not found" for most | The schedule PDF does not list departments | Only departments stated in a primary source are recorded: Eskom (Department of Electricity and Energy, Eskom integrated report 2026, PDF page 5); Alexkor and CEF (Mineral and Petroleum Resources portfolio) and SAA (Transport portfolio), SAFCOL (Forestry, Fisheries and the Environment portfolio), from AGSA portfolio groupings, PDF pages 153-154. All others: not found. |
| 7 | Websites | Universe list: "not found" for SITA and SANRAL; NSFAS as https://www.nsfas.org.za | Not applicable | Recorded https://www.sita.co.za and https://www.nra.co.za (both load); NSFAS recorded as https://nsfas.org.za (loads; the www host failed the TLS check from the build host). IDC website returned HTTP 403 to automated requests. |
| 8 | PRASA classification | Brief: "PRASA (Sch 3B)" | Schedule 3 Part B item 9 | No difference. |
