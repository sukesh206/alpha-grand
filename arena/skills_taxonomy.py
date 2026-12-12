"""Skill taxonomy: canonical skill -> aliases. Used by every agent so that
"ML", "Machine Learning" and "k8s"/"Kubernetes" are treated consistently."""
import re

TAXONOMY = {
    "python": ["python", "python3"],
    "java": ["java"],
    "javascript": ["javascript", "js"],
    "react": ["react", "reactjs"],
    "nodejs": ["node.js", "nodejs"],
    "sql": ["sql", "postgresql", "postgres", "mysql"],
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning"],
    "pytorch": ["pytorch"],
    "tensorflow": ["tensorflow"],
    "scikit-learn": ["scikit-learn", "sklearn"],
    "nlp": ["nlp", "natural language processing"],
    "llm": ["llm", "llms", "large language models"],
    "langchain": ["langchain"],
    "docker": ["docker"],
    "kubernetes": ["kubernetes", "k8s"],
    "aws": ["aws", "amazon web services"],
    "terraform": ["terraform"],
    "git": ["git", "github"],
    "django": ["django"],
    "spring": ["spring boot", "spring"],
    "ci/cd": ["ci/cd", "jenkins"],
    "excel": ["excel", "ms excel"],
    "tableau": ["tableau"],
    "seo": ["seo", "search engine optimization"],
    "content marketing": ["content marketing"],
    "google analytics": ["google analytics"],
    "food safety": ["food safety", "haccp"],
    "menu planning": ["menu planning"],
    "team management": ["team management"],
}

_PATTERNS = {}
for _canon, _aliases in TAXONOMY.items():
    _alts = sorted(_aliases, key=len, reverse=True)
    _PATTERNS[_canon] = re.compile(
        r"(?<![\w.])(?:" + "|".join(re.escape(a) for a in _alts) + r")(?![\w+#])",
        re.IGNORECASE,
    )


def find_skills(text):
    """Return the sorted list of canonical skills mentioned in text."""
    return sorted(c for c, p in _PATTERNS.items() if p.search(text or ""))


def normalize_skill(skill):
    """Map any alias (or unknown string) to its canonical lowercase name."""
    s = (skill or "").strip().lower()
    for canon, aliases in TAXONOMY.items():
        if s == canon or s in aliases:
            return canon
    return s
