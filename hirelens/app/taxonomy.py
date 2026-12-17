"""Skill taxonomy shared by the resume parser, data-cleaning pipeline and matching engine.

Canonical name -> (category, aliases).  Aliases are matched case-insensitively on word boundaries.
"""
import re

SKILLS = {
    # Programming & web
    "Python": ("Programming", ["python3", "python 3"]),
    "Java": ("Programming", ["core java", "java se"]),
    "JavaScript": ("Programming", ["js", "ecmascript", "es6"]),
    "C++": ("Programming", ["cpp"]),
    "HTML/CSS": ("Web", ["html", "css", "html5", "css3", "html & css"]),
    "Flask": ("Web", []),
    "Django": ("Web", []),
    "React": ("Web", ["reactjs", "react.js"]),
    "Node.js": ("Web", ["nodejs", "node js"]),
    "REST APIs": ("Web", ["rest api", "restful", "rest apis", "restful apis"]),
    # Data & analytics
    "SQL": ("Data", ["structured query language", "t-sql", "pl/sql", "postgresql", "postgres"]),
    "MySQL": ("Data", []),
    "MongoDB": ("Data", ["mongo db", "mongo"]),
    "Excel": ("Data", ["ms excel", "microsoft excel", "advanced excel", "ms-excel"]),
    "Power BI": ("Data", ["powerbi", "power-bi", "microsoft power bi"]),
    "Tableau": ("Data", []),
    "Statistics": ("Data", ["statistical analysis", "statistical modelling", "statistical modeling", "stats"]),
    "Pandas": ("Data", []),
    "NumPy": ("Data", ["numpy"]),
    "Matplotlib": ("Data", []),
    "Data Visualization": ("Data", ["data visualisation", "data viz"]),
    "ETL": ("Data", ["etl pipelines", "data pipelines"]),
    # Machine learning
    "Machine Learning": ("ML", ["ml", "machine-learning", "predictive modelling", "predictive modeling"]),
    "Scikit-learn": ("ML", ["sklearn", "scikit learn"]),
    "Deep Learning": ("ML", ["neural networks"]),
    "NLP": ("ML", ["natural language processing"]),
    "TensorFlow": ("ML", ["tensor flow"]),
    # Engineering practice
    "Git": ("Engineering", ["github", "gitlab", "version control"]),
    "AWS": ("Engineering", ["amazon web services", "aws cloud"]),
    "Docker": ("Engineering", ["containers", "containerization"]),
    "Linux": ("Engineering", ["unix", "bash"]),
    "Testing": ("Engineering", ["unit testing", "pytest", "test automation", "manual testing", "selenium"]),
    "Agile": ("Engineering", ["scrum", "agile methodology", "kanban"]),
    # Soft skills
    "Communication": ("Soft", ["communication skills", "stakeholder management", "presentation skills"]),
    "Leadership": ("Soft", ["team leadership", "mentoring"]),
}

CATEGORY = {name: v[0] for name, v in SKILLS.items()}
_LOOKUP = {}
for _name, (_cat, _aliases) in SKILLS.items():
    _LOOKUP[_name.lower()] = _name
    for _a in _aliases:
        _LOOKUP[_a.lower()] = _name


def normalize_skill(raw):
    """Map a raw skill string to its canonical name; return None when unknown/blank."""
    key = re.sub(r"\s+", " ", (raw or "").strip().lower().strip(".,;:"))
    return _LOOKUP.get(key) if key else None


def _pattern(term):
    return re.compile(r"(?<![A-Za-z0-9+#.])" + re.escape(term) + r"(?![A-Za-z0-9+#])", re.I)


_PATTERNS = [(name, [_pattern(t) for t in [name.lower()] + [a.lower() for a in aliases]])
             for name, (_c, aliases) in SKILLS.items()]


def find_skills(text):
    """Scan free text and return the canonical skills it mentions."""
    return sorted({name for name, pats in _PATTERNS if any(p.search(text) for p in pats)})
