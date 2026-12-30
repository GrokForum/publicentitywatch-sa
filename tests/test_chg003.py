import hashlib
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


def findings(text, vocab=None):
    banned = popia_gate.load_banned()
    vocab = popia_gate.load_vocab() if vocab is None else vocab
    holders = popia_gate.load_holders()
    return popia_gate.scan_text(text, "probe", banned, vocab, holders, text)


@pytest.mark.parametrize("text", ["[j]", "(j)", "_j_", "[J]", "(J)", "_J_", '"j"', "'j'"])
def test_wrapped_and_quoted_initials_fail(text):
    assert any("initial" in e for e in findings(text)), text


@pytest.mark.parametrize("text", ["St" + "age 6 load shedding", "e.g.", "R 5 billion"])
def test_ordinary_text_exceptions_pass(text):
    assert findings(text) == [], text
    assert findings(text, popia_gate.load_changes_vocab()) == [], text


def test_numbered_release_label_still_fails():
    assert any("release-label" in e for e in findings("St" + "age 6"))


def test_entity_initials_allowlist_passes_exact_names():
    assert findings("O.R. Tambo") == []
    assert findings("Ntinga O.R. Tambo Development Agency") == []


def test_organisation_allowlist_does_not_hide_other_initials():
    assert any("initial" in e for e in findings("O.R. Smith"))


def test_email_hyphen_passes_public_and_fails_change_records():
    assert findings("e-mail") == []
    assert findings("E-mail") == []
    assert any("unlisted word" in e for e in findings("e-mail", popia_gate.load_changes_vocab()))


def test_repo_initials_check_covers_readme(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "build", "__pycache__", ".pytest_cache"))
    readme = root / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\nSigned by [j].\n", encoding="utf-8")
    errors = popia_gate.check_repo(root)
    assert any(e.startswith("README.md:") and "initial" in e for e in errors)


def test_repo_vocabulary_check_covers_readme(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "build", "__pycache__", ".pytest_cache"))
    readme = root / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\nZyxqvbn\n", encoding="utf-8")
    errors = popia_gate.check_repo(root)
    assert any(e.startswith("README.md:") and "unlisted" in e for e in errors)


def test_schedule_pdf_is_not_hosted():
    assert not (ROOT / "data" / "sources" / "pfma-schedules-2025-11-21.pdf").exists()
    text = (ROOT / "data" / "entities.yaml").read_text(encoding="utf-8")
    assert "c0580a3841b37de866cc6a294383c27c8f6738a2f9441c6b2814c9fead38a4a0" in text
    assert "https://www.treasury.gov.za/legislation/pfma/public%20entities/2025-11-21%20Public%20institutions%20Sch%201-3D.pdf" in text
    assert "schedule_2_count: 21" in text


def test_pages_exclusions_cover_licences_and_commercial_note():
    for name in ("LICENSE", "DATA-LICENSE", "COMMERCIAL.md", "README.md"):
        assert name in popia_gate.EXCLUDED_REPO_FILES
        assert f"  - {name}\n" in popia_gate.SITE_CONFIG


def test_custom_404_has_shared_page_elements(tmp_path):
    out = tmp_path / "site"
    build_site.build(out)
    page = out / "404.html"
    assert page.is_file()
    text = page.read_text(encoding="utf-8")
    assert '<meta name="robots" content="noindex, nofollow">' in text
    assert "Content-Security-Policy" in text
    assert "DRAFT." in text
    assert '<header>' in text
    assert "<footer>" in text
    assert 'href="/"' in text
    sitemap = out / "sitemap.xml"
    if sitemap.exists():
        assert "404" not in sitemap.read_text(encoding="utf-8")
    assert site_gate.check(out) == []


def test_near_copy_of_shared_privacy_section_fails(tmp_path):
    out = tmp_path / "site"
    build_site.build(out)
    shared = (ROOT / "shared" / "watch-privacy-shared-section.html").read_text(encoding="utf-8")
    altered = shared.replace("Privacy notice", "Privacy notices", 1)
    assert altered != shared
    page = out / "index.html"
    page.write_text(page.read_text(encoding="utf-8").replace("</main>", altered + "</main>", 1), encoding="utf-8")
    errors = site_gate.check(out)
    assert any("near copy" in e or "shared privacy section" in e for e in errors)


