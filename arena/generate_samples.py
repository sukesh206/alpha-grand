"""Creates the sample dataset: 15 resumes, 3 job descriptions, and a hand-made
ground truth (extraction fields, skills, missing fields, reference rankings).
Run once:  python generate_samples.py"""
import json
import os

from skills_taxonomy import TAXONOMY

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PRESENT = (2026, 12)
BULLETS = ["Owned end-to-end delivery of key product features",
           "Collaborated with cross-functional teams to meet quarterly goals",
           "Mentored new joiners and documented team processes"]

# (title, company, (start_year, start_month), (end_year, end_month) or None for present)
CANDS = [
    dict(id="C01", name="Aarav Mehta", email="aarav.mehta@mail.com", phone="+91 98450 11001",
         location="Bengaluru, India",
         edu=("M.Tech", "Computer Science", "IISc Bengaluru", 2019, 3),
         jobs=[("Senior Machine Learning Engineer", "Finlytics", (2022, 1), None),
               ("Machine Learning Engineer", "DataNova", (2019, 6), (2021, 12))],
         skills=["python", "machine learning", "sql", "git", "docker", "pytorch", "nlp", "aws", "kubernetes", "llm"],
         certs=["AWS Certified Solutions Architect"], projects=["Document question answering platform"],
         summary="Results-oriented engineer who ships dependable production systems."),
    dict(id="C02", name="Priya Nair", email="priya.nair@mail.com", phone="+91 98860 22002",
         location="Chennai, India",
         edu=("B.Tech", "Computer Science and Engineering", "NIT Trichy", 2020, 2),
         jobs=[("Machine Learning Engineer", "Zenith Labs", (2022, 8), None),
               ("Junior Data Scientist", "Insightly", (2021, 1), (2022, 7))],
         skills=["python", "machine learning", "sql", "git", "docker", "pytorch", "nlp", "aws"],
         certs=[], projects=[], summary="Engineer focused on turning data into dependable products."),
    dict(id="C03", name="Rohan Das", email="rohan.das@mail.com", phone="+91 99001 33003",
         location="Kolkata, India",
         edu=("M.Sc", "Statistics", "Presidency University", 2019, 3),
         jobs=[("Senior Data Scientist", "RetailIQ", (2025, 1), None),
               ("Data Scientist", "RetailIQ", (2020, 3), (2024, 12))],
         skills=["python", "machine learning", "sql", "git", "scikit-learn", "tensorflow", "tableau"],
         certs=[], projects=[], summary="Analytical thinker with a strong statistics background."),
    dict(id="C04", name="Sneha Iyer", email="sneha.iyer@mail.com", phone="+91 97311 44004",
         location="Pune, India",
         edu=("B.E.", "Computer Science", "PICT Pune", 2021, 2),
         jobs=[("AI Engineer", "Convo Systems", (2023, 6), None),
               ("Software Engineer", "Convo Systems", (2021, 7), (2023, 5))],
         skills=["python", "machine learning", "sql", "git", "docker", "llm", "langchain", "aws", "nlp"],
         certs=[], projects=["Customer support assistant for enterprise clients"],
         summary="Builder of conversational products for enterprise customers."),
    dict(id="C05", name="Karthik Rao", email="karthik.rao@mail.com", phone="+91 98200 55005",
         location="Hyderabad, India",
         edu=("B.Tech", "Information Technology", "JNTU Hyderabad", 2018, 2),
         jobs=[("Backend Developer", "PayStack India", (2019, 1), None)],
         skills=["python", "django", "sql", "git", "docker", "kubernetes", "aws", "ci/cd"],
         certs=[], projects=[], summary="Backend specialist who cares about reliability and performance."),
    dict(id="C06", name="Ananya Singh", email="ananya.singh@mail.com", phone="+91 96200 66006",
         location="Delhi, India",
         edu=("B.Tech", "Computer Science", "DTU Delhi", 2026, 2),
         jobs=[("Machine Learning Intern", "Startup Studio", (2026, 6), None)],
         skills=["python", "machine learning", "sql", "git"],
         certs=[], projects=["Student attendance tracker"], summary="Recent graduate eager to learn."),
    dict(id="C07", name="Vikram Patel", email="vikram.patel@mail.com", phone="+91 98980 77007",
         location="Ahmedabad, India",
         edu=("B.Sc", "Computer Science", "Gujarat University", 2017, 2),
         jobs=[("DevOps Engineer", "CloudBridge", (2018, 9), None)],
         skills=["docker", "kubernetes", "aws", "terraform", "git", "python", "ci/cd"],
         certs=["Certified Kubernetes Administrator"], projects=[],
         summary="Infrastructure engineer who automates everything."),
    dict(id="C08", name="Meera Joshi", email="meera.joshi@mail.com", phone="+91 98330 88008",
         location="Mumbai, India",
         edu=("B.Com", "Commerce", "Mumbai University", 2020, 2),
         jobs=[("Data Analyst", "TradeWorks", (2021, 5), None)],
         skills=["sql", "python", "excel", "tableau", "git"],
         certs=[], projects=[], summary="Analyst who turns numbers into clear stories."),
    dict(id="C09", name="Arjun Reddy", email=None, phone=None, location="Hyderabad, India",
         edu=None,
         jobs=[("Machine Learning Engineer", "VisionWorks", (2022, 4), None)],
         skills=["python", "machine learning", "sql", "docker", "pytorch", "git"],
         certs=[], projects=[], summary="Engineer with a track record of delivering models to production."),
    dict(id="C10", name="Divya Menon", email="divya.menon@mail.com", phone="+91 97400 10010",
         location="Kochi, India",
         edu=("B.E.", "Computer Science", "CUSAT Kochi", 2026, 2),
         jobs=[],
         skills=["python", "machine learning", "nlp", "pytorch"],
         certs=[], projects=["Sentiment classification of product reviews", "Resume parser prototype"],
         summary="Fresh graduate with hands-on academic projects."),
    dict(id="C11", name="Rahul Khanna", email="rahul.khanna@mail.com", phone="+91 98100 11011",
         location="Gurugram, India",
         edu=("MBA", "Marketing", "IMT Ghaziabad", 2018, 3),
         jobs=[("Marketing Manager", "BrandLoop", (2019, 2), None)],
         skills=["seo", "content marketing", "google analytics", "excel", "team management"],
         certs=["Google Analytics Certified"], projects=[],
         summary="Marketing leader driving brand growth and audience engagement."),
    dict(id="C12", name="Fatima Sheikh", email="fatima.sheikh@mail.com", phone="+91 98765 12012",
         location="Lucknow, India",
         edu=("Diploma", "Culinary Arts", "IHM Lucknow", 2018, 1),
         jobs=[("Head Chef", "Saffron Table", (2023, 1), None),
               ("Sous Chef", "Saffron Table", (2018, 4), (2022, 12))],
         skills=["food safety", "menu planning", "team management"],
         certs=["ServSafe Food Handler"], projects=[],
         summary="Creative chef passionate about regional cuisine."),
    dict(id="C13", name="Suresh Kumar", email="suresh.kumar@mail.com", phone="+91 99620 13013",
         location="Chennai, India",
         edu=("B.E.", "Computer Science", "Anna University", 2019, 2),
         jobs=[("Java Developer", "BankTech", (2020, 6), None)],
         skills=["java", "spring", "sql", "git", "docker", "aws"],
         certs=[], projects=[], summary="Enterprise developer building banking platforms."),
    dict(id="C14", name="Neha Gupta", email="neha.gupta@mail.com", phone=None, location=None,
         edu=("PhD", "Computational Linguistics", "IIIT Hyderabad", 2025, 4),
         jobs=[("NLP Researcher", "LangLab", (2025, 1), None),
               ("Research Intern", "LangLab", (2024, 1), (2024, 12))],
         skills=["python", "pytorch", "nlp", "llm", "machine learning", "git"],
         certs=[], projects=["Open-source benchmark for low-resource languages"],
         summary="Researcher exploring how machines understand human language."),
    dict(id="C15", name="Imran Qureshi", email="imran.qureshi@mail.com", phone="+91 98111 15015",
         location="Noida, India",
         edu=("B.Tech", "Computer Science", "AKTU Lucknow", 2021, 2),
         jobs=[("Full Stack Developer", "ShopSphere", (2022, 2), None)],
         skills=["javascript", "react", "nodejs", "sql", "git", "docker", "aws"],
         certs=[], projects=[], summary="Web developer building fast and accessible storefronts."),
]

