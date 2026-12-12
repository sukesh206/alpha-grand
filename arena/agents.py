"""Multi-agent resume screening pipeline (offline, deterministic, explainable).

Agents
  1. ExtractionAgent     resume text  -> structured profile (+ missing-field flags)
  2. SkillMatchingAgent  profile + JD -> matched / missing skills and component scores
  3. RankingAgent        matches      -> ranked candidates with tiers
  4. ReportAgent         everything   -> per-candidate evaluation report (markdown)
ScreeningSystem is the orchestrator. Extraction is cached, so when the job
description changes only matching -> ranking -> reports are re-run (rerank).
"""
import glob
import json
import os
import re

from skills_taxonomy import find_skills, normalize_skill

# "Today" for open-ended jobs ("Present"). Fixed so results are reproducible.
REFERENCE_DATE = (2026, 12)
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
EDU_LEVELS = {"none": 0, "diploma": 1, "bachelor": 2, "master": 3, "phd": 4}
LEVEL_NAMES = {v: k for k, v in EDU_LEVELS.items()}
EXPECTED_FIELDS = ["email", "phone", "location", "education", "experience", "skills"]

SECTION_ALIASES = {
    "summary": "summary", "profile": "summary", "objective": "summary",
    "experience": "experience", "work experience": "experience",
    "professional experience": "experience",
    "education": "education",
    "skills": "skills", "technical skills": "skills",
    "certifications": "certifications", "projects": "projects",
}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<!\d)\+?\d[\d \-]{8,}\d(?!\d)")
LOCATION_RE = re.compile(r"Location:\s*(.+)", re.I)
JOB_RE = re.compile(
    r"^(?P<title>[^|]+?)\s*\|\s*(?P<company>[^|]+?)\s*\|\s*"
    r"(?P<s_m>[A-Za-z]{3})[a-z]*\.?\s+(?P<s_y>\d{4})\s*(?:-|–|to)\s*"
    r"(?:(?P<present>Present|Current|Now)|(?P<e_m>[A-Za-z]{3})[a-z]*\.?\s+(?P<e_y>\d{4}))\s*$",
    re.I,
)


def edu_level(degree):
    first = degree.lower().split(" in ")[0].replace(".", "")
    tokens = set(re.findall(r"[a-z]+", first))
    if tokens & {"phd", "doctorate", "doctor"}:
        return 4
    if tokens & {"mtech", "msc", "mba", "master", "masters", "me", "ms"}:
        return 3
    if tokens & {"btech", "bsc", "bcom", "be", "bachelor", "bachelors", "bca", "ba"}:
        return 2
    if "diploma" in tokens:
        return 1
    return 0


# --------------------------------------------------------------------------
# Agent 1: information extraction
# --------------------------------------------------------------------------
class ExtractionAgent:
    name = "Extraction Agent"

    def _split_sections(self, text):
        header, sections, current = [], {}, None
        for raw in text.splitlines():
            line = raw.strip()
            key = SECTION_ALIASES.get(line.lower()) if line and line == line.upper() else None
            if key:
                current = key
                sections.setdefault(current, [])
            elif current is None:
                if line:
                    header.append(line)
            elif line:
                sections[current].append(line)
        return header, sections

    def run(self, text, source):
        header_lines, sections = self._split_sections(text)
        header = "\n".join(header_lines)

        name = header_lines[0] if header_lines and "@" not in header_lines[0] \
            and not re.search(r"\d", header_lines[0]) else None
        m = EMAIL_RE.search(header)
        email = m.group(0) if m else None
        m = PHONE_RE.search(header)
        phone = m.group(0).strip() if m else None
        m = LOCATION_RE.search(header)
        location = m.group(1).strip() if m else None

        # Experience: parse "Title | Company | Mon YYYY - Mon YYYY/Present"
        jobs, bullets = [], []
        for line in sections.get("experience", []):
            jm = JOB_RE.match(line)
            if jm:
                sy, sm = int(jm["s_y"]), MONTHS.get(jm["s_m"].lower(), 1)
                if jm["present"]:
                    ey, em = REFERENCE_DATE
                else:
                    ey, em = int(jm["e_y"]), MONTHS.get(jm["e_m"].lower(), 12)
                months = max(0, (ey * 12 + em) - (sy * 12 + sm))
                jobs.append({"title": jm["title"].strip(), "company": jm["company"].strip(),
                             "start": f"{sy}-{sm:02d}", "end": "present" if jm["present"] else f"{ey}-{em:02d}",
                             "months": months})
            else:
                bullets.append(line.lstrip("-• ").strip())
        total_years = round(sum(j["months"] for j in jobs) / 12, 1)

        # Education: "Degree [in Field] | Institution | Year"
        education = []
        for line in sections.get("education", []):
            parts = [p.strip() for p in line.split("|")]
            degree = parts[0]
            field = degree.split(" in ", 1)[1].strip() if " in " in degree else None
            year = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
            education.append({"degree": degree.split(" in ")[0].strip(), "field": field,
                              "institution": parts[1] if len(parts) > 1 else None,
                              "year": year, "level": edu_level(degree)})
        highest = max((e["level"] for e in education), default=0)

        certs = [l.lstrip("-• ").strip() for l in sections.get("certifications", [])]

        # Skills: declared in the skills section + evidenced in bullets/projects/certs.
        # Job titles are deliberately NOT treated as skill evidence.
        if sections:
            declared = find_skills("\n".join(sections.get("skills", [])))
            context = find_skills("\n".join(bullets + sections.get("projects", []) + certs))
        else:  # unstructured resume: fall back to the whole text
            declared, context = find_skills(text), []
        skills = sorted(set(declared) | set(context))

        profile = {
            "candidate_id": os.path.splitext(os.path.basename(source))[0],
            "source": os.path.basename(source),
            "name": name, "email": email, "phone": phone, "location": location,
            "education": education, "highest_education_level": highest,
            "experience": jobs, "total_years": total_years,
            "skills": skills, "skills_declared": declared,
            "certifications": certs,
        }
        profile["missing_fields"] = [f for f in EXPECTED_FIELDS if not profile.get(f)]
        return profile


