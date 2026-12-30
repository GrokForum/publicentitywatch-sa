import hashlib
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

# All values below are synthetic and are assembled at runtime.
NAME = "Zebedee " + "Quillfeather"
EMAIL = "someone" + "@" + "example.org"
ID_NUMBER = "800101" + "5009087"
PHONE = "082" + " 555 " + "0199"
ADDRESS = "17 " + "Example " + "Street"
ACCOUNT = "bank account " + "number: " + "12345" + "67890"
KEY = "gh" + "p_" + "A1b2C3d4E5" * 3


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("popia") / "site"
    build_site.build(out)
    return out


@pytest.fixture
def site(built, tmp_path):
    out = tmp_path / "site"
    shutil.copytree(built, out)
    return out


@pytest.fixture
def site_repo(site, tmp_path):
    out = tmp_path / "site-repo"
    shutil.copytree(site, out)
    (out / ".git").mkdir()
    for name, source in popia_gate.LICENCES.items():
        shutil.copyfile(ROOT / source, out / name)
    (out / "README.md").write_text("Repository documentation.\n", encoding="utf-8")
    (out / "_config.yml").write_text(popia_gate.SITE_CONFIG, encoding="utf-8")
    return out


def inject(site, fragment):
    p = site / "index.html"
    t = p.read_text(encoding="utf-8")
    assert "</main>" in t
    p.write_text(t.replace("</main>", fragment + "</main>", 1), encoding="utf-8")


def assert_fails(site, expected):
    errors = popia_gate.check_site(site)
    assert any(expected in e for e in errors), errors
    assert any(expected in e for e in site_gate.check(site))


def test_clean_site_and_data_pass(site):
    assert popia_gate.check_site(site) == []
    assert popia_gate.check_data() == []


MUTATIONS = [
    ("private-name", f"<p>{NAME} received the contract.</p>", "possible personal name"),
    ("titled-name", "<p>Mr " + "Review indicated no further comment.</p>", "titled person"),
    ("split-name", "<p><span>Zebedee</span> <b>Quillfeather</b></p>", "possible personal name"),
    ("encoded-name", "<p>&#90;ebedee Quillfeather</p>", "possible personal name"),
    ("uppercase-name", f"<p>{NAME.upper()}</p>", "possible personal name"),
    ("attribute-name", f'<p title="{NAME}">text</p>', "possible personal name"),
    ("comment-name", f"<!-- {NAME} -->", "possible personal name"),
    ("id", f"<p>{ID_NUMBER}</p>", "identity-number pattern"),
    ("id-spaced", "<p>800101 " + "5009 " + "087</p>", "identity-number pattern"),
    ("id-split", "<p>800101<span>5009087</span></p>",
     "identity-number pattern"),
    ("email", f"<p>{EMAIL}</p>", "email address"),
    ("email-encoded", "<p>" + EMAIL.replace("@", "&#64;") + "</p>", "email address"),
    ("email-obfuscated", "<p>" + EMAIL.replace("@", " [at] ") + "</p>", "email address"),
    ("email-link", f'<a href="mailto:{EMAIL}">contact</a>', "email address"),
    ("phone", f"<p>{PHONE}</p>", "phone-number pattern"),
    ("phone-international", "<p>+27 " + "82 555 0199</p>", "phone-number pattern"),
    ("phone-link", '<a href="tel:' + "082" + "555" + "0199" + '">contact</a>', "phone-number pattern"),
    ("address", f"<p>{ADDRESS}</p>", "address pattern"),
    ("po-box", "<p>PO Box " + "1234</p>", "address pattern"),
    ("account", f"<p>{ACCOUNT}</p>", "account-number pattern"),
    ("iban", "<p>" + "GB82 " + "WEST 1234 " + "5698 7654 32" + "</p>", "account-number pattern"),
    ("key", f"<p>{KEY}</p>", "key or credential pattern"),
    ("private-key", "<!-- " + "-----BEGIN " + "PRIVATE KEY-----" + " -->", "key or credential pattern"),
    ("password", "<p>password" + "=" + "synthetic-value</p>", "key or credential pattern"),
    ("revie" + "wer", "<p>pending review by the " + "revie" + "wer</p>", "internal process wording"),
    ("process", "<p>RFC-" + "PEW-001</p>", "internal process wording"),
    ("local-path", "<p>/" + "workspace/example</p>", "local file-system path"),
    ("split-email", "<p>someone</p><p>" + EMAIL[EMAIL.index("@"):] + "</p>", "email address"),
]


