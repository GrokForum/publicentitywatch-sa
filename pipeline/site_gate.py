#!/usr/bin/env python3
"""Gate for the generated PublicEntityWatch draft site.

Usage: python3 pipeline/site_gate.py [site_dir]   (default: build/site)
       python3 pipeline/site_gate.py --site-repo DIR

Exits 1 if: a required file is missing; a page lacks an effective
"noindex, nofollow" robots meta in <head>; a page lacks the visible DRAFT
banner; robots.txt does not disallow all crawling; the shared footer lines
are missing or out of order; changes/ or STATUS.md is inside the site; an
internal link is broken; a page contains a script; or public text contains
a local path or internal process wording; or the shared privacy section
is missing or differs from its pinned version.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import popia_gate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SITE = ROOT / "build" / "site"

DRAFT_TEXT = "DRAFT. This site is an unfinished draft and is not published. It is not indexed. Every fact carries a source and a label."
FOOTER_LINES = [
    'Fact labels: Proven, Established, Alleged, Disputed, Not established (<a href="/method/">Method</a>). <a href="/privacy/">Privacy notice</a>.',
    '<p><a href="https://watch.grokforum.site/" rel="noopener noreferrer">Part of the Watch network — watch.grokforum.site</a></p>',
    "<p>Software: AGPL-3.0. Data and text: CC BY-SA 4.0.</p>",
    '<p><abbr title="Errors and omissions excepted">E&amp;OE</abbr>. Findings are subject to the source data. Our methodology is published on the <a href="/method/">Method</a> page. Report errors to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a>; confirmed errors will be retracted.</p>',
]
NAV_MIN = ['<a href="/"', '<a href="/method/"', '<a href="/privacy/"']
NEVER_IN_SITE = ("changes", "STATUS.md", ".git", "docs")
INTERNAL_PATTERNS = [
    re.compile(r"/workspace/"), re.compile(r"/home/box"), re.compile(r"file://"),
    re.compile(r"(?i)\b(PM decision|owner override|reviewer|review chatter|drafting note)\b"),
]
HIDDEN = {"template", "noscript", "script", "style", "textarea"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.in_head = False
        self.seen_body = False
        self.robots = []
        self.draft_depth = None
        self.draft = []
        self.buf = []
        self.hrefs = []
        self.scripts = 0

    def hidden(self):
        return any(t in HIDDEN for t in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self.scripts += 1
        if "href" in a:
            self.hrefs.append(a["href"])
        if tag == "head":
            self.in_head = True
        if tag == "body":
            self.seen_body = True
            self.in_head = False
        if tag == "meta" and (a.get("name") or "").lower() == "robots":
            ok = self.in_head and not self.seen_body and not self.hidden()
            self.robots.append(((a.get("content") or "").strip().lower(), ok))
        if tag in VOID:
            return
        if tag == "div" and "draft" in (a.get("class") or "").split() and self.draft_depth is None and not self.hidden():
            self.draft_depth = len(self.stack)
            self.buf = []
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID or tag not in self.stack:
            return
        while self.stack:
            t = self.stack.pop()
            if self.draft_depth is not None and t == "div" and len(self.stack) == self.draft_depth:
                self.draft.append(" ".join("".join(self.buf).split()))
                self.draft_depth = None
            if t == tag:
                break

    def handle_data(self, data):
        if self.draft_depth is not None:
            self.buf.append(data)


def check(site, site_repo=False):
    site = Path(site)
    errors = []
    if not site.is_dir():
        return [f"site directory missing: {site.name}"]
    excluded = set()
    if site_repo:
        config_errors, excluded = popia_gate.site_repo_exclusions(site)
        errors.extend(config_errors)
        excluded = excluded | {".git"}
        for name in popia_gate.LICENCES:
            lic = site / name
            if not lic.is_file():
                errors.append(f"{name}: licence file missing from site repository")
            else:
                err = popia_gate.licence_error(lic, name)
                if err:
                    errors.append(err)
    else:
        for name in ("LICENSE", "LICENSE-DATA", "DATA-LICENSE", "README.md", "_config.yml"):
            if (site / name).exists():
                errors.append(f"{name}: repository file must not be in the build output")
    for path in sorted(site.rglob("*")):
        rel = path.relative_to(site)
        if rel.parts[0] in excluded:
            continue
        if path.name in NEVER_IN_SITE:
            errors.append(f"{path.name} must not be in the site")
    try:
        doc = json.loads((site / "manifest.json").read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            raise ValueError("manifest is not an object")
        if doc.get("status") != "DRAFT" or doc.get("indexable") is not False:
            errors.append("manifest.json: must be a non-indexable DRAFT")
        if "cadence_days" not in doc:
            errors.append("manifest.json: cadence_days missing")
        else:
            cadence = doc["cadence_days"]
            if cadence is not None and not (isinstance(cadence, int) and not isinstance(cadence, bool) and cadence > 0):
                errors.append("manifest.json: cadence_days must be null or a positive whole number of days")
    except (OSError, ValueError):
        errors.append("manifest.json: missing or invalid JSON")
    errors.extend(popia_gate.check_site(site, site_repo=site_repo))
    errors.extend(check_shared_privacy(site))
    robots = site / "robots.txt"
    if not robots.is_file():
        errors.append("robots.txt missing")
    else:
        lines = [l.strip() for l in robots.read_text(encoding="utf-8").splitlines() if l.strip()]
        if "User-agent: *" not in lines or "Disallow: /" not in lines:
            errors.append("robots.txt does not disallow all crawling")
    html_files = [f for f in sorted(site.rglob("*.html")) if f.relative_to(site).parts[0] not in excluded]
    if not html_files:
        errors.append("no HTML pages")
    for f in html_files:
        rel = f.relative_to(site).as_posix()
        text = f.read_text(encoding="utf-8")
        p = Page()
        p.feed(text)
        if p.robots != [("noindex, nofollow", True)]:
            errors.append(f"{rel}: missing effective noindex, nofollow robots meta in head")
        if DRAFT_TEXT not in p.draft:
            errors.append(f"{rel}: visible DRAFT banner missing")
        if p.scripts:
            errors.append(f"{rel}: script element present")
        pos = -1
        for line in FOOTER_LINES:
            i = text.find(line)
            if i < 0:
                errors.append(f"{rel}: shared footer line missing")
            elif i < pos:
                errors.append(f"{rel}: shared footer lines out of order")
            else:
                pos = i
        nav = re.search(r'<nav aria-label="Site"><ul>(.*?)</ul></nav>', text, re.S)
        if not nav:
            errors.append(f"{rel}: site navigation missing")
        else:
            idx = [nav.group(1).find(n) for n in NAV_MIN]
            if -1 in idx or idx != sorted(idx):
                errors.append(f"{rel}: navigation must start Home, Method, Privacy")
        if '<a class="skip" href="#main">Skip to content</a>' not in text:
            errors.append(f"{rel}: skip link missing")
        for pat in INTERNAL_PATTERNS:
            if pat.search(text):
                errors.append(f"{rel}: internal path or process wording present ({pat.pattern})")
        for h in p.hrefs:
            u = urlsplit(h)
            if u.scheme in ("http", "https", "mailto") or h.startswith("#"):
                continue
            target = site / u.path.lstrip("/") if u.path.startswith("/") else f.parent / u.path
            if u.path.endswith("/") or u.path == "":
                target = target / "index.html"
            if not target.exists():
                errors.append(f"{rel}: broken internal link {h}")
    return errors


def check_shared_privacy(site):
    import hashlib
    from pathlib import Path
    shared_path = Path(__file__).resolve().parent.parent / "shared" / "watch-privacy-shared-section.html"
    if not shared_path.is_file():
        return ["shared/watch-privacy-shared-section.html: missing"]
    raw = shared_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "53ed3da8555d18ea0f6153fb1f8546fcf74399561517f2995045c2c502a0896b":
        return ["shared/watch-privacy-shared-section.html: sha256 mismatch"]
    try:
        text = (Path(site) / "privacy" / "index.html").read_bytes().decode("utf-8")
    except (OSError, UnicodeError):
        return ["privacy/index.html: missing or unreadable"]
    shared_text = raw.decode("utf-8")
    if text.count(shared_text) != 1 or '<section id="about-this-site">' not in text:
        return ["privacy/index.html: shared privacy section missing or duplicated"]
    if text.index(shared_text) > text.index('<section id="about-this-site">'):
        return ["privacy/index.html: shared privacy section must precede about-this-site"]
    return []


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--site-repo":
        errs = check(sys.argv[2], site_repo=True)
    else:
        errs = check(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SITE)
    for x in errs:
        print("FAIL", x)
    print(f"site gate: {len(errs)} error(s)")
    sys.exit(1 if errs else 0)
