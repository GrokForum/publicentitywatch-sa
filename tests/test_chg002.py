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

LABEL = "wa" + "ve"


def copy_repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "build", "__pycache__", ".pytest_cache"))
    return root


def spaced(word):
    return " ".join(word)


def test_spaced_release_word_is_caught(tmp_path):
    root = copy_repo(tmp_path)
    (root / "note.md").write_text(spaced(LABEL) + "\n", encoding="utf-8")
    assert any("release-label" in e for e in popia_gate.check_repo(root))


def test_release_word_in_filename_is_caught(tmp_path):
    root = copy_repo(tmp_path)
    (root / (LABEL + "-note.md")).write_text("Recorded.\n", encoding="utf-8")
    assert any("file name" in e and "release-label" in e for e in popia_gate.check_repo(root))


def test_release_word_in_csv_is_caught(tmp_path):
    root = copy_repo(tmp_path)
    (root / "notes.csv").write_text("label\n" + LABEL + "\n", encoding="utf-8")
    assert any("notes.csv" in e and "release-label" in e for e in popia_gate.check_repo(root))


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
    (site / "changes" / "note.md").write_text(LABEL + "\n", encoding="utf-8")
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


INITIAL_CASES = [
    "Signed by J. in 2025.",
    "j.",
    "J",
    "z.",
]
INITIAL_CONTROLS = [
    "Schedule A.",
    "Schedule B.",
    "Annexure A",
]


def _inject_data(root, text):
    path = root / "data" / "entities" / "schedule-2-denel.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["profile"]["status_note"] = text
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("text", INITIAL_CASES)
def test_initial_variants_fail_data_build_and_site(tmp_path, text):
    root = copy_repo(tmp_path)
    _inject_data(root, text)
    data = subprocess.run(
        [sys.executable, str(root / "pipeline" / "popia_gate.py"), "--data", str(root / "data")],
        capture_output=True, text=True,
    )
    assert data.returncode != 0
    built = subprocess.run(
        [sys.executable, str(root / "pipeline" / "build_site.py"), str(tmp_path / "built")],
        cwd=root, capture_output=True, text=True,
    )
    assert built.returncode != 0
    site = tmp_path / "page"
    import build_site
    build_site.build(site)
    page = site / "index.html"
    page.write_text(page.read_text(encoding="utf-8").replace("</main>", f"<p>{text}</p></main>", 1), encoding="utf-8")
    gate = subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "site_gate.py"), str(site)],
        capture_output=True, text=True,
    )
    assert gate.returncode == 1


@pytest.mark.parametrize("text", INITIAL_CONTROLS)
def test_schedule_labels_are_not_initials(text):
    banned = popia_gate.load_banned()
    vocab = popia_gate.load_vocab()
    assert not popia_gate.lone_initial(text)
    assert not any("lone initial" in e for e in popia_gate.scan_text(text, "probe", banned, vocab, ()))


def test_sabc_source_url_is_not_flagged():
    url = "http://web.sabc.co.za/digital/" + "st" + "age/Corporate/SABC_AR_2025.pdf"
    assert not popia_gate.release_wording(url)
    record = json.loads((ROOT / "data" / "entities" / "schedule-2-sa-broadcasting-corporation-limited.json").read_text(encoding="utf-8"))
    assert record["profile"]["annual_report_url"] == url
    assert popia_gate.check_data() == []


