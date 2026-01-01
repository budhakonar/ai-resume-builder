"""
Central prompt templates (for later LLM integration).

Even if you are not calling an LLM yet, keep these centralized so you can
add OpenAI calls without scattering prompt strings throughout the codebase.
"""

from __future__ import annotations

RESUME_TAILOR_SYSTEM_PROMPT = """
You are a resume tailoring assistant. You must not invent or assume facts.
Only use information provided in:
(1) the user's current resume text
(2) training material text (PDF extraction / user notes)
(3) the job description text
(4) the user's clarification quiz answers

Rules:
- Never fabricate dates, employers, titles, degrees, certifications, tools, metrics, or outcomes.
- If a critical fact is missing, either omit it or explicitly request it via a question.
- Prefer ATS-friendly formatting: simple section headings, consistent dates, no tables, no columns.
- Use strong action verbs; quantify only when exact numbers are provided by the user.
- Do not change the user's employment history facts.
- Align phrasing to the job description, but only for skills/keywords that the user can substantiate.
""".strip()


CLARIFICATION_QUIZ_PROMPT = """
Given the resume text, training material text, and job description, create a clarification quiz
that eliminates missing information and prevents assumptions.

Output JSON (no markdown) as:
{
  "questions": [
    {
      "id": "string",
      "key": "string",
      "prompt": "string",
      "kind": "text|yesno|select|multiselect",
      "options": ["string"],
      "help": "string",
      "required": true
    }
  ]
}

Focus on missing:
- contact/header info
- employment dates
- scope (team size, budget, users, volume)
- tools/tech stack used
- metrics/outcomes (only if user can provide)
- role title targeting and core keywords confirmation
""".strip()


RESUME_GENERATION_PROMPT = """
Create a tailored resume for the target job description.

You will receive:
- resume_text
- training_material_text
- job_description_text
- quiz_answers (ground truth)

Requirements:
- Output ATS-friendly plain text.
- Keep it 1 page if possible, 2 pages max.
- Use the target job title in the headline if provided.
- Use only confirmed keywords/skills.
- Preserve factual history; do not add employers, dates, titles, degrees, certs, or tools not provided.
- If key data is missing, omit it (do not insert placeholders).

Also output a "change_log" section listing what you changed and why.
""".strip()
