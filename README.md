# Evidence-grounded multi-agent resume screener

A deterministic-by-default hackathon system for screening 10–20 resumes, explaining every decision, and re-ranking against updated requirements. The system never uses candidate names, gender, age, or institution prestige in its score.

## Project tree

```text
.
├── agents.py                 # Extraction, requirements, skill, missing-info and relevance agents
├── app.py                    # Minimal Streamlit upload/review/re-rank UI
├── evaluate.py               # Ground-truth metrics and metrics.json
├── generate_samples.py       # Reproducible 15-resume mixed-format dataset
├── ground_truth.json         # Expected fields, skills, missing data and ranking
├── jd.txt                    # Original Machine Learning Engineer requirements
├── jd_v2.txt                 # Updated requirements for reranking
├── llm_agents.py             # Optional temperature-zero provider adapter
├── main.py                   # CLI entry point
├── orchestrator.py           # Parallel extraction, cache, matching and reporting
├── parser_agent.py           # TXT/DOCX/PDF parsing and scanned-PDF OCR fallback
├── prompts/
│   ├── borderline.md         # Borderline skill verification JSON prompt
│   ├── extraction.md         # Evidence-backed extraction schema and examples
│   └── requirements.md       # Requirements schema and examples
├── ranking_agent.py          # Transparent weighted score and tie-breaks
├── report_agent.py           # JSON-only Markdown and PDF report generation
├── requirements.txt
├── requirements-semantic.txt # Optional embedding model dependency
├── schemas.py                # Strict Pydantic v2 models
├── skills_taxonomy.py        # Aliases, fuzzy match and conservative implications
└── resumes/                  # Generated 5 TXT + 5 DOCX + 5 PDF examples
```

## Install and run

Python 3.10+:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python generate_samples.py
python main.py --resumes ./resumes --jd jd.txt
python evaluate.py
python main.py --rerank --jd jd_v2.txt
```

The CLI writes `output/candidates.json`, `evaluations.json`, `requirements.json`, `ranking.json`, `ranking.csv`, `reports/<candidate>.md`, and `reports/<candidate>.pdf`. `evaluate.py` writes `output/metrics.json`. Reranking reads cached candidate extractions and does not reopen resumes.

Run the UI:

```powershell
streamlit run ui.py
```

Upload resumes and a JD, review the ranking and per-candidate report, edit the JD text, and select **Re-rank cached candidates**. The UI keeps extracted profiles in session state and output cache.

### Optional LLM mode

Copy `.env.example` to `.env`, add a supported provider key and model ID, then run:

```powershell
python main.py --resumes ./resumes --jd jd.txt --llm
```

Anthropic Messages API is supported with temperature 0. `ANTHROPIC_MODEL` is configurable; confirm the model identifier enabled for your Anthropic account. Groq, Gemini, and OpenAI-compatible endpoints can also be selected by their environment variables in `.env.example`. The Anthropic API does not expose a fixed-seed parameter; OpenAI-compatible calls use `LLM_SEED`. Leave `--llm` off for fully local, repeatable extraction.

LLM extraction is validated against Pydantic and every evidence quote is checked against the resume text. Invalid JSON, schema errors, or ungrounded quotes trigger exactly one corrective retry. A second failure is surfaced as an error. The optional LLM verifier only sees an evidence quote already verified during extraction.

For Anthropic Messages Batches API extraction, install the Anthropic SDK (included in `requirements.txt`), set `ANTHROPIC_API_KEY` in `.env`, then run:

```powershell
python main.py --resumes ./resumes --jd jd.txt --llm --anthropic-batch
```

Batch extraction defaults to `claude-haiku-5-5`; set `ANTHROPIC_BATCH_MODEL=claude-opus-5-5` to use Opus instead. This path submits only uncached resumes as a batch, waits for completion, validates returned JSON/evidence, and retries an invalid item once using the regular Messages API. Reranking does not submit a new extraction batch. Keep the API key only in `.env` or the process environment; do not paste it into source files or commit `.env`.

### Optional embeddings and OCR

Embedding-based similarity is opt-in because it downloads a model:

```powershell
python -m pip install -r requirements-semantic.txt
python main.py --resumes ./resumes --jd jd.txt --embeddings
```

Without that flag the system uses exact/alias/fuzzy matching plus an explicit conservative implication table (for example, PyTorch may partially imply Deep Learning). Scanned-PDF OCR uses `pytesseract` and `pdf2image`; install the Tesseract and Poppler executables on the machine as well as the Python requirements. OCR errors are reported rather than silently treated as an empty resume.

## Architecture

```mermaid
flowchart LR
    A[TXT / DOCX / PDF resumes] --> B[Parser Agent]
    B --> C[Extraction Agent]
    C --> D[Pydantic evidence validation]
    D --> E[Cached candidate profiles]
    F[JD / changed JD] --> G[Requirement Agent]
    E --> H[Skill Matching Agent]
    G --> H
    H --> I[Missing-Info Agent]
    H --> J[Relevance Agent]
    I --> K[Ranking Agent]
    J --> K
    G --> K
    K --> L[JSON-only Report Agent]
    L --> M[Markdown / PDF reports]
    E --> N[Evaluation harness]
    K --> N
```

## Agent contracts

1. **Parser:** accepts TXT, DOCX and PDF. OCR is attempted only when PDF text extraction is empty.
2. **Extraction:** returns strict Pydantic objects. Null means not stated; every scalar and every collection item must carry a literal source quote. The rule-based extractor is offline and deterministic; `--llm` selects an environment-configured provider.
3. **Requirements:** parses labeled JD fields and supports `update_requirements(new_JD_or_diff)`. Optional `Weight must_have: 0.40`, `Weight nice_to_have: 0.15`, `Weight experience: 0.25`, `Weight education: 0.10`, and `Weight projects_certifications: 0.10` JD lines configure weights (they must sum to 1).
4. **Skill matching:** canonicalizes common abbreviations, uses high-threshold fuzzy matching, supports opt-in sentence-transformer embeddings, and outputs matched/partial/missing status plus evidence and method.
5. **Missing-info and relevance:** identifies missing contact, education, experience dates, and skills; flags undated roles and long gaps. Only domain-relevant jobs contribute relevant experience.
6. **Ranking:** computes weighted components using the required 0.40/0.15/0.25/0.10/0.10 defaults, reports an explicit missing-information penalty, applies the configurable must-have hard cap, and breaks ties by must-have hit count then relevant years.
7. **Reports:** all factual sections are rendered from validated source models. Reports include evidence, gaps, component scores, and a consistency check against a fresh render of the same JSON inputs.

The reference date for ongoing experience is fixed to December 2026 so unchanged resumes produce unchanged durations. Extraction and ranking avoid demographic attributes and school prestige. This demo is not a substitute for human review and should not be used as an automated hiring decision.

## Evaluation

```powershell
python evaluate.py
```

The scoreboard reports field-level extraction accuracy, skill precision/recall/F1, Spearman correlation, Kendall tau, Top-3 overlap, missing-field precision/recall, and report consistency. Ground truth is generated independently from the resume fixture definitions and includes an explicitly curated reference order. It is a demo benchmark, not organiser-provided ground truth; replace it with the organiser's labels when available.