def test_sync_keeps_repository_workflow_files(tmp_path):
    built = tmp_path / "built"
    build_site.build(built)
    site = tmp_path / "site-repo"
    site.mkdir()
    (site / ".github" / "workflows").mkdir(parents=True)
    (site / ".github" / "CODEOWNERS").write_text("/.github/ @GrokForum\n", encoding="utf-8")
    (site / ".github" / "workflows" / "pr-check.yml").write_text("name: check\n", encoding="utf-8")
    (site / "README.md").write_text("repository\n", encoding="utf-8")
    (site / "_config.yml").write_text(popia_gate.SITE_CONFIG, encoding="utf-8")
    build_site.sync_site_repo(built, site)
    assert (site / ".github" / "CODEOWNERS").read_text(encoding="utf-8") == "/.github/ @GrokForum\n"
    assert (site / ".github" / "workflows" / "pr-check.yml").read_text(encoding="utf-8") == "name: check\n"
    assert (site / "404.html").is_file()
    assert (site / "README.md").is_file()


PERSONAL_VALUES = {
    "identity": ("800101" + "5009087", "identity-number pattern"),
    "phone": ("082" + "5550199", "phone-number pattern"),
    "account": ("12345" + "67890", "account-number pattern"),
    "email": ("dead" + "beef" + "@" + "example.org", "email address"),
}


