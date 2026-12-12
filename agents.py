"""Deterministic, evidence-first agents for resume screening."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Callable, Optional

from pydantic import ValidationError

from schemas import (
    CandidateProfile, Education, Experience, EvidenceItem, JobRequirements, Link,
    MatchResult, Project, SkillMatch,
)
from skills_taxonomy import fuzzy_skill, implied_skills, normalize_skill

REFERENCE_MONTH = (2026, 12)
DATE_RANGE_RE = re.compile(
    r"(?P<start>(?:19|20)\d{2}[-/](?:0?[1-9]|1[0-2]))\s*(?:to|[-–—])\s*"
    r"(?P<end>(?:(?:19|20)\d{2}[-/](?:0?[1-9]|1[0-2]))|present|current)",
    re.I,
)


def _section_lines(text: str) -> dict[str, list[str]]:
    aliases = {
        "education": {"education", "academic background"},
        "experience": {"experience", "work experience", "employment"},
        "skills": {"skills", "technical skills", "core skills"},
        "certifications": {"certifications", "certificates"},
        "projects": {"projects", "selected projects"},
        "links": {"links", "profiles"},
    }
    sections = {name: [] for name in aliases}
    current = ""
    for line in text.splitlines():
        normalized = line.strip().rstrip(":").casefold()
        found = next((name for name, headings in aliases.items() if normalized in headings), None)
        if found:
            current = found
        elif line.strip() and not re.fullmatch(r"[-=*_ ]{3,}", line.strip()):
            if current:
                sections[current].append(line.strip())
    return sections


def _label(text: str, label: str) -> Optional[tuple[str, str]]:
    match = re.search(rf"(?im)^\s*{re.escape(label)}\s*:\s*(.+?)\s*$", text)
    return (match.group(1).strip(), match.group(0).strip()) if match else None


def _date_value(value: str) -> Optional[str]:
    if value.casefold() in {"present", "current"}:
        return "present"
    match = re.search(r"((?:19|20)\d{2})[-/](0?[1-9]|1[0-2])", value)
    return f"{match.group(1)}-{int(match.group(2)):02d}" if match else None


def _duration_months(start: Optional[str], end: Optional[str]) -> Optional[int]:
    if not start or not end:
        return None
    sy, sm = map(int, start.split("-"))
    if end == "present":
        ey, em = REFERENCE_MONTH
    else:
        ey, em = map(int, end.split("-"))
    return max(0, ey * 12 + em - (sy * 12 + sm))


def _find_skill_evidence(skill: str, text: str) -> Optional[str]:
    pattern = re.compile(rf"(?i)(?<![\w+#]){re.escape(skill)}(?![\w+#])")
    match = pattern.search(text)
    return match.group(0) if match else None


class ExtractionAgent:
    """Extract explicit fields from labeled resumes; absent data remains null."""

    def run(self, text: str, source: str, llm_call: Optional[Callable] = None) -> CandidateProfile:
        if llm_call:
            from llm_agents import extract_with_retry
            return extract_with_retry(text, source, llm_call, self._validate_grounding)
        profile = self._extract_rules(text, source)
        self._validate_grounding(profile, text)
        return profile

    def _extract_rules(self, text: str, source: str) -> CandidateProfile:
        sections = _section_lines(text)
        scalar: dict[str, Optional[str]] = {}
        evidence: dict[str, str] = {}
        for field in ("name", "email", "phone", "location"):
            item = _label(text, field)
            scalar[field] = item[0] if item else None
            if item:
                evidence[field] = item[1]
        if not scalar["email"]:
            email = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)
            if email:
                scalar["email"] = email.group(0)
                evidence["email"] = email.group(0)
        if not scalar["phone"]:
            phone = re.search(r"(?<!\w)(?:\+\d{1,3}[\s-]?)?(?:\d[\s().-]?){8,14}\d(?!\w)", text)
            if phone:
                scalar["phone"] = phone.group(0).strip()
                evidence["phone"] = phone.group(0).strip()

        education = []
        for line in sections["education"]:
            fields = {m.group(1).strip().casefold(): m.group(2).strip()
                      for m in re.finditer(r"([\w ]+)\s*:\s*([^|]+)", line)}
            if not fields:
                continue
            year_value = fields.get("year", "")
            year_match = re.search(r"(?:19|20)\d{2}", year_value)
            education.append(Education(
                degree=fields.get("degree"), field=fields.get("field"),
                institution=fields.get("institution"),
                year=int(year_match.group(0)) if year_match else None,
                evidence=line,
            ))

        experiences = []
        for index, line in enumerate(sections["experience"]):
            fields = {m.group(1).strip().casefold(): m.group(2).strip()
                      for m in re.finditer(r"([\w ]+)\s*:\s*([^|]+)", line)}
            title = fields.get("title")
            if not title:
                continue
            company = fields.get("company")
            dates = fields.get("dates", "")
            date_match = DATE_RANGE_RE.search(dates or line)
            start = _date_value(date_match.group("start")) if date_match else None
            end = _date_value(date_match.group("end")) if date_match else None
            responsibilities = []
            if index + 1 < len(sections["experience"]):
                next_line = sections["experience"][index + 1]
                if next_line.startswith(("-", "•", "*")):
                    responsibilities.append(next_line.lstrip("-•* ").strip())
            duration = _duration_months(start, end)
            responsibilities = [x.strip() for x in fields.get("responsibilities", "").split(";") if x.strip()]
            experiences.append(Experience(title=title, company=company, start=start, end=end,
                                          duration_months=duration,
                                          responsibilities=responsibilities, evidence=line))

        skills = []
        for line in sections["skills"]:
            for value in re.split(r"[,;|]", line):
                value = value.strip().lstrip("-•* ").strip()
                if value:
                    value = re.sub(r"\s*[\[(].*$", "", value).strip()
                    if value:
                        skills.append(EvidenceItem(value=normalize_skill(value), evidence=line))

        certifications = []
        for line in sections["certifications"]:
            value = line.lstrip("-•* ").strip()
            if value:
                certifications.append(EvidenceItem(value=value, evidence=value))

        projects = []
        for line in sections["projects"]:
            fields = {m.group(1).strip().casefold(): m.group(2).strip()
                      for m in re.finditer(r"([\w ]+)\s*:\s*([^|]+)", line)}
            title = fields.get("title")
            if title:
                project_skills = [normalize_skill(x.strip()) for x in fields.get("skills", "").split(",")
                                  if x.strip()]
                projects.append(Project(title=title, description=fields.get("description"),
                                        skills=project_skills, evidence=line))

        links = []
        for line in sections["links"]:
            url = re.search(r"https?://\S+", line)
            if url:
                links.append(Link(url=url.group(0).rstrip(".,)"), kind=line.split(":", 1)[0], evidence=line))

        duration_values = [job.duration_months for job in experiences if job.duration_months is not None]
        total_years = round(sum(duration_values) / 12, 2) if experiences and len(duration_values) == len(experiences) else None
        if total_years is not None:
            evidence["total_experience_years"] = "\n".join(job.evidence for job in experiences)

        return CandidateProfile(
            candidate_id=Path(source).stem, source_file=Path(source).name, **scalar,
            education=education, experience=experiences, total_experience_years=total_years,
            skills=skills, certifications=certifications, projects=projects, links=links,
            field_evidence=evidence, source_sha256=None,
        )

    @staticmethod
    def _validate_grounding(profile: CandidateProfile, source_text: str) -> None:
        normalized = source_text.casefold()
        for key, quote in profile.field_evidence.items():
            if quote.casefold() not in normalized:
                raise ValueError(f"Evidence for {key} is not a literal source span")
        for collection in ("education", "experience", "skills", "certifications", "projects", "links"):
            for item in getattr(profile, collection):
                if item.evidence.casefold() not in normalized:
                    raise ValueError(f"Evidence for {collection} is not a literal source span")


class RequirementAgent:
    DEFAULT_WEIGHTS = {
        "must_have": 0.40, "nice_to_have": 0.15, "experience": 0.25,
        "education": 0.10, "projects_certifications": 0.10,
    }

    def parse(self, jd_text: str) -> JobRequirements:
        labels = {}
        for line in jd_text.splitlines():
            match = re.match(r"\s*([A-Za-z _-]+)\s*:\s*(.*?)\s*$", line)
            if match:
                labels[re.sub(r"[\s-]+", "_", match.group(1).strip().casefold())] = match.group(2)
        title_match = re.search(r"(?im)^\s*(?:job title|title)\s*:\s*(.+)$", jd_text)
        if not title_match:
            title_match = re.search(r"(?im)^\s*#\s*(.+)$", jd_text)
        title = title_match.group(1).strip() if title_match else "Role"
        def skill_list(*keys):
            value = next((labels[key] for key in keys if labels.get(key)), "")
            return [normalize_skill(x.strip()) for x in re.split(r"[,;]", value) if x.strip()]
        years_value = labels.get("min_experience_years") or labels.get("minimum_experience_years") or "0"
        year_match = re.search(r"\d+(?:\.\d+)?", years_value)
        weight_values = dict(self.DEFAULT_WEIGHTS)
        weight_labels = {
            "weight_must_have": "must_have",
            "weight_nice_to_have": "nice_to_have",
            "weight_experience": "experience",
            "weight_education": "education",
            "weight_projects_certifications": "projects_certifications",
        }
        for label, key in weight_labels.items():
            if label in labels:
                weight_values[key] = float(labels[label])
        return JobRequirements(
            title=title,
            must_have_skills=skill_list("must_have_skills", "must_have", "required_skills"),
            nice_to_have_skills=skill_list("nice_to_have_skills", "nice_to_have", "preferred_skills"),
            min_experience_years=float(year_match.group(0)) if year_match else 0,
            education=labels.get("education"),
            domain=labels.get("domain", ""),
            weights=weight_values,
            missing_info_penalty=float(labels.get("missing_info_penalty", 0.03)),
            hard_gate_max_missing_must_haves=int(labels.get("hard_gate_max_missing_must_haves", 2)),
            hard_gate_score_cap=float(labels.get("hard_gate_score_cap", 39)),
        )

    def update_requirements(self, new_jd_or_diff, current: Optional[JobRequirements] = None) -> JobRequirements:
        if isinstance(new_jd_or_diff, str):
            return self.parse(new_jd_or_diff)
        if current is None:
            raise ValueError("A current requirements object is required when applying a diff")
        update = dict(new_jd_or_diff)
        payload = current.model_dump()
        for key, value in update.items():
            if key == "weights" and isinstance(value, dict):
                payload["weights"].update(value)
            else:
                payload[key] = value
        return JobRequirements.model_validate(payload)


class MissingInfoAgent:
    REQUIRED = ("email", "phone", "education", "experience", "skills")

    def run(self, profile: CandidateProfile) -> tuple[list[str], list[str]]:
        missing = []
        if not profile.email:
            missing.append("email")
        if not profile.phone:
            missing.append("phone")
        if not profile.education:
            missing.append("education")
        if not profile.experience:
            missing.append("experience")
        elif any(job.start is None or job.end is None for job in profile.experience):
            missing.append("experience_dates")
        if not profile.skills:
            missing.append("skills")
        ambiguous = []
        if profile.experience and any(job.start is None or job.end is None for job in profile.experience):
            ambiguous.append("experience_dates")
        dated = sorted((job.start, job.end) for job in profile.experience if job.start and job.end)
        for previous, following in zip(dated, dated[1:]):
            prev_end = previous[1]
            if prev_end == "present":
                continue
            if _duration_months(prev_end, following[0]) and _duration_months(prev_end, following[0]) > 12:
                ambiguous.append("employment_gaps")
                break
        return missing, ambiguous


class SkillMatchingAgent:
    def __init__(self, llm_call=None, use_embeddings: bool = True):
        self.llm_call = llm_call
        self.embedding_model = None
        if use_embeddings:
            try:
                from sentence_transformers import SentenceTransformer
                self.embedding_model = SentenceTransformer(
                    __import__("os").environ.get("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
                )
            except ImportError:
                self.embedding_model = None

    def _semantic(self, target: str, profile: CandidateProfile):
        declared = {normalize_skill(item.value): item for item in profile.skills}
        for source, item in declared.items():
            if target in implied_skills(source):
                return item.evidence, 0.72, "semantic"
        if self.embedding_model:
            candidates = [(item.value, item.evidence) for item in profile.skills]
            candidates.extend((p_skill, project.evidence) for project in profile.projects for p_skill in project.skills)
            if candidates:
                vectors = self.embedding_model.encode([target] + [item[0] for item in candidates], normalize_embeddings=True)
                similarities = vectors[1:] @ vectors[0]
                best = int(similarities.argmax())
                if float(similarities[best]) >= 0.78:
                    return candidates[best][1], float(similarities[best]), "semantic"
        return None

    def _one(self, target: str, category: str, profile: CandidateProfile) -> SkillMatch:
        target_norm = normalize_skill(target)
        declared = list(profile.skills)
        all_evidence = [(item.value, item.evidence, "explicit") for item in declared]
        all_evidence.extend((skill, project.evidence, "explicit") for project in profile.projects for skill in project.skills)
        all_evidence.extend((cert.value, cert.evidence, "explicit") for cert in profile.certifications)
        for value, quote, _ in all_evidence:
            if normalize_skill(value) == target_norm:
                method = "alias" if value.casefold() != target.casefold() else "exact"
                weak = re.search(r"\b(basic|familiar|exposure|coursework|read[- ]only|theoretical|heard of|keyword)\b",
                                 quote, re.I)
                return SkillMatch(skill=target, category=category,
                                  status="partial" if weak else "matched", evidence=quote,
                                  confidence=0.55 if weak else 1.0, method=method)
        fuzzy_name, ratio = fuzzy_skill(target_norm, [value for value, _, _ in all_evidence], 0.90)
        if fuzzy_name:
            matching = next((quote for value, quote, _ in all_evidence if normalize_skill(value) == fuzzy_name), None)
            if matching:
                if self.llm_call and matching:
                    # Extraction has already verified that this exact quote occurs in the resume.
                    from pathlib import Path
                    prompt_template = (Path(__file__).resolve().parent / "prompts" / "borderline.md").read_text(encoding="utf-8")
                    prompt = prompt_template.replace("{{SKILL}}", target).replace("{{EVIDENCE}}", matching)
                    try:
                        import json
                        response = self.llm_call(prompt, 120)
                        payload = json.loads(response[response.find("{"):response.rfind("}") + 1])
                        supported = payload.get("supported") is True
                    except (OSError, ValueError, TypeError):
                        supported = False
                    if supported:
                        return SkillMatch(skill=target, category=category, status="partial", evidence=matching,
                                          confidence=ratio, method="llm")
                return SkillMatch(skill=target, category=category, status="partial", evidence=matching,
                                  confidence=ratio, method="fuzzy")
        semantic = self._semantic(target_norm, profile)
        if semantic:
            evidence, confidence, method = semantic
            return SkillMatch(skill=target, category=category, status="partial", evidence=evidence,
                              confidence=confidence, method=method)
        return SkillMatch(skill=target, category=category, status="missing", evidence=None,
                          confidence=0.0, method="none")

    def run(self, profile: CandidateProfile, requirements: JobRequirements):
        targets = [(s, "must_have") for s in requirements.must_have_skills]
        targets += [(s, "nice_to_have") for s in requirements.nice_to_have_skills]
        matches = [self._one(skill, category, profile) for skill, category in targets]
        must = [m for m in matches if m.category == "must_have"]
        nice = [m for m in matches if m.category == "nice_to_have"]
        coverage = lambda group: (sum(1 if m.status == "matched" else .5 if m.status == "partial" else 0 for m in group) / len(group)) if group else 1.0
        predicted = {normalize_skill(item.value) for item in profile.skills}
        expected = {normalize_skill(skill) for skill, _ in targets}
        correct = len(predicted & expected)
        precision = correct / len(predicted) if predicted else (1.0 if not expected else 0.0)
        recall = correct / len(expected) if expected else 1.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return matches, coverage(must), coverage(nice), precision, recall, f1


class RelevanceAgent:
    def run(self, profile: CandidateProfile, requirements: JobRequirements) -> tuple[float, float]:
        domain_terms = {normalize_skill(x) for x in [requirements.domain, requirements.title] if x}
        domain_terms.update(normalize_skill(x) for x in requirements.must_have_skills)
        relevant = 0
        for job in profile.experience:
            text = " ".join([job.title, *(job.responsibilities or [])]).casefold()
            if any(term.casefold() in text for term in domain_terms if term):
                relevant += job.duration_months or 0
        years = round(relevant / 12, 2)
        fit = min(1.0, years / requirements.min_experience_years) if requirements.min_experience_years else (1.0 if years else 0.0)
        return years, fit


class EvaluationBuilder:
    def __init__(self, matcher: Optional[SkillMatchingAgent] = None):
        self.matcher = matcher or SkillMatchingAgent(use_embeddings=False)
        self.missing_agent = MissingInfoAgent()
        self.relevance_agent = RelevanceAgent()

    def run(self, profile: CandidateProfile, requirements: JobRequirements) -> MatchResult:
        skills, must, nice, precision, recall, f1 = self.matcher.run(profile, requirements)
        missing, ambiguous = self.missing_agent.run(profile)
        relevant_years, experience_fit = self.relevance_agent.run(profile, requirements)
        education_fit = self._education_fit(profile, requirements)
        project_skill_set = {normalize_skill(s) for p in profile.projects for s in p.skills}
        project_skill_set.update(normalize_skill(c.value) for c in profile.certifications)
        expected = {normalize_skill(s) for s in requirements.must_have_skills + requirements.nice_to_have_skills}
        project_fit = len(project_skill_set & expected) / len(expected) if expected else 1.0
        return MatchResult(
            candidate_id=profile.candidate_id, skills=skills, must_have_coverage=must,
            nice_to_have_coverage=nice, precision=precision, recall=recall, f1=f1,
            missing_fields=missing, ambiguous_fields=ambiguous,
            relevant_experience_years=relevant_years, experience_fit=experience_fit,
            education_fit=education_fit, projects_certifications_fit=project_fit,
            confidence=max(0.0, 1.0 - 0.1 * len(missing) - 0.05 * len(ambiguous)),
        )

    @staticmethod
    def _education_fit(profile: CandidateProfile, requirements: JobRequirements) -> float:
        if not requirements.education:
            return 1.0
        if not profile.education:
            return 0.0
        target = requirements.education.casefold()
        for item in profile.education:
            degree = (item.degree or "").casefold()
            normalized_degree = (
                "bachelor" if any(mark in degree for mark in ("bachelor", "b.tech", "b.e", "b.sc", "b.com", "bca"))
                else "master" if any(mark in degree for mark in ("master", "m.tech", "m.e", "m.sc", "mba"))
                else "doctorate" if any(mark in degree for mark in ("ph.d", "phd", "doctor"))
                else degree
            )
            target_level = ("bachelor" if "bachelor" in target else
                            "master" if "master" in target else
                            "doctorate" if any(x in target for x in ("ph.d", "phd", "doctor")) else target)
            if target_level in normalized_degree or normalized_degree in target_level:
                return 1.0
        return 0.0
