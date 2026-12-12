"""CLI entry point. Reranking reuses output/candidates.json and skips extraction."""
from __future__ import annotations

import argparse
import sys

from orchestrator import run_pipeline


def build_parser():
    parser = argparse.ArgumentParser(description="Evidence-grounded multi-agent resume screener")
    parser.add_argument("--resumes", default="./resumes", help="Directory containing TXT, DOCX, and PDF resumes")
    parser.add_argument("--jd", required=True, help="Job description text file")
    parser.add_argument("--rerank", action="store_true", help="Reuse cached extractions and rerun matching/ranking/reports")
    parser.add_argument("--llm", action="store_true", help="Use configured LLM provider for extraction and borderline checks")
    parser.add_argument("--anthropic-batch", action="store_true",
                        help="Batch new resume extractions with Anthropic Messages Batches API (requires --llm)")
    parser.add_argument("--embeddings", action="store_true", help="Enable optional sentence-transformer semantic matching")
    parser.add_argument("--output", default="./output", help="Output/cache directory")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        result = run_pipeline(args.resumes, args.jd, args.output, args.rerank, args.llm,
                              args.embeddings, args.anthropic_batch)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Screening failed: {exc}", file=sys.stderr)
        return 2
    print(f"{'Reranked' if args.rerank else 'Screened'} {len(result['profiles'])} candidates.")
    for row in result["ranking"]:
        print(f"{row.rank:>2}. {row.name:<24} {row.score:>6.2f}  {row.tier}")
    print(f"Files written to {result['output_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
