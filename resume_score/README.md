# Resume Score (Weeks 1–2)

An applied structured-extraction and candidate-scoring pipeline that parses `.pdf` and `.docx` resumes and scores them against a target job description using Groq and Pydantic.

## Learning Progression

- **Weeks 1–2 — Applied Structured Outputs**: Builds directly on the Pydantic extraction patterns from `../basic_llm/jobd_parser.py`, combining document parsing with deterministic + LLM-assisted scoring before introducing RAG in `../rag/`.

## Key Files & Symbols

- `resume_parser.py` — End-to-end resume parsing and scoring script:
  - **Pydantic Models**: `JobD`, `MatchResult`, `Experience`, `Resume`
  - **Functions**: `read_pdf(file_path)`, `read_resume(file_path)`, `parse_resume(resume_text)`, `get_job()`, `final_score(job, resume)`, `main()`
- `resumes/` — Sample `.pdf` and `.docx` resumes used as input.

## Prerequisites

- Python 3.10+ with `groq`, `pydantic`, `python-dotenv`, and PDF/DOCX parsing dependencies installed.
- Environment variable in `.env` or shell:
  - `GROQ_API_KEY`

## How to Run

From this directory (`resume_score/`):

```bash
python resume_parser.py
```

---

[← Back to Root README](../README.md)
