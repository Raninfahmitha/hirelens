"""Resume parsing: PyMuPDF (PDF) / python-docx (DOCX) for text, regular expressions for fields."""
import re
from datetime import date

from .taxonomy import find_skills

# ----------------------------------------------------------------------------- text extraction
def extract_text(path):
    ext = path.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        try:
            import pymupdf  # PyMuPDF >= 1.24.3
        except ImportError:  # older releases expose the module as "fitz"
            import fitz as pymupdf
        with pymupdf.open(path) as doc:
            return "\n".join(page.get_text() for page in doc).strip()
    if ext == "docx":
        import docx
        d = docx.Document(path)
        parts = [p.text for p in d.paragraphs]
        for table in d.tables:                       # many CV templates put content in tables
            for row in table.rows:
                parts.extend(cell.text for cell in row.cells)
        return "\n".join(parts).strip()
    raise ValueError("Only PDF and DOCX resumes are supported")


# ----------------------------------------------------------------------------- patterns
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![\w/])(\+?\d[\d\s().-]{7,17}\d)(?![\w/])")
YEAR_RANGE_ONLY = re.compile(r"^\s*(19|20)\d{2}\s*[-–]\s*(19|20)\d{2}\s*$")
NAME_BLOCKLIST = re.compile(
    r"resume|curriculum|vitae|\bcv\b|profile|summary|objective|contact|email|phone|address|"
    r"experience|education|skills|projects|linkedin|github|engineer|developer|analyst|scientist|manager",
    re.I)

# canonical degree -> patterns (abbreviations are case-sensitive so "BE"/"be" is never confused with a word)
DEGREES = [
    ("PhD", [r"\bPh\.?\s?D\b", r"(?i:doctor of philosophy)"]),
    ("M.Tech", [r"\bM\.?\s?Tech\b", r"(?i:master of technology)"]),
    ("MCA", [r"\bMCA\b", r"\bM\.C\.A\b", r"(?i:master of computer applications?)"]),
    ("MBA", [r"\bMBA\b", r"(?i:master of business administration)"]),
    ("M.Sc", [r"\bM\.?\s?Sc\b", r"(?i:master of science)"]),
    ("B.Tech", [r"\bB\.?\s?Tech\b", r"(?i:bachelor of technology)"]),
    ("B.E.", [r"\bB\.E\.?(?=\W)", r"\bBE\b", r"(?i:bachelor of engineering)"]),
    ("BCA", [r"\bBCA\b", r"\bB\.C\.A\b", r"(?i:bachelor of computer applications?)"]),
    ("B.Sc", [r"\bB\.?\s?Sc\b", r"(?i:bachelor of science)"]),
    ("Diploma", [r"(?i:\bdiploma\b)"]),
]
_DEGREE_RE = [(name, [re.compile(p) for p in pats]) for name, pats in DEGREES]

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DATE = r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+)?(?:19|20)\d{2}"
RANGE_RE = re.compile(rf"({DATE})\s*(?:-|–|—|to)\s*({DATE}|present|current|till date|now)", re.I)
EXPLICIT_EXP_RE = re.compile(
    r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:[a-z]+\s+){0,2}?experience", re.I)
HEADING_RE = re.compile(r"^\s*(work\s+experience|professional\s+experience|experience|employment(?:\s+history)?|"
                        r"work\s+history|internships?)\s*:?\s*$", re.I)
OTHER_HEADING_RE = re.compile(r"^\s*(education|academic.*|skills|technical skills|projects|certifications?|"
                              r"achievements|awards|summary|profile|languages|interests|references)\s*:?\s*$", re.I)


def _month_index(token):
    token = token.lower()
    year = int(re.search(r"(?:19|20)\d{2}", token).group())
    m = next((i for i, name in enumerate(MONTHS) if token.startswith(name)), 0)
    return year * 12 + m


def _experience_section(text):
    lines, out, inside = text.splitlines(), [], False
    for line in lines:
        if HEADING_RE.match(line):
            inside = True
            continue
        if inside and OTHER_HEADING_RE.match(line):
            inside = False
        if inside:
            out.append(line)
    return "\n".join(out)


def parse_name(text, email=None):
    m = re.search(r"^\s*name\s*[:\-]\s*([A-Za-z][A-Za-z .'-]{2,60})\s*$", text, re.I | re.M)
    if m:
        return _tidy(m.group(1))
    for line in [l.strip() for l in text.splitlines() if l.strip()][:8]:
        if EMAIL_RE.search(line) or re.search(r"\d", line) or NAME_BLOCKLIST.search(line):
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z][A-Za-z.'-]*", w) for w in words):
            return _tidy(line)
    if email:  # last resort: jane.doe@x.com -> Jane Doe
        local = re.split(r"[._-]", email.split("@")[0])
        local = [p for p in local if p.isalpha()]
        if local:
            return " ".join(p.capitalize() for p in local[:3])
    return None


def _tidy(name):
    name = re.sub(r"\s+", " ", name).strip()
    return name.title() if name.isupper() or name.islower() else name


def parse_phone(text):
    for m in PHONE_RE.finditer(text):
        raw = m.group(1).strip()
        digits = re.sub(r"\D", "", raw)
        if 8 <= len(digits) <= 15 and not YEAR_RANGE_ONLY.match(raw):
            return raw
    return None


def parse_education(text):
    """Return degrees found, highest first, each with the line it appeared on."""
    found = {}
    for line in text.splitlines():
        for name, pats in _DEGREE_RE:
            if any(p.search(line) for p in pats):
                found.setdefault(name, line.strip()[:160])
    order = [d for d, _ in DEGREES]
    return [{"degree": d, "detail": found[d]} for d in order if d in found]


def parse_experience_years(text):
    explicit = [float(x) for x in EXPLICIT_EXP_RE.findall(text)]
    spans, today = [], date.today()
    for start, end in RANGE_RE.findall(_experience_section(text)):
        s = _month_index(start)
        e = today.year * 12 + today.month - 1 if re.match(r"(?i)present|current|till|now", end) else _month_index(end)
        if e >= s:
            spans.append((s, e + 1))
    months, last_end = 0, -1
    for s, e in sorted(spans):                       # merge overlaps so concurrent roles are not double counted
        s = max(s, last_end)
        if e > s:
            months += e - s
            last_end = e
    from_dates = round(months / 12, 1)
    if explicit:
        return max(explicit)
    return from_dates


def quality_score(parsed):
    """Heuristic 0-100 completeness score used as the resume score for newly parsed resumes."""
    score = 0
    score += 15 if parsed["email"] else 0
    score += 10 if parsed["phone"] else 0
    score += 15 if parsed["name"] else 0
    score += 20 if parsed["education"] else 0
    score += 10 if parsed["experience_years"] else 0
    score += min(len(parsed["skills"]), 6) * 5
    return min(score, 100)


def parse_resume(text):
    email = (EMAIL_RE.findall(text) or [None])[0]
    parsed = {
        "name": parse_name(text, email),
        "email": email.lower() if email else None,
        "phone": parse_phone(text),
        "education": parse_education(text),
        "experience_years": parse_experience_years(text),
        "skills": find_skills(text),
    }
    parsed["quality_score"] = quality_score(parsed)
    parsed["highest_degree"] = parsed["education"][0]["degree"] if parsed["education"] else None
    return parsed
