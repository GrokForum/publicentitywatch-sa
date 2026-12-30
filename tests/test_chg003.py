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