# Hand-defined reference rankings (best -> worst), by recruiter-style judgement.
REF_V1 = ["C01", "C02", "C04", "C09", "C03", "C14", "C05", "C06", "C10",
          "C07", "C08", "C13", "C15", "C11", "C12"]
REF_V2 = ["C01", "C04", "C05", "C07", "C02", "C09", "C14", "C13", "C15",
          "C03", "C08", "C06", "C10", "C11", "C12"]

JD_V1 = {
    "title": "Machine Learning Engineer",
    "description": "Build and deploy ML models and NLP features for our product. 3+ years experience, "
                   "Python and SQL, containerised deployments.",
    "required_skills": ["python", "machine learning", "sql", "git", "docker"],
    "preferred_skills": ["pytorch", "nlp", "aws", "kubernetes", "llm"],
    "min_years_experience": 3, "min_education": "bachelor",
    "relevant_titles": ["machine learning", "ml", "ai", "data scientist", "nlp", "research"],
}
JD_V2 = {
    "title": "LLM Platform Engineer",
    "description": "REQUIREMENTS CHANGED: now a cloud-heavy role operating LLM services. 4+ years experience.",
    "required_skills": ["python", "llm", "aws", "kubernetes", "docker"],
    "preferred_skills": ["pytorch", "sql", "machine learning", "git"],
    "min_years_experience": 4, "min_education": "bachelor",
    "relevant_titles": ["machine learning", "ai", "llm", "devops", "cloud", "platform", "backend"],
}
JD_V3_TXT = """Title: Data Analyst
Required skills: sql, python, excel, tableau
Preferred skills: git, machine learning
Min experience: 2 years
Min education: bachelor
Relevant titles: data analyst, analyst, data scientist
"""


