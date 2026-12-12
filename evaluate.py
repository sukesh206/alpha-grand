"""Ground-truth evaluation for extraction, skills, ranking, missing data, and reports."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from report_agent import ReportAgent
from schemas import CandidateProfile, JobRequirements, MatchResult, RankingEntry
from skills_taxonomy import normalize_skill

EXTRACTION_FIELDS = (
    "name", "email", "phone", "location", "education", "experience",
    "total_experience_years", "skills", "certifications", "projects", "links",
)


def _values(profile: dict, key: str):
    if key in {"skills", "certifications"}:
        return sorted(item["value"] for item in profile.get(key, []))
    if key == "education":
        return [{name: item.get(name) for name in ("degree", "field", "institution", "year")}
                for item in profile.get(key, [])]
    if key == "experience":
        return [{name: item.get(name) for name in
                 ("title", "company", "start", "end", "duration_months", "responsibilities")}
                for item in profile.get(key, [])]
    if key == "projects":
        return [{name: item.get(name) for name in ("title", "description", "skills")}
                for item in profile.get(key, [])]
    if key == "links":
        return [{name: item.get(name) for name in ("url", "kind")} for item in profile.get(key, [])]
    return profile.get(key)


def _spearman(reference: list[str], actual: list[str]) -> float:
    if len(reference) < 2:
        return 1.0
    expected_rank = {candidate: index + 1 for index, candidate in enumerate(reference)}
    actual_rank = {candidate: index + 1 for index, candidate in enumerate(actual)}
    common = [candidate for candidate in reference if candidate in actual_rank]
    if len(common) < 2:
        return 0.0
    n = len(common)
    sum_sq = sum((expected_rank[item] - actual_rank[item]) ** 2 for item in common)
    return 1.0 - 6 * sum_sq / (n * (n * n - 1))


def _kendall(reference: list[str], actual: list[str]) -> float:
    actual_rank = {candidate: index for index, candidate in enumerate(actual)}
    common = [candidate for candidate in reference if candidate in actual_rank]
    concordant = discordant = 0
    for index, first in enumerate(common):
        for second in common[index + 1:]:
            if actual_rank[first] < actual_rank[second]:
                concordant += 1
            else:
                discordant += 1
    total = concordant + discordant
    return (concordant - discordant) / total if total else 1.0


def evaluate(output_dir="output", ground_truth_path="ground_truth.json", metrics_path=None):
    output = Path(output_dir)
    truth = json.loads(Path(ground_truth_path).read_text(encoding="utf-8"))
    profiles = {item["candidate_id"]: item for item in
                json.loads((output / "candidates.json").read_text(encoding="utf-8"))}
    evaluations = {item["profile"]["candidate_id"]: item for item in
                   json.loads((output / "evaluations.json").read_text(encoding="utf-8"))}

    field_correct = field_total = 0
    for candidate_id, expected in truth["candidates"].items():
        actual = profiles.get(candidate_id, {})
        expected_profile = expected["expected_extraction"]
        for field in EXTRACTION_FIELDS:
            field_total += 1
            field_correct += _values(actual, field) == expected_profile.get(field)

    true_positive = false_positive = false_negative = 0
    for candidate_id, expected in truth["candidates"].items():
        actual = evaluations.get(candidate_id, {}).get("match", {}).get("skills", [])
        predicted = {normalize_skill(item["skill"]) for item in actual if item["status"] == "matched"}
        gold = {normalize_skill(skill) for skill in expected["matched_skills"]}
        true_positive += len(predicted & gold)
        false_positive += len(predicted - gold)
        false_negative += len(gold - predicted)
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 1.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    reference = truth["reference_ranking"]
    actual_order = [item["candidate_id"] for item in
                    sorted(evaluations.values(), key=lambda row: row["ranking"]["rank"])]
    top_n = min(3, len(reference))
    top_overlap = len(set(reference[:top_n]) & set(actual_order[:top_n])) / top_n if top_n else 1.0

    missing_tp = missing_fp = missing_fn = 0
    for candidate_id, expected in truth["candidates"].items():
        actual = set(evaluations.get(candidate_id, {}).get("match", {}).get("missing_fields", []))
        gold = set(expected["missing_fields"])
        missing_tp += len(actual & gold)
        missing_fp += len(actual - gold)
        missing_fn += len(gold - actual)
    missing_precision = missing_tp / (missing_tp + missing_fp) if missing_tp + missing_fp else 1.0
    missing_recall = missing_tp / (missing_tp + missing_fn) if missing_tp + missing_fn else 1.0

    requirements = JobRequirements.model_validate_json((output / "requirements.json").read_text(encoding="utf-8"))
    report_agent = ReportAgent()
    report_pass = report_total = 0
    for candidate_id, item in evaluations.items():
        profile = CandidateProfile.model_validate(item["profile"])
        match = MatchResult.model_validate(item["match"])
        ranking = RankingEntry.model_validate(item["ranking"])
        report_path = output / "reports" / f"{candidate_id}.md"
        report_total += 1
        valid = report_path.exists() and report_agent.consistency_check(
            report_path.read_text(encoding="utf-8"), profile, match, ranking, requirements
        )
        report_pass += bool(valid and item.get("report_consistency"))

    metrics = {
        "extraction_field_accuracy": field_correct / field_total if field_total else 0,
        "extraction_fields_correct": field_correct,
        "extraction_fields_total": field_total,
        "skill_precision": precision, "skill_recall": recall, "skill_f1": f1,
        "skill_true_positive": true_positive, "skill_false_positive": false_positive,
        "skill_false_negative": false_negative,
        "ranking_spearman": _spearman(reference, actual_order),
        "ranking_kendall_tau": _kendall(reference, actual_order),
        "ranking_top3_overlap": top_overlap,
        "missing_precision": missing_precision, "missing_recall": missing_recall,
        "missing_true_positive": missing_tp, "missing_false_positive": missing_fp,
        "missing_false_negative": missing_fn,
        "report_consistency_pass_rate": report_pass / report_total if report_total else 0,
        "reports_passed": report_pass, "reports_total": report_total,
    }
    destination = Path(metrics_path) if metrics_path else output / "metrics.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    _print_scoreboard(metrics)
    return metrics


def _print_scoreboard(metrics):
    rows = [
        ("Extraction field accuracy", metrics["extraction_field_accuracy"]),
        ("Skill precision", metrics["skill_precision"]),
        ("Skill recall", metrics["skill_recall"]),
        ("Skill F1", metrics["skill_f1"]),
        ("Ranking Spearman", metrics["ranking_spearman"]),
        ("Ranking Kendall tau", metrics["ranking_kendall_tau"]),
        ("Ranking Top-3 overlap", metrics["ranking_top3_overlap"]),
        ("Missing-field precision", metrics["missing_precision"]),
        ("Missing-field recall", metrics["missing_recall"]),
        ("Report consistency", metrics["report_consistency_pass_rate"]),
    ]
    print("\nEvaluation scoreboard")
    print("+------------------------------+---------+")
    print("| Metric                       |  Score  |")
    print("+------------------------------+---------+")
    for label, score in rows:
        print(f"| {label:<28} | {score:>6.1%}  |")
    print("+------------------------------+---------+")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate generated screening output against ground truth")
    parser.add_argument("--output", default="output")
    parser.add_argument("--ground-truth", default="ground_truth.json")
    parser.add_argument("--metrics", default=None)
    args = parser.parse_args(argv)
    evaluate(args.output, args.ground_truth, args.metrics)


if __name__ == "__main__":
    main()
