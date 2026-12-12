"""Canonical skill names and conservative implications for resume matching."""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher


ALIASES = {
    "javascript": {"js", "ecmascript"},
    "typescript": {"ts"},
    "kubernetes": {"k8s"},
    "machine learning": {"ml", "machine-learning"},
    "deep learning": {"dl"},
    "natural language processing": {"nlp"},
    "large language models": {"llm", "large language model", "generative ai"},
    "amazon web services": {"aws"},
    "google cloud platform": {"gcp"},
    "microsoft azure": {"azure"},
    "postgresql": {"postgres"},
    "scikit-learn": {"sklearn", "scikit learn"},
    "pytorch": {"torch"},
    "tensorflow": {"tf"},
    "continuous integration": {"ci"},
    "continuous delivery": {"cd"},
    "c++": {"cpp"},
    "c#": {"c sharp"},
    "natural language processing": {"nlp"},
}

IMPLICATIONS = {
    "pytorch": {"deep learning"},
    "tensorflow": {"deep learning"},
    "keras": {"deep learning"},
    "hugging face transformers": {"natural language processing"},
    "transformers": {"natural language processing"},
    "langchain": {"large language models"},
    "llamaindex": {"large language models"},
    "scikit-learn": {"machine learning"},
}


def _key(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold().strip()
    value = value.replace("&", " and ")
    value = re.sub(r"[_/]+", " ", value)
    value = re.sub(r"[^a-z0-9+#. -]", "", value)
    return re.sub(r"\s+", " ", value).strip(" .")


_CANONICAL = {_key(k): k for k in ALIASES}
_ALIAS_LOOKUP = {_key(alias): canonical for canonical, aliases in ALIASES.items()
                 for alias in aliases}


def normalize_skill(value: str) -> str:
    key = _key(value)
    return _ALIAS_LOOKUP.get(key, _CANONICAL.get(key, key))


def fuzzy_skill(value: str, candidates: list[str], threshold: float = 0.90):
    """Return canonical candidate and similarity only for high-confidence typos."""
    normalized = normalize_skill(value)
    best_name, best_ratio = None, 0.0
    try:
        from rapidfuzz.fuzz import ratio as fuzzy_ratio
        score = lambda left, right: fuzzy_ratio(left, right) / 100
    except ImportError:
        score = lambda left, right: SequenceMatcher(None, left, right).ratio()
    for candidate in candidates:
        canonical = normalize_skill(candidate)
        ratio = score(normalized, canonical)
        if ratio > best_ratio:
            best_name, best_ratio = canonical, ratio
    return (best_name, best_ratio) if best_ratio >= threshold else (None, best_ratio)


def implied_skills(skill: str) -> set[str]:
    return {normalize_skill(item) for item in IMPLICATIONS.get(normalize_skill(skill), set())}