@pytest.mark.parametrize("fragment,expected", [(f, x) for _, f, x in MUTATIONS], ids=[i for i, _, _ in MUTATIONS])
def test_page_mutations_fail(site, fragment, expected):
    assert popia_gate.check_site(site) == []
    inject(site, fragment)
    assert_fails(site, expected)


def test_internal_names_fail(site, tmp_path, monkeypatch):
    # Use synthetic internal names so no real internal name is written here.
    banned = tmp_path / "banned.sha256"
    salt = popia_gate.load_salt()
    lines = [popia_gate.term_digest(t, salt) for t in ("syntheticagent", "synthetic team")]
    banned.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
    monkeypatch.setattr(popia_gate, "BANNED_FILE", banned)
    assert popia_gate.check_site(site) == []
    for content in ("syntheticagent", "SYNTHETIC-TEAM"):
        inject(site, f"<p>{content}</p>")
        assert_fails(site, "internal name")


def test_zero_width_characters_do_not_hide_values(site):
    inject(site, "<p>800101\u200b5009087</p>")
    assert_fails(site, "identity-number pattern")


@pytest.mark.parametrize("filename,content,expected", [
    ("robots.txt", EMAIL, "email address"),
    ("assets/site.css", ACCOUNT, "account-number pattern"),
    ("manifest.json", NAME, "possible personal name"),
])
def test_non_html_mutations_fail(site, filename, content, expected):
    p = site / filename
    if p.suffix == ".json":
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["extra"] = content
        p.write_text(json.dumps(doc), encoding="utf-8")
    elif p.suffix == ".css":
        p.write_text(p.read_text(encoding="utf-8") + f"\n/* {content} */\n", encoding="utf-8")
    else:
        p.write_text(p.read_text(encoding="utf-8") + f"# {content}\n", encoding="utf-8")
    assert_fails(site, expected)


def test_numeric_json_identity_fails(site):
    p = site / "manifest.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["extra"] = int(ID_NUMBER)
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert_fails(site, "identity-number pattern")


@pytest.mark.parametrize("kind", ["unknown-type", "invalid-json", "invalid-encoding", "symlink", "readme", "licence", "internal-html"])
def test_unexpected_files_fail_closed(site, tmp_path, kind):
    if kind == "unknown-type":
        (site / "attachment.pdf").write_bytes(b"%PDF")
    elif kind == "invalid-json":
        (site / "extra.json").write_text("{", encoding="utf-8")
    elif kind == "invalid-encoding":
        (site / "extra.txt").write_bytes(b"\xff\xfe")
    elif kind == "symlink":
        target = tmp_path / "outside.txt"
        target.write_text("text", encoding="utf-8")
        (site / "extra.txt").symlink_to(target)
    elif kind == "readme":
        (site / "README.md").write_text("repository", encoding="utf-8")
    elif kind == "licence":
        shutil.copyfile(ROOT / "LICENSE", site / "LICENSE")
    elif kind == "internal-html":
        (site / "changes").mkdir()
        (site / "changes" / "note.html").write_text(f"<p>{EMAIL}</p>", encoding="utf-8")
    assert popia_gate.check_site(site)
    assert site_gate.check(site)


@pytest.mark.parametrize("config", ["BANNED_FILE", "VOCAB_FILE"])
@pytest.mark.parametrize("state", ["missing", "empty"])
def test_missing_gate_configuration_fails_closed(site, tmp_path, monkeypatch, config, state):
    p = tmp_path / "config"
    if state == "empty":
        p.write_text("", encoding="utf-8")
    monkeypatch.setattr(popia_gate, config, p)
    assert any("fails closed" in e for e in popia_gate.check_site(site))


