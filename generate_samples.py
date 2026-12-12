"""Generate a 15-resume mixed-format demo set and independent benchmark truth."""
from __future__ import annotations

import json
from pathlib import Path

from skills_taxonomy import normalize_skill

ROOT = Path(__file__).resolve().parent
REFERENCE_MONTH = (2026, 12)

CANDIDATES = [
    {
        "id": "C01_Aarav_Mehta", "name": "Aarav Mehta", "email": "aarav.mehta@example.test",
        "phone": "+91 98450 11001", "location": "Bengaluru, India",
        "education": {"degree": "Ph.D.", "field": "Computer Science", "institution": "Institute of Technology", "year": 2013},
        "experience": {"title": "Principal Machine Learning Engineer", "company": "Northstar AI", "start": "2014-01", "end": "present",
                       "responsibilities": "Led machine learning platform design using Python, SQL, Docker, and PyTorch."},
        "skills": ["Python", "Machine Learning", "SQL", "Docker", "PyTorch", "AWS", "Kubernetes"],
        "certifications": ["AWS Certified Machine Learning Specialty"],
        "projects": [{"title": "Model Serving Platform", "description": "Built a production inference platform for machine learning workloads.", "skills": ["Python", "Machine Learning", "PyTorch"]}],
        "links": ["LinkedIn: https://example.test/in/aarav"],
    },
    {
        "id": "C02_Priya_Nair", "name": "Priya Nair", "email": "priya.nair@example.test",
        "phone": "+91 98860 22002", "location": "Chennai, India",
        "education": {"degree": "B.Tech", "field": "Computer Science", "institution": "Coastal Engineering College", "year": 2020},
        "experience": {"title": "Machine Learning Engineer", "company": "Meridian Labs", "start": "2020-06", "end": "present",
                       "responsibilities": "Trained machine learning models in Python and evaluated them with SQL-based analytics."},
        "skills": ["Python", "Machine Learning", "SQL", "Docker", "PyTorch"],
        "certifications": ["Cloud Practitioner Certificate"],
        "projects": [{"title": "Demand Forecasting", "description": "Developed a forecasting service for retail demand.", "skills": ["Python", "Machine Learning", "PyTorch"]}],
        "links": ["GitHub: https://example.test/priya"],
    },
    {
        "id": "C03_Rohan_Das", "name": "Rohan Das", "email": "rohan.das@example.test",
        "phone": "+91 99001 33003", "location": "Kolkata, India",
        "education": {"degree": "M.Sc.", "field": "Statistics", "institution": "Eastern State University", "year": 2021},
        "experience": {"title": "Data Scientist", "company": "RetailIQ", "start": "2022-01", "end": "present",
                       "responsibilities": "Built ML prototypes with Python and SQL; containerized inference jobs with Docker."},
        "skills": ["ML", "Python", "SQL", "Docker", "PyTorch", "k8s"],
        "certifications": [],
        "projects": [{"title": "Product Classifier", "description": "Classified catalog items with supervised learning.", "skills": ["ML", "Python", "PyTorch"]}],
        "links": [],
    },
    {
        "id": "C04_Sneha_Iyer", "name": "Sneha Iyer", "email": "sneha.iyer@example.test",
        "phone": "+91 97311 44004", "location": "Pune, India",
        "education": {"degree": "B.E.", "field": "Information Technology", "institution": "Deccan Technical University", "year": 2021},
        "experience": {"title": "Applied Machine Learning Engineer", "company": "Convo Systems", "start": "2022-06", "end": "present",
                       "responsibilities": "Shipped machine learning and NLP services with Python, SQL, Docker, and PyTorch."},
        "skills": ["Python", "Machine Learning", "SQL", "Docker", "PyTorch", "AWS"],
        "certifications": [],
        "projects": [{"title": "Support Intent Model", "description": "Delivered a natural-language intent classifier.", "skills": ["Python", "Machine Learning", "PyTorch"]}],
        "links": ["Portfolio: https://example.test/sneha"],
    },
    {
        "id": "C05_Karthik_Rao", "name": "Karthik Rao", "email": "karthik.rao@example.test",
        "phone": "+91 98200 55005", "location": "Hyderabad, India",
        "education": {"degree": "B.Tech", "field": "Information Technology", "institution": "Deccan Technical University", "year": 2018},
        "experience": {"title": "Backend Engineer", "company": "PayStack India", "start": "2018-01", "end": "present",
                       "responsibilities": "Maintained payment APIs and relational database services for merchant transactions."},
        "skills": ["Python", "SQL", "Docker", "AWS", "Java", "JavaScript"],
        "certifications": ["AWS Certified Developer"],
        "projects": [{"title": "Payment Reconciliation", "description": "Built an auditable transaction reconciliation API.", "skills": ["Python", "SQL", "AWS"]}],
        "links": [],
    },
    {
        "id": "C06_Ananya_Singh", "name": "Ananya Singh", "email": "ananya.singh@example.test",
        "phone": "+91 97400 10006", "location": "Jaipur, India",
        "education": {"degree": "B.Sc.", "field": "Computer Science", "institution": "Desert State University", "year": 2024},
        "experience": {"title": "Junior Machine Learning Engineer", "company": "SignalWorks", "start": "2024-01", "end": "present",
                       "responsibilities": "Prepared Python datasets and evaluated machine learning experiments for forecasting."},
        "skills": ["Python", "Machine Learning", "SQL", "AWS"],
        "certifications": [],
        "projects": [{"title": "Forecasting Notebook", "description": "Compared baseline forecasting models on public data.", "skills": ["Python", "Machine Learning"]}],
        "links": [],
    },
    {
        "id": "C07_Vikram_Patel", "name": "Vikram Patel", "email": "vikram.patel@example.test",
        "phone": "+91 97900 77007", "location": "Bengaluru, India",
        "education": {"degree": "M.Tech", "field": "Artificial Intelligence", "institution": "National Computing University", "year": 2019},
        "experience": {"title": "Senior Machine Learning Engineer", "company": "Finlytics", "start": "2019-01", "end": "present",
                       "responsibilities": "Built machine learning services in Python, SQL, Docker, and PyTorch for risk scoring."},
        "skills": ["Python", "Machine Learning", "SQL", "Docker", "AWS", "PyTorch", "Kubernetes"],
        "certifications": ["AWS Solutions Architect Associate"],
        "projects": [{"title": "Risk Scoring Service", "description": "Deployed a monitored credit risk model.", "skills": ["Python", "Machine Learning", "AWS"]}],
        "links": ["LinkedIn: https://example.test/in/vikram"],
    },
    {
        "id": "C08_Meera_Joshi", "name": "Meera Joshi", "email": "meera.joshi@example.test",
        "phone": "+91 98330 88008", "location": "Mumbai, India",
        "education": {"degree": "B.Com.", "field": "Commerce", "institution": "Western City University", "year": 2020},
        "experience": {"title": "Data Analyst", "company": "TradeWorks", "start": "2021-05", "end": "present",
                       "responsibilities": "Prepared monthly sales reports and reconciled spreadsheet records for operations."},
        "skills": ["Python", "SQL", "Excel", "Tableau"],
        "certifications": [],
        "projects": [{"title": "Sales Reporting", "description": "Automated a recurring management report.", "skills": ["SQL", "Tableau"]}],
        "links": [],
    },
    {
        "id": "C09_Arjun_Reddy", "name": "Arjun Reddy", "email": None,
        "phone": "+91 98888 99009", "location": "Hyderabad, India",
        "education": {"degree": "B.Tech", "field": "Computer Science", "institution": "South City Institute", "year": 2020},
        "experience": {"title": "Machine Learning Engineer", "company": "VisionWorks", "start": "2020-02", "end": "present",
                       "responsibilities": "Developed machine learning pipelines with Python, SQL, Docker, and PyTorch."},
        "skills": ["Python", "Machine Learning", "SQL", "Docker", "PyTorch"],
        "certifications": [],
        "projects": [{"title": "Image Triage", "description": "Built an image classification service for review queues.", "skills": ["Python", "Machine Learning", "PyTorch"]}],
        "links": [],
    },
    {
        "id": "C10_Divya_Menon", "name": "Divya Menon", "email": "divya.menon@example.test",
        "phone": "+91 97400 10010", "location": "Kochi, India",
        "education": {"degree": "B.E.", "field": "Computer Science", "institution": "Coastal Engineering College", "year": 2025},
        "experience": {"title": "Machine Learning Engineer", "company": "Independent Projects", "start": None, "end": None,
                       "responsibilities": "Prototyped machine learning workflows in Python and SQL."},
        "skills": ["Python", "Machine Learning", "SQL", "Docker", "AWS"],
        "certifications": [],
        "projects": [{"title": "Text Categorizer", "description": "Created a small text classification proof of concept.", "skills": ["Python", "Machine Learning"]}],
        "links": [],
    },
    {
        "id": "C11_Rahul_Khanna", "name": "Rahul Khanna", "email": "rahul.khanna@example.test",
        "phone": "+91 98100 11011", "location": "Gurugram, India",
        "education": {"degree": "MBA", "field": "Marketing", "institution": "Metro Business School", "year": 2018},
        "experience": {"title": "Retail Cashier", "company": "CityMart", "start": "2019-02", "end": "present",
                       "responsibilities": "Processed customer purchases, balanced tills, and assisted shoppers."},
        "skills": None,
        "certifications": [],
        "projects": [],
        "links": [],
    },
    {
        "id": "C12_Fatima_Sheikh", "name": "Fatima Sheikh", "email": "fatima.sheikh@example.test",
        "phone": "+91 98765 12012", "location": "Lucknow, India",
        "education": {"degree": "Diploma", "field": "Culinary Arts", "institution": "Regional Hospitality Institute", "year": 2018},
        "experience": {"title": "Head Chef", "company": "Saffron Table", "start": "2018-04", "end": "present",
                       "responsibilities": "Planned menus, managed kitchen shifts, and maintained food-safety logs."},
        "skills": ["Food Safety", "Menu Planning", "Team Management"],
        "certifications": ["Food Safety Certificate"],
        "projects": [],
        "links": [],
    },
    {
        "id": "C13_Suresh_Kumar", "name": "Suresh Kumar", "email": "suresh.kumar@example.test",
        "phone": "+91 99620 13013", "location": "Chennai, India",
        "education": {"degree": "B.E.", "field": "Mechanical Engineering", "institution": "South City Institute", "year": 2017},
        "experience": {"title": "Retail Operations Manager", "company": "MarketSquare", "start": "2017-06", "end": "present",
                       "responsibilities": "Managed store schedules, inventory counts, and supplier coordination."},
        "skills": ["Excel", "SQL", "Communication", "Python"],
        "certifications": [],
        "projects": [{"title": "Inventory Workbook", "description": "Created a spreadsheet for weekly stock counts.", "skills": ["Excel"]}],
        "links": [],
    },
    {
        "id": "C14_Neha_Gupta", "name": "Neha Gupta", "email": "neha.gupta@example.test",
        "phone": "+91 98222 14014", "location": "Noida, India",
        "education": {"degree": "B.Sc.", "field": "Information Systems", "institution": "Northern State University", "year": 2022},
        "experience": {"title": "IT Support Analyst", "company": "Helpdesk One", "start": "2023-01", "end": "present",
                       "responsibilities": "Resolved desktop setup requests and documented support tickets."},
        "skills": ["Python [basic exposure]", "Machine Learning [read-only familiarity]", "SQL [coursework]", "Docker [theoretical familiarity]"],
        "certifications": [],
        "projects": [],
        "links": [],
    },
    {
        "id": "C15_Imran_Qureshi", "name": "Imran Qureshi", "email": "imran.qureshi@example.test",
        "phone": "+91 98111 15015", "location": "Noida, India",
        "education": {"degree": "B.Tech", "field": "Computer Science", "institution": "Northern State University", "year": 2021},
        "experience": {"title": "Sales Development Associate", "company": "CloudReach", "start": "2022-02", "end": "present",
                       "responsibilities": "Qualified sales leads and maintained account notes in the CRM."},
        "skills": ["Python [heard of]", "ML [keyword only]", "SQL [basic exposure]", "Docker [coursework]", "AWS [theoretical familiarity]"],
        "certifications": [],
        "projects": [],
        "links": [],
    },
]

