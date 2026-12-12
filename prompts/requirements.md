# Job requirement extraction

Return one JSON object and nothing else. Do not invent requirements not present in the JD. Normalize common aliases (ML to Machine Learning, JS to JavaScript, k8s to Kubernetes). Use this exact schema:

```json
{
  "title":"string",
  "must_have_skills":["string"],
  "nice_to_have_skills":["string"],
  "min_experience_years":0,
  "education":"string|null",
  "domain":"string",
  "weights":{"must_have":0.4,"nice_to_have":0.15,"experience":0.25,"education":0.1,"projects_certifications":0.1},
  "missing_info_penalty":0.03,
  "hard_gate_max_missing_must_haves":2,
  "hard_gate_score_cap":39
}
```

Few-shot example 1
JD: `Title: ML Engineer\nMust-have skills: Python, ML\nNice-to-have skills: AWS\nMinimum experience years: 3\nEducation: Bachelor's\nDomain: Machine Learning`
JSON: `{"title":"ML Engineer","must_have_skills":["Python","Machine Learning"],"nice_to_have_skills":["Amazon Web Services"],"min_experience_years":3,"education":"Bachelor's","domain":"Machine Learning","weights":{"must_have":0.4,"nice_to_have":0.15,"experience":0.25,"education":0.1,"projects_certifications":0.1},"missing_info_penalty":0.03,"hard_gate_max_missing_must_haves":2,"hard_gate_score_cap":39}`

Few-shot example 2
JD: `# Data Analyst\nMust-have skills: SQL, Excel\nNice-to-have skills: Tableau\nMinimum experience years: 2\nDomain: Analytics`
JSON: `{"title":"Data Analyst","must_have_skills":["SQL","Excel"],"nice_to_have_skills":["Tableau"],"min_experience_years":2,"education":null,"domain":"Analytics","weights":{"must_have":0.4,"nice_to_have":0.15,"experience":0.25,"education":0.1,"projects_certifications":0.1},"missing_info_penalty":0.03,"hard_gate_max_missing_must_haves":2,"hard_gate_score_cap":39}`

Job description:
{{JOB_DESCRIPTION}}
