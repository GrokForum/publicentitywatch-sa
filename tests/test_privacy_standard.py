import hashlib
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
SHARED_PATH = ROOT / "shared" / "watch-privacy-shared-section.html"
EXPECTED_SHARED_SHA256 = "53ed3da8555d18ea0f6153fb1f8546fcf74399561517f2995045c2c502a0896b"


def test_shared_privacy_section_sha256():
    raw = SHARED_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHARED_SHA256


def test_built_privacy_page_and_counter(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "pipeline"))
    import build_site
    out = tmp_path / "site"
    if hasattr(build_site, "build"):
        build_site.build(out)
    else:
        assert build_site.main([str(out)]) == 0
    shared_text = SHARED_PATH.read_text(encoding="utf-8")
    privacy_html = (out / "privacy" / "index.html").read_text(encoding="utf-8")
    assert privacy_html.count(shared_text) == 1
    assert '<section id="about-this-site">' in privacy_html
    assert privacy_html.index(shared_text) < privacy_html.index('<section id="about-this-site">')
    for html_file in sorted(out.rglob("*.html")):
        text = html_file.read_text(encoding="utf-8")
        assert "img-src 'self' https://grokforum.goatcounter.com" in text
        assert "goatcounter.com/counter" not in text
        assert "goatcounter.com/count" not in text

import shutil
import subprocess
import sys


def _run_gate(repo, *args):
    return subprocess.run(
        [sys.executable, str(repo / "pipeline" / "site_gate.py"), *map(str, args)],
        cwd=repo, capture_output=True, text=True,
    )


def test_site_gate_rejects_one_byte_change_to_shared_privacy(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    for name in ("pipeline", "shared", "data"):
        shutil.copytree(ROOT / name, repo / name, ignore=shutil.ignore_patterns("__pycache__"))
    site = tmp_path / "site"
    build = [sys.executable, str(repo / "pipeline" / "build_site.py"), str(site)]
    subprocess.run(build, cwd=repo, check=True, capture_output=True, text=True)

    control = _run_gate(repo, site)
    assert control.returncode == 0, control.stdout + control.stderr

    shared = repo / "shared" / "watch-privacy-shared-section.html"
    raw = bytearray(shared.read_bytes())
    raw[raw.index(b"<section") + 1] = ord("S")
    shared.write_bytes(bytes(raw))

    for args in ((site,), ("--site-repo", site)):
        result = _run_gate(repo, *args)
        assert result.returncode != 0
        assert "shared/watch-privacy-shared-section.html: sha256 mismatch" in result.stdout

    rebuilt = subprocess.run(build, cwd=repo, capture_output=True, text=True)
    if rebuilt.returncode == 0:
        result = _run_gate(repo, site)
        assert result.returncode != 0
        assert "shared/watch-privacy-shared-section.html: sha256 mismatch" in result.stdout


@pytest.mark.parametrize("mutation", ["missing", "altered", "duplicated"])
def test_site_gate_rejects_invalid_privacy_page(tmp_path, mutation):
    sys.path.insert(0, str(ROOT / "pipeline"))
    import build_site

    site = tmp_path / "site"
    build_site.build(site)
    privacy = site / "privacy" / "index.html"
    text = privacy.read_text(encoding="utf-8")
    shared = SHARED_PATH.read_text(encoding="utf-8")
    if mutation == "missing":
        privacy.unlink()
    elif mutation == "altered":
        privacy.write_text(text.replace(shared, shared.replace("<section", "<section ", 1)), encoding="utf-8")
    else:
        privacy.write_text(text.replace(shared, shared + shared, 1), encoding="utf-8")
    result = _run_gate(ROOT, site)
    assert result.returncode != 0
    assert "privacy/index.html:" in result.stdout
    assert "Traceback" not in result.stderr
