from __future__ import annotations

import re
import hashlib
from typing import List, Set

from src.models import QuizQuestion


_STOPWORDS = {
    "a","an","the","and","or","but","if","then","else","when","while","for","to","of","in","on","at","by","with",
    "from","as","is","are","was","were","be","been","being","this","that","these","those","you","your","we","our",
    "i","me","my","they","them","their","it","its","into","over","under","about","across","via","per"
}

_COMMON_SKILLS = [
    # General
    "python","java","javascript","typescript","sql","excel","power bi","tableau",
    "aws","azure","gcp","docker","kubernetes",
    "git","jira","confluence",
    "agile","scrum","kanban",
    "stakeholder management","cross-functional",
    # Data/ML
    "machine learning","deep learning","nlp","llm","statistics","data analysis",
    "pandas","numpy","scikit-learn","pytorch","tensorflow",
    # Product/PM-ish
    "roadmap","requirements","user stories","metrics","okrs","a/b testing",
]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(\+\d{1,2}\s?)?(\(?\d{3}\)?[\s\.-]?)\d{3}[\s\.-]?\d{4}\b")
LINKEDIN_RE = re.compile(r"(https?://)?(www\.)?linkedin\.com/[A-Za-z0-9_/\-]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"(https?://)?(www\.)?github\.com/[A-Za-z0-9_\-]+", re.IGNORECASE)

DATE_HINT_RE = re.compile(r"\b(20\d{2}|19\d{2}|jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\b", re.IGNORECASE)
METRIC_RE = re.compile(r"(\b\d+(\.\d+)?\b)|(%|\$|k\b|m\b|bn\b)", re.IGNORECASE)


def _qid(seed: str) -> str:
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]


def _tokenize(text: str) -> List[str]:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\+\#\.\s-]", " ", text)
    parts = [p.strip() for p in text.split() if p.strip()]
    return parts


def extract_jd_keywords(jd_text: str, max_keywords: int = 12) -> List[str]:
    """
    Lightweight keyword extraction for MVP:
    - includes common skills if they appear in JD
    - also includes high-frequency tokens (excluding stopwords)
    """
    jd_lower = jd_text.lower()

    found_skills = []
    for s in _COMMON_SKILLS:
        if s in jd_lower:
            found_skills.append(s)

    tokens = [t for t in _tokenize(jd_text) if t not in _STOPWORDS and len(t) > 2]
    freq = {}
    for t in tokens:
        freq[t] = freq.get(t, 0) + 1

    top_tokens = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    top_tokens = [t for t, _ in top_tokens][:max_keywords]

    # Deduplicate while preserving order
    seen: Set[str] = set()
    keywords = []
    for k in found_skills + top_tokens:
        if k not in seen:
            seen.add(k)
            keywords.append(k)

    return keywords[:max_keywords]


def build_clarification_quiz(resume_text: str, jd_text: str, training_text: str) -> List[QuizQuestion]:
    """
    Generates a no-assumptions clarification quiz based on obvious gaps.
    Rule-based MVP: reliable and predictable (you can add LLM-driven quiz later).
    """
    resume = (resume_text or "").strip()
    jd = (jd_text or "").strip()
    training = (training_text or "").strip()

    combined = "\n\n".join([resume, training]).strip()

    questions: List[QuizQuestion] = []

    # --- Contact / header checks ---
    if not EMAIL_RE.search(combined):
        questions.append(QuizQuestion(
            id=_qid("contact.email"),
            key="contact.email",
            prompt="What email address should appear on the resume?",
            kind="text",
            help="Needed for resume header. (We will not guess this.)",
            required=True
        ))

    if not PHONE_RE.search(combined):
        questions.append(QuizQuestion(
            id=_qid("contact.phone"),
            key="contact.phone",
            prompt="What phone number should appear on the resume?",
            kind="text",
            help="Use the exact format you prefer (e.g., 555-555-5555).",
            required=True
        ))

    if not LINKEDIN_RE.search(combined):
        questions.append(QuizQuestion(
            id=_qid("contact.linkedin"),
            key="contact.linkedin",
            prompt="Do you want to include a LinkedIn URL? If yes, paste it; if not, type 'No'.",
            kind="text",
            help="ATS typically benefits from a LinkedIn URL when available.",
            required=False
        ))

    # --- Targeting checks ---
    if jd:
        questions.append(QuizQuestion(
            id=_qid("target.role_title"),
            key="target.role_title",
            prompt="What exact job title should we target for this resume (from the JD)?",
            kind="text",
            help="We’ll align the headline and bullets to this role title without misrepresenting experience.",
            required=True
        ))
    else:
        questions.append(QuizQuestion(
            id=_qid("target.role_title_nojd"),
            key="target.role_title",
            prompt="No JD detected. What job title are you targeting with this resume?",
            kind="text",
            required=True
        ))

    # --- Experience quality checks (simple heuristics) ---
    # If we see little evidence of dates, ask for key roles timeframe
    if combined and not DATE_HINT_RE.search(combined):
        questions.append(QuizQuestion(
            id=_qid("experience.dates_missing"),
            key="experience.dates_missing",
            prompt="Your materials do not clearly show employment dates. Please list each role with start/end (Month YYYY – Month YYYY).",
            kind="text",
            help="Example: Product Manager, ABC Corp (Jan 2022 – Mar 2024).",
            required=True
        ))

    # If we see few metrics, ask for measurable outcomes
    metric_hits = len(METRIC_RE.findall(combined)) if combined else 0
    if combined and metric_hits < 6:
        questions.append(QuizQuestion(
            id=_qid("experience.metrics"),
            key="experience.metrics",
            prompt="Please provide 3–8 measurable outcomes (numbers) you want included (impact, scale, revenue, cost, latency, adoption, etc.).",
            kind="text",
            help="Example: 'Reduced processing time by 35%' or 'Supported 120K MAU'. If you don’t have exact numbers, provide ranges or proxies.",
            required=False
        ))

    # --- JD alignment checks (confirm skills rather than assume) ---
    if jd:
        keywords = extract_jd_keywords(jd, max_keywords=10)
        if keywords:
            questions.append(QuizQuestion(
                id=_qid("jd.keywords_confirm"),
                key="jd.keywords_confirm",
                prompt="Which of these JD keywords/skills do you want to CLAIM on the resume (only select what you can support with evidence)?",
                kind="multiselect",
                options=keywords,
                help="We will only write bullets for items you confirm.",
                required=False
            ))
            questions.append(QuizQuestion(
                id=_qid("jd.keywords_examples"),
                key="jd.keywords_examples",
                prompt="For the skills you selected, provide 1–2 proof points each (project/context + what you did + outcome).",
                kind="text",
                required=False
            ))

    # --- Training material presence check ---
    if not training:
        questions.append(QuizQuestion(
            id=_qid("training.confirm"),
            key="training.confirm",
            prompt="No training PDF text is loaded. Do you want to proceed using only the pasted resume + JD?",
            kind="yesno",
            help="Training documents improve accuracy and reduce omissions.",
            required=True
        ))

    return questions
