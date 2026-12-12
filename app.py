"""Minimal Streamlit interface for uploads, review, and extraction-free reranking."""
from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st  # type: ignore[import-not-found]

from orchestrator import extract_profiles, rank_profiles


st.set_page_config(page_title="Resume Screening", page_icon="📄", layout="wide")
st.title("Resume Screening")
st.caption("Evidence-grounded candidate ranking · deterministic scoring · cached extraction")

output_dir = Path("output")
jd_upload = st.file_uploader("Upload a job description (.txt)", type=["txt"], key="jd_upload")
resume_uploads = st.file_uploader(
    "Upload resumes (.txt, .docx, .pdf)", type=["txt", "docx", "pdf"],
    accept_multiple_files=True, key="resume_uploads",
)

jd_default = jd_upload.getvalue().decode("utf-8-sig") if jd_upload else st.session_state.get("jd_text", "")
jd_text = st.text_area("Edit job requirements", value=jd_default, height=190,
                       help="Use explicit lines: Job Title, Domain, Must-have skills, Nice-to-have skills, Minimum experience years, Education.")
use_llm = st.checkbox("Use configured LLM for extraction/borderline cases", value=False)

col1, col2 = st.columns(2)
with col1:
    screen_clicked = st.button("Screen uploaded resumes", type="primary", disabled=not resume_uploads or not jd_text.strip())
with col2:
    rerank_clicked = st.button("Re-rank cached candidates", disabled=not jd_text.strip())

if screen_clicked:
    with tempfile.TemporaryDirectory(prefix="resume-ui-") as directory:
        resume_dir = Path(directory)
        for upload in resume_uploads:
            file_name = Path(upload.name).name
            (resume_dir / file_name).write_bytes(upload.getvalue())
        try:
            with st.spinner("Extracting evidence and evaluating candidates..."):
                profiles = extract_profiles(resume_dir, output_dir, use_llm=use_llm)
                result = rank_profiles(profiles, jd_text, output_dir, use_llm=use_llm)
            st.session_state["profiles"] = [profile.model_dump(mode="json") for profile in result["profiles"]]
            st.session_state["jd_text"] = jd_text
            st.success(f"Screened {len(profiles)} resumes.")
        except (OSError, ValueError, RuntimeError) as exc:
            st.error(f"Screening failed: {exc}")

if rerank_clicked:
    cached_profiles = st.session_state.get("profiles")
    if cached_profiles:
        from schemas import CandidateProfile
        profiles = [CandidateProfile.model_validate(profile) for profile in cached_profiles]
    elif (output_dir / "candidates.json").exists():
        import json
        from schemas import CandidateProfile
        profiles = [CandidateProfile.model_validate(item) for item in
                    json.loads((output_dir / "candidates.json").read_text(encoding="utf-8"))]
    else:
        profiles = []
    if not profiles:
        st.error("No cached extractions found. Upload resumes and screen them first.")
    else:
        try:
            with st.spinner("Re-ranking without re-reading resumes..."):
                result = rank_profiles(profiles, jd_text, output_dir, use_llm=use_llm, rerank=True)
            st.session_state["profiles"] = [profile.model_dump(mode="json") for profile in result["profiles"]]
            st.session_state["jd_text"] = jd_text
            st.success("Requirements updated. Extraction cache reused.")
        except (OSError, ValueError, RuntimeError) as exc:
            st.error(f"Re-ranking failed: {exc}")

ranking_path = output_dir / "ranking.json"
evaluations_path = output_dir / "evaluations.json"
if ranking_path.exists() and evaluations_path.exists():
    import json
    ranking = json.loads(ranking_path.read_text(encoding="utf-8"))
    evaluations = json.loads(evaluations_path.read_text(encoding="utf-8"))
    st.subheader("Ranked candidates")
    st.dataframe(
        [{"Rank": row["rank"], "Candidate": row["name"], "Score": row["score"],
          "Tier": row["tier"], "Must-have skills": f"{row['must_have_hit']}/{row['must_have_total']}",
          "Missing information": ", ".join(row["missing_fields"]) or "None"} for row in ranking],
        use_container_width=True, hide_index=True,
    )
    labels = {row["profile"]["candidate_id"]: f"{row['ranking']['rank']}. {row['profile'].get('name') or row['profile']['candidate_id']}"
              for row in evaluations}
    candidate_id = st.selectbox("Open candidate report", list(labels), format_func=labels.get)
    if candidate_id:
        report_path = output_dir / "reports" / f"{candidate_id}.md"
        if report_path.exists():
            st.markdown(report_path.read_text(encoding="utf-8"))
            pdf_path = report_path.with_suffix(".pdf")
            if pdf_path.exists():
                st.download_button("Download report PDF", pdf_path.read_bytes(),
                                   file_name=pdf_path.name, mime="application/pdf")
