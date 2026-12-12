# Borderline skill evidence verification

Decide whether the exact evidence span demonstrates the requested skill. Do not infer from a role title or general familiarity. Return exactly JSON matching `{"supported": true}` or `{"supported": false}`.

Few-shot example 1
Skill: Python
Evidence: `Implemented data cleaning scripts in Python.`
JSON: `{"supported":true}`

Few-shot example 2
Skill: Kubernetes
Evidence: `Interested in learning container orchestration.`
JSON: `{"supported":false}`

Skill to verify: {{SKILL}}
Resume evidence span: {{EVIDENCE}}
