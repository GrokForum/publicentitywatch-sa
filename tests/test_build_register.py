import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    return root


def snapshot(root):
    return {
        p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in sorted(root.rglob("*")) if p.is_file()
    }


def run(root, *args):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, str(root / "pipeline" / "build_register.py"), *args],
        cwd=root, capture_output=True, text=True, env=env,
    )


def test_import_has_no_side_effects(repo):
    before = snapshot(repo)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    code = "import sys; sys.path.insert(0, sys.argv[1]); import build_register"
    result = subprocess.run(
        [sys.executable, "-c", code, str(repo / "pipeline")],
        cwd=repo, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert snapshot(repo) == before


def test_help_writes_nothing(repo):
    before = snapshot(repo)
    result = run(repo, "--help")
    assert result.returncode == 0, result.stderr
    assert "--force-overwrite-curated" in result.stdout
    assert snapshot(repo) == before


def test_run_without_flag_refuses_and_preserves_curated_data(repo):
    before = snapshot(repo)
    result = run(repo)
    assert result.returncode != 0
    assert "Refusing to overwrite" in result.stderr
    assert "--force-overwrite-curated" in result.stderr
    assert snapshot(repo) == before


def test_explicit_flag_allows_overwrite(repo):
    record = repo / "data" / "entities" / "schedule-2-eskom.json"
    assert json.loads(record.read_text(encoding="utf-8"))["finances_and_guarantees"]
    result = run(repo, "--force-overwrite-curated")
    assert result.returncode != 0
    assert "schedule PDF is not stored" in result.stderr
    assert json.loads(record.read_text(encoding="utf-8"))["finances_and_guarantees"]
    assert len(list((repo / "data" / "entities").glob("*.json"))) == 27
    assert "entity_count: 27" in (repo / "data" / "entities.yaml").read_text(encoding="utf-8")


def test_yaml_register_matches_entity_records():
    records = {
        p.stem: json.loads(p.read_text(encoding="utf-8"))
        for p in (ROOT / "data" / "entities").glob("*.json")
    }
    entries = []
    current = None
    header = {}
    note = None
    in_notes = False
    for line in (ROOT / "data" / "entities.yaml").read_text(encoding="utf-8").splitlines():
        if line.startswith("  - id: "):
            current = {"id": json.loads(line.split(":", 1)[1].strip())}
            entries.append(current)
            note = None
            in_notes = False
        elif current is not None and line.startswith("      - "):
            in_notes = True
            note = {}
            current.setdefault("status_notes", []).append(note)
            key, _, value = line.strip()[2:].partition(":")
            note[key.strip()] = json.loads(value.strip())
        elif current is not None and in_notes and line.startswith("        "):
            key, _, value = line.strip().partition(":")
            note[key] = json.loads(value.strip())
        elif current is not None and line.startswith("    ") and not line.startswith("      "):
            in_notes = False
            key, _, value = line.strip().partition(":")
            if value.strip() == "[]" and key == "status_notes":
                current[key] = []
            elif value.strip():
                current[key] = json.loads(value.strip())
        elif current is None:
            key, sep, value = line.strip().partition(":")
            if sep and value.strip() and not line.startswith("#"):
                header[key] = value.strip()
    assert [e["id"] for e in entries] and {e["id"] for e in entries} == set(records)
    assert len(entries) == len(records) == int(header["entity_count"]) == 27
    assert sum(e["release_group"] == "PFMA Schedule 2" for e in entries) == int(header["schedule_2_count"]) == 21
    for e in entries:
        d = records[e["id"]]
        p = d["profile"]
        assert e["release"] == p["release"] == "initial"
        assert e["full_name"] == p["name"]
        assert e["shareholder_or_executive_department"] == (p["parent_department"] or "not found")
        assert e["department_source_url"] == p["parent_department_source_url"]
        assert e["latest_annual_report_url"] == (p["annual_report_url"] or "not found")
        assert e["latest_annual_report_note"] == (p.get("annual_report_note") or "not found")
        assert e["audit_outcomes_2024_25"] == [a["opinion"] for a in d["audit_outcomes"] if a.get("fy") == "2024-25"]
        assert e["official_website"] == (p.get("website") or "not found")
        assert e["acronym"] == p["short_name"]
        assert e.get("website_archive_url") == p.get("website_archive_url")
        assert e.get("website_archive_note") == p.get("website_archive_note")
        assert e["status_notes"] == d.get("status_notes")
    assert int(header["shareholder_or_executive_department"]) == sum(bool(d["profile"]["parent_department"]) for d in records.values())
    assert int(header["latest_annual_report_url"]) == sum(bool(d["profile"]["annual_report_url"]) for d in records.values())
    assert int(header["audit_outcomes_2024_25"]) == sum(bool(e["audit_outcomes_2024_25"]) for e in entries)
    assert int(header["siu_proclamations"]) == sum(bool(d["siu_proclamations"]) for d in records.values())
