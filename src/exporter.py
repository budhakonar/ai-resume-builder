from __future__ import annotations

from io import BytesIO
from typing import Dict, List, Tuple

from docx import Document


KNOWN_HEADINGS = {
    "summary": "Summary",
    "skills": "Skills",
    "experience": "Experience",
    "projects": "Projects",
    "education": "Education",
    "certifications": "Certifications",
    "selected impact (user-provided metrics)": "Selected Impact (User-Provided Metrics)",
    "additional context (user-provided)": "Additional Context (User-Provided)",
}


def _norm(s: str) -> str:
    return " ".join((s or "").strip().lower().split())


def _remove_paragraph(paragraph):
    # python-docx paragraph removal
    p = paragraph._element
    p.getparent().remove(p)
    paragraph._p = paragraph._element = None


def split_generated_into_sections(generated_text: str) -> Tuple[str, Dict[str, List[str]]]:
    """
    Converts the generated resume plain text into:
      - header_block (first 1–2 blocks before first known heading)
      - sections: heading_lower -> list of lines
    """
    blocks = [b.strip() for b in (generated_text or "").split("\n\n") if b.strip()]
    sections: Dict[str, List[str]] = {}

    header_blocks: List[str] = []
    i = 0

    # collect blocks until we hit a known heading
    while i < len(blocks):
        first_line = blocks[i].splitlines()[0].strip()
        if _norm(first_line) in KNOWN_HEADINGS:
            break
        header_blocks.append(blocks[i])
        i += 1

    # parse remaining blocks as sections by heading line
    while i < len(blocks):
        lines = [ln.rstrip() for ln in blocks[i].splitlines() if ln.strip()]
        heading = _norm(lines[0])
        body_lines = lines[1:] if len(lines) > 1 else []
        if heading in KNOWN_HEADINGS:
            sections[heading] = body_lines
        i += 1

    header_block = "\n\n".join(header_blocks).strip()
    return header_block, sections


def build_docx_basic(generated_text: str) -> bytes:
    """
    Fallback if no template is provided. Produces a simple DOCX.
    """
    doc = Document()
    for block in [b for b in (generated_text or "").split("\n\n") if b.strip()]:
        for line in block.splitlines():
            doc.add_paragraph(line)
        doc.add_paragraph("")  # spacing
    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()


def build_docx_from_template(template_docx_bytes: bytes, generated_text: str) -> bytes:
    """
    Uses the user-provided DOCX as a formatting template, and replaces section bodies
    under matching headings. This preserves the template’s formatting as closely as possible.
    """
    doc = Document(BytesIO(template_docx_bytes))

    header_block, sections = split_generated_into_sections(generated_text)

    # Build a list of paragraph indices that are headings
    heading_positions: List[Tuple[int, str]] = []
    for idx, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if not t:
            continue
        nt = _norm(t)
        if nt in KNOWN_HEADINGS:
            heading_positions.append((idx, nt))

    # Replace content between headings
    # Iterate in reverse so paragraph indices remain stable during deletions/insertions
    for pos_i in range(len(heading_positions) - 1, -1, -1):
        start_idx, heading_key = heading_positions[pos_i]
        end_idx = heading_positions[pos_i + 1][0] if pos_i + 1 < len(heading_positions) else len(doc.paragraphs)

        # Paragraphs between start_idx+1 and end_idx-1 are the body we replace
        body_range = list(range(start_idx + 1, end_idx))

        # Remove existing body paragraphs
        for j in reversed(body_range):
            if j < len(doc.paragraphs):
                _remove_paragraph(doc.paragraphs[j])

        # Insert new body
        new_lines = sections.get(heading_key, [])
        insert_after = doc.paragraphs[start_idx]

        # If empty, leave blank (do not invent)
        for line in new_lines:
            # Try to keep bullet feel if template supports it; otherwise normal paragraph
            para = insert_after.insert_paragraph_after(line)
            insert_after = para

    # Optional: Replace the very top header block if your template has a header area.
    # For MVP, we do NOT attempt to surgically rewrite the template header to avoid layout breakage.
    # If you want header replacement next, we can implement a safer rule (e.g., replace first N lines).

    out = BytesIO()
    doc.save(out)
    return out.getvalue()