# --------------------------------------------------------------------------
# Agent 2: skill matching
# --------------------------------------------------------------------------
class SkillMatchingAgent:
    name = "Skill Matching Agent"

    @staticmethod
    def _title_relevant(title, keywords):
        return any(re.search(r"\b" + re.escape(k.lower()) + r"\b", title.lower()) for k in keywords)

    def run(self, profile, jd):
        req, pref = jd["required_skills"], jd["preferred_skills"]
        have = set(profile["skills"])
        m_req = [s for s in req if s in have]
        m_pref = [s for s in pref if s in have]

        rel_months = sum(j["months"] for j in profile["experience"]
                         if self._title_relevant(j["title"], jd["relevant_titles"]))
        rel_years = round(rel_months / 12, 1)
        total = profile["total_years"]

        req_cov = len(m_req) / len(req) if req else 1.0
        pref_cov = len(m_pref) / len(pref) if pref else 0.0
        target = jd["min_years_experience"]
        effective = rel_years + 0.3 * max(0.0, total - rel_years)  # irrelevant years count less
        exp_score = min(1.0, effective / target) if target > 0 else 1.0
        need = EDU_LEVELS[jd["min_education"]]
        lvl = profile["highest_education_level"]
        edu_score = 1.0 if lvl >= need else (0.5 if lvl > 0 and lvl == need - 1 else 0.0)
        title_score = 1.0 if rel_years > 0 else 0.0

        w = jd["weights"]
        comps = {"required_skills": req_cov, "preferred_skills": pref_cov,
                 "experience": exp_score, "education": edu_score, "title_relevance": title_score}
        score = round(100 * sum(w[k] * comps[k] for k in comps) / sum(w.values()), 1)
        return {
            "candidate_id": profile["candidate_id"], "name": profile["name"],
            "matched_required": m_req, "missing_required": [s for s in req if s not in have],
            "matched_preferred": m_pref, "missing_preferred": [s for s in pref if s not in have],
            "extra_skills": sorted(have - set(req) - set(pref)),
            "total_years": total, "relevant_years": rel_years,
            "components": {k: round(v, 3) for k, v in comps.items()},
            "score": score, "required_coverage": req_cov,
        }


