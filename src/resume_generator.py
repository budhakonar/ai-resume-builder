from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from src.resume_parser import ParsedResume


_STOPWORDS = {
    "a","an","the","and","or","but","if","then","else","when","while","for","to","of","in","on","at","by","with",
    "from","as","is","are","was","were","be","been","being","this","that","these","those","you","your","we","our",
    "i","me","my","they","them","their","it","its","into","over","under","about","across","via","per"
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\+\#\.\s-]", " ", text)
    parts = [p.strip() for p in text.split() if p.strip()]
    return [p for p in parts if p not in _STOPWORDS and len(p) > 2]


def extract_keywords_from_jd(jd_text: str, max_keywords: int = 12) -> List[str]:
    """
    Basic keyword extraction:
    - token frequency with stopword removal
    """
    tokens = _tokenize(jd_text)
    freq: Dict[str, int] = {}
    for t in tokens:
        freq[t] = freq.get(t, 0) + 1
    ranked = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [t for t, _ in ranked[:max_keywords]]


def _render_contact_block(contact: Dict[str, str], quiz_answers: Dict[str, object]) -> str:
    # Prefer quiz answers if provided (ground truth)
    email = (quiz_answers.get("contact.email") or contact.get("email") or "").strip()
    phone = (quiz_answers.get("contact.phone") or contact.get("phone") or "").strip()

    linkedin = (quiz_answers.get("contact.linkedin") or contact.get("linkedin") or "").strip()
    if linkedin.lower() == "no":
        linkedin = ""

    name = contact.get("name_guess", "").strip()

    parts = []
    if name:
        parts.append(name)
    line2 = " | ".join([p for p in [email, phone, linkedin] if p])
    if line2:
        parts.append(line2)
    return "\n".join(parts).strip()


def _maybe_target_headline(target_role_title: str) -> str:
    t = _norm(target_role_title)
    if not t:
        return ""
    return t  # simple headline line; you can later enrich (e.g., "Target: ...")


def _select_skills_block(resume_skills_text: str,
                         jd_text: str,
                         quiz_answers: Dict[str, object]) -> Tuple[str, List[str]]:
    """
    Builds a skills block:
    - If user confirmed skills via quiz multiselect, prefer those
    - Else, try to align skills by intersecting JD keywords with skills section text
    """
    confirmed = quiz_answers.get("jd.keywords_confirm")
    if isinstance(confirmed, list) and confirmed:
        skills = [str(s).strip() for s in confirmed if str(s).strip()]
        return "Skills\n" + ", ".join(skills), skills

    jd_kws = extract_keywords_from_jd(jd_text, max_keywords=12)
    skills_text = (resume_skills_text or "").lower()

    matched = []
    for kw in jd_kws:
        if kw in skills_text and kw not in matched:
            matched.append(kw)

    # If we found none, fall back to raw skills section (as-is)
    if not matched:
        raw = _norm(resume_skills_text)
        if raw:
            return "Skills\n" + raw, []
        return "", []

    return "Skills\n" + ", ".join(matched), matched


def _format_section(title: str, body: str) -> str:
    body = (body or "").strip()
    if not body:
        return ""
    return f"{title}\n{body}"


def generate_tailored_resume_text(
    parsed: ParsedResume,
    jd_text: str,
    training_text: str,
    quiz_answers: Dict[str, object],
    extra_responsibilities: str = ""
) -> Tuple[str, Dict[str, List[str]]]:
    """
    Returns:
      - ATS-friendly resume plain text
      - metadata dict with:
          change_log: list[str]
          missing_info: list[str]
          notes: list[str]
    """
    change_log: List[str] = []
    missing_info: List[str] = []
    notes: List[str] = []

    jd_text = jd_text or ""
    training_text = training_text or ""
    extra_responsibilities = extra_responsibilities or ""
    quiz_answers = quiz_answers or {}

    # Contact block
    contact_block = _render_contact_block(parsed.contact, quiz_answers)
    if not contact_block:
        missing_info.append("Missing contact header (name/email/phone). Provide via quiz.")

    # Target headline
    target_role = str(quiz_answers.get("target.role_title") or "").strip()
    headline = _maybe_target_headline(target_role)
    if headline:
        change_log.append(f"Set targeted headline to: {headline}")

    # Summary section: prefer existing; else build minimal from confirmed info only
    existing_summary = parsed.sections.get("summary", "").strip()
    summary = existing_summary
    if not summary and headline:
        # minimal, safe summary without claiming years, tools, domains
        summary = f"Summary\nCandidate targeting {headline}. Tailored resume aligned to the job description keywords confirmed by the user."
        change_log.append("Created a minimal Summary section (no assumptions).")
    elif summary:
        summary = _format_section("Summary", summary)

    # Experience: keep as-is for MVP (safe). Later you can rewrite bullets with LLM using verified facts.
    experience_raw = parsed.sections.get("experience", "").strip()
    if not experience_raw:
        missing_info.append("Experience section not detected; resume parser could not find an Experience header.")
        experience_block = ""
    else:
        experience_block = _format_section("Experience", experience_raw)

    # Projects
    projects_raw = parsed.sections.get("projects", "").strip()
    projects_block = _format_section("Projects", projects_raw)

    # Education
    education_raw = parsed.sections.get("education", "").strip()
    education_block = _format_section("Education", education_raw)

    # Certifications
    certs_raw = parsed.sections.get("certifications", "").strip()
    certs_block = _format_section("Certifications", certs_raw)

    # Skills: align to JD but only if confirmed/matched
    skills_raw = parsed.sections.get("skills", "").strip()
    skills_block, skills_used = _select_skills_block(skills_raw, jd_text, quiz_answers)
    if skills_block:
        if skills_used:
            change_log.append("Prioritized skills aligned to JD keywords (only from confirmed or matched items).")
        else:
            change_log.append("Kept Skills section as-is (no confirmed keyword matches).")
    else:
        # skills truly missing
        missing_info.append("Skills section not detected; consider adding a Skills section.")

    # Add “Selected Impact” from quiz metrics (safe: user-provided)
    metrics = str(quiz_answers.get("experience.metrics") or "").strip()
    selected_impact = ""
    if metrics:
        selected_impact = _format_section("Selected Impact (User-Provided Metrics)", metrics)
        change_log.append("Added Selected Impact section using user-provided metrics.")
    else:
        notes.append("No user-provided metrics captured; resume will remain unquantified unless metrics exist in the resume text.")

    # Extra responsibilities: add as “Additional Context” (user-provided) rather than injecting into roles
    extra = _norm(extra_responsibilities)
    extra_block = ""
    if extra:
        extra_block = _format_section("Additional Context (User-Provided)", extra)
        change_log.append("Included Additional Context from user-provided responsibilities/achievements.")

    # Training material note: do not dump it into resume; only use it later for bullet rewrites
    if not training_text.strip():
        notes.append("No training material loaded; generation relies on resume + quiz answers only.")

    # Build final output in sensible order
    parts = []
    if contact_block:
        parts.append(contact_block)
    if headline:
        parts.append(headline)

    if summary:
        parts.append(summary)
    if skills_block:
        parts.append(skills_block)
    if selected_impact:
        parts.append(selected_impact)
    if experience_block:
        parts.append(experience_block)
    if projects_block:
        parts.append(projects_block)
    if education_block:
        parts.append(education_block)
    if certs_block:
        parts.append(certs_block)
    if extra_block:
        parts.append(extra_block)

    resume_text = "\n\n".join(p for p in parts if p).strip()

    meta = {
        "change_log": change_log,
        "missing_info": missing_info,
        "notes": notes,
    }
    return resume_text, meta
