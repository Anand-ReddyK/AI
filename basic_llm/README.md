# Basic LLM (Week 1)

Introductory scripts demonstrating core LLM API usage with Groq: basic completions, system prompts, streaming, token inspection, prompt engineering, and structured JSON extraction with Pydantic.

## Learning Progression

- **Week 1 — LLM Fundamentals**: Direct API calls, model discovery, prompt design, streaming responses, and schema-validated JSON outputs before moving on to applied extraction (`../resume_score/`) and retrieval (`../rag/`).

## Key Files & Symbols

- `hello_llm.py` — Minimal chat completion request to Groq.
- `available_models.py` — Lists models available via the Groq API.
- `system_llm.py` — Demonstrates system vs. user message roles.
- `tokens.py` — Inspects token usage returned by completions.
- `prompt_eng.py` — Prompt engineering experiments using `llm_ans(prompt)`.
- `streaming.py` — Streams completion tokens incrementally to stdout.
- `extract_info_json.py` — Extracts structured support ticket data into the Pydantic `Ticket` model.
- `jobd_parser.py` — Parses a job description into the structured Pydantic `JobD` model.

## Prerequisites

- Python 3.10+ with `groq`, `pydantic`, and `python-dotenv` installed.
- Environment variable in `.env` or shell:
  - `GROQ_API_KEY`

## How to Run

From this directory (`basic_llm/`):

```bash
python hello_llm.py
python available_models.py
python system_llm.py
python tokens.py
python prompt_eng.py
python streaming.py
python extract_info_json.py
python jobd_parser.py
```

---

[← Back to Root README](../README.md)
