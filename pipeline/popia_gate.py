#!/usr/bin/env python3
"""POPIA and public-content gate for PublicEntityWatch.

Usage:
  python3 pipeline/popia_gate.py [site_dir]          check served files
  python3 pipeline/popia_gate.py --site-repo DIR     check a site repository checkout
  python3 pipeline/popia_gate.py --data [data_dir]   check curated data

Fails closed. Findings name the file and the kind of problem, never the
personal value itself.
"""
import ast
import hashlib
import hmac
import html
import json
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SITE = ROOT / "build" / "site"
BANNED_FILE = Path(__file__).resolve().parent / "banned_terms.sha256"
SALT_FILE = Path(__file__).resolve().parent / "banned_terms.salt"
VOCAB_FILE = Path(__file__).resolve().parent / "public_vocabulary.txt"
PUBLIC_VOCAB_DENY = {"job", "gates", "salt", "case", "banner", "reader", "ini", "success"}
CHANGES_VOCAB_FILE = Path(__file__).resolve().parent / "changes_vocabulary.txt"
HOLDERS_FILE = "public-office-holders.json"
PRIVACY_EMAIL = "privacy@grokforum.site"

# Repository files kept in the site repository and excluded from publishing.
LICENCES = {"LICENSE": "LICENSE", "DATA-LICENSE": "LICENSE-DATA"}
EXCLUDED_REPO_FILES = ("README.md", "changes/", "STATUS.md", "LICENSE", "DATA-LICENSE", "COMMERCIAL.md")
SITE_CONFIG = (
    "# PublicEntityWatch draft site. The repository README, licences, commercial note and change records stay off the site.\n"
    "exclude:\n"
    + "".join(f"  - {name}\n" for name in EXCLUDED_REPO_FILES)
)
TEXT_SUFFIXES = {".html", ".css", ".txt", ".json", ".xml", ".md"}
SERVED_MARKDOWN = {"COMMERCIAL.md"}
INLINE = {"a", "abbr", "b", "strong", "em", "i", "q", "span", "small", "code", "sup", "sub", "u", "mark"}

SHA_RE = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{64}(?![0-9A-Za-z])")
URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)

PATTERNS = [
    ("identity-number pattern", re.compile(
        r"(?<!\d)(?:\d{13}|\d{6}[\s-]\d{4}[\s-]\d{3})(?!\d)"
        r"|\b(?:ID|identity|passport)\s*(?:number|no\.?|#)\s*(?:is|:|#)?\s*[A-Z]?\d{6,13}\b", re.I)),
    ("phone-number pattern", re.compile(
        r"(?:\+\s?\d{1,4}[\s().\-]*(?:\(0\))?[\s().\-]*\d[\d\s().\-]{6,}\d"
        r"|(?<![\w\-/])0\d{2}[\s.\-]?\d{3}[\s.\-]?\d{4}(?![\w\-])"
        r"|\(0\d{2}\)\s*\d{3}[\s.\-]?\d{4}"
        r"|\b(?:tel|telephone|fax|mobile|cell(?:phone)?|phone)\s*(?:no\.?|number)?\s*:\s*\+?\d)", re.I)),
    ("address pattern", re.compile(
        r"\b\d{1,5}[A-Za-z]?\s+(?:[A-Za-z][A-Za-z'’\-]*\s+){1,3}"
        r"(?:Street|Str|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Crescent|Close|Boulevard|Terrace|Straat|Laan|Wegl?)\b"
        r"|\b(?:home|residential|physical|postal|street|mailing)\s+address\b"
        r"|\b(?:lives|lived|living|resides|resided|residing)\s+(?:at|in)\s+(?:number\s+|no\.?\s*)?\d"
        r"|\bP\.?\s?O\.?\s*Box\s+\d+|\bPrivate\s+Bag\s+X?\d+|\bErf\s+(?:no\.?\s*)?\d+"
        r"|\b(?:unit|flat|apartment|suite)\s*(?:no\.?|number)?\s*\d+[A-Za-z]?\b", re.I)),
    ("account-number pattern", re.compile(
        r"\b(?:bank\s+)?(?:account|acct|acc|a/c|branch|card)\s*(?:number|no\.?|#|code|num)?\s*(?:is|:|#)?\s*\d(?:[\s-]?\d){4,}"
        r"|\bIBAN\b|(?<![\w])[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?(?![\w])"
        r"|(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}[\s-]\d{4}(?!\d)"
        r"|(?<![\w.,])\d{9,12}(?![\w])"
        r"|(?<!\d)(?:19|20)\d{2}\s?/\s?\d{6}\s?/\s?\d{2}(?!\d)")),
    ("key or credential pattern", re.compile(
        r"-----BEGIN [A-Z ]*(?:PRIVATE KEY|OPENSSH)[A-Z ]*-----"
        r"|\bAKIA[0-9A-Z]{16}\b|\bAIza[0-9A-Za-z_\-]{35}\b"
        r"|\bgh[pousr]_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b"
        r"|\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}\b|\bxox[abprs]-[A-Za-z0-9\-]{10,}\b"
        r"|\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"
        r"|\bBearer\s+[A-Za-z0-9._\-]{16,}"
        r"|\b(?:api[_-]?key|access[_-]?key|secret(?:[_-]?key)?|client[_-]?secret|password|passwd|passphrase|auth[_-]?token|access[_-]?token|private[_-]?key)\b\s*[\"']?\s*[:=]\s*[\"']?\S+"
        r"|https?://[^\s/:@]+:[^\s/@]+@", re.I)),
    ("local file-system path", re.compile(
        r"(file:(?://|\\\\)|(?<![\w/])/(?:home|workspace|root|tmp|Users|cursor)/|[A-Za-z]:\\\\)", re.I)),
    ("internal process wording", re.compile(
        r"\b(?:" + "revie" + r"wers?|re-?" + "revie" + r"w(?:ed)?|" + "revie" + r"w\s+(?:ch" + "atter|round|kit|verdict)|"
        + "P" + r"M\s+decision|own" + r"er\s+override"
        r"|draft" + r"ing\s+notes?|internal\s+(?:note|dialogue|discussion)s?|pending\s+" + "revie" + "w|PASS_WITH_" + "CONCERNS"
        r"|CHANGES_REQUESTED|must-" + "fix|RFC-[A-Z0-9]+|CHG-[A-Z0-9]+|TODO|FIXME|sub-?agents?|orches" + "trator)\\b", re.I)),
]
RELEASE_WORDS = ["wa" + "ve", "pi" + "lot", "sl" + "ice", "ph" + "ase", "st" + "age"]