# --------------------------------------------------------------------------
# Agent 3: ranking
# --------------------------------------------------------------------------
class RankingAgent:
    name = "Ranking Agent"

    @staticmethod
    def tier(score, req_cov):
        if req_cov == 0:
            return "Not a fit"
        if score >= 70:
            return "Strong match"
        if score >= 50:
            return "Good match"
        if score >= 30:
            return "Partial match"
        return "Weak match"

    def run(self, matches):
        ordered = sorted(matches, key=lambda m: (-m["score"], -m["required_coverage"],
                                                 -m["relevant_years"], m["name"] or ""))
        ranking = []
        for i, m in enumerate(ordered, 1):
            e = dict(m, rank=i, tier=self.tier(m["score"], m["required_coverage"]))
            e["rationale"] = (f"{len(m['matched_required'])}/{len(m['matched_required']) + len(m['missing_required'])} "
                              f"required, {len(m['matched_preferred'])}/{len(m['matched_preferred']) + len(m['missing_preferred'])} "
                              f"preferred skills; {m['relevant_years']} relevant of {m['total_years']} total years")
            ranking.append(e)
        return ranking


# --------------------------------------------------------------------------
# Agent 4: report generation (built ONLY from extracted data + ranking)
# --------------------------------------------------------------------------
class ReportAgent:
    name = "Report Agent"

    @staticmethod
    def _csv(items):
        return ", ".join(items) if items else "none"

    @staticmethod
    def recommendation(entry, profile):
        has_gaps = bool(profile["missing_fields"])
        if entry["tier"] == "Strong match":
            return "Shortlist - verify missing details first" if has_gaps else "Shortlist for interview"
        if entry["tier"] == "Good match":
            return "Shortlist if capacity allows" + (" - verify missing details" if has_gaps else "")
        if entry["tier"] == "Partial match":
            return "Hold - consider only if the pool is thin"
        return "Do not proceed"

    def run(self, profile, entry, jd, n):
        p, e = profile, entry
        years = f"{p['total_years']} years" if p["experience"] else "not stated (no experience section)"
        rel = f"{e['relevant_years']} years" if p["experience"] else "not stated"
        edu = LEVEL_NAMES[p["highest_education_level"]] if p["education"] else "not stated"
        L = [f"# Evaluation Report: {p['name'] or p['candidate_id']}", "",
             f"Role: **{jd['title']}**  |  Source file: `{p['source']}`", "",
             "## Key facts",
             f"- Rank: {e['rank']} of {n}",
             f"- Score: {e['score']}/100",
             f"- Tier: {e['tier']}",
             f"- Total experience: {years}",
             f"- Relevant experience: {rel}",
             f"- Highest education: {edu}",
             f"- Matched required skills: {self._csv(e['matched_required'])}",
             f"- Missing required skills: {self._csv(e['missing_required'])}",
             f"- Matched preferred skills: {self._csv(e['matched_preferred'])}",
             f"- Missing information: {self._csv(p['missing_fields'])}",
             f"- Recommendation: {self.recommendation(e, p)}", "",
             "## Candidate profile",
             f"- Email: {p['email'] or 'NOT PROVIDED'}",
             f"- Phone: {p['phone'] or 'NOT PROVIDED'}",
             f"- Location: {p['location'] or 'NOT PROVIDED'}"]
        if p["education"]:
            for ed in p["education"]:
                L.append(f"- Education: {ed['degree']}" + (f" in {ed['field']}" if ed['field'] else "")
                         + f", {ed['institution']}" + (f" ({ed['year']})" if ed['year'] else ""))
        else:
            L.append("- Education: NOT PROVIDED")
        if p["experience"]:
            for j in p["experience"]:
                L.append(f"- Experience: {j['title']} at {j['company']} ({j['start']} to {j['end']}, "
                         f"{round(j['months'] / 12, 1)} yrs)")
        else:
            L.append("- Experience: NOT PROVIDED")
        L += ["", "## Score breakdown (0-1 per component)"]
        w = jd["weights"]
        for k, v in e["components"].items():
            L.append(f"- {k.replace('_', ' ').title()}: {v} (weight {w[k]})")
        L += ["", "## Assessment", f"- Ranking rationale: {e['rationale']}."]
        if e["missing_required"]:
            L.append(f"- Skill gaps to probe in interview: {self._csv(e['missing_required'])}.")
        if e["extra_skills"]:
            L.append(f"- Additional skills not in this JD: {self._csv(e['extra_skills'])}.")
        if p["missing_fields"]:
            L.append(f"- Data quality: resume is missing {self._csv(p['missing_fields'])}; "
                     "scores for these areas are conservative until confirmed.")
        if e["relevant_years"] == 0 and p["experience"]:
            L.append("- Past roles are not relevant to this position.")
        return "\n".join(L) + "\n"


# --------------------------------------------------------------------------
# Job description handling
# --------------------------------------------------------------------------
DEFAULT_WEIGHTS = {"required_skills": 0.5, "preferred_skills": 0.15, "experience": 0.2,
                   "education": 0.1, "title_relevance": 0.05}


