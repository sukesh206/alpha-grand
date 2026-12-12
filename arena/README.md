# Multi-Agent Resume Screening System

Offline, deterministic, explainable. Pure Python 3 standard library: no API keys, no installs.

## Agents (agents.py)
| Agent | Job |
|---|---|
| Extraction Agent | resume text -> structured profile (contact, education, jobs with dates, skills) and flags missing fields |
| Skill Matching Agent | profile + JD -> matched/missing required and preferred skills, relevant vs total experience, component scores |
| Ranking Agent | scores -> ranked list with tiers (Strong / Good / Partial / Weak / Not a fit) |
| Report Agent | builds a per-candidate markdown report only from extracted data and ranking, so it cannot invent facts |

`ScreeningSystem` orchestrates them. Extraction results are cached, so a changed JD only re-runs match -> rank -> report.

## Run
    python generate_samples.py   # 15 resumes, 3 JDs, ground_truth.json
    python main.py               # screen with jd_v1, then rerank with changed jd_v2
    python evaluate.py           # scores the 5 judging criteria
    python main.py --jd jds/jd_v1.json --rerank-jd jds/jd_v3_data_analyst.txt
    python main.py --new-required "python,llm,aws" --new-min-years 5   # live requirement change
    python main.py --resumes <organiser_resume_dir> --jd <organiser_jd.json>

Outputs go to `output/<jd_id>/` (ranking.md, ranking.csv, ranking.json, reports/*.md) plus `output/rerank_comparison.md`.

## Scenarios covered
- 15 sample resumes, mixed formats and skill aliases (ML, k8s, sklearn...)
- Missing information: C09 (no email/phone/education), C10 (no experience), C14 (no phone/location)
- Irrelevant experience: C11 marketing, C12 chef; they get a "Not a fit" tier
- Changing requirements: jd_v1 (ML Engineer) -> jd_v2 (LLM Platform Engineer), with a rank-movement table

## Scoring
Required skills 50%, preferred 15%, experience 20% (irrelevant years count 30%), education 10%, title relevance 5%. Weights can be overridden in a JD.

## Limits
Resume input is .txt in a simple sectioned layout. The skill taxonomy in skills_taxonomy.py is finite; add aliases there for new domains. The reference rankings in ground_truth.json were hand-written by us, not the organisers'.