def test_missing_and_empty_directories_fail(tmp_path):
    assert popia_gate.check_site(tmp_path / "missing")
    assert popia_gate.check_site(tmp_path)
    assert popia_gate.check_data(tmp_path / "missing")
    assert popia_gate.check_data(tmp_path)


def set_holders(tmp_path, monkeypatch):
    root = tmp_path / "holder-root"
    (root / "data").mkdir(parents=True)
    holder = {"name": NAME, "role": "Chief Executive", "source_url": "https://example.org/annual-report"}
    (root / "data" / popia_gate.HOLDERS_FILE).write_text(json.dumps({"holders": [holder]}), encoding="utf-8")
    monkeypatch.setattr(popia_gate, "ROOT", root)
    return holder


@pytest.mark.parametrize("wording", [f"Chief Executive {NAME}", f"{NAME}, Chief Executive", f"{NAME} (Chief Executive)"])
def test_office_holder_allowed_only_in_sourced_public_role(site, tmp_path, monkeypatch, wording):
    h = set_holders(tmp_path, monkeypatch)
    source = f'<a href="{h["source_url"]}">Source</a>'
    inject(site, f"<p>{wording} {source}</p>")
    assert popia_gate.check_site(site) == []
    inject(site, f"<p>{NAME}</p>")
    assert any("public office holder" in e for e in popia_gate.check_site(site))


def test_office_holder_without_source_fails(site, tmp_path, monkeypatch):
    set_holders(tmp_path, monkeypatch)
    inject(site, f"<p>Chief Executive {NAME}</p>")
    assert any("public office holder" in e for e in popia_gate.check_site(site))


@pytest.mark.parametrize("value,expected", [
    (NAME, "titled"),
    (EMAIL, "email address"),
    (ID_NUMBER, "identity-number pattern"),
    (PHONE, "phone-number pattern"),
    (ADDRESS, "address pattern"),
    (ACCOUNT, "account-number pattern"),
    (KEY, "key or credential pattern"),
])
def test_data_mutations_fail_and_stop_build(site, tmp_path, monkeypatch, value, expected):
    # Use a separate copy of the repository so the real data is never changed.
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("LICENSE", "LICENSE-DATA"):
        shutil.copyfile(ROOT / name, root / name)
    p = root / "data" / "entities" / "schedule-2-eskom.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    if expected == "titled":
        doc["status_notes"] = list(doc.get("status_notes") or []) + [{"claim": "Mr " + value}]
        expected = "titled person"
    else:
        doc["extra"] = value
    p.write_text(json.dumps(doc), encoding="utf-8")
    errors = popia_gate.check_data(root / "data")
    assert any(expected in e for e in errors), errors
    # A failed pre-build check must leave existing output alone.
    (site / "marker.txt").write_text("text", encoding="utf-8")
    result = subprocess.run([sys.executable, str(root / "pipeline" / "build_site.py"), str(site)], capture_output=True, text=True)
    assert result.returncode != 0
    assert "POPIA gate failed on data" in result.stderr
    assert (site / "marker.txt").exists()


def test_private_name_in_data_stops_build_and_removes_output(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    p = root / "data" / "entities" / "schedule-2-eskom.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["profile"]["short_name"] = NAME
    p.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "output"
    result = subprocess.run([sys.executable, str(root / "pipeline" / "build_site.py"), str(out)], capture_output=True, text=True)
    assert result.returncode != 0
    assert "POPIA gate failed on data" in result.stderr or "POPIA gate failed on built site" in result.stderr
    assert NAME not in result.stderr
    assert not out.exists()


def test_errors_do_not_repeat_personal_values(site):
    inject(site, f"<p>{EMAIL} {ID_NUMBER}</p>")
    result = subprocess.run([sys.executable, str(ROOT / "pipeline" / "popia_gate.py"), str(site)], capture_output=True, text=True)
    assert result.returncode == 1
    assert EMAIL not in result.stdout and ID_NUMBER not in result.stdout


def test_test_session_runs_popia_gate(tmp_path):
    root = tmp_path / "repo"
    for folder in ("data", "pipeline", "tests"):
        shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("conftest.py", "pytest.ini"):
        shutil.copyfile(ROOT / name, root / name)
    p = root / "data" / "privacy-rules.txt"
    p.write_text(p.read_text(encoding="utf-8") + "\n" + EMAIL + "\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_site.py::test_schedule_pdf_hash_pinned"],
        cwd=root, capture_output=True, text=True)
    assert result.returncode != 0
    assert "POPIA gate failed" in result.stdout + result.stderr


