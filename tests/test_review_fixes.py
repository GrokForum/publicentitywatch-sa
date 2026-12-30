import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import build_site  # noqa: E402
import popia_gate  # noqa: E402
import site_gate  # noqa: E402

LOWER_NAME = "thandeka " + "mokoena-test"
CAP_NAME = "Thandeka " + "Mokoena"
INITIALS = "T. " + "Mokoena"
PARTICLE = "van der " + "mokoena"
HYPHEN = "mokoena" + "-" + "test"
URL_NAME = "https://example.org/people/" + "thandeka-mokoena"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("review") / "site"
    build_site.build(out)
    return out


@pytest.fixture
def site(built, tmp_path):
    out = tmp_path / "site"
    shutil.copytree(built, out)
    return out


def copy_repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("LICENSE", "LICENSE-DATA"):
        shutil.copyfile(ROOT / name, root / name)
    return root


def put_data_value(root, value):
    p = root / "data" / "entities" / "schedule-2-eskom.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["status_notes"] = list(doc.get("status_notes") or []) + [{"claim": value}]
    p.write_text(json.dumps(doc), encoding="utf-8")


@pytest.mark.parametrize("value", [LOWER_NAME, CAP_NAME, INITIALS, PARTICLE, HYPHEN, URL_NAME])
def test_name_forms_fail_data_check_and_build(tmp_path, value):
    root = copy_repo(tmp_path)
    put_data_value(root, "reported by " + value)
    errors = popia_gate.check_data(root / "data")
    assert errors, value
    out = tmp_path / "output"
    result = subprocess.run([sys.executable, str(root / "pipeline" / "build_site.py"), str(out)], capture_output=True, text=True)
    assert result.returncode != 0
    assert not out.exists()


@pytest.mark.parametrize("fragment", [
    "<p>reported by " + LOWER_NAME + "</p>",
    "<p>" + INITIALS + " signed the report.</p>",
    "<p>" + PARTICLE + " signed the report.</p>",
    "<p>" + HYPHEN + "</p>",
    '<a href="' + URL_NAME + '">source</a>',
    '<a href="/people/' + "thandeka-mokoena" + '/">source</a>',
])
def test_name_forms_fail_site_check(site, fragment):
    assert popia_gate.check_site(site) == []
    p = site / "index.html"
    t = p.read_text(encoding="utf-8")
    p.write_text(t.replace("</main>", fragment + "</main>", 1), encoding="utf-8")
    assert popia_gate.check_site(site)


@pytest.mark.parametrize("word", ["wa" + "ve", "Wa" + "ve 1", "pi" + "lot", "sl" + "ice", "ph" + "ase", "wa" + "ve1"])
def test_release_words_fail_site_data_and_repo(site, tmp_path, word):
    p = site / "index.html"
    t = p.read_text(encoding="utf-8")
    p.write_text(t.replace("</main>", "<p>" + word + "</p></main>", 1), encoding="utf-8")
    assert any("release-label" in e for e in popia_gate.check_site(site))

    root = copy_repo(tmp_path)
    put_data_value(root, word)
    assert any("release-label" in e for e in popia_gate.check_data(root / "data"))
    note = root / "STATUS.md"
    note.write_text(word + "\n", encoding="utf-8")
    assert any("release-label" in e for e in popia_gate.check_repo(root))
    shutil.copyfile(ROOT / "data" / "entities" / "schedule-2-eskom.json", root / "data" / "entities" / "schedule-2-eskom.json")
    changes = root / "changes"
    changes.mkdir()
    (changes / "note.md").write_text(word + chr(10), encoding="utf-8")
    note.write_text("Recorded." + chr(10), encoding="utf-8")
    assert any(e.startswith("changes/note.md:") and "release-label" in e for e in popia_gate.check_repo(root))
    (changes / "note.md").write_text("Recorded." + chr(10), encoding="utf-8")
    assert popia_gate.check_repo(root) == []


@pytest.mark.parametrize("kind", ["name", "email"])
def test_personal_data_in_change_record_fails(tmp_path, kind):
    (tmp_path / "changes").mkdir()
    value = LOWER_NAME if kind == "name" else "someone" + "@" + "example.org"
    (tmp_path / "changes" / "note.md").write_text("reported by " + value + chr(10), encoding="utf-8")
    expected = "possible personal name" if kind == "name" else "email address"
    assert any("changes/note.md" in e and expected in e for e in popia_gate.check_repo(tmp_path))


def test_detector_exemption_does_not_cover_rest_of_file(tmp_path):
    (tmp_path / "pipeline").mkdir()
    source = (ROOT / "pipeline" / "site_gate.py").read_text(encoding="utf-8")
    target = tmp_path / "pipeline" / "site_gate.py"
    target.write_text(source, encoding="utf-8")
    assert popia_gate.check_repo(tmp_path) == []
    target.write_text(source + chr(10) + "# /" + "workspace/example" + chr(10), encoding="utf-8")
    assert any("local file-system path" in e for e in popia_gate.check_repo(tmp_path))


def test_robots_requires_exact_disallow(site):
    assert site_gate.check(site) == []
    robots = site / "robots.txt"
    robots.write_text("User-agent: *\nDisallow:\n", encoding="utf-8")
    assert any("robots.txt" in e for e in site_gate.check(site))
    robots.write_text("User-agent: *\nDisallow: /\nAllow: /\n", encoding="utf-8")
    assert any("robots.txt" in e for e in site_gate.check(site))
    robots.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    assert site_gate.check(site) == []


def test_robots_check_cannot_be_skipped(site, monkeypatch):
    robots = site / "robots.txt"
    robots.write_text("User-agent: *\nDisallow:\n", encoding="utf-8")
    assert any("robots.txt" in e for e in site_gate.check(site))