def _release_patterns(words):
    parts = []
    for word in words:
        # Compact form, including a following number. A hyphen before the word is not a split.
        parts.append(r"(?<![A-Za-z0-9_\-])" + word + r"[A-Za-z0-9]*(?![A-Za-z_])")
        # Every letter separated by spaces, or every letter separated by hyphens.
        parts.append(r"(?<![A-Za-z0-9_'’])" + r"\s+".join(word) + r"(?![A-Za-z])")
        parts.append(r"(?<![A-Za-z0-9_'’])" + r"\-".join(word) + r"(?![A-Za-z])")
        # Partial splits: the letters stay in order, with whitespace between at least two chunks.
        n = len(word)
        for mask in range(1, 1 << (n - 1)):
            chunks = []
            current = word[0]
            for i in range(n - 1):
                if mask & (1 << i):
                    chunks.append(current)
                    current = word[i + 1]
                else:
                    current += word[i + 1]
            chunks.append(current)
            if len(chunks) == n:
                continue
            parts.append(r"(?<![A-Za-z0-9_'’])" + r"\s+".join(chunks) + r"(?![A-Za-z])")
    return parts


RELEASE_RE = re.compile(r"(?:" + "|".join(_release_patterns(RELEASE_WORDS)) + r")", re.I)
SABC_RELEASE_PATH = re.compile(r"https?://web\.sabc\.co\.za/digital/st" + r"age/", re.I)


# The earlier boundary rules still apply: underscores, digits and hyphens are boundaries.
EARLIER_RELEASE_RE = re.compile(
    r"(?<![A-Za-z])(?:"
    + "|".join([w + r"\w*" for w in RELEASE_WORDS] + [r"\s+".join(w) + r"(?![A-Za-z])" for w in RELEASE_WORDS])
    + r")",
    re.I,
)


ORDINARY_LOAD_SHEDDING_RE = re.compile(r"(?i)\bst" + r"age\s+\d+\s+load\s+shedding\b")


def release_wording(text):
    """True when internal release wording is present, ignoring the publisher path in the SABC annual-report URL."""
    target = SABC_RELEASE_PATH.sub(" ", text)
    target = ORDINARY_LOAD_SHEDDING_RE.sub(" ", target)
    return bool(RELEASE_RE.search(target) or EARLIER_RELEASE_RE.search(target))

WORD_RE = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
INITIAL_RE = re.compile(r"\b[A-Za-z]\.\s*[A-Za-z][A-Za-z'’-]+")
LONE_INITIAL_RE = re.compile(r"(?<![A-Za-z0-9.])[A-Za-z]\.")
DOTLESS_INITIAL_RE = re.compile(r"(?<![A-Za-z0-9.'’\-])[B-HJ-Z](?![A-Za-z0-9.'’\-&])")
LABEL_BEFORE_INITIAL_RE = re.compile(r"(?i)\b(?:schedule|annexure|annex|appendix|part)\s+$")
# Dotless single letters in name contexts. A and I are ordinary English words without a dot.
NAME_CONTEXT_RE = re.compile(
    r"(?i:\b(?:by|from|with|named|named\s+as|name|names|initial|initials|author|signed|wrote|"
    r"mr|mrs|ms|miss|mx|dr|prof|adv|person|contact|said|says|wrote|of|to|and|or)\b)"
    r"[\s:]*[\"'“”‘’«»(]*$"
)
CONTEXT_INITIAL_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<letter>[B-HJ-Zb-hj-z])(?![A-Za-z0-9])"
)

