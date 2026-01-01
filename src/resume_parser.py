from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(\+\d{1,2}\s?)?(\(?\d{3}\)?[\s\.-]?)\d{3}[\s\.-]?\d{4}\b")
LINKEDIN_RE = re.compile(r"(https?://)?(www\.)?linkedin\.com/[A-Za-z0-9_/\-]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"(https?://)?(www\.)?github\.com/[A-Za-z0-9_\-]+", re.IGNORECASE)

SECTION_HEADERS = {
    "summary": ["summary", "professional summary", "profile", "about"],
    "experience": ["experience", "work experience", "professional experience", "employment"],
    "projects": ["projects", "project experience"],
    "skills": ["skills", "technical skills", "core skills", "competencies"],
    "education": ["education", "academic background"],
    "certifications": ["certifications", "certificates", "licenses"],
    "awards": ["awards", "honors"],
    "publications": ["publications"],
}

# Flatten for matching
ALL_HEADER_ALIASES = {alias: canonical for canonical, aliases in SECTION_HEADERS.items() for alias in aliases}


@dataclass
class ParsedResume:
    raw_text: str
    contact: Dict[str, str] = field(default_factory=dict)
    sections: Dict[str, str] = field(default_factory=dict)  # canonical -> text block
    unknown_sections: Dict[str, str] = field(default_factory=dict)  # header -> block


def normalize_text(text: str) -> str:
    if not text:
        return ""
    # normalize line endings and reduce trailing spaces
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    # collapse excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def extract_contact(text: str) -> Dict[str, str]:
    contact: Dict[str, str] = {}

    email = EMAIL_RE.search(text)
    if email:
        contact["email"] = email.group(0)

    phone = PHONE_RE.search(text)
    if phone:
        contact["phone"] = phone.group(0)

    linkedin = LINKEDIN_RE.search(text)
    if linkedin:
        contact["linkedin"] = linkedin.group(0)

    github = GITHUB_RE.search(text)
    if github:
        contact["github"] = github.group(0)

    # naive name guess: first non-empty line that isn't clearly a header/label
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        first = lines[0]
        if len(first) <= 80 and not any(k in first.lower() for k in ["summary", "experience", "skills", "education"]):
            contact["name_guess"] = first

    return contact


def _is_header_line(line: str) -> Optional[str]:
    """
    Returns canonical section name if line looks like a known section header.
    """
    cleaned = re.sub(r"[^A-Za-z ]", "", line).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return None
    if cleaned in ALL_HEADER_ALIASES:
        return ALL_HEADER_ALIASES[cleaned]
    return None


def split_into_sections(text: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Splits resume text into sections using common headings.
    Returns (canonical_sections, unknown_sections).
    """
    lines = text.split("\n")

    # Identify header line indices
    header_positions: List[Tuple[int, str, str]] = []  # (idx, canonical, original_line)
    for i, line in enumerate(lines):
        canonical = _is_header_line(line)
        if canonical:
            header_positions.append((i, canonical, line))

    if not header_positions:
        # nothing detected; treat all as a single unknown block
        return {}, {"full_text": text.strip()}

    # Build blocks
    canonical_sections: Dict[str, str] = {}
    unknown_sections: Dict[str, str] = {}

    for j, (idx, canonical, original_line) in enumerate(header_positions):
        start = idx + 1
        end = header_positions[j + 1][0] if j + 1 < len(header_positions) else len(lines)
        block = "\n".join(lines[start:end]).strip()

        # If repeated canonical section headers occur, append
        if canonical in canonical_sections:
            canonical_sections[canonical] = (canonical_sections[canonical] + "\n\n" + block).strip()
        else:
            canonical_sections[canonical] = block

    # Anything before the first header is typically header/contact
    preamble = "\n".join(lines[: header_positions[0][0]]).strip()
    if preamble:
        unknown_sections["preamble"] = preamble

    return canonical_sections, unknown_sections


def parse_resume(resume_text: str) -> ParsedResume:
    """
    Parse resume into contact info and sections. Conservative by design.
    """
    raw = normalize_text(resume_text)
    contact = extract_contact(raw)

    sections, unknown = split_into_sections(raw)

    return ParsedResume(
        raw_text=raw,
        contact=contact,
        sections=sections,
        unknown_sections=unknown,
    )