JD_V1 = """Job Title: Machine Learning Engineer
Domain: Machine Learning
Must-have skills: Python, Machine Learning, SQL, Docker
Nice-to-have skills: PyTorch, AWS
Minimum experience years: 3
Education: Bachelor's
"""

JD_V2 = """Job Title: Machine Learning Engineer — Cloud Platform
Domain: Machine Learning
Must-have skills: Python, Machine Learning, SQL, Docker, AWS
Nice-to-have skills: PyTorch, Kubernetes
Minimum experience years: 5
Education: Bachelor's
"""

# Independent expected ordering; evaluation compares measured ranking to this list.
REFERENCE_RANKING = [
    "C01_Aarav_Mehta", "C07_Vikram_Patel", "C04_Sneha_Iyer", "C02_Priya_Nair",
    "C09_Arjun_Reddy", "C03_Rohan_Das", "C06_Ananya_Singh", "C10_Divya_Menon",
    "C05_Karthik_Rao", "C08_Meera_Joshi", "C14_Neha_Gupta", "C15_Imran_Qureshi",
    "C13_Suresh_Kumar", "C12_Fatima_Sheikh", "C11_Rahul_Khanna",
]


def _month_difference(start: str, end: str) -> int:
    sy, sm = map(int, start.split("-"))
    if end == "present":
        ey, em = REFERENCE_MONTH
    else:
        ey, em = map(int, end.split("-"))
    return max(0, ey * 12 + em - (sy * 12 + sm))


