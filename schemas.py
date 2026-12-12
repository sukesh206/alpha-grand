"""Strict, evidence-carrying schemas shared by the screening pipeline."""
from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EvidenceItem(StrictModel):
    value: str = Field(min_length=1)
    evidence: str = Field(min_length=1)
    confidence: Literal["explicit", "inferred"] = "explicit"


class Education(StrictModel):
    degree: Optional[str] = None
    field: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[int] = None
    evidence: str = Field(min_length=1)


class Experience(StrictModel):
    title: str = Field(min_length=1)
    company: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    duration_months: Optional[int] = Field(default=None, ge=0)
    responsibilities: List[str] = Field(default_factory=list)
    evidence: str = Field(min_length=1)


class Project(StrictModel):
    title: str = Field(min_length=1)
    description: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    evidence: str = Field(min_length=1)


class Link(StrictModel):
    url: str = Field(min_length=1)
    kind: Optional[str] = None
    evidence: str = Field(min_length=1)


class CandidateProfile(StrictModel):
    candidate_id: str = Field(min_length=1)
    source_file: str = Field(min_length=1)
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    education: List[Education] = Field(default_factory=list)
    experience: List[Experience] = Field(default_factory=list)
    total_experience_years: Optional[float] = Field(default=None, ge=0)
    skills: List[EvidenceItem] = Field(default_factory=list)
    certifications: List[EvidenceItem] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    links: List[Link] = Field(default_factory=list)
    field_evidence: Dict[str, str] = Field(default_factory=dict)
    missing_fields: List[str] = Field(default_factory=list)
    ambiguous_fields: List[str] = Field(default_factory=list)
    source_sha256: Optional[str] = None

    @model_validator(mode="after")
    def require_evidence_for_populated_scalars(self):
        for field in ("name", "email", "phone", "location", "total_experience_years"):
            if getattr(self, field) is not None and not self.field_evidence.get(field):
                raise ValueError(f"{field} requires a source quote in field_evidence")
        return self


class ScoringWeights(StrictModel):
    must_have: float = Field(default=0.40, ge=0)
    nice_to_have: float = Field(default=0.15, ge=0)
    experience: float = Field(default=0.25, ge=0)
    education: float = Field(default=0.10, ge=0)
    projects_certifications: float = Field(default=0.10, ge=0)

    @model_validator(mode="after")
    def weights_sum_to_one(self):
        total = sum(self.model_dump().values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError("Scoring weights must sum to 1.0")
        return self


class JobRequirements(StrictModel):
    title: str
    must_have_skills: List[str] = Field(default_factory=list)
    nice_to_have_skills: List[str] = Field(default_factory=list)
    min_experience_years: float = Field(default=0, ge=0)
    education: Optional[str] = None
    domain: str = ""
    weights: ScoringWeights = Field(default_factory=ScoringWeights)
    missing_info_penalty: float = Field(default=0.03, ge=0, le=0.25)
    hard_gate_max_missing_must_haves: int = Field(default=2, ge=0)
    hard_gate_score_cap: float = Field(default=39, ge=0, le=100)


class SkillMatch(StrictModel):
    skill: str
    category: Literal["must_have", "nice_to_have"]
    status: Literal["matched", "partial", "missing"]
    evidence: Optional[str] = None
    confidence: float = Field(ge=0, le=1)
    method: Literal["exact", "alias", "fuzzy", "semantic", "llm", "none"]


class MatchResult(StrictModel):
    candidate_id: str
    skills: List[SkillMatch]
    must_have_coverage: float = Field(ge=0, le=1)
    nice_to_have_coverage: float = Field(ge=0, le=1)
    precision: float = Field(ge=0, le=1)
    recall: float = Field(ge=0, le=1)
    f1: float = Field(ge=0, le=1)
    confidence: float = Field(default=1.0, ge=0, le=1)
    missing_fields: List[str] = Field(default_factory=list)
    ambiguous_fields: List[str] = Field(default_factory=list)
    relevant_experience_years: float = Field(ge=0)
    experience_fit: float = Field(ge=0, le=1)
    education_fit: float = Field(ge=0, le=1)
    projects_certifications_fit: float = Field(ge=0, le=1)


class RankingEntry(StrictModel):
    candidate_id: str
    name: str
    rank: int = Field(ge=1)
    score: float = Field(ge=0, le=100)
    tier: Literal["Strong", "Good", "Partial", "Weak", "Not a fit"]
    must_have_hit: int = Field(ge=0)
    must_have_total: int = Field(ge=0)
    breakdown: Dict[str, float]
    missing_fields: List[str] = Field(default_factory=list)


class CandidateEvaluation(StrictModel):
    profile: CandidateProfile
    match: MatchResult
    ranking: RankingEntry
