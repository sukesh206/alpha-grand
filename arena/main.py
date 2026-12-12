"""Resume screening CLI.

  python main.py                                   # screen with jd_v1, then rerank with jd_v2
  python main.py --jd jds/jd_v1.json --rerank-jd jds/jd_v3_data_analyst.txt
  python main.py --new-required "python,llm,aws" --new-min-years 5     # live requirement change
"""
import argparse
import csv
import json
import os

from agents import ScreeningSystem, compare_rankings, load_jd, revise_jd


def write_outputs(out_dir, jd, ranking, reports):
    os.makedirs(os.path.join(out_dir, "reports"), exist_ok=True)
    with open(os.path.join(out_dir, "ranking.json"), "w", encoding="utf-8") as f:
        json.dump(ranking, f, indent=2)
    with open(os.path.join(out_dir, "ranking.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "candidate_id", "name", "score", "tier", "matched_required",
                    "missing_required", "matched_preferred", "total_years", "relevant_years"])
        for e in ranking:
            w.writerow([e["rank"], e["candidate_id"], e["name"], e["score"], e["tier"],
                        "; ".join(e["matched_required"]), "; ".join(e["missing_required"]),
                        "; ".join(e["matched_preferred"]), e["total_years"], e["relevant_years"]])
    lines = [f"# Ranking: {jd['title']}", "",
             f"Required: {', '.join(jd['required_skills'])}  |  Preferred: {', '.join(jd['preferred_skills'])}  |  "
             f"Min experience: {jd['min_years_experience']} yrs", "",
             "| Rank | Candidate | Score | Tier | Required matched | Missing required |", "|---|---|---|---|---|---|"]
    for e in ranking:
        n_req = len(e["matched_required"]) + len(e["missing_required"])
        lines.append(f"| {e['rank']} | {e['name']} | {e['score']} | {e['tier']} | "
                     f"{len(e['matched_required'])}/{n_req} | {', '.join(e['missing_required']) or '-'} |")
    for cid, text in reports.items():
        with open(os.path.join(out_dir, "reports", f"{cid}.md"), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(out_dir, "ranking.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def print_table(ranking, profiles):
    print(f"{'#':>2}  {'Candidate':<16}{'Score':>6}  {'Tier':<14}{'Req':>5}  Missing info")
    for e in ranking:
        n_req = len(e["matched_required"]) + len(e["missing_required"])
        miss = ", ".join(profiles[e["candidate_id"]]["missing_fields"]) or "-"
        print(f"{e['rank']:>2}  {e['name']:<16}{e['score']:>6}  {e['tier']:<14}"
              f"{len(e['matched_required'])}/{n_req:<3}  {miss}")


def split(v):
    return [s.strip() for s in v.split(",") if s.strip()] if v else None


def main():
    ap = argparse.ArgumentParser(description="Multi-agent resume screening")
    ap.add_argument("--resumes", default="resumes")
    ap.add_argument("--jd", default="jds/jd_v1.json")
    ap.add_argument("--rerank-jd", help="a changed JD file (.json or .txt) to rerank with")
    ap.add_argument("--new-required", help="comma-separated required skills for a revised JD")
    ap.add_argument("--new-preferred", help="comma-separated preferred skills for a revised JD")
    ap.add_argument("--new-min-years", type=float)
    ap.add_argument("--out", default="output")
    a = ap.parse_args()

    system = ScreeningSystem(a.resumes)
    profiles = system.ingest()
    print(f"[Extraction Agent] parsed {len(profiles)} resumes")

    jd = load_jd(a.jd)
    ranking, reports = system.screen(jd)
    write_outputs(os.path.join(a.out, jd["id"]), jd, ranking, reports)
    print(f"\n=== {jd['title']} ({jd['id']}) ===")
    print_table(ranking, profiles)

    overrides = a.new_required or a.new_preferred or a.new_min_years is not None
    rerank_jd = None
    if a.rerank_jd:
        rerank_jd = load_jd(a.rerank_jd)
    elif overrides:
        rerank_jd = revise_jd(jd, split(a.new_required), split(a.new_preferred), a.new_min_years)
    elif a.jd == "jds/jd_v1.json" and os.path.exists("jds/jd_v2.json"):
        rerank_jd = load_jd("jds/jd_v2.json")

    if rerank_jd:
        # Extraction is NOT repeated: only matching -> ranking -> reports re-run.
        new_ranking, new_reports = system.screen(rerank_jd)
        write_outputs(os.path.join(a.out, rerank_jd["id"]), rerank_jd, new_ranking, new_reports)
        with open(os.path.join(a.out, "rerank_comparison.md"), "w", encoding="utf-8") as f:
            f.write(compare_rankings(ranking, new_ranking, jd, rerank_jd))
        print(f"\n=== RERANK with changed requirements: {rerank_jd['title']} ===")
        print_table(new_ranking, profiles)
        print(f"\nComparison written to {a.out}/rerank_comparison.md")
    print(f"Reports and rankings written under {a.out}/")


if __name__ == "__main__":
    main()