def _resume_text(candidate: dict) -> str:
    lines = [f"Name: {candidate['name']}"]
    for field in ("email", "phone", "location"):
        if candidate[field]:
            lines.append(f"{field.title()}: {candidate[field]}")
    lines.extend(["", "EDUCATION"])
    education = candidate["education"]
    lines.append(f"Degree: {education['degree']} | Field: {education['field']} | Institution: {education['institution']} | Year: {education['year']}")
    lines.extend(["", "EXPERIENCE"])
    job = candidate["experience"]
    dates = f"{job['start']} to {job['end']}" if job["start"] and job["end"] else "Undated"
    lines.append(f"Title: {job['title']} | Company: {job['company']} | Dates: {dates} | Responsibilities: {job['responsibilities']}")
    if candidate["skills"] is not None:
        lines.extend(["", "SKILLS"])
        lines.append(", ".join(candidate["skills"]) if candidate["skills"] else "None listed")
    if candidate["certifications"]:
        lines.extend(["", "CERTIFICATIONS"])
        lines.extend(f"- {item}" for item in candidate["certifications"])
    if candidate["projects"]:
        lines.extend(["", "PROJECTS"])
        for project in candidate["projects"]:
            lines.append(f"Title: {project['title']} | Description: {project['description']} | Skills: {', '.join(project['skills'])}")
    if candidate["links"]:
        lines.extend(["", "LINKS", *candidate["links"]])
    return "\n".join(lines) + "\n"


