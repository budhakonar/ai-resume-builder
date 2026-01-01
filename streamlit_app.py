import streamlit as st
from src.quiz_engine import build_clarification_quiz
from src.models import QuizQuestion
from src.pdf_utils import extract_text_from_pdf_bytes

from src.resume_parser import parse_resume
from src.resume_generator import generate_tailored_resume_text
from src.exporter import build_docx_basic, build_docx_from_template



st.set_page_config(page_title="Resume Tailor Agent", layout="wide")

st.title("Resume Tailor Agent")
st.caption("Tailor your resume to a job description, with a clarification quiz to avoid assumptions.")

tab1, tab2, tab3, tab4 = st.tabs(["1) Training Material", "2) Inputs", "3) Clarification Quiz", "4) Generate & Export"])

from src.pdf_utils import extract_text_from_pdf_bytes


with tab1:
    st.subheader("Training Material (PDF Upload)")
    st.write(
        "Upload supporting documents (brag doc, performance reviews, project docs). "
        "We extract the text and treat it as ground truth to avoid assumptions."
    )

    uploaded_pdfs = st.file_uploader(
        "Upload training material PDF(s)",
        type=["pdf"],
        accept_multiple_files=True
    )

    # Optional: allow user to add additional notes alongside PDFs
    extra_notes = st.text_area("Optional notes to add (plain text)", height=150)

    if "training_material_text" not in st.session_state:
        st.session_state.training_material_text = ""

    if uploaded_pdfs:
        combined_text_parts = []
        total_pages = 0

        for f in uploaded_pdfs:
            pdf_bytes = f.read()
            text, pages = extract_text_from_pdf_bytes(pdf_bytes)
            total_pages += pages

            combined_text_parts.append(
                f"\n\n---\nSOURCE FILE: {f.name}\nPAGES: {pages}\n---\n\n{text}"
            )

        combined_text = "\n".join(combined_text_parts).strip()

        if extra_notes.strip():
            combined_text = f"{combined_text}\n\n---\nUSER NOTES\n---\n\n{extra_notes.strip()}"

        st.session_state.training_material_text = combined_text

        st.success(f"Loaded {len(uploaded_pdfs)} PDF(s), total pages: {total_pages}")
        st.text_area(
            "Extracted training material (preview)",
            value=st.session_state.training_material_text[:6000],
            height=250,
            help="Showing the first ~6000 characters for preview."
        )
    else:
        st.info("No PDFs uploaded yet. Upload one or more PDFs to load training material.")

with tab2:
    st.subheader("Inputs")

    # 1) Existing resume as PDF
    resume_pdf = st.file_uploader(
        "Upload your existing resume (PDF)",
        type=["pdf"],
        accept_multiple_files=False
    )

    resume_text = ""
    if resume_pdf is not None:
        pdf_bytes = resume_pdf.read()
        resume_text, pages = extract_text_from_pdf_bytes(pdf_bytes)
        st.success(f"Loaded resume PDF: {resume_pdf.name} ({pages} page(s))")

        st.text_area(
            "Extracted resume text (preview)",
            value=resume_text[:6000],
            height=220,
            help="Preview only. We use the full extracted text internally."
        )
    else:
        st.info("Upload your resume PDF to proceed.")

    # 2) Optional template for exact formatting (DOCX)
    st.divider()
    st.subheader("Optional: Exact formatting template")
    template_docx = st.file_uploader(
        "Upload the editable resume template (DOCX) to preserve exact formatting",
        type=["docx"],
        accept_multiple_files=False
    )
    if template_docx is None:
        st.caption(
            "To preserve the exact look (fonts/margins/spacing), upload the DOCX version of your resume. "
            "PDF alone cannot be used as an exact formatting template."
        )

    # 3) Job description and extras
    jd_text = st.text_area("Job description (paste text)", height=250)
    extra_responsibilities = st.text_area("Extra responsibilities / achievements (optional)", height=150)

    # Persist for other tabs
    st.session_state.resume_text = resume_text
    st.session_state.jd_text = jd_text
    st.session_state.extra_responsibilities = extra_responsibilities
    st.session_state.template_docx_bytes = template_docx.read() if template_docx is not None else None



