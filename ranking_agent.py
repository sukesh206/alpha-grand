"""Transparent weighted ranking with explicit missing-data penalties and ties."""
from __future__ import annotations

from schemas import CandidateProfile, JobRequirements, MatchResult, RankingEntry


class RankingAgent:
    def run(self, profiles: list[CandidateProfile], matches: list[MatchResult],
            requirements: JobRequirements) -> list[RankingEntry]:
        by_id = {profile.candidate_id: profile for profile in profiles}
        match_by_id = {item.candidate_id: item for item in matches}
        weights = requirements.weights
        provisional = []
        for candidate_id, match in match_by_id.items():
            profile = by_id[candidate_id]
            component_scores = {
                "must_have_coverage": match.must_have_coverage * 100,
                "nice_to_have_coverage": match.nice_to_have_coverage * 100,
                "relevant_experience_fit": match.experience_fit * 100,
                "education_fit": match.education_fit * 100,
                "projects_certifications_fit": match.projects_certifications_fit * 100,
            }
            weighted = (
                weights.must_have * component_scores["must_have_coverage"]
                + weights.nice_to_have * component_scores["nice_to_have_coverage"]
                + weights.experience * component_scores["relevant_experience_fit"]
                + weights.education * component_scores["education_fit"]
                + weights.projects_certifications * component_scores["projects_certifications_fit"]
            )
            penalty = min(20.0, len(match.missing_fields) * requirements.missing_info_penalty * 100)
            score = max(0.0, weighted - penalty)
            must_matches = [skill for skill in match.skills if skill.category == "must_have"
                            and skill.status == "matched"]
            must_missing = len(requirements.must_have_skills) - len(must_matches)
            hard_gate_applied = must_missing > requirements.hard_gate_max_missing_must_haves
            if hard_gate_applied:
                score = min(score, requirements.hard_gate_score_cap)
            breakdown = {**component_scores, "weighted_total": round(weighted, 2),
                         "missing_info_penalty": round(penalty, 2),
                         "hard_gate_cap": requirements.hard_gate_score_cap if hard_gate_applied else 0.0,
                         "final_score": round(score, 2)}
            provisional.append({
                "candidate_id": candidate_id,
                "name": profile.name or "Name not provided",
                "score": round(score, 2),
                "must_hit": len(must_matches),
                "must_total": len(requirements.must_have_skills),
                "relevant_years": match.relevant_experience_years,
                "breakdown": breakdown,
                "missing_fields": match.missing_fields,
            })
        provisional.sort(key=lambda row: (
            -row["score"], -row["must_hit"], -row["relevant_years"], row["candidate_id"]
        ))
        result = []
        count = len(provisional)
        for index, row in enumerate(provisional, start=1):
            ratio = row["must_hit"] / row["must_total"] if row["must_total"] else 1.0
            score = row["score"]
            if score >= 80 and ratio >= 0.8:
                tier = "Strong"
            elif score >= 65:
                tier = "Good"
            elif score >= 45:
                tier = "Partial"
            elif score >= 25:
                tier = "Weak"
            else:
                tier = "Not a fit"
            result.append(RankingEntry(
                candidate_id=row["candidate_id"], name=row["name"], rank=index,
                score=score, tier=tier, must_have_hit=row["must_hit"],
                must_have_total=row["must_total"], breakdown=row["breakdown"],
                missing_fields=row["missing_fields"],
            ))
        return result
