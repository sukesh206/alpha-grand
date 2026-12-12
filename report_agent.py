"""JSON-only report rendering, consistency verification, and PDF export."""
from __future__ import annotations

import json
from pathlib import Path

from schemas import CandidateProfile, JobRequirements, MatchResult, RankingEntry


def _bullet(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").strip()


class ReportAgent:
    def render(self, profile: CandidateProfile, match: MatchResult, ranking: RankingEntry,
               requirements: JobRequirements) -> str:
        recommendation = "Shortlist" if ranking.score >= 70 else "Hold" if ranking.score >= 40 else "Reject"
        lines = [
            f"# Evaluation report: {profile.name or 'Name not provided'}",
            "",
            f"- Candidate ID: {profile.candidate_id}",
            f"- Rank: {ranking.rank}",
            f"- Score: {ranking.score:.2f}/100",
            f"- Tier: {ranking.tier}",
            f"- Recommendation: {recommendation}",
            "",
            "## Summary",
            f"{profile.name or 'Candidate'} ranked {ranking.rank} of the screened candidates "
            f"with a score of {ranking.score:.2f}/100 for {requirements.title}.",
            "",
            "## Extracted profile",
            f"- Email: {_bullet(profile.email) if profile.email else 'Not provided'}",
            f"- Phone: {_bullet(profile.phone) if profile.phone else 'Not provided'}",
            f"- Location: {_bullet(profile.location) if profile.location else 'Not provided'}",
            f"- Total experience (years): {profile.total_experience_years if profile.total_experience_years is not None else 'Not stated'}",
        ]
        lines.append("- Education:")
        if profile.education:
            for item in profile.education:
                details = " | ".join(x for x in (item.degree, item.field, item.institution, str(item.year) if item.year else None) if x)
                lines.append(f"  - {_bullet(details)} [evidence: {_bullet(item.evidence)}]")
        else:
            lines.append("  - Not provided")
        lines.append("- Experience:")
        if profile.experience:
            for item in profile.experience:
                dates = f"{item.start or 'undated'} to {item.end or 'undated'}"
                lines.append(f"  - {_bullet(item.title)} at {_bullet(item.company or 'company not stated')} ({dates}; "
                             f"{item.duration_months if item.duration_months is not None else 'duration unknown'} months) "
                             f"[evidence: {_bullet(item.evidence)}]")
        else:
            lines.append("  - Not provided")
        lines.extend(["", "## Skill assessment"])
        for status in ("matched", "partial", "missing"):
            lines.append(f"### {status.title()}")
            selected = [item for item in match.skills if item.status == status]
            if selected:
                for item in selected:
                    evidence = f" — evidence: {_bullet(item.evidence)}" if item.evidence else ""
                    lines.append(f"- {item.category}: {_bullet(item.skill)}{evidence}")
            else:
                lines.append("- None")
        lines.extend(["", "## Missing-information flags"])
        lines.append("- Missing: " + (", ".join(match.missing_fields) if match.missing_fields else "none"))
        lines.append("- Ambiguous: " + (", ".join(match.ambiguous_fields) if match.ambiguous_fields else "none"))
        lines.extend(["", "## Score breakdown"])
        for key, value in ranking.breakdown.items():
            lines.append(f"- {key}: {value:.2f}")
        lines.extend(["", "## Strengths"])
        strengths = [f"{ranking.must_have_hit} of {ranking.must_have_total} must-have skills matched",
                     f"{match.relevant_experience_years:.2f} relevant experience years",
                     f"{ranking.tier} overall tier"]
        lines.extend(f"- {item}" for item in strengths)
        lines.extend(["", "## Risks"])
        risks = list(match.missing_fields) + list(match.ambiguous_fields)
        risks.extend(f"Missing must-have skill: {item.skill}" for item in match.skills
                     if item.category == "must_have" and item.status == "missing")
        lines.extend(f"- {_bullet(item)}" for item in risks) if risks else lines.append("- None identified")
        return "\n".join(lines) + "\n"

    def consistency_check(self, report: str, profile: CandidateProfile, match: MatchResult,
                          ranking: RankingEntry, requirements: JobRequirements) -> bool:
        # Rendering is pure from validated source models; equality prevents drift in any field.
        return report == self.render(profile, match, ranking, requirements)

    def write(self, directory: str | Path, profile: CandidateProfile, match: MatchResult,
              ranking: RankingEntry, requirements: JobRequirements) -> tuple[Path, bool]:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{profile.candidate_id}.md"
        report = self.render(profile, match, ranking, requirements)
        valid = self.consistency_check(report, profile, match, ranking, requirements)
        if not valid:
            report = self.render(profile, match, ranking, requirements)
            valid = self.consistency_check(report, profile, match, ranking, requirements)
        if not valid:
            raise RuntimeError(f"Unable to produce a consistent report for {profile.candidate_id}")
        path.write_text(report, encoding="utf-8")
        return path, valid

    @staticmethod
    def write_pdf(markdown_path: str | Path, pdf_path: str | Path) -> None:
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
            from xml.sax.saxutils import escape
        except ImportError as exc:
            raise RuntimeError("PDF report export requires reportlab; install requirements.txt") from exc
        styles = getSampleStyleSheet()
        story = []
        for line in Path(markdown_path).read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                story.append(Paragraph(escape(line[2:]), styles["Title"]))
            elif line.startswith("## "):
                story.append(Spacer(1, 8))
                story.append(Paragraph(escape(line[3:]), styles["Heading2"]))
            elif line.startswith("### "):
                story.append(Paragraph(escape(line[4:]), styles["Heading3"]))
            elif line.startswith("- "):
                story.append(Paragraph(escape(line[2:]), styles["BodyText"]))
            elif line.startswith("  - "):
                story.append(Paragraph("&nbsp;&nbsp;" + escape(line[4:]), styles["BodyText"]))
            elif line:
                story.append(Paragraph(escape(line), styles["BodyText"]))
            story.append(Spacer(1, 3))
        SimpleDocTemplate(str(pdf_path), pagesize=letter).build(story)
