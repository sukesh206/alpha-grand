"""Parallel extraction cache plus matching-only reranking orchestration."""
from __future__ import annotations

import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agents import EvaluationBuilder, ExtractionAgent, RequirementAgent, SkillMatchingAgent
from parser_agent import ParserAgent
from ranking_agent import RankingAgent
from report_agent import ReportAgent
from schemas import CandidateProfile, JobRequirements


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_profiles(resumes_dir: str | Path, output_dir: str | Path, use_llm: bool = False) -> list[CandidateProfile]:
    resume_root = Path(resumes_dir)
    if not resume_root.is_dir():
        raise FileNotFoundError(f"Resume directory does not exist: {resume_root}")
    supported = {".txt", ".pdf", ".docx"}
    sources = sorted((path for path in resume_root.iterdir() if path.is_file() and path.suffix.casefold() in supported),
                     key=lambda path: path.name.casefold())
    if not sources:
        raise ValueError(f"No .txt, .pdf, or .docx resumes found in {resume_root}")
    output_root = Path(output_dir)
    cache_path = output_root / "candidates.json"
    cached = {}
    if cache_path.exists():
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        cached = {item["candidate_id"]: CandidateProfile.model_validate(item) for item in data}
    parser = ParserAgent()
    extractor = ExtractionAgent()
    llm_call = None
    if use_llm:
        from llm_agents import call_llm
        llm_call = call_llm

    def one(path: Path):
        digest = _sha256(path)
        previous = cached.get(path.stem)
        if previous and previous.source_sha256 == digest:
            return previous
        text = parser.parse(path)
        if not text:
            raise ValueError(f"No readable text was extracted from {path}")
        profile = extractor.run(text, str(path), llm_call=llm_call)
        return profile.model_copy(update={"source_sha256": digest})

    with ThreadPoolExecutor(max_workers=min(6, len(sources)), thread_name_prefix="resume-extract") as pool:
        profiles = list(pool.map(one, sources))
    return profiles


def rank_profiles(profiles: list[CandidateProfile], jd_text: str, output_dir: str | Path = "output",
                  use_llm: bool = False, use_embeddings: bool = False, rerank: bool = False):
    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    requirement_agent = RequirementAgent()
    previous_path = output_root / "requirements.json"
    previous = None
    if rerank and previous_path.exists():
        previous = JobRequirements.model_validate_json(previous_path.read_text(encoding="utf-8"))
    requirements = requirement_agent.update_requirements(jd_text, previous)
    requirements_path = output_root / "requirements.json"
    requirements_path.write_text(requirements.model_dump_json(indent=2), encoding="utf-8")
    (output_root / "latest_jd.txt").write_text(jd_text, encoding="utf-8")

    llm_call = None
    if use_llm:
        from llm_agents import call_llm
        llm_call = call_llm
    matcher = SkillMatchingAgent(llm_call=llm_call, use_embeddings=use_embeddings)
    builder = EvaluationBuilder(matcher)
    matches = [builder.run(profile, requirements) for profile in profiles]
    rankings = RankingAgent().run(profiles, matches, requirements)
    by_id = {profile.candidate_id: profile for profile in profiles}
    match_by_id = {match.candidate_id: match for match in matches}
    report_agent = ReportAgent()
    reports = {}
    report_checks = {}
    for ranking in rankings:
        profile = by_id[ranking.candidate_id]
        match = match_by_id[ranking.candidate_id]
        markdown, valid = report_agent.write(output_root / "reports", profile, match, ranking, requirements)
        report_agent.write_pdf(markdown, markdown.with_suffix(".pdf"))
        reports[ranking.candidate_id] = str(markdown)
        report_checks[ranking.candidate_id] = valid

    (output_root / "candidates.json").write_text(
        json.dumps([profile.model_dump(mode="json") for profile in profiles], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    evaluations = [
        {"profile": by_id[ranking.candidate_id].model_dump(mode="json"),
         "match": match_by_id[ranking.candidate_id].model_dump(mode="json"),
         "ranking": ranking.model_dump(mode="json"),
         "report_consistency": report_checks[ranking.candidate_id]}
        for ranking in rankings
    ]
    (output_root / "evaluations.json").write_text(json.dumps(evaluations, indent=2, ensure_ascii=False), encoding="utf-8")
    (output_root / "ranking.json").write_text(
        json.dumps([ranking.model_dump(mode="json") for ranking in rankings], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    with (output_root / "ranking.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        columns = ["rank", "candidate_id", "name", "score", "tier", "must_have_hit",
                   "must_have_total", "missing_fields"]
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rankings:
            values = row.model_dump()
            values["missing_fields"] = "; ".join(values["missing_fields"])
            writer.writerow({key: values[key] for key in columns})
    return {"requirements": requirements, "profiles": profiles, "matches": matches,
            "ranking": rankings, "report_checks": report_checks, "output_dir": output_root}


def run_pipeline(resumes_dir: str | Path, jd_path: str | Path, output_dir: str | Path = "output",
                 rerank: bool = False, use_llm: bool = False, use_embeddings: bool = False):
    jd_source = Path(jd_path)
    if not jd_source.is_file():
        raise FileNotFoundError(f"Job description not found: {jd_source}")
    jd_text = jd_source.read_text(encoding="utf-8-sig")
    if rerank:
        cache_path = Path(output_dir) / "candidates.json"
        if not cache_path.is_file():
            raise FileNotFoundError("Cannot rerank: output/candidates.json is missing. Run the initial screening first.")
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        profiles = [CandidateProfile.model_validate(item) for item in data]
    else:
        profiles = extract_profiles(resumes_dir, output_dir, use_llm=use_llm)
    return rank_profiles(profiles, jd_text, output_dir, use_llm=use_llm,
                         use_embeddings=use_embeddings, rerank=rerank)
