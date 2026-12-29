import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import popia_gate  # noqa: E402
import site_gate  # noqa: E402

STAGE = "wa" + "ve"


def copy_repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "build", "__pycache__", ".pytest_cache"))
    return root


def spaced(word):
    return " ".join(word)


def test_spaced_stage_word_is_caught(tmp_path):
    root = copy_repo(tmp_path)
    (root / "note.md").write_text(spaced(STAGE) + "\n", encoding="utf-8")
    assert any("build-stage" in e for e in popia_gate.check_repo(root))


def test_stage_word_in_filename_is_caught(tmp_path):
    root = copy_repo(tmp_path)
    (root / (STAGE + "-note.md")).write_text("Recorded.\n", encoding="utf-8")
    assert any("file name" in e and "build-stage" in e for e in popia_gate.check_repo(root))


def test_stage_word_in_csv_is_caught(tmp_path):
    root = copy_repo(tmp_path)
    (root / "notes.csv").write_text("label\n" + STAGE + "\n", encoding="utf-8")
    assert any("notes.csv" in e and "build-stage" in e for e in popia_gate.check_repo(root))


@pytest.mark.parametrize("name", ["banned_terms.sha256", "banned_terms.salt", "public_vocabulary.txt", "changes_vocabulary.txt"])
@pytest.mark.parametrize("state", ["missing", "broken"])
def test_repo_gate_fails_closed_without_configuration(tmp_path, name, state):
    root = copy_repo(tmp_path)
    target = root / "pipeline" / name
    if state == "missing":
        target.unlink()
    elif name.endswith(".sha256"):
        target.write_text("not-a-digest\n", encoding="utf-8")
    else:
        target.write_text("", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(root / "pipeline" / "popia_gate.py"), "--repo", str(root)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "fails closed" in result.stdout
    assert "Traceback" not in result.stderr


def test_lone_initial_is_treated_as_a_name(tmp_path):
    site = tmp_path / "site"
    import build_site
    build_site.build(site)
    page = site / "index.html"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace("</main>", "<p>Signed by J.</p></main>", 1), encoding="utf-8")
    assert any("lone initial" in e for e in popia_gate.check_site(site))


def test_job_gates_fails_on_public_page(tmp_path):
    import build_site
    site = tmp_path / "site"
    build_site.build(site)
    page = site / "index.html"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace("</main>", "<p>Job Gates</p></main>", 1), encoding="utf-8")
    assert popia_gate.check_site(site)


def test_site_gate_scans_excluded_change_record(tmp_path):
    repo = copy_repo(tmp_path)
    site = tmp_path / "site-repo"
    shutil.copytree(ROOT / "build" / "site", site)
    for name in ("LICENSE", "DATA-LICENSE", "README.md", "_config.yml", "COMMERCIAL.md"):
        source = ROOT.parent / "publicentitywatch-site" / name
        if source.exists():
            shutil.copyfile(source, site / name)
    (site / "changes").mkdir()
    (site / "changes" / "note.md").write_text(STAGE + "\n", encoding="utf-8")
    assert any("changes/note.md" in e for e in site_gate.check(site, site_repo=True))


def test_force_abbreviation_is_rejected(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    result = subprocess.run(
        [sys.executable, str(root / "pipeline" / "build_register.py"), "--force"],
        cwd=root, capture_output=True, text=True,
    )
    assert result.returncode != 0
    after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert after == before


def test_build_site_help_writes_nothing(tmp_path):
    out = tmp_path / "out"
    result = subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "build_site.py"), "--help"],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "usage:" in result.stdout
    assert not out.exists()
    assert list(tmp_path.iterdir()) == []


def test_rfc_figures_match_register():
    text = (ROOT / "changes" / ("RFC-" + "PEW-002.md")).read_text(encoding="utf-8")
    records = list((ROOT / "data" / "entities").glob("*.json"))
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in records]
    assert "27 public entities" in text
    assert "21" in text
    assert f"2024-25 audit outcomes: {sum(any(a.get('fy') == '2024-25' for a in d['audit_outcomes']) for d in docs)} of 27" in text
    assert f"shareholder or executive departments: {sum(bool(d['profile'].get('parent_department')) for d in docs)} of 27" in text
    assert f"annual reports: {sum(bool(d['profile'].get('annual_report_url')) for d in docs)} of 27" in text
    assert "SIU proclamations: not found" in text
    assert len(docs) == 27


def test_shared_privacy_section_is_byte_identical():
    import hashlib
    shared = (ROOT / "shared" / "watch-privacy-shared-section.html").read_bytes()
    assert hashlib.sha256(shared).hexdigest() == "53ed3da8555d18ea0f6153fb1f8546fcf74399561517f2995045c2c502a0896b"
    page = (ROOT / "build" / "site" / "privacy" / "index.html").read_bytes()
    assert page.count(shared) == 1
    assert b'<section id="about-this-site">' in page
    assert page.index(shared) < page.index(b'<section id="about-this-site">')