with tab3:
    st.subheader("Clarification Quiz")
    st.write(
        "The agent asks questions when information is missing. "
        "This prevents assumptions (dates, metrics, tools, scope, outcomes)."
    )

    # Pull current inputs (safe defaults)
    resume_text = st.session_state.get("resume_text", "")
    jd_text = st.session_state.get("jd_text", "")
    training_text = st.session_state.get("training_material_text", "")

    colA, colB = st.columns([1, 1])
    with colA:
        generate = st.button("Generate quiz", type="primary")
    with colB:
        reset = st.button("Reset quiz")

    if reset:
        st.session_state.pop("quiz_questions", None)
        st.session_state.pop("quiz_index", None)
        st.session_state.pop("quiz_answers", None)
        st.session_state.pop("quiz_complete", None)
        st.rerun()

    if generate:
        questions = build_clarification_quiz(resume_text, jd_text, training_text)
        st.session_state.quiz_questions = questions
        st.session_state.quiz_index = 0
        st.session_state.quiz_answers = {}
        st.session_state.quiz_complete = False
        st.rerun()

    questions = st.session_state.get("quiz_questions", [])
    if not questions:
        st.info("Click **Generate quiz** to create your clarification questions.")
    else:
        idx = st.session_state.get("quiz_index", 0)
        answers = st.session_state.get("quiz_answers", {})

        total = len(questions)
        idx = max(0, min(idx, total))  # guard

        if idx >= total:
            st.success("Quiz complete. Your answers are saved and will be used to generate the tailored resume.")
            st.session_state.quiz_complete = True

            # Show compact summary
            with st.expander("View collected answers"):
                for q in questions:
                    val = answers.get(q.key, "")
                    st.write(f"**{q.key}**: {val if val != '' else '(blank)'}")
        else:
            q: QuizQuestion = questions[idx]
            st.progress((idx) / total)
            st.markdown(f"**Question {idx + 1} of {total}**")
            st.write(q.prompt)
            if q.help:
                st.caption(q.help)

            current_val = answers.get(q.key)

            # Render input by question kind
            if q.kind == "text":
                val = st.text_area("Your answer", value=current_val or "", height=120)
            elif q.kind == "yesno":
                # map stored values to radio index
                options = ["Yes", "No"]
                default = 0 if (current_val in (None, "", "Yes")) else 1
                val = st.radio("Select one", options, index=default)
            elif q.kind == "select":
                val = st.selectbox("Select one", q.options or [], index=0)
            elif q.kind == "multiselect":
                val = st.multiselect("Select all that apply", q.options or [], default=current_val or [])
            else:
                val = st.text_area("Your answer", value=current_val or "", height=120)

            # Navigation
            c1, c2, c3 = st.columns([1, 1, 2])
            with c1:
                back = st.button("Back", disabled=(idx == 0))
            with c2:
                next_ = st.button("Next")
            with c3:
                skip = st.button("Skip (leave blank)", disabled=q.required)

            # Apply actions
            if back:
                st.session_state.quiz_index = max(0, idx - 1)
                st.rerun()

            if skip:
                answers[q.key] = ""
                st.session_state.quiz_answers = answers
                st.session_state.quiz_index = idx + 1
                st.rerun()

            if next_:
                # Save answer
                if q.kind == "multiselect":
                    answers[q.key] = val
                else:
                    answers[q.key] = (val or "").strip() if isinstance(val, str) else val

                # Required enforcement
                if q.required:
                    is_blank = answers[q.key] == "" or answers[q.key] == [] or answers[q.key] is None
                    if is_blank:
                        st.error("This question is required. Please provide an answer.")
                        st.stop()

                st.session_state.quiz_answers = answers
                st.session_state.quiz_index = idx + 1
                st.rerun()


with tab4:
    st.subheader("Generate & Export")

    resume_text = st.session_state.get("resume_text", "")
    jd_text = st.session_state.get("jd_text", "")
    training_text = st.session_state.get("training_material_text", "")
    quiz_answers = st.session_state.get("quiz_answers", {})  # from your quiz tab
    extra = st.session_state.get("extra_responsibilities", "")
    template_bytes = st.session_state.get("template_docx_bytes", None)

    if not resume_text:
        st.error("Please upload your resume PDF in the Inputs tab.")
        st.stop()

    if st.button("Generate tailored resume", type="primary"):
        parsed = parse_resume(resume_text)
        generated_text, meta = generate_tailored_resume_text(
            parsed=parsed,
            jd_text=jd_text,
            training_text=training_text,
            quiz_answers=quiz_answers,
            extra_responsibilities=extra,
        )

        st.session_state.generated_resume_text = generated_text
        st.session_state.generated_meta = meta

    generated_text = st.session_state.get("generated_resume_text", "")
    meta = st.session_state.get("generated_meta", {})

    if generated_text:
        st.text_area("Tailored resume (ATS plain text preview)", value=generated_text, height=400)

        with st.expander("Change log / Missing info / Notes"):
            for item in meta.get("change_log", []):
                st.write(f"- {item}")
            if meta.get("missing_info"):
                st.write("**Missing info**")
                for item in meta.get("missing_info", []):
                    st.write(f"- {item}")
            if meta.get("notes"):
                st.write("**Notes**")
                for item in meta.get("notes", []):
                    st.write(f"- {item}")

        st.divider()
        st.subheader("Export")

        if template_bytes:
            docx_bytes = build_docx_from_template(template_bytes, generated_text)
            st.success("Export will preserve the DOCX template formatting.")
        else:
            docx_bytes = build_docx_basic(generated_text)
            st.warning("No DOCX template uploaded. Export will use a basic format (not exact).")

        st.download_button(
            label="Download tailored resume (DOCX)",
            data=docx_bytes,
            file_name="tailored_resume.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