@pytest.mark.parametrize("value", [None, 1, 7])
def test_valid_cadence_passes(site, value):
    p = site / "manifest.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    assert "cadence_days" in doc and doc["cadence_days"] is None
    doc["cadence_days"] = value
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert site_gate.check(site) == []


@pytest.mark.parametrize("value", ["missing", 0, -1, True, False, 1.5, "7", [], {}])
def test_invalid_cadence_fails(site, value):
    p = site / "manifest.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    if value == "missing":
        del doc["cadence_days"]
    else:
        doc["cadence_days"] = value
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert any("cadence_days" in e for e in site_gate.check(site))


@pytest.mark.parametrize("content", [None, "{", "[]"])
def test_missing_or_invalid_manifest_fails(site, content):
    p = site / "manifest.json"
    if content is None:
        p.unlink()
    else:
        p.write_text(content, encoding="utf-8")
    assert any("manifest.json" in e for e in site_gate.check(site))


def test_site_repo_keeps_licences_and_excludes_them_from_publishing(site, site_repo):
    for name in ("LICENSE", "DATA-LICENSE", "LICENSE-DATA", "README.md"):
        assert not (site / name).exists()
    files, errors = popia_gate.iter_served(site_repo, site_repo=True)
    served = {p.relative_to(site_repo).as_posix() for p in files}
    assert errors == []
    assert "LICENSE" not in served
    assert "DATA-LICENSE" not in served
    assert (site_repo / "LICENSE").is_file()
    assert (site_repo / "DATA-LICENSE").is_file()
    assert "README.md" not in served
    assert site_gate.check(site_repo, site_repo=True) == []


@pytest.mark.parametrize("mutation", ["no-config", "changed-config", "nojekyll", "changed-licence", "missing-licence", "exposed-changes", "nested-readme", "page-leak"])
def test_site_repo_mutations_fail(site_repo, mutation):
    if mutation == "no-config":
        (site_repo / "_config.yml").unlink()
    elif mutation == "changed-config":
        (site_repo / "_config.yml").write_text(
            popia_gate.SITE_CONFIG.replace("  - README.md\n", ""), encoding="utf-8")
    elif mutation == "nojekyll":
        (site_repo / ".nojekyll").write_text("", encoding="utf-8")
    elif mutation == "changed-licence":
        with (site_repo / "LICENSE").open("a", encoding="utf-8") as f:
            f.write("\n" + EMAIL + "\n")
    elif mutation == "missing-licence":
        (site_repo / "DATA-LICENSE").unlink()
    elif mutation == "exposed-changes":
        (site_repo / "_config.yml").unlink()
        (site_repo / "changes").mkdir()
        (site_repo / "changes" / "note.txt").write_text("text", encoding="utf-8")
    elif mutation == "nested-readme":
        (site_repo / "method" / "README.md").write_text("text", encoding="utf-8")
    elif mutation == "page-leak":
        inject(site_repo, f"<p>{EMAIL}</p>")
    assert site_gate.check(site_repo, site_repo=True)
    if mutation not in {"missing-licence", "changed-config"}:
        assert popia_gate.check_site(site_repo, site_repo=True)

def test_build_refuses_to_replace_site_repository(site_repo):
    before = hashlib.sha256((site_repo / "README.md").read_bytes()).hexdigest()
    with pytest.raises(SystemExit):
        build_site.build(site_repo)
    assert hashlib.sha256((site_repo / "README.md").read_bytes()).hexdigest() == before