@pytest.mark.parametrize("where", [
    "README.md",
    "STATUS.md",
    "docs/SCHEDULE-DIFFERENCES.md",
    "data/privacy-rules.txt",
    "shared/watch-privacy-shared-section.html",
])
@pytest.mark.parametrize("kind", sorted(PERSONAL_VALUES))
def test_repo_check_rejects_personal_data_in_ordinary_files(tmp_path, where, kind):
    root = tmp_path / "repo"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "build", "__pycache__", ".pytest_cache"))
    value, expected = PERSONAL_VALUES[kind]
    path = root / where
    if where == "STATUS.md" and kind == "email":
        # Put the address first so that preceding text cannot form part of the detected address.
        value = "a1b2c3d4" * 8 + "@" + "example.org"
        path.write_text(value + "\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        path.write_text(path.read_text(encoding="utf-8") + "\n" + value + "\n", encoding="utf-8")
    errors = popia_gate.check_repo(root)
    assert any(e.startswith(where + ":") and expected in e for e in errors), errors


def test_site_gate_internal_wording_pattern_matches():
    pattern = site_gate.INTERNAL_PATTERNS[-1]
    assert "\x08" not in pattern.pattern
    assert pattern.pattern.endswith(r"\b")
    for phrase in (
        "revie" + "wer",
        "revie" + "w ch" + "atter",
        "drafting " + "note",
    ):
        assert pattern.search(phrase), phrase


def test_register_refuses_pdf_that_does_not_match_pinned_hash(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    bad = tmp_path / "other.pdf"
    bad.write_bytes(b"%PDF-1.4 not the pinned schedule")
    before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    result = subprocess.run(
        [sys.executable, str(root / "pipeline" / "build_register.py"), "--force-overwrite-curated", "--pdf", str(bad)],
        cwd=root, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "does not match the pinned SHA-256" in result.stderr
    after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert after == before


def test_sync_does_not_replace_github_files_from_built_output(tmp_path):
    built = tmp_path / "built"
    build_site.build(built)
    (built / ".github" / "workflows").mkdir(parents=True)
    (built / ".github" / "CODEOWNERS").write_text("generated\n", encoding="utf-8")
    (built / ".github" / "workflows" / "pr-check.yml").write_text("generated\n", encoding="utf-8")
    site = tmp_path / "site-repo"
    (site / ".github" / "workflows").mkdir(parents=True)
    (site / ".github" / "CODEOWNERS").write_text("/.github/ @GrokForum\n", encoding="utf-8")
    (site / ".github" / "workflows" / "pr-check.yml").write_text("name: check\n", encoding="utf-8")
    build_site.sync_site_repo(built, site)
    assert (site / ".github" / "CODEOWNERS").read_text(encoding="utf-8") == "/.github/ @GrokForum\n"
    assert (site / ".github" / "workflows" / "pr-check.yml").read_text(encoding="utf-8") == "name: check\n"


def test_sync_rejects_symlink_before_changing_destination(tmp_path):
    built = tmp_path / "built"
    build_site.build(built)
    (built / "link.html").symlink_to(built / "index.html")
    site = tmp_path / "site-repo"
    (site / ".github" / "workflows").mkdir(parents=True)
    (site / ".github" / "CODEOWNERS").write_text("/.github/ @GrokForum\n", encoding="utf-8")
    (site / ".github" / "workflows" / "pr-check.yml").write_text("name: check\n", encoding="utf-8")
    marker = site / "index.html"
    marker.write_text("before\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        build_site.sync_site_repo(built, site)
    assert marker.read_text(encoding="utf-8") == "before\n"


def test_sync_checks_required_github_files_before_changing_destination(tmp_path):
    built = tmp_path / "built"
    build_site.build(built)
    site = tmp_path / "site-repo"
    site.mkdir()
    marker = site / "index.html"
    marker.write_text("before\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        build_site.sync_site_repo(built, site)
    assert marker.read_text(encoding="utf-8") == "before\n"
    assert not (site / "404.html").exists()

HEX_ID = "800101" + "5009087"
HEX_VALUES = {
    "identity-64": (("deadbeef" + HEX_ID + "a" * 64)[:64], "identity-number pattern"),
    "identity-40": (("deadbeef" + HEX_ID + "a" * 40)[:40], "identity-number pattern"),
    "email-64": ("a1b2c3d4" * 8 + "@" + "example.org", "email address"),
}
NORMAL_SHA256 = "c0580a3841b37de866cc6a294383c27c8f6738a2f9441c6b2814c9fead38a4a0"
NORMAL_COMMIT = "e87f913013ca3386a3f3590cec23a9d643007dd3"


def copy_test_data(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(ROOT / "data", data)
    return data


@pytest.mark.parametrize("kind", sorted(HEX_VALUES))
def test_data_rejects_personal_data_inside_hexadecimal_tokens(tmp_path, kind):
    import json
    value, expected = HEX_VALUES[kind]
    data = copy_test_data(tmp_path)
    path = data / "entities" / "schedule-2-eskom.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["status_notes"].append(value)
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    errors = popia_gate.check_data(data)
    assert any(e.startswith("data/entities/schedule-2-eskom.json:") and expected in e for e in errors), errors


@pytest.fixture(scope="module")
def built_for_hexadecimal_tests(tmp_path_factory):
    out = tmp_path_factory.mktemp("hexadecimal") / "site"
    build_site.build(out)
    return out


@pytest.mark.parametrize("kind", sorted(HEX_VALUES))
def test_pages_reject_personal_data_inside_hexadecimal_tokens(built_for_hexadecimal_tests, tmp_path, kind):
    value, expected = HEX_VALUES[kind]
    out = tmp_path / "site"
    shutil.copytree(built_for_hexadecimal_tests, out)
    page = out / "entities" / "schedule-2-eskom" / "index.html"
    text = page.read_text(encoding="utf-8")
    assert "</main>" in text
    page.write_text(text.replace("</main>", "<p>" + value + "</p></main>", 1), encoding="utf-8")
    rel = "entities/schedule-2-eskom/index.html"
    for errors in (popia_gate.check_site(out), site_gate.check(out)):
        assert any(e.startswith(rel) and expected in e for e in errors), errors


@pytest.mark.parametrize("where", ["repository", "site repository"])
@pytest.mark.parametrize("kind", sorted(HEX_VALUES))
def test_change_records_reject_personal_data_inside_hexadecimal_tokens(tmp_path, where, kind):
    value, expected = HEX_VALUES[kind]
    root = tmp_path / "repo"
    (root / "changes").mkdir(parents=True)
    (root / "changes" / "note.md").write_text(value + "\n", encoding="utf-8")
    if where == "repository":
        errors = popia_gate.check_repo(root)
    else:
        errors = site_gate.scan_excluded_changes(root)
    assert any(e.startswith("changes/note.md:") and expected in e for e in errors), errors


def test_change_records_accept_ordinary_hashes(tmp_path):
    root = tmp_path / "repo"
    (root / "changes").mkdir(parents=True)
    (root / "changes" / "note.md").write_text(NORMAL_COMMIT + "\n" + NORMAL_SHA256 + "\n", encoding="utf-8")
    assert popia_gate.check_repo(root) == []
    assert site_gate.scan_excluded_changes(root) == []


@pytest.mark.parametrize("where", [
    "data/other.json",
    "data/entities/schedule-2-eskom.json",
    "README.md",
    "changes/note.md",
    "data/reuse-manifest.json",
])
def test_recorded_digest_exception_is_limited_to_its_field(tmp_path, where):
    import json
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    manifest = root / "data" / "reuse-manifest.json"
    digest = json.loads(manifest.read_text(encoding="utf-8"))["exports"][1]["sha256"]
    assert popia_gate.check_data(root / "data") == []
    assert popia_gate.check_repo(root) == []

    path = root / where
    if where == "data/reuse-manifest.json":
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["exports"][0]["sha256"] = digest
        path.write_text(json.dumps(doc), encoding="utf-8")
    elif where.endswith(".json"):
        doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        doc["status_notes"] = [digest]
        path.write_text(json.dumps(doc), encoding="utf-8")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(digest + "\n", encoding="utf-8")
    assert any(e.startswith(where + ":") and "identity-number pattern" in e
               for e in popia_gate.check_repo(root))
    if where.startswith("data/"):
        assert any(e.startswith(where + ":") and "identity-number pattern" in e
                   for e in popia_gate.check_data(root / "data"))


@pytest.mark.parametrize("text", [
    "{j}", "{J}", "{ j }", "{jk}", "【j】", "〈j〉", "[j k]", "(j k)", "{j, k}",
    "*j*", "**J**", "~j~", "<J>", "< j >",
])
def test_other_wrapped_initials_fail(text):
    for vocab in (popia_gate.load_vocab(), popia_gate.load_changes_vocab(), popia_gate.load_repo_vocab()):
        result = findings("Signed by " + text + ".", vocab)
        assert any("initial" in e for e in result), (text, result)


def minimal_schedule_pdf(lines):
    def escape(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = "BT /F1 10 Tf 12 TL 40 800 Td\n" + "".join(
        "(" + escape(line) + ") Tj T*\n" for line in lines
    ) + "ET\n"
    stream = content.encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 1000 850] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 " + str(len(objects) + 1).encode() + b"\n0000000000 65535 f \n"
    for offset in offsets:
        out += ("%010d 00000 n \n" % offset).encode()
    out += b"trailer\n<< /Size " + str(len(objects) + 1).encode() + b" /Root 1 0 R >>\nstartxref\n"
    out += str(xref).encode() + b"\n%%EOF\n"
    return bytes(out)


def test_register_rebuilds_from_supplied_pdf_with_matching_hash(tmp_path):
    import json
    import build_register

    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data")
    shutil.copytree(ROOT / "pipeline", root / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    original = (root / "pipeline" / "build_register.py").read_bytes()
    shutil.rmtree(root / "data" / "entities")
    (root / "data" / "entities.yaml").unlink()

    lines = ["SCHEDULE 2"]
    for i, item in enumerate(build_register.SCH2, 1):
        lines.append(f"{i}. {item[1]}")
    for edition, header in (
        ("3B", "Part B: National Government Business Enterprises"),
        ("3A", "Part A: National Public Entities"),
    ):
        lines.append(header)
        for i, item in enumerate(build_register.EXTRA, 1):
            if item[0].startswith("schedule-" + edition.lower() + "-"):
                lines.append(f"{i}. {item[1]}")
    pdf = tmp_path / "schedule.pdf"
    pdf.write_bytes(minimal_schedule_pdf(lines))
    fixture_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()

    script = """
import hashlib, json, sys, types
from pathlib import Path
root, pdf, fixture_hash = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(root / "pipeline"))
import build_register
pinned = build_register.PINNED_SCHEDULE_SHA256

def sha256(data=b""):
    if data == pdf.read_bytes() and hashlib.sha256(data).hexdigest() == fixture_hash:
        return types.SimpleNamespace(hexdigest=lambda: pinned)
    return hashlib.sha256(data)

build_register.hashlib = types.SimpleNamespace(sha256=sha256)
code = build_register.main(["--pdf", str(pdf)])
assert build_register.PINNED_SCHEDULE_SHA256 == pinned
sys.exit(code)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(root), str(pdf), fixture_hash],
        cwd=root, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "pipeline" / "build_register.py").read_bytes() == original
    pinned = build_register.PINNED_SCHEDULE_SHA256
    assert pinned == NORMAL_SHA256
    register = (root / "data" / "entities.yaml").read_text(encoding="utf-8")
    assert f'schedule_source_sha256: "{pinned}"' in register
    files = sorted((root / "data" / "entities").glob("*.json"))
    expected = [item[0] for item in build_register.SCH2 + build_register.EXTRA]
    assert {p.stem for p in files} == set(expected)
    assert len(files) == 27
    eskom = json.loads((root / "data" / "entities" / "schedule-2-eskom.json").read_text(encoding="utf-8"))
    assert eskom["profile"]["short_name"] == "Eskom"
    assert popia_gate.check_data(root / "data") == []
