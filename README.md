# Resume Tailor Agent

Resume Tailor Agent is a personal resume builder that tailors your resume to a specific job description (JD) while explicitly avoiding assumptions. It uses a clarification quiz to collect missing details before generating output, and it can preserve your exact resume formatting when you provide an editable DOCX template.

## What This App Does

**Inputs**
- Existing resume as **PDF** (text extracted)
- Training material as **PDF(s)** (optional; text extracted)
- Target job description (paste text)
- Optional: extra responsibilities/achievements (paste text)
- Optional: existing resume **DOCX template** to preserve exact formatting

**Process**
1. Extract text from PDFs (resume + training docs)
2. Generate a **Clarification Quiz** to fill missing facts (contact info, target title, metrics, JD keyword confirmation, etc.)
3. Generate an ATS-friendly tailored resume (no fabricated facts)
4. Export:
   - **DOCX using template** (preserves formatting best)
   - or basic DOCX fallback if no template is provided

## Key Features

- **No-assumptions workflow**: the quiz collects missing facts instead of the system guessing.
- **PDF-based ingestion**: resume and training material uploaded as PDFs.
- **JD alignment**: helps align wording and skills to the job description without misrepresentation.
- **Template-preserving export**: if a DOCX template is supplied, the app replaces section content while retaining layout/styling.
- **ATS-friendly output**: plain-text preview and clean DOCX export.

## Why “Exact Formatting” Requires DOCX

PDFs do not reliably preserve editable formatting structure (styles, margins, columns, spacing).  
If you want the output resume to match your existing resume formatting as closely as possible, upload the **DOCX version** of your resume as a template.

If you only have a PDF, the app can still tailor content, but the exported formatting will be “best effort,” not exact.

## Tech Stack

- **Streamlit**: UI
- **pypdf**: PDF text extraction
- **pydantic**: structured quiz models
- **python-docx**: DOCX export and template-based formatting preservation

## Repo Structure

```text
.
├── streamlit_app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
├── src/
│   ├── __init__.py
│   ├── pdf_utils.py
│   ├── models.py
│   ├── quiz_engine.py
│   ├── resume_parser.py
│   ├── resume_generator.py
│   ├── exporter.py
│   └── prompts.py
├── tests/
└── outputs/            # local output artifacts (gitignored)