def _normalize_jd(jd):
    jd = dict(jd)
    jd["required_skills"] = [normalize_skill(s) for s in jd.get("required_skills", [])]
    jd["preferred_skills"] = [normalize_skill(s) for s in jd.get("preferred_skills", [])]
    jd.setdefault("title", "Untitled role")
    jd.setdefault("min_years_experience", 0)
    jd.setdefault("min_education", "bachelor")
    jd.setdefault("relevant_titles", [])
    jd["weights"] = dict(DEFAULT_WEIGHTS, **jd.get("weights", {}))
    return jd


def load_jd(path):
    """Load a JD from .json, or from a simple .txt with 'Key: value' lines."""
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    if path.lower().endswith(".json"):
        jd = json.loads(raw)
    else:
        jd = {}
        for line in raw.splitlines():
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            kl = k.lower()
            items = [s.strip() for s in v.split(",") if s.strip()]
            if kl == "title":
                jd["title"] = v
            elif kl.startswith("required"):
                jd["required_skills"] = items
            elif kl.startswith("preferred"):
                jd["preferred_skills"] = items
            elif "experience" in kl:
                jd["min_years_experience"] = float(re.findall(r"[\d.]+", v)[0])
            elif "education" in kl:
                jd["min_education"] = v.lower()
            elif kl.startswith("relevant"):
                jd["relevant_titles"] = items
    jd = _normalize_jd(jd)
    jd["id"] = os.path.splitext(os.path.basename(path))[0]
    return jd


def revise_jd(jd, required=None, preferred=None, min_years=None, min_education=None, suffix="revised"):
    """Create a changed copy of a JD (used for the 'changing requirements' scenario)."""
    new = dict(jd)
    if required is not None:
        new["required_skills"] = required
    if preferred is not None:
        new["preferred_skills"] = preferred
    if min_years is not None:
        new["min_years_experience"] = min_years
    if min_education is not None:
        new["min_education"] = min_education
    new = _normalize_jd(new)
    new["id"] = f"{jd.get('id', 'jd')}_{suffix}"
    new["title"] = f"{jd['title']} ({suffix})"
    return new


# --------------------------------------------------------------------------
# Orchestrator
# --------------------------------------------------------------------------
class ScreeningSystem:
    def __init__(self, resume_dir="resumes"):
        self.resume_dir = resume_dir
        self.extractor, self.matcher = ExtractionAgent(), SkillMatchingAgent()
        self.ranker, self.reporter = RankingAgent(), ReportAgent()
        self.profiles = {}

    def ingest(self):
        for path in sorted(glob.glob(os.path.join(self.resume_dir, "*.txt"))):
            with open(path, encoding="utf-8") as f:
                p = self.extractor.run(f.read(), path)
            self.profiles[p["candidate_id"]] = p
        return self.profiles

    def screen(self, jd):
        """Match -> rank -> report for one JD. Extraction results are reused."""
        if not self.profiles:
            self.ingest()
        matches = [self.matcher.run(p, jd) for p in self.profiles.values()]
        ranking = self.ranker.run(matches)
        reports = {e["candidate_id"]: self.reporter.run(self.profiles[e["candidate_id"]], e, jd, len(ranking))
                   for e in ranking}
        return ranking, reports


def compare_rankings(old, new, old_jd, new_jd):
    old_pos = {e["candidate_id"]: e for e in old}
    L = [f"# Rerank: {old_jd['title']} -> {new_jd['title']}", "",
         "## Requirement changes",
         f"- Required: {', '.join(old_jd['required_skills'])}  ->  {', '.join(new_jd['required_skills'])}",
         f"- Preferred: {', '.join(old_jd['preferred_skills'])}  ->  {', '.join(new_jd['preferred_skills'])}",
         f"- Min experience: {old_jd['min_years_experience']}  ->  {new_jd['min_years_experience']} years", "",
         "| New rank | Candidate | Old rank | Move | Old score | New score | New tier |",
         "|---|---|---|---|---|---|---|"]
    for e in new:
        o = old_pos[e["candidate_id"]]
        d = o["rank"] - e["rank"]
        move = f"up {d}" if d > 0 else (f"down {-d}" if d < 0 else "same")
        L.append(f"| {e['rank']} | {e['name']} | {o['rank']} | {move} | {o['score']} | {e['score']} | {e['tier']} |")
    return "\n".join(L) + "\n"