def _write_document(path: Path, text: str):
    if path.suffix == ".txt":
        path.write_text(text, encoding="utf-8")
    elif path.suffix == ".docx":
        from docx import Document
        document = Document()
        for line in text.splitlines():
            document.add_paragraph(line)
        document.save(str(path))
    elif path.suffix == ".pdf":
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        page = canvas.Canvas(str(path), pagesize=letter)
        y = 750
        for line in text.splitlines():
            if y < 55:
                page.showPage()
                y = 750
            page.setFont("Helvetica", 9)
            page.drawString(40, y, line[:120])
            y -= 14
        page.save()


def _expected(candidate: dict) -> dict:
    job = candidate["experience"]
    duration = _month_difference(job["start"], job["end"]) if job["start"] and job["end"] else None
    experiences = [{
        "title": job["title"], "company": job["company"], "start": job["start"], "end": job["end"],
        "duration_months": duration, "responsibilities": [job["responsibilities"]],
    }]
    total = round(duration / 12, 2) if duration is not None else None
    skills = sorted({normalize_skill(value.split("[", 1)[0].strip()) for value in (candidate["skills"] or [])})
    projects = [{"title": item["title"], "description": item["description"],
                 "skills": [normalize_skill(skill) for skill in item["skills"]]} for item in candidate["projects"]]
    return {
        "name": candidate["name"], "email": candidate["email"], "phone": candidate["phone"],
        "location": candidate["location"],
        "education": [{**candidate["education"]}],
        "experience": experiences,
        "total_experience_years": total, "skills": skills,
        "certifications": sorted(candidate["certifications"]),
        "projects": projects,
        "links": [{"url": link.split(":", 1)[1].strip(), "kind": link.split(":", 1)[0]} for link in candidate["links"]],
    }


def generate(root: Path = ROOT):
    resumes = root / "resumes"
    resumes.mkdir(parents=True, exist_ok=True)
    extensions = [".txt", ".docx", ".pdf"] * 5
    for candidate, extension in zip(CANDIDATES, extensions):
        _write_document(resumes / f"{candidate['id']}{extension}", _resume_text(candidate))
    (root / "jd.txt").write_text(JD_V1, encoding="utf-8")
    (root / "jd_v2.txt").write_text(JD_V2, encoding="utf-8")

    truth_candidates = {}
    for candidate in CANDIDATES:
        expected = _expected(candidate)
        skills = {normalize_skill(value.split("[", 1)[0].strip()): value for value in (candidate["skills"] or [])}
        matched = []
        for skill in ("Python", "Machine Learning", "SQL", "Docker", "PyTorch", "AWS"):
            raw = skills.get(normalize_skill(skill))
            if raw and not any(word in raw.casefold() for word in
                               ("basic", "familiar", "exposure", "coursework", "read-only", "theoretical", "heard of", "keyword")):
                matched.append(normalize_skill(skill))
        missing = []
        if not candidate["email"]:
            missing.append("email")
        if not candidate["experience"]["start"] or not candidate["experience"]["end"]:
            missing.append("experience_dates")
        if not candidate["skills"]:
            missing.append("skills")
        ambiguous = ["experience_dates"] if "experience_dates" in missing else []
        truth_candidates[candidate["id"]] = {
            "expected_extraction": expected, "matched_skills": sorted(set(matched)),
            "missing_fields": missing, "ambiguous_fields": ambiguous,
        }
    truth = {"jd_id": "jd_v1", "candidates": truth_candidates,
             "reference_ranking": REFERENCE_RANKING}
    (root / "ground_truth.json").write_text(json.dumps(truth, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated {len(CANDIDATES)} resumes (5 TXT, 5 DOCX, 5 PDF), jd.txt, jd_v2.txt, and ground_truth.json")


if __name__ == "__main__":
    generate()