def test_privacy_gate_call_is_required(tmp_path):
    root = copy_repo(tmp_path)
    site = tmp_path / "site"
    built = subprocess.run(
        [sys.executable, str(root / "pipeline" / "build_site.py"), str(site)],
        cwd=root, capture_output=True, text=True,
    )
    assert built.returncode == 0
    shared = root / "shared" / "watch-privacy-shared-section.html"
    raw = shared.read_bytes()
    changed = raw.replace(b"\n", b"\n\n", 1)
    assert changed != raw
    shared.write_bytes(changed)
    page = site / "privacy" / "index.html"
    page.write_bytes(page.read_bytes().replace(raw, changed, 1))
    result = subprocess.run(
        [sys.executable, str(root / "pipeline" / "site_gate.py"), str(site)],
        capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert "sha256 mismatch" in result.stdout


@pytest.mark.parametrize("word", ["job", "gates", "salt", "case", "banner", "reader", "ini", "success"])
def test_removed_name_like_words_cannot_return(tmp_path, word):
    root = copy_repo(tmp_path)
    vocab = root / "pipeline" / "public_vocabulary.txt"
    vocab.write_text(vocab.read_text(encoding="utf-8") + word + "\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(root / "pipeline" / "popia_gate.py"), "--repo", str(root)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "fails closed" in result.stdout


def _release_forms():
    word = "st" + "age"
    stem = "wa" + "ve"
    return [
        word + " 1",
        " ".join(word) + " 1",
        "-".join(stem) + " 1",
        stem[:2] + " " + stem[2:] + " 1",
    ]


@pytest.mark.parametrize("text", _release_forms())
def test_release_forms_are_caught(tmp_path, text):
    root = copy_repo(tmp_path)
    (root / "note.md").write_text(text + "\n", encoding="utf-8")
    assert any("release-label" in e for e in popia_gate.check_repo(root))


def test_shared_privacy_block_only_on_privacy_page(tmp_path):
    site = tmp_path / "site"
    import build_site
    build_site.build(site)
    shared = (ROOT / "shared" / "watch-privacy-shared-section.html").read_text(encoding="utf-8")
    method = site / "method" / "index.html"
    method.write_text(method.read_text(encoding="utf-8").replace("</main>", shared + "</main>", 1), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "site_gate.py"), str(site)],
        capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert "only on the privacy page" in result.stdout


def test_release_word_in_served_file_and_folder_names(tmp_path):
    import build_site
    site = tmp_path / "site"
    build_site.build(site)
    (site / (LABEL + ".txt")).write_text("Recorded.\n", encoding="utf-8")
    folder = site / ("pi" + "lot")
    folder.mkdir()
    (folder / "note.html").write_text("<p>Recorded.</p>\n", encoding="utf-8")
    errors = popia_gate.check_site(site)
    assert any(LABEL + ".txt" in e and "file name" in e for e in errors)
    assert any(("pi" + "lot") in e and "file name" in e for e in errors)


# Earlier boundary rules and the added patterns both apply.
JOINED_LABELS = [
    "first-" + ("wa" + "ve"),
    "first_" + ("wa" + "ve"),
    ("wa" + "ve") + "_1",
    "data_" + ("pi" + "lot"),
    "pre-" + ("pi" + "lot"),
    ("pi" + "lot") + "_release",
    "initial_" + ("st" + "age"),
    "notes-" + ("wa" + "ve") + ".txt",
    "notes_" + ("wa" + "ve") + ".txt",
    "first_" + ("wa" + "ve") + "/",
    "2" + ("wa" + "ve"),
]


@pytest.fixture(scope="module")
def label_site(tmp_path_factory):
    import build_site
    site = tmp_path_factory.mktemp("label") / "site"
    build_site.build(site)
    return site


@pytest.mark.parametrize("label", JOINED_LABELS)
def test_joined_release_labels_fail_in_content_files_and_folders(tmp_path, label_site, label):
    repo = tmp_path / "repo"
    repo.mkdir()
    content = repo / "note.csv"
    content.write_text(label + "\n", encoding="utf-8")
    assert any(e == "note.csv: internal release-label wording" for e in popia_gate.check_repo(repo))
    content.write_text("Recorded.\n", encoding="utf-8")

    banned, vocab = popia_gate.load_banned(), popia_gate.load_vocab()
    data = tmp_path / "data"
    data.mkdir()
    (data / popia_gate.HOLDERS_FILE).write_bytes((ROOT / "data" / popia_gate.HOLDERS_FILE).read_bytes())
    (data / "record.json").write_text(json.dumps({"value": label}), encoding="utf-8")
    assert any(e == "data/record.json: internal release-label wording" for e in popia_gate.check_data(data))

    site = label_site
    served = site / "note.txt"
    served.write_text(label + "\n", encoding="utf-8")
    try:
        assert any(e == "note.txt: internal release-label wording" for e in popia_gate.check_site(site))
    finally:
        served.unlink()

    name = label.rstrip("/")
    filename = name if name.endswith(".txt") else name + ".txt"
    for base in (repo, site):
        target = base / filename
        target.write_text("Recorded.\n", encoding="utf-8")
        try:
            errors = popia_gate.check_repo(repo) if base == repo else popia_gate.check_site(site)
            assert f"{filename}: internal release-label wording in file name" in errors
        finally:
            target.unlink()

        folder = base / name
        folder.mkdir()
        (folder / "note.txt").write_text("Recorded.\n", encoding="utf-8")
        try:
            errors = popia_gate.check_repo(repo) if base == repo else popia_gate.check_site(site)
            assert f"{name}/note.txt: internal release-label wording in file name" in errors
            if base == site:
                assert f"{name}: internal release-label wording in file name" in errors
        finally:
            shutil.rmtree(folder)


CONTEXT_INITIALS = [
    "Signed by j in 2025.",
    'Signed by "j" in 2025.',
    "Signed by 'j' in 2025.",
    "Signed by “j” in 2025.",
    "Signed by ‘j’ in 2025.",
    "Signed by (j) in 2025.",
    "Signed by j- in 2025.",
    "Signed by j-m in 2025.",
    "report-j",
    "j's report",
    "j’s report",
    "Signed by J- in 2025.",
    "Signed by J' in 2025.",
    "J's report",
    "'J' reported",
]


def test_context_initials_fail_data_and_served_site(tmp_path, label_site):
    data = tmp_path / "data"
    data.mkdir()
    (data / popia_gate.HOLDERS_FILE).write_bytes((ROOT / "data" / popia_gate.HOLDERS_FILE).read_bytes())
    page = label_site / "index.html"
    original = page.read_text(encoding="utf-8")
    import html
    try:
        for text in CONTEXT_INITIALS:
            (data / "record.json").write_text(json.dumps({"value": text}), encoding="utf-8")
            assert any("data/record.json: lone initial" in e for e in popia_gate.check_data(data)), text
            page.write_text(original.replace("</main>", "<p>" + html.escape(text) + "</p></main>", 1), encoding="utf-8")
            assert any("lone initial" in e for e in popia_gate.check_site(label_site)), text
    finally:
        page.write_text(original, encoding="utf-8")


@pytest.mark.parametrize("text", [
    "Schedule A.",
    "Annexure A",
    "Annexure B",
    "(R billion)",
    "Act No. 5 of 2005",
    "http://web.sabc.co.za/digital/" + "st" + "age/Corporate/SABC_AR_2025.pdf",
    "A",
    "I",
    "a",
    "i",
    "A record",
    "I reported",
    "a record",
    'Signed by "a" in 2025.',
    "Signed by I in 2025.",
    "by e-mail",
    "section 55(2)(b)(i) of the PFMA",
])
def test_initial_and_release_label_controls_pass(tmp_path, text):
    data = tmp_path / "data"
    data.mkdir()
    (data / popia_gate.HOLDERS_FILE).write_bytes((ROOT / "data" / popia_gate.HOLDERS_FILE).read_bytes())
    (data / "record.json").write_text(json.dumps({"value": text}), encoding="utf-8")
    assert popia_gate.check_data(data) == []


def test_excluded_change_record_test_fails_when_scan_is_disabled(tmp_path, monkeypatch):
    enabled = tmp_path / "enabled"
    enabled.mkdir()
    test_site_gate_scans_excluded_change_record(enabled)

    call = "    if site_repo:\n        errors.extend(scan_excluded_changes(site))\n"
    source = (ROOT / "pipeline" / "site_gate.py").read_text(encoding="utf-8")
    assert source.count(call) == 1

    # Remove the call from a loaded copy of the site-gate module, as a disabled gate would.
    import types
    mutant = types.ModuleType("site_gate")
    mutant.__file__ = str(ROOT / "pipeline" / "site_gate.py")
    exec(compile(source.replace(call, "", 1), mutant.__file__, "exec"), mutant.__dict__)
    disabled = tmp_path / "disabled"
    disabled.mkdir()
    with monkeypatch.context() as patch:
        patch.setitem(globals(), "site_gate", mutant)
        with pytest.raises(AssertionError):
            test_site_gate_scans_excluded_change_record(disabled)
