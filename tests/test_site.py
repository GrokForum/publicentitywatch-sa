import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import site_gate  # noqa: E402

DATA = ROOT / "data" / "entities"
LABELS = {"Proven", "Established", "Alleged", "Disputed", "Not established"}
SCHED_SHA = "c0580a3841b37de866cc6a294383c27c8f6738a2f9441c6b2814c9fead38a4a0"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "site"
    subprocess.run([sys.executable, str(ROOT / "pipeline" / "build_site.py"), str(out)], check=True, capture_output=True)
    return out


def entities():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("*.json"))]


def test_gate_passes_on_clean_build(site):
    assert site_gate.check(site) == []


def test_release_has_27_entities_21_schedule_2(site):
    ents = entities()
    assert len(ents) == 27
    assert sum(1 for d in ents if d["profile"]["type_or_schedule"].startswith("PFMA Schedule 2")) == 21
    pages = list((site / "entities").glob("*/index.html"))
    assert len(pages) == 27


def test_schedule_pdf_hash_pinned():
    assert not (ROOT / "data" / "sources" / "pfma-schedules-2025-11-21.pdf").exists()
    assert SCHED_SHA in (ROOT / "data" / "entities.yaml").read_text(encoding="utf-8")
    assert "https://www.treasury.gov.za/legislation/pfma/public%20entities/2025-11-21%20Public%20institutions%20Sch%201-3D.pdf" in (ROOT / "data" / "entities.yaml").read_text(encoding="utf-8")


def walk(v):
    if isinstance(v, dict):
        yield v
        for x in v.values():
            yield from walk(x)
    elif isinstance(v, list):
        for x in v:
            yield from walk(x)


def test_every_sourced_record_has_https_source_and_label():
    for d in entities():
        for node in walk(d):
            if "label" in node and node.get("label") is not None:
                assert node["label"] in LABELS, (d["id"], node["label"])
                if not str(node.get("claim", node.get("text", ""))).endswith("not found."):
                    assert (node.get("source_url") or "").startswith("https://"), (d["id"], node)
            for k, v in node.items():
                if k.endswith("source_url") and v is not None:
                    assert v.startswith("https://"), (d["id"], v)


def test_every_page_has_all_sections(site):
    ids = ["mandate", "finances_and_guarantees", "audit_outcomes", "tenders", "budgets", "oversight",
           "siu_proclamations", "zondo_findings", "operating_kpis", "entity_response"]
    for p in (site / "entities").glob("*/index.html"):
        t = p.read_text(encoding="utf-8")
        for i in ids:
            assert f'id="{i}"' in t, (p, i)


def test_unfilled_eskom_sections_show_not_found(site):
    t = (site / "entities" / "schedule-2-eskom" / "index.html").read_text(encoding="utf-8")
    for i in ["oversight", "siu_proclamations", "zondo_findings"]:
        seg = t.split(f'id="{i}"', 1)[1][:200]
        assert "not found" in seg


def test_eskom_figures_present_with_sources(site):
    t = (site / "entities" / "schedule-2-eskom" / "index.html").read_text(encoding="utf-8")
    for s in ["R340.9 billion", "R230 billion", "R352.6 billion", "Qualified with findings (9 years)", "Qualified opinion"]:
        assert s in t
    assert "2026_Review_chapter_8.pdf#page=5" in t
    assert "FullBR.pdf#page=106" in t


@pytest.mark.parametrize("mutation", ["noindex", "draft", "robots", "footer", "changes"])
def test_gate_fails_closed(site, tmp_path, mutation):
    s = tmp_path / "site"
    shutil.copytree(site, s)
    page = s / "index.html"
    t = page.read_text(encoding="utf-8")
    if mutation == "noindex":
        page.write_text(t.replace('<meta name="robots" content="noindex, nofollow">', ""), encoding="utf-8")
    elif mutation == "draft":
        page.write_text(t.replace('<div class="draft" role="note">', '<div class="x">'), encoding="utf-8")
    elif mutation == "robots":
        (s / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    elif mutation == "footer":
        page.write_text(t.replace("<p>Software: AGPL-3.0. Data and text: CC BY-SA 4.0.</p>", ""), encoding="utf-8")
    elif mutation == "changes":
        (s / "changes").mkdir()
    assert site_gate.check(s), mutation


def test_no_internal_wording_in_site(site):
    for p in site.rglob("*"):
        if p.is_file() and p.suffix in {".html", ".txt", ".json", ".css"}:
            t = p.read_text(encoding="utf-8")
            assert "/" + "workspace" not in t and "/" + "home/box" not in t