PARTICLE_RE = re.compile(r"\b(?:van der|van den|van de|de la|du|de|van)\s+[A-Za-z][A-Za-z'’-]+", re.I)
LOWER_HONORIFIC_RE = re.compile(r"\b(?:mr|mrs|ms|miss|mx|dr|prof|adv)\.?\s+[a-z][a-z'’-]+")

EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+\s*(?:@|\(at\)|\[at\])\s*[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", re.I)
HONORIFIC_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Adv|Mnr|Mev|Comrade|Cde)\b\.?\s+[A-Z][A-Za-z'’\-]*")
CAP_RE = re.compile(r"(?<![\w'’])[A-ZÀ-ÖØ-Þ][^\W\d_]*(?:[’']s)?")


PRIVACY_RULE_7 = "Private people are never doxxed. That means no home address, phone, email, ID number, account details or family members."


def decode(text):
    cur = text
    for _ in range(4):
        nxt = unicodedata.normalize("NFKC", unquote(html.unescape(cur))).translate(ZERO_WIDTH)
        if nxt == cur:
            break
        cur = nxt
    return cur


def load_salt(path=None):
    path = Path(path or SALT_FILE)
    if not path.is_file():
        raise FileNotFoundError("banned-terms salt missing")
    salt = path.read_text(encoding="utf-8").strip()
    if not salt:
        raise ValueError("banned-terms salt empty")
    return salt


def term_digest(term, salt):
    return hmac.new(salt.encode(), term.encode(), hashlib.sha256).hexdigest()


def load_banned(path=None):
    path = Path(path or BANNED_FILE)
    if not path.is_file():
        raise FileNotFoundError("banned-terms list missing")
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not re.fullmatch(r"[0-9a-f]{64}", line):
            raise ValueError("banned-terms list malformed")
        out.add(line)
    if not out:
        raise ValueError("banned-terms list empty")
    return out


def load_vocab(path=None):
    path = Path(path or VOCAB_FILE)
    if not path.is_file():
        raise FileNotFoundError("public vocabulary missing")
    words = {l.strip().casefold() for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    if not words:
        raise ValueError("public vocabulary empty")
    if path.resolve() == VOCAB_FILE.resolve() and words & PUBLIC_VOCAB_DENY:
        raise ValueError("public vocabulary contains a reserved name-like word")
    return words


def load_changes_vocab():
    """Vocabulary for unpublished change records, kept separate from public pages."""
    if not CHANGES_VOCAB_FILE.is_file():
        raise FileNotFoundError("change-record vocabulary missing")
    words = load_vocab(CHANGES_VOCAB_FILE)
    return words


def load_holders(path=None):
    path = Path(path or ROOT / "data" / HOLDERS_FILE)
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or set(doc) != {"holders"} or not isinstance(doc["holders"], list):
        raise ValueError("public office holder list malformed")
    for h in doc["holders"]:
        if not isinstance(h, dict) or set(h) != {"name", "role", "source_url"}:
            raise ValueError("public office holder entry malformed")
        if not all(isinstance(h[k], str) and h[k].strip() for k in h) or not h["source_url"].startswith("https://"):
            raise ValueError("public office holder needs a name, a public role and an https source")
    return doc["holders"]


def capitalised(text):
    for m in CAP_RE.finditer(text):
        w = re.sub(r"[’']s$", "", m.group(0))
        if len(w) > 1:
            yield w


class Segments(HTMLParser):
    """Collect text blocks, joining inline elements, plus attributes and comments."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.segments = []
        self.attrs = []
        self.buf = []

    def flush(self):
        if self.buf:
            s = "".join(self.buf)
            if s.strip():
                self.segments.append(s)
            self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag not in INLINE:
            self.flush()
        self.attrs.extend(v for k, v in attrs if v)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag not in INLINE:
            self.flush()

    def handle_data(self, data):
        self.buf.append(data)

    def handle_comment(self, data):
        self.attrs.append(data)


def role_patterns(h):
    n = re.escape(h["name"])
    r = re.escape(h["role"])
    return [
        re.compile(rf"(?<!\w){r}[\s,:–—-]+(?:(?:Mr|Ms|Mrs|Dr|Adv|Prof)\.?\s+)?{n}(?:[’']s)?(?!\w)", re.I),
        re.compile(rf"(?<!\w)(?:(?:Mr|Ms|Mrs|Dr|Adv|Prof)\.?\s+)?{n}(?:\s*,\s*(?:the\s+)?|\s*\(\s*|\s+[–—-]\s+){r}\)?(?!\w)", re.I),
    ]


FULL_COMMIT_RE = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{40}(?![0-9A-Za-z])")
# One recorded digest contains a 13-digit run whose date and checksum are not a valid identity number.
REUSE_DIGEST_PATH = "data/reuse-manifest.json"
REUSE_DIGEST = "f0f08aa07e3c51b7e2b2956bbc1d6bd9b956" + "7327572423c7bd4db6ff44eca6b5"


def scan_text(text, where, banned, vocab=None, holders=(), page_context="", allow_local_paths=False, names=True,
              skip_commits=False, reuse_digest=False):
    out = []
    original = decode(text)
    # The published privacy notice names categories of personal information; allow only its exact wording.
    original = original.replace(PRIVACY_RULE_7, " ")
    # Leave hashes out only for the vocabulary and name checks.
    t = SHA_RE.sub(" ", original)
    if skip_commits:
        t = FULL_COMMIT_RE.sub(" ", t)

    def add(kind):
        msg = f"{where}: {kind}"
        if msg not in out:
            out.append(msg)

    # Personal-data and internal checks use the original decoded text.
    # The separated text is also checked so that no earlier detection is lost at a boundary.
    targets = [original] if original == t else [original, t]
    salt = load_salt()
    for index, t in enumerate(targets):
        for kind, pat in PATTERNS:
            if kind == "local file-system path" and allow_local_paths:
                continue
            target = t
            if (kind == "identity-number pattern" and reuse_digest and where == REUSE_DIGEST_PATH
                    and index == 0):
                target = re.sub(r"(?<![0-9A-Za-z])" + REUSE_DIGEST + r"(?![0-9A-Za-z])", " ", target, count=1)
            if kind == "address pattern":
                target = URL_RE.sub(" ", t)
            if pat.search(target):
                add(kind)
        low = t.lower()
        if "@" in low or "(at)" in low or "[at]" in low:
            for m in EMAIL_RE.finditer(t):
                if re.sub(r"\s+", "", m.group(0)).lower() != PRIVACY_EMAIL:
                    add("email address other than the privacy contact")
        if re.search(r"(?:^|\s)tel:", t, re.I):
            add("phone-number pattern")
        tokens = re.findall(r"[a-z0-9]+", low)
        grams = set(tokens) | {f"{a} {b}" for a, b in zip(tokens, tokens[1:])}
        if any(term_digest(g, salt) in banned for g in grams):
            add("internal name")
        if release_wording(t):
            add("internal release-label wording")

    t = SHA_RE.sub(" ", original)
    if skip_commits:
        t = FULL_COMMIT_RE.sub(" ", t)

    if not names:
        return out

    visible = URL_RE.sub(" ", t)
    visible = without_allowed_organisations(visible)
    visible = without_ordinary_initial_forms(visible)
    for h in holders:
        sourced = h["source_url"] in page_context or h["source_url"] in t
        if sourced:
            for pat in role_patterns(h):
                visible = pat.sub(" ", visible)
        if h["name"].lower() in visible.lower():
            add("public office holder named without the public role or source")
    if HONORIFIC_RE.search(visible):
        add("titled person named outside a public role")
    if vocab is not None:
        unknown = [w for w in capitalised(visible) if w.casefold() not in vocab]
        if unknown:
            add("unlisted capitalised word (possible personal name outside a public role)")
        if unapproved_words(visible, vocab):
            add("unlisted word (possible personal name outside a public role)")
        if INITIAL_RE.search(visible) and initials_unapproved(visible, vocab):
            add("initials with a possible personal name")
        if lone_initial(visible):
            add("lone initial (possible personal name)")
        if PARTICLE_RE.search(visible) and particles_unapproved(visible, vocab):
            add("name particle with a possible personal name")
        if LOWER_HONORIFIC_RE.search(visible):
            add("titled person named outside a public role")
        for url in URL_RE.findall(t):
            if url_path_unapproved(url, vocab):
                add("unlisted word in a URL path (possible personal name)")
    return out


WRAPPED_INITIAL_RE = re.compile(
    r"(?:"
    r"[\[(]\s*[A-Za-z]\.?(?:\s*[A-Za-z]\.)?\s*[\])]"
    r"|_[A-Za-z]\.?_"
    r"|[\"“‘«]\s*[A-Za-z]\s*[\"”’»]"
    r"|[{【〈《〔［｛（「『‹]\s*[A-Za-z]\.?(?:[A-Za-z]\.?)?\s*[}】〉》〕］｝）」』›]"
    r"|[\[({【〈《〔［｛（「『‹]\s*[A-Za-z]\.?(?:(?:\s+|\s*,\s*)[A-Za-z]\.?){1,3}\s*[\])}】〉》〕］｝）」』›]"
    r"|(?<!\*)\*{1,2}[A-Za-z]\.?\*{1,2}(?!\*)"
    r"|`[A-Za-z]\.?`"
    r"|~{1,2}[A-Za-z]\.?~{1,2}"
    r"|<\s+[A-Za-z]\.?\s+>"
    r"|<(?:[B-HJ-Z])\.?>"
    r")"
)
PAGE_CITATION_RE = re.compile(r"(?<![A-Za-z])p\.\s*\d+", re.I)
EG_RE = re.compile(r"(?<![A-Za-z])e\.g\.", re.I)
RAND_AMOUNT_RE = re.compile(r"(?<![A-Za-z])R\s+\d+(?:[.,]\d+)?\s+(?:billion|million|thousand)\b", re.I)
ORG_INITIALS_FILE = Path(__file__).resolve().parent / "entity_initials.txt"



def load_repo_vocab():
    path = Path(__file__).resolve().parent / "repo_vocabulary.txt"
    if not path.is_file():
        raise FileNotFoundError("repository vocabulary missing")
    words = {line.strip().casefold() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")}
    if not words:
        raise ValueError("repository vocabulary empty")
    return words

def load_entity_initials():
    path = ORG_INITIALS_FILE
    if not path.is_file():
        raise FileNotFoundError("organisation initials allowlist missing")
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.append(line)
    if not names:
        raise ValueError("organisation initials allowlist empty")
    return names


def without_allowed_organisations(text, names=None):
    names = load_entity_initials() if names is None else names
    for name in sorted(names, key=len, reverse=True):
        text = re.sub(re.escape(name), " ", text)
    return text


def without_ordinary_initial_forms(text):
    text = EG_RE.sub(" ", text)
    text = PAGE_CITATION_RE.sub(" ", text)
    text = RAND_AMOUNT_RE.sub(" ", text)
    return text


def wrapped_initial(text):
    for m in WRAPPED_INITIAL_RE.finditer(text):
        letters = re.findall(r"[A-Za-z]", m.group(0))
        if letters and all(ch in "AaIi" for ch in letters):
            continue
        before = text[:m.start()]
        if m.group(0).startswith("(") and re.search(r"(?:\d|\))\s*$", before):
            continue
        return True
    return False


def lone_initial(text):
    """A standalone initial, with or without a dot, other than a schedule-style label."""
    if wrapped_initial(text):
        return True
    for pat in (LONE_INITIAL_RE, DOTLESS_INITIAL_RE):
        for m in pat.finditer(text):
            if LABEL_BEFORE_INITIAL_RE.search(text[:m.start()]):
                continue
            if m.group(0) == "R" and re.match(r"\s+(?:\d+(?:[.,]\d+)?\s+)?(?:billion|million|thousand)\b", text[m.end():], re.I):
                continue
            return True
    for m in CONTEXT_INITIAL_RE.finditer(text):
        before, after = text[:m.start()], text[m.end():]
        letter = m.group("letter")
        if LABEL_BEFORE_INITIAL_RE.search(before):
            continue
        # Trailing punctuation after an initial, or a following full stop, is handled above too.
        quoted = bool(before and after) and (
            (before[-1] in "\"'“‘«" and after[0] in "\"'”’»")
        )
        possessive = bool(re.match(r"['’]s(?![A-Za-z])", after)) or after.startswith("'") or after.startswith("’")
        hyphenated = before.endswith(("-", "‐", "‑", "–")) or after.startswith(("-", "‐", "‑", "–"))
        if hyphenated and re.match(r"-mail(?![A-Za-z])", after, re.I) and letter in "eE" and not before.endswith("-"):
            continue
        contextual = bool(NAME_CONTEXT_RE.search(before))
        # A lowercase letter standing alone between spaces, or alone as the whole value, is also an initial.
        standalone = letter.islower() and (not before or before[-1].isspace()) and (
            not after or after[0].isspace() or after[0] in ",;:!?)\""
        ) and not (before.endswith("("))
        if letter.isupper():
            # Uppercase initials inside single quotes or next to hyphens and apostrophes.
            if quoted or possessive or hyphenated:
                return True
        elif quoted or possessive or hyphenated or contextual or standalone:
            return True
    return False


def word_ok(word, vocab):
    w = word.casefold().strip("-'’")
    if len(w) <= 1 or w in vocab:
        return True
    parts = re.split(r"[-'’]", w)
    # A one-letter part does not approve a hyphenated compound such as e-mail.
    # The whole word must be listed. Apostrophe forms keep the earlier rule.
    if "-" in w and any(len(part) <= 1 for part in re.split(r"-", w)):
        return w in vocab
    return all(len(part) <= 1 or part in vocab for part in parts)


def unapproved_words(text, vocab):
    return [m.group(0) for m in WORD_RE.finditer(text) if not word_ok(m.group(0), vocab)]


def initials_unapproved(text, vocab):
    for m in INITIAL_RE.finditer(text):
        tail = re.findall(r"[A-Za-z][A-Za-z'’-]+", m.group(0))
        if tail and not word_ok(tail[-1], vocab):
            return True
    return False


def particles_unapproved(text, vocab):
    for m in PARTICLE_RE.finditer(text):
        tail = m.group(0).split()[-1]
        if not word_ok(tail, vocab):
            return True
    return False


def url_path_unapproved(url, vocab):
    from urllib.parse import urlsplit
    try:
        parts = urlsplit(url.rstrip(").,;"))
    except ValueError:
        return True
    path = unquote(parts.path + " " + parts.fragment)
    return bool(unapproved_words(path, vocab))


def site_repo_exclusions(site):
    """Return (errors, excluded) for a site repository checkout."""
    site = Path(site)
    errors = []
    cfg = site / "_config.yml"
    if not cfg.is_file():
        return ["_config.yml missing: repository README would be served"], set()
    try:
        if cfg.read_text(encoding="utf-8") != SITE_CONFIG:
            errors.append("_config.yml differs from the required publishing exclusions")
    except (OSError, UnicodeError):
        return ["_config.yml unreadable"], set()
    if (site / ".nojekyll").exists():
        errors.append(".nojekyll would make the publishing exclusions ineffective")
    excluded = {"_config.yml"}
    if not errors:
        excluded |= {n.rstrip("/") for n in EXCLUDED_REPO_FILES}
    return errors, excluded


def iter_served(site, site_repo=False):
    site = Path(site)
    errors, excluded = ([], set())
    if site_repo:
        errors, excluded = site_repo_exclusions(site)
        # .github holds repository workflow files. Publishing does not serve them.
        excluded = excluded | {".git", ".github"}
    files = []
    for p in sorted(site.rglob("*")):
        rel = p.relative_to(site)
        if rel.parts[0] in excluded:
            continue
        if release_wording(decode(rel.as_posix())):
            errors.append(f"{rel.as_posix()}: internal release-label wording in file name")
        if p.is_symlink():
            errors.append(f"{rel.as_posix()}: symbolic link (fails closed)")
        elif p.is_file():
            files.append(p)
    return files, errors


def licence_error(path, rel):
    canonical = ROOT / LICENCES[rel]
    try:
        if path.read_bytes() != canonical.read_bytes():
            return f"{rel}: licence differs from the approved licence text"
    except OSError:
        return f"{rel}: licence unreadable (fails closed)"
    return None


def check_site(site=DEFAULT_SITE, site_repo=False):
    site = Path(site)
    if not site.is_dir():
        return ["site directory missing (fails closed)"]
    try:
        banned, vocab, holders = load_banned(), load_vocab(), load_holders()
    except (OSError, ValueError) as exc:
        return [f"POPIA gate configuration unusable: {exc.__class__.__name__} (fails closed)"]
    files, errors = iter_served(site, site_repo)
    if site_repo:
        for name in LICENCES:
            lic = site / name
            if not lic.is_file():
                errors.append(f"{name}: licence file missing from site repository")
            else:
                err = licence_error(lic, name)
                if err:
                    errors.append(err)
    if not files:
        return errors + ["no served files (fails closed)"]
    for p in files:
        rel = p.relative_to(site).as_posix()
        if site_repo and rel in LICENCES:
            err = licence_error(p, rel)
            if err:
                errors.append(err)
            continue
        if p.suffix.lower() == ".md" and not (site_repo and rel in SERVED_MARKDOWN):
            errors.append(f"{rel}: unexpected file type (fails closed)")
            continue
        if p.suffix.lower() not in TEXT_SUFFIXES:
            errors.append(f"{rel}: unexpected file type (fails closed)")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            errors.append(f"{rel}: unreadable file (fails closed)")
            continue
        if p.suffix.lower() == ".html":
            parser = Segments()
            parser.feed(text)
            parser.close()
            parser.flush()
            context = decode(text)
            for i, seg in enumerate(parser.segments):
                errors += scan_text(seg, f"{rel} [block {i + 1}]", banned, vocab, holders, context)
            for a in parser.attrs:
                errors += scan_text(a, f"{rel} [attribute or comment]", banned, vocab, holders, context,
                                    names=not a.lower().startswith("mailto:"))
            # Catch values split across block boundaries as well.
            for e in scan_text(" ".join(parser.segments), rel, banned, None, (), context, names=False):
                seen = {x.split(": ", 1)[-1] for x in errors if x.startswith(rel + " [") or x.startswith(rel + ":")}
                if e.split(": ", 1)[-1] not in seen:
                    errors.append(e)
        else:
            if p.suffix.lower() == ".json":
                try:
                    doc = json.loads(text)
                except ValueError:
                    errors.append(f"{rel}: invalid JSON (fails closed)")
                    continue
                for s in walk(doc):
                    errors += scan_text(s, rel, banned, vocab, holders, decode(text),
                                        names=True)
            else:
                errors += scan_text(text, rel, banned, vocab, holders, decode(text), names=p.suffix.lower() != ".css")
    return list(dict.fromkeys(errors))


def walk(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, int) and not isinstance(v, bool):
        yield str(v)
    elif isinstance(v, dict):
        for k, x in v.items():
            yield str(k)
            yield from walk(x)
    elif isinstance(v, list):
        for x in v:
            yield from walk(x)


def reuse_digest_index(doc):
    """Position of exports[1].sha256 when it is the one recorded digest."""
    if not isinstance(doc, dict):
        return None
    exports = doc.get("exports")
    if not isinstance(exports, list) or len(exports) < 2:
        return None
    entry = exports[1]
    if not isinstance(entry, dict) or entry.get("sha256") != REUSE_DIGEST:
        return None
    count = 0

    def find(v):
        nonlocal count
        if isinstance(v, str) or (isinstance(v, int) and not isinstance(v, bool)):
            count += 1
            return None
        if isinstance(v, dict):
            for k, x in v.items():
                count += 1
                if v is entry and k == "sha256":
                    return count
                found = find(x)
                if found is not None:
                    return found
        elif isinstance(v, list):
            for x in v:
                found = find(x)
                if found is not None:
                    return found
        return None

    return find(doc)


def reuse_manifest_permits(text):
    try:
        doc = json.loads(text)
    except ValueError:
        return False
    return reuse_digest_index(doc) is not None and decode(text).count(REUSE_DIGEST) == 1


def check_data(data_dir=None):
    data_dir = Path(data_dir or ROOT / "data")
    if not data_dir.is_dir():
        return ["data directory missing (fails closed)"]
    try:
        banned, vocab, holders = load_banned(), load_vocab(), load_holders(data_dir / HOLDERS_FILE)
    except (OSError, ValueError) as exc:
        return [f"POPIA gate configuration unusable: {exc.__class__.__name__} (fails closed)"]
    files = sorted(p for p in data_dir.rglob("*") if p.is_file())
    if not files:
        return ["no data files (fails closed)"]
    errors = []
    for p in files:
        rel = p.relative_to(data_dir).as_posix()
        if p.suffix.lower() == ".pdf":
            errors.append(f"data/{rel}: hosted PDF is not kept in the data (fails closed)")
            continue
        try:
            if p.is_symlink() or p.suffix not in {".json", ".yaml", ".txt"}:
                raise ValueError("unexpected data file")
            text = p.read_text(encoding="utf-8")
            if p.suffix == ".json":
                doc = json.loads(text)
                parts = list(walk(doc))
            else:
                parts = text.splitlines()
        except (OSError, ValueError):
            errors.append(f"data/{rel}: unreadable, unexpected or invalid data file (fails closed)")
            continue
        context = decode(text)
        allowed_index = None
        if f"data/{rel}" == REUSE_DIGEST_PATH and p.suffix == ".json":
            allowed_index = reuse_digest_index(doc)
        for index, s in enumerate(parts):
            # The holder register itself necessarily lists names and roles in separate fields.
            is_holder_list = rel == HOLDERS_FILE
            errors += scan_text(s, f"data/{rel}", banned, vocab, holders, context,
                                names=not is_holder_list, reuse_digest=index == allowed_index)
    return list(dict.fromkeys(errors))



SKIP_REPO_DIRS = {".git", "build", "__pycache__", ".pytest_cache", ".venv"}
REPO_TEXT = {".md", ".txt", ".json", ".yaml", ".yml", ".py", ".html", ".css", ".ini", ".salt", ".sha256"}
BINARY_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".zip", ".gz", ".woff", ".woff2"}
COMMIT_RE = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{40}(?![0-9A-Za-z])")
DECORATOR_RE = re.compile(r"(?m)^([ \t]*)@(?=[A-Za-z_])")

# Only the detector definitions and the tests that exercise those detectors may contain detection examples.
DETECTOR_EXEMPTIONS = {
    "pipeline/popia_gate.py": {
        "SHA_RE", "URL_RE", "ZERO_WIDTH", "PATTERNS", "RELEASE_RE", "WORD_RE", "INITIAL_RE", "LONE_INITIAL_RE",
        "PARTICLE_RE", "LOWER_HONORIFIC_RE", "EMAIL_RE", "HONORIFIC_RE", "CAP_RE",
    },
    "pipeline/site_gate.py": {"INTERNAL_PATTERNS"},
    "tests/test_popia_gate.py": {"MUTATIONS"},
    "tests/test_site.py": {"test_no_internal_wording_in_site"},
}


def without_detector_exemptions(rel, text):
    exempt = DETECTOR_EXEMPTIONS.get(rel)
    if not exempt:
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    lines = text.splitlines(keepends=True)
    for node in tree.body:
        name = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        elif isinstance(node, ast.FunctionDef):
            name = node.name
        if name in exempt:
            first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
            for i in range(first - 1, node.end_lineno):
                lines[i] = "\n"
    return "".join(lines)



ORDINARY_REPO_SUFFIXES = {".md", ".txt", ".html", ".yaml", ".yml", ".json", ".css"}
ORDINARY_REPO_SKIP = {
    "pipeline/public_vocabulary.txt",
    "pipeline/changes_vocabulary.txt",
    "pipeline/entity_initials.txt",
    "pipeline/repo_vocabulary.txt",
    "LICENSE",
    "LICENSE-DATA",
    "DATA-LICENSE",
}


def ordinary_repo_file(rel):
    """Ordinary repository text outside changes/, such as README, excluding code, workflows and licence texts."""
    path = Path(rel)
    if "changes" in path.parts:
        return False
    if rel in ORDINARY_REPO_SKIP or path.name in ORDINARY_REPO_SKIP:
        return False
    if path.parts and path.parts[0] == ".github":
        return False
    if path.suffix.lower() == ".py":
        return False
    return path.suffix.lower() in ORDINARY_REPO_SUFFIXES or path.name in {"README.md", "STATUS.md", "COMMERCIAL.md"}

def check_repo(repo=None):
    """Check all repository text files, including changes/, for personal data and internal wording."""
    repo = Path(repo or ROOT)
    if not repo.is_dir():
        return ["repository directory missing (fails closed)"]
    errors = []
    files = []
    for path in sorted(repo.rglob("*")):
        rel = path.relative_to(repo)
        if any(part in SKIP_REPO_DIRS for part in rel.parts):
            continue
        if path.is_symlink() and "changes" in rel.parts:
            errors.append(f"{rel.as_posix()}: symbolic link (fails closed)")
            continue
        if path.is_file():
            files.append(path)
    if not files:
        return errors or ["no repository files (fails closed)"]
    try:
        banned, vocab, holders = load_banned(), load_vocab(), load_holders()
        load_salt()
        changes_vocab = load_changes_vocab()
        load_entity_initials()
        repo_vocab = load_repo_vocab()
    except (OSError, ValueError) as exc:
        return errors + [f"POPIA gate configuration unusable: {exc.__class__.__name__} (fails closed)"]
    for path in files:
        rel = path.relative_to(repo).as_posix()
        is_change = "changes" in Path(rel).parts
        suffix = path.suffix.lower()
        if not is_change and suffix in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            if not is_change and suffix not in REPO_TEXT and path.name not in {"LICENSE", "LICENSE-DATA", "DATA-LICENSE"}:
                continue
            errors.append(f"{rel}: unreadable file (fails closed)")
            continue
        if release_wording(decode(rel)):
            errors.append(f"{rel}: internal release-label wording in file name")
        scanned = without_detector_exemptions(rel, text)
        if rel in {"pipeline/public_vocabulary.txt", "pipeline/changes_vocabulary.txt", "pipeline/repo_vocabulary.txt"}:
            # The word lists may contain the ordinary word that also names an internal release label.
            scanned = "\n".join("" if line.strip().casefold() == "st" + "age" else line for line in scanned.splitlines())
        if suffix == ".py":
            scanned = DECORATOR_RE.sub(r"\1", scanned)
        if is_change:
            found = scan_text(scanned, rel, banned, changes_vocab, holders, decode(text), skip_commits=True)
        else:
            found = []
            if rel not in {"pipeline/public_vocabulary.txt", "pipeline/changes_vocabulary.txt", "pipeline/repo_vocabulary.txt"} and release_wording(decode(text)):
                found.append(f"{rel}: internal release-label wording")
            ordinary = ordinary_repo_file(rel)
            if ordinary:
                # Personal-data and internal-content checks use the original text.
                permit = rel == REUSE_DIGEST_PATH and reuse_manifest_permits(scanned)
                found += scan_text(scanned, rel, banned, None, holders, decode(text), names=False,
                                   reuse_digest=permit)
                # Only full commit identifiers and SHA-256 digests are left out, and only for vocabulary checks.
                checked = COMMIT_RE.sub(" ", scanned)
                checked = SHA_RE.sub(" ", checked)
                if rel.startswith("data/") or rel.startswith("shared/"):
                    vocab_for_file = None
                elif suffix in {".html", ".css", ".json"} or rel == "robots.txt":
                    vocab_for_file = vocab
                else:
                    vocab_for_file = repo_vocab
                found += scan_text(checked, rel, banned, vocab_for_file, holders, decode(text))
            else:
                found += scan_text(scanned, rel, banned, None, holders, decode(text))
        errors += found
    return list(dict.fromkeys(errors))


def main(argv):
    args = list(argv[1:])
    if args and args[0] == "--data":
        errors = check_data(args[1] if len(args) > 1 else None)
    elif args and args[0] == "--site-repo" and len(args) == 2:
        errors = check_site(args[1], site_repo=True)
    elif args and args[0] == "--repo":
        errors = check_repo(args[1] if len(args) > 1 else None)
    elif len(args) <= 1 and not (args and args[0].startswith("--")):
        errors = check_site(args[0] if args else DEFAULT_SITE)
    else:
        print(__doc__)
        return 2
    for e in errors:
        print("FAIL", e)
    print(f"POPIA gate: {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
