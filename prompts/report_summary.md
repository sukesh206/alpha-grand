# Report summary

Write a one-sentence factual summary using only the supplied JSON. Do not infer fit, personality, demographic details, prestige, or missing facts. Return exactly JSON matching `{"summary":"string"}`.

Few-shot example 1
Facts: `{"name":"Lee Tan","rank":1,"score":84,"role":"Data Analyst","matched_skills":["SQL"]}`
JSON: `{"summary":"Lee Tan ranked 1 with a score of 84 for Data Analyst and matched SQL."}`

Few-shot example 2
Facts: `{"name":null,"rank":3,"score":42,"role":"Engineer","matched_skills":[]}`
JSON: `{"summary":"Name not provided ranked 3 with a score of 42 for Engineer; no required skills were matched."}`

Facts JSON:
{{FACTS_JSON}}
