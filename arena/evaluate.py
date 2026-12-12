"""Scores the system on the five judging criteria against ground_truth.json.
Usage: python evaluate.py [--resumes resumes] [--truth ground_truth.json]"""
import argparse
import json
import re

from agents import ScreeningSystem, load_jd


def spearman(ref, got):
    pos = {c: i for i, c in enumerate(got)}
    n = len(ref)
    d2 = sum((i - pos[c]) ** 2 for i, c in enumerate(ref))
    return 1 - 6 * d2 / (n * (n * n - 1))


def kendall(ref, got):
    pos = {c: i for i, c in enumerate(got)}
    conc = disc = 0
    for i in range(len(ref)):
        for j in range(i + 1, len(ref)):
            if pos[ref[i]] < pos[ref[j]]:
                conc += 1
            else:
                disc += 1
    return (conc - disc) / (conc + disc)


def fact(report, label):
    m = re.search(rf"^- {re.escape(label)}: (.*)$", report, re.M)
    return m.group(1).strip() if m else None


def as_set(v):
    return set() if v in (None, "none") else {s.strip() for s in v.split(",")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resumes", default="resumes")
    ap.add_argument("--truth", default="ground_truth.json")
    a = ap.parse_args()
    truth = json.load(open(a.truth, encoding="utf-8"))
    T = truth["candidates"]
    system = ScreeningSystem(a.resumes)
    P = system.ingest()

    # 1. Information extraction accuracy (field-level exact match)
    ok = tot = 0
    wrong = []
    for cid, t in T.items():
        p = P[cid]
        checks = {
            "name": p["name"] == t["name"], "email": p["email"] == t["email"],
            "phone": p["phone"] == t["phone"], "location": p["location"] == t["location"],
            "total_years": abs(p["total_years"] - t["total_years"]) <= 0.1,
            "education_level": p["highest_education_level"] == t["highest_education_level"],
            "num_jobs": len(p["experience"]) == t["num_jobs"],
        }
        for k, v in checks.items():
            tot += 1
            ok += v
            if not v:
                wrong.append(f"{cid}.{k}")
    print(f"1. Information extraction accuracy : {ok}/{tot} = {ok / tot:.1%}")
    if wrong:
        print("   mismatches:", ", ".join(wrong))

    # 2. Skill matching precision / recall (micro-averaged)
    tp = fp = fn = 0
    for cid, t in T.items():
        got, exp = set(P[cid]["skills"]), set(t["skills"])
        tp += len(got & exp)
        fp += len(got - exp)
        fn += len(exp - got)
    prec, rec = tp / (tp + fp), tp / (tp + fn)
    print(f"2. Skill precision / recall / F1   : {prec:.1%} / {rec:.1%} / {2 * prec * rec / (prec + rec):.1%}")

    # 4. Missing-information detection
    tp = fp = fn = exact = 0
    for cid, t in T.items():
        got, exp = set(P[cid]["missing_fields"]), set(t["missing_fields"])
        tp += len(got & exp)
        fp += len(got - exp)
        fn += len(exp - got)
        exact += got == exp
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    print(f"4. Missing-info precision / recall : {prec:.1%} / {rec:.1%}  "
          f"(candidates fully correct: {exact}/{len(T)})")

    # 3 & 5. Ranking accuracy and report correctness, per JD
    for key in ("jd_v1", "jd_v2"):
        jd = load_jd(f"jds/{key}.json")
        ranking, reports = system.screen(jd)
        got = [e["candidate_id"] for e in ranking]
        ref = truth["rankings"][key]
        exact_pos = sum(g == r for g, r in zip(got, ref))
        top3 = len(set(got[:3]) & set(ref[:3]))
        print(f"3. Ranking [{key}] Spearman {spearman(ref, got):.3f} | Kendall tau {kendall(ref, got):.3f} | "
              f"top-3 overlap {top3}/3 | exact positions {exact_pos}/{len(ref)}")
        print("      system :", " ".join(c[:3] for c in got))
        print("      ref    :", " ".join(c[:3] for c in ref))

        by_id = {e["candidate_id"]: e for e in ranking}
        ok = tot = 0
        for cid, rep in reports.items():
            t, e = T[cid], by_id[cid]
            req = set(jd["required_skills"])
            checks = [
                t["name"] in rep,
                fact(rep, "Rank") == f"{e['rank']} of {len(ranking)}",
                fact(rep, "Score") == f"{e['score']}/100",
                as_set(fact(rep, "Matched required skills")) == req & set(t["skills"]),
                as_set(fact(rep, "Missing required skills")) == req - set(t["skills"]),
                as_set(fact(rep, "Missing information")) == set(t["missing_fields"]),
                (fact(rep, "Total experience") or "").startswith(
                    f"{t['total_years']} years" if "experience" not in t["missing_fields"] else "not stated"),
            ]
            tot += len(checks)
            ok += sum(checks)
        print(f"5. Report correctness [{key}]       : {ok}/{tot} = {ok / tot:.1%}")


if __name__ == "__main__":
    main()