def alias(skill, idx):
    names = TAXONOMY[skill]
    return names[(idx + len(skill)) % len(names)]


def render(i, c):
    alt = i % 2 == 0
    L = [c["name"]]
    if c["email"]:
        L.append(f"Email: {c['email']}")
    if c["phone"]:
        L.append(f"Phone: {c['phone']}")
    if c["location"]:
        L.append(f"Location: {c['location']}")
    L += ["", "SUMMARY", c["summary"], ""]
    if c["jobs"]:
        L.append("WORK EXPERIENCE" if alt else "EXPERIENCE")
        for title, comp, s, e in c["jobs"]:
            end = "Present" if e is None else f"{MON[e[1] - 1]} {e[0]}"
            L.append(f"{title} | {comp} | {MON[s[1] - 1]} {s[0]} - {end}")
            L += [f"- {b}" for b in BULLETS[:2]]
        L.append("")
    if c["edu"]:
        d, f, sch, y, _ = c["edu"]
        L += ["EDUCATION", f"{d} in {f} | {sch} | {y}", ""]
    L += ["TECHNICAL SKILLS" if alt else "SKILLS",
          ", ".join(alias(s, i) for s in c["skills"]), ""]
    if c["certs"]:
        L += ["CERTIFICATIONS"] + [f"- {x}" for x in c["certs"]] + [""]
    if c["projects"]:
        L += ["PROJECTS"] + [f"- {x}" for x in c["projects"]] + [""]
    return "\n".join(L)


def months(job):
    _, _, s, e = job
    e = e or PRESENT
    return (e[0] * 12 + e[1]) - (s[0] * 12 + s[1])


def main():
    os.makedirs("resumes", exist_ok=True)
    os.makedirs("jds", exist_ok=True)
    truth = {"candidates": {}, "rankings": {"jd_v1": [], "jd_v2": []}}
    stems = {}
    for i, c in enumerate(CANDS):
        stem = f"{c['id']}_{c['name'].replace(' ', '_')}"
        stems[c["id"]] = stem
        with open(f"resumes/{stem}.txt", "w", encoding="utf-8") as f:
            f.write(render(i, c))
        missing = [k for k, v in [("email", c["email"]), ("phone", c["phone"]), ("location", c["location"]),
                                  ("education", c["edu"]), ("experience", c["jobs"]),
                                  ("skills", c["skills"])] if not v]
        truth["candidates"][stem] = {
            "name": c["name"], "email": c["email"], "phone": c["phone"], "location": c["location"],
            "total_years": round(sum(months(j) for j in c["jobs"]) / 12, 1),
            "highest_education_level": c["edu"][4] if c["edu"] else 0,
            "num_jobs": len(c["jobs"]), "skills": sorted(c["skills"]), "missing_fields": missing,
        }
    truth["rankings"]["jd_v1"] = [stems[x] for x in REF_V1]
    truth["rankings"]["jd_v2"] = [stems[x] for x in REF_V2]
    with open("ground_truth.json", "w", encoding="utf-8") as f:
        json.dump(truth, f, indent=2)
    for name, jd in (("jd_v1", JD_V1), ("jd_v2", JD_V2)):
        with open(f"jds/{name}.json", "w", encoding="utf-8") as f:
            json.dump(jd, f, indent=2)
    with open("jds/jd_v3_data_analyst.txt", "w", encoding="utf-8") as f:
        f.write(JD_V3_TXT)
    print(f"Wrote {len(CANDS)} resumes, 3 JDs and ground_truth.json")


if __name__ == "__main__":
    main()
